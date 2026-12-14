import csv, io, json, math, sys, zipfile, shutil
from pathlib import Path
from datetime import date, timedelta
from collections import Counter, defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from rasterio.warp import transform

root, work = map(Path, sys.argv[1:])
crash = root / "01 Traffic Crash Hotspots"
drought = root / "02 Drought Monitoring"
counties = [f for f in json.loads((work/"counties.json").read_text())["features"] if f["id"].startswith("51")]
names = {f["id"]:f["properties"]["NAME"]+" "+f["properties"]["LSAD"] for f in counties}

def geo(path, features):
    path.write_text(json.dumps({"type":"FeatureCollection","features":features},separators=(",",":")),encoding="utf-8")

def table(path, rows):
    with path.open("w", newline="",encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(rows)

def outline(ax, values=None):
    rings, colors = [], []
    for f in counties:
        g=f["geometry"]
        for p in ([g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"]):
            rings.append(p[0])
            colors.append(values.get(f["id"], float("nan")) if values else 0)
    if values:
        from matplotlib.colors import Normalize
        import numpy as np
        pc=PolyCollection(rings, cmap="YlOrBr",norm=Normalize(0,100),edgecolor="#8c8275",linewidth=.25)
        pc.set_array(np.array(colors))
    else:
        pc=PolyCollection(rings, facecolor="#eaf1f0",edgecolor="#8caaa7",linewidth=.4)
    ax.add_collection(pc)
    ax.autoscale()
    ax.set_aspect(1/math.cos(math.radians(37.5)))
    ax.axis("off")
    return pc

points, cells, excluded = [], defaultdict(Counter), 0
for year in range(2021,2024):
    with zipfile.ZipFile(work/f"fars{year}.zip") as z:
        name=next(n for n in z.namelist() if Path(n).name.lower()=="accident.csv")
        for r in csv.DictReader(io.TextIOWrapper(z.open(name),encoding="utf-8-sig",errors="replace")):
            if int(r["STATE"])!=51: continue
            lon,lat=float(r["LONGITUD"]),float(r["LATITUDE"])
            if not (-84<lon<-75 and 36<lat<40):
                excluded+=1
                continue
            p={"year":year,"case":r["ST_CASE"],"fatalities":int(r["FATALS"]),"county_fips":f"51{int(r['COUNTY']):03d}"}
            points.append({"type":"Feature","geometry":{"type":"Point","coordinates":[lon,lat]},"properties":p})
geo(crash/"fatal_crashes.geojson",points)
xy=[p["geometry"]["coordinates"] for p in points]
for x,y,p in zip(*transform("EPSG:4326","EPSG:5070",*zip(*xy)),points):
    cells[math.floor(x/5000),math.floor(y/5000)][p["properties"]["year"]]+=1
rows=[["rank","grid_e","grid_n","latitude","longitude","crashes","2021","2022","2023"]]
hot=[]
for rank,((i,j),c) in enumerate(sorted(cells.items(),key=lambda item:(-sum(item[1].values()),item[0])),1):
    x,y=i*5000,j*5000
    lon,lat=transform("EPSG:5070","EPSG:4326",[x,x+5000,x+5000,x,x,x+2500],[y,y,y+5000,y+5000,y,y+2500])
    n=sum(c.values())
    rows.append([rank,i,j,lat[-1],lon[-1],n,*[c[k] for k in range(2021,2024)]])
    hot.append({"type":"Feature","properties":{"rank":rank,"crashes":n,"years_with_crashes":len(c)},"geometry":{"type":"Polygon","coordinates":[list(zip(lon[:5],lat[:5]))]}})
assert sum(r[5] for r in rows[1:])==len(points)
table(crash/"ranked_grid.csv",rows)
geo(crash/"crash_grid.geojson",hot)
fig,ax=plt.subplots(figsize=(13,6))
outline(ax)
ax.scatter(*zip(*xy),s=3,c="#1e6375",alpha=.35)
top=rows[1:11]
ax.scatter([r[4] for r in top],[r[3] for r in top],s=[r[5]*5 for r in top],facecolors="none",edgecolors="#c03b24",linewidth=1.3,label="Top 10 grid cells")
ax.legend(loc="lower right")
ax.set_title(f"Virginia fatal crashes, 2021–2023  |  {len(points):,} mapped crashes\nNHTSA FARS • ranked by counts in 5 km equal-area cells",loc="left")
fig.savefig(crash/"map.png",dpi=170,bbox_inches="tight")
(crash/"README.md").write_text(f"""# Virginia fatal crash hotspots

Open map.png for the overview. Load fatal_crashes.geojson and crash_grid.geojson into QGIS and style the grid by crashes. ranked_grid.csv includes cell centers and annual counts.

Source: https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars

Mapped {len(points):,} fatal crashes from 2021–2023. Excluded {excluded} rows with coordinates outside the Virginia bounding check. Each crash counts once. Ranked counts use a fixed 5 km EPSG:5070 grid with deterministic grid-index tie breaks. Counts reflect crash concentration and are unadjusted for traffic volume. Cell ranks can vary with grid placement.
""",encoding="utf-8")

history=defaultdict(dict)
with (work/"drought.json").open() as f:
    for r in csv.DictReader(f):
        history[r["FIPS"]][r["ValidStart"]]=float(r["D1"])
assert set(names)-set(history)=={"51515"} and set(history)<=set(names)
counties = [f for f in counties if f["id"] in history]
common=sorted(set.intersection(*(set(v) for v in history.values())))
train=[d for d in common if d<"2022"]
test=[d for d in common if d>="2022"]
errors=[[],[]]
forecast=[]
for key,series in history.items():
    mean=sum(series[d] for d in train)/len(train)
    for d,t in zip(test,test[4:]):
        errors[0].append(abs(series[t]-series[d]))
        errors[1].append(abs(series[t]-mean))
    target = date.fromisoformat(common[-1]) + timedelta(weeks=4)
    forecast.append([key,names[key],common[-1],target.isoformat(),series[common[-1]],mean])
mae=[sum(e)/len(e) for e in errors]
shutil.copyfile(work/"drought.json",drought/"weekly_usdm.csv")
table(drought/"four_week_forecast.csv",[["fips","locality","issue_date","target_date","persistence_d1_pct","historical_mean_d1_pct"],*forecast])
values={k:v[common[-1]] for k,v in history.items()}
for f in counties:
    f["properties"]["D1_or_worse_pct"]=values[f["id"]]
    f["properties"]["mean_weekly_D1_or_worse_pct"]=round(sum(history[f["id"]][d] for d in common)/len(common),3)
geo(drought/"locality_drought.geojson",counties)
fig,(ax,chart)=plt.subplots(2,1,figsize=(12,9),height_ratios=[2,1],layout="constrained")
fig.colorbar(outline(ax,values),ax=ax,label="Locality area in D1 or worse (%)",shrink=.8)
ax.set_title("Virginia drought conditions • "+common[-1],loc="left")
import datetime as dt
dates=[dt.date.fromisoformat(d) for d in common]
chart.plot(dates,[sum(v[d] for v in history.values())/len(history) for d in common],color="#a0521c",lw=1.2)
chart.set(ylabel="Mean locality D1+ (%)",ylim=(0,100),title="Weekly drought history • localities weighted equally")
chart.grid(alpha=.2)
fig.savefig(drought/"map_and_history.png",dpi=150)
(drought/"README.md").write_text(f"""# Virginia drought monitoring and four-week forecast

Open map_and_history.png for the overview. Load locality_drought.geojson into QGIS and style by D1_or_worse_pct or mean_weekly_D1_or_worse_pct. weekly_usdm.csv contains the source observations.

The {len(history)} localities share {len(common)} weekly dates from {common[0]} through {common[-1]}. The boundary source includes the former Bedford independent city (51515), which was removed because it has no observations in this USDM extract. D1 is the cumulative percent of locality area in moderate drought or worse.

The four-week forecast CSV compares persistence (carry forward the latest observation) with a 2010–2021 historical-mean baseline. A 2022–2025 holdout gave mean absolute errors of {mae[0]:.2f} and {mae[1]:.2f} percentage points respectively, pooling locality-weeks equally. Because the data end in 2025, this is a historical prototype. It does not use climate predictors.

Sources:
- https://www.droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx
- https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json
""",encoding="utf-8")
print(len(points),rows[1],len(history),mae)



