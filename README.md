# Virginia drought monitoring and four-week forecast

![Virginia drought conditions by locality and weekly drought history](./map_and_history.png)

Open map_and_history.png for the overview. Load locality_drought.geojson into QGIS and style by D1_or_worse_pct or mean_weekly_D1_or_worse_pct. weekly_usdm.csv contains the source observations.

The 133 localities share 836 weekly dates from 2009-12-29 through 2025-12-30. The boundary source includes the former Bedford independent city (51515), which was removed because it has no observations in this USDM extract. D1 is the cumulative percent of locality area in moderate drought or worse.

The four-week forecast CSV compares persistence (carry forward the latest observation) with a 2010–2021 historical-mean baseline. A 2022–2025 holdout gave mean absolute errors of 14.62 and 21.39 percentage points respectively, pooling locality-weeks equally. Because the data end in 2025, this is a historical prototype. It does not use climate predictors.

Sources:
- https://www.droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx
- https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json

## How to run

Open `map_and_history.png` for the map and trend chart. Load
`locality_drought.geojson` in QGIS and open `four_week_forecast.csv` to inspect
the forecast by locality.

To regenerate the outputs, place this folder alongside `01 Traffic Crash Hotspots`
under `CGIT`. The shared build uses the source data in the crash project. Run
these commands from the drought project folder:

```powershell
py -m pip install numpy matplotlib rasterio
py .\build_vectors.py .. '..\01 Traffic Crash Hotspots\source-data'
```
