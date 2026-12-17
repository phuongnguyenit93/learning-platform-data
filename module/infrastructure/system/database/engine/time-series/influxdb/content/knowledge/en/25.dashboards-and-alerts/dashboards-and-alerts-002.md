# Dashboards in InfluxDB 2.x and InfluxDB 3 Explorer

> **Chapter:** Dashboards and Alerts. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides building dashboards to monitor metrics, sensors, and events in two interfaces with different models: the InfluxDB 2.x UI and InfluxDB 3 Explorer. The focus is on creating dashboards/cells, writing appropriate queries, using variables and time controls, choosing visualizations, controlling refresh, sharing, and maintaining dashboards according to the capabilities of each generation.

A good dashboard helps operators quickly answer questions: is the system healthy, which metrics changed, when did the change start, which devices or regions are affected, and is the data fresh enough to trust? A page packed with charts but lacking context, units, time ranges, and clear filters is hard to use during an incident. Therefore, design from operational questions first, and then select queries, charts, and layouts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain dashboards, cells, and queries in the InfluxDB 2.x UI and InfluxDB 3 Explorer.
2. Create dashboards, add cells, adjust visualizations, and manage dashboards in InfluxDB 2.x.
3. Use Flux dashboard variables such as `v.timeRangeStart`, `v.timeRangeStop`, `v.windowPeriod`, and custom variables.
4. Select appropriate time ranges, timezones, refresh intervals, and presentation mode.
5. Use InfluxDB 3 Explorer to build dashboards from SQL/InfluxQL queries and Data Explorer.
6. Choose charts based on data shape and map Time, Value, Series, and State columns.
7. Use time controls, interval macros, cell time overrides, and compare in Explorer.
8. Share dashboards properly, export/import JSON, restore versions, and manage deleted dashboards.
9. Design performant dashboards, avoiding overly broad queries and overly frequent refreshes.
10. Distinguish visualization thresholds/annotations from an actual alert rule.

## 2. Dashboards, Cells, and Queries

### 2.1. Dashboards Are the Presentation Layer for Time-Series Data

A dashboard is a page aggregating multiple visual components. In InfluxDB 2.x, each data component is stored as a dashboard cell. In InfluxDB 3 Explorer, a dashboard is also a grid of cells; each cell runs a query and displays the result as a chart or table.

A cell typically consists of:
- Query: specifies the bucket/database, measurement/table, field/column, tag filters, and time range.
- Visualization: determines how the results are rendered.
- Name and description: informs viewers of the metric and purpose of the cell.
- Time behavior: whether the cell uses the dashboard-wide time range or its own range.
- Layout: position and size of the cell on the page.

Dashboards do not generate data on their own. If Telegraf or the application has not written metrics, queries return no points; if schemas or tags/fields are inconsistent, cells may return empty results or split series unexpectedly.

### 2.2. Distinguishing Dashboards from Alert Rules

Chart thresholds, warning colors, gauge ranges, or annotations help viewers spot anomalies on a dashboard. They do not automatically replace periodic evaluation and notification delivery mechanisms.

If you need notifications when CPU crosses a threshold or a sensor stops sending data, configure separate checks/alerts and notifications in Monitor & Alert or an integrated alerting system. Dashboards should display metrics, status, and context to help alert responders investigate. Do not assume a red threshold line on a chart will automatically send an email, webhook, or PagerDuty alert.

### 2.3. Choosing the Right Interface for the Server

| Platform | Interface | Primary Query | Dashboard Model |
| --- | --- | --- | --- |
| InfluxDB OSS/Cloud 2.x (TSM) | InfluxDB UI | Flux; InfluxQL via compatibility API | Dashboard cells, Flux variables, and time selector |
| InfluxDB 3 Core | InfluxDB 3 Explorer | SQL or InfluxQL | Dashboard cells, Data Explorer, time/interval macros |
| InfluxDB 3 Enterprise | InfluxDB 3 Explorer | SQL or InfluxQL | Same as Core; Explorer installation options depend on server version |
| Grafana with InfluxDB | Grafana | Depends on datasource and version | Grafana dashboards/panels, exchangeable via JSON with Explorer |

Do not copy Flux queries and `v.*` variables from InfluxDB 2.x and paste them directly into Explorer 3. InfluxDB 3 Explorer queries using SQL or InfluxQL; Flux is not a query language of InfluxDB 3 Core.

## 3. Designing a Dashboard Before Building It

### 3.1. Start from the Audience and Questions

A dashboard for an on-call SRE differs from a dashboard for a plant manager. Before creating cells, identify:
- Who will open the dashboard: on-call operators, developers, data analysts, or managers.
- What they need to detect within the first few seconds.
- Which metrics matter and their units.
- Whether comparisons by host, site, sensor, region, or service are needed.
- Which time range is appropriate: 15 minutes, 6 hours, 24 hours, 7 days, or 30 days.
- Whether raw data is needed for debugging or aggregated data for trends.
- Whether refresh frequency needs to be real-time or every few minutes.

Do not put every measurement into one dashboard simply because they are in the same bucket. Each dashboard should have a goal that can be stated in one sentence, e.g., "Monitor API health and request latency over the last 24 hours."

### 3.2. Layout Ordered by Investigation Flow

An operational layout can be divided into three tiers:

1. **Overall status:** Single Stat, Gauge, or small table for current state, request rate, error rate, p95 latency, and number of online sensors.
2. **Trends:** Line/Area charts showing changes over time, comparing hosts or sites.
3. **Isolation:** Ranking, table, Heatmap, or State timeline helping pinpoint which device, endpoint, or zone is anomalous.

Place the most important charts in prominent positions. Use cell names that clearly state the metric, dimension, and unit, such as "CPU usage — % by host," rather than "Chart 1."

### 3.3. Choosing Time Ranges and Resolution

| Purpose | Reference Time Range | Reference Resolution |
| --- | --- | --- |
| Investigating a recent spike | 15–30 minutes | Raw or 10–30 seconds |
| Shift monitoring | 6 hours | 1 minute |
| Daily report | 24 hours | 5 minutes |
| Weekly trend | 7 days | 15 minutes or 1 hour |
| Long-term comparison | 30–90 days | 1 hour or 1 day |

These are design guidelines, not hard limits. If a sensor sends every 10 minutes, there is no need to query a 1-second window. If you need to detect a 5-second spike, do not display only a 15-minute mean; also keep max/min or create a debug dashboard with raw points.

### 3.4. Standardizing Schemas and Units

A multi-cell dashboard is hard to read if the same quantity has multiple field names or different units. Standardize:
- Measurement/table names for the same metric type.
- Field keys and data types.
- Tag keys used for grouping, e.g., host, site, sensor_id.
- Units: %, ms, °C, requests/s, bytes.
- Timestamp and timezone conventions.
- Recognizable series/legend names.

If there are multiple hosts, use the `host` tag to separate series. Do not put constantly changing UUIDs/request IDs into tags just to create legend labels; high cardinality makes queries and visualizations hard to manage.

## 4. Creating Dashboards in InfluxDB 2.x

### 4.1. Creating a New Dashboard

In the InfluxDB 2.x UI:

1. Open the InfluxDB UI and select **Dashboards** in the navigation bar.
2. Select **Create Dashboard**, then **New Dashboard**.
3. Give the dashboard a meaningful name, e.g., Production API Overview.
4. Open the newly created dashboard.
5. Use **Add Cell** to create a new visualization.

Menu labels may vary slightly between UI versions, but the core model remains a dashboard containing cells. You can import an existing dashboard JSON or clone a dashboard to create environment-specific variants.

### 4.2. Creating a Cell from Data Explorer

1. In the dashboard, click **Add Cell** to open Data Explorer.
2. Select the source bucket.
3. Select measurement, field, and tag filters using Query Builder or switch to Script Editor to write Flux.
4. Select a time range covering the data to view.
5. Select an appropriate visualization.
6. Run the query and inspect the results.
7. Name the cell and save it back to the dashboard.

Query Builder is useful for exploring schemas or building basic queries. Script Editor is suitable when you need `aggregateWindow()`, multiple filters, variables, calculations, or complex Flux logic.

### 4.3. Flux Example for a CPU Cell

Assume the `telemetry` bucket has measurement `cpu`, field `usage_user`, and tag `host`. The cell below uses the dashboard's time variables and a custom `host` variable:

~~~flux
from(bucket: v.bucket)
    |> range(
        start: v.timeRangeStart,
        stop: v.timeRangeStop,
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.host == v.host
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "cpu_mean")
~~~

`v.bucket` and `v.host` are custom dashboard variables created by the user. `v.timeRangeStart` and `v.timeRangeStop` come from the time range selector. `v.windowPeriod` is the window width computed from the query range and cell dimensions, avoiding the need to return a point for every raw sample when the viewer zooms out to a long range.

### 4.4. Saving and Verifying the Cell

After running the query:
- Verify the correct measurement and field.
- Verify the tag filter produces the expected number of series.
- Verify timestamps fall within the time range.
- Verify units and legends.
- Verify behavior when the query returns no data.
- Save the cell and return to the dashboard.

Do not assume a chart is correct just because it draws a line. A chart can render while having the wrong unit, wrong timezone, wrong field, or semantically incorrect aggregation.

## 5. Dashboard Variables in InfluxDB 2.x

### 5.1. Predefined Variables

The InfluxDB 2.x UI provides several dashboard variables in the `v` record:

| Variable | Meaning | Where Commonly Used |
| --- | --- | --- |
| v.timeRangeStart | Start of the selected time range | `range(start: ...)` |
| v.timeRangeStop | End of the selected time range | `range(stop: ...)` |
| v.windowPeriod | Aggregation window width suited to the time range | `aggregateWindow(every: ...)` |

These variables allow a cell query to adapt to the time selector without manually editing timestamps. `v.windowPeriod` typically increases when users select a wider time range, adjusting point density on the chart.

### 5.2. Creating Custom Variables

Custom variables allow viewers to switch site, host, measurement, or bucket via a dropdown. InfluxDB 2.x supports these variable types:
- **Map:** a list of key/value pairs, suitable when displaying human-readable names while querying with technical IDs.
- **Query:** fetches a list of values from a Flux query result.
- **CSV:** a static list of values, suitable when querying the database is unnecessary.

Variables are referenced using dot notation like `v.host`. Dashboard variables are scoped to the organization.

### 5.3. Query Variable Example Fetching a List of Hosts

A query variable only reads values from the `_value` column and only uses the first table of the output stream. Therefore, you need to rename the tag column to `_value` and merge into a single table before building the list:

~~~flux
from(bucket: "telemetry")
    |> range(start: -30d)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> keep(columns: ["host"])
    |> group()
    |> distinct(column: "host")
    |> rename(columns: {host: "_value"})
    |> sort(columns: ["_value"])
~~~

Create a custom variable named `host` of type Query and use the query above to populate the dropdown. Cells can then filter:

~~~flux
|> filter(fn: (r) => r.host == v.host)
~~~

If a query variable returns multiple tables, the UI only uses the first table. Use `group()` to combine the list into a single table. Do not reference predefined dashboard variables inside the query used to populate a custom variable.

### 5.4. Sharing URLs with Variables

When a variable value is selected on a dashboard, the UI appends the value to the URL as `vars[variable_name]`. This lets you reopen the dashboard with the chosen host/site preselected. The URL preserves the display selection; data access still depends on authentication and organization/token permissions.

## 6. Controlling a 2.x Dashboard

### 6.1. Time Range and Timezone

Use the time range selector to pick a quick range or custom range. Dashboards in 2.x support selecting Local or UTC timezone; custom time ranges use the selected timezone.

For multi-region systems, UTC helps avoid confusion when comparing logs/metrics across regions. For on-site operators at a single location, Local may be easier to read. The key is to document the timezone in operational procedures and never mix offset-less local timestamps with UTC.

### 6.2. Dashboard Refresh

You can refresh the entire dashboard or an individual cell. Choose the refresh interval based on ingest cadence and observation needs:
- Infrastructure metrics updating every 10 seconds may use a 10–30 second refresh if queries are lightweight.
- Minute-level trend reports may only need to refresh every minute or every few minutes.
- Historical dashboards that rarely change can be refreshed manually.

Refreshing too frequently increases concurrent queries, CPU, and IO. If a dashboard has many cells and each cell scans many series, a short interval can generate heavier load than expected.

### 6.3. Notes and Presentation Mode

Dashboards in 2.x support note cells written in Markdown. Notes can explain normal thresholds, recent deployments, owner names, or troubleshooting steps when a query returns no data. You can enable showing a note only when a query returns no data to help viewers understand the empty state.

Presentation mode displays the dashboard full screen, suitable for NOC screens or dedicated monitoring displays. Dark/light mode can be toggled according to the viewing environment.

## 7. Managing 2.x Dashboards

### 7.1. Clone, Import, and Export

Dashboards can be cloned to create dedicated versions for staging, production, or individual teams. The UI supports importing dashboards from JSON files or pasting JSON into the import dialog. Export dashboards to back them up or move them to another environment.

When importing a dashboard, verify:
- Buckets or DBRP mappings in the target environment.
- Whether variables exist in the target organization.
- Whether the user's token has read access to the buckets.
- Whether queries use the matching measurements/fields/tags.
- Whether the time range and visualizations suit the new data.

Dashboard JSON does not automatically grant data access. Viewers opening the dashboard need appropriate permissions on the organization and buckets.

### 7.2. ID and URL

Each dashboard has its own ID; the ID typically appears in the URL when opening the dashboard. Use the ID to identify the dashboard when managing it or calling the corresponding API/CLI. Do not treat a URL as the sole backup; export JSON and store it in configuration management if the dashboard is an important operational asset.

## 8. What Is InfluxDB 3 Explorer?

### 8.1. Role of Explorer

InfluxDB 3 Explorer is a web application for querying, visualizing, and managing data in InfluxDB 3 Core and Enterprise. Explorer includes Data Explorer for writing SQL/InfluxQL, browsing schemas, running queries, and saving results as dashboard cells.

Explorer is not a renamed InfluxDB 2.x UI. Key differences:
- InfluxDB 2.x uses Flux dashboard queries and `v.*` dashboard variables.
- InfluxDB 3 Explorer uses SQL or InfluxQL.
- Explorer has dashboard time controls and SQL macros like `$__interval` and `$__dateBin(column)`.
- Dashboards in Explorer belong to the user who created them; share with other users via export/import.
- How Explorer is installed depends on the server and Explorer versions.

### 8.2. Installation Depends on Server Version

According to current Explorer documentation:
- InfluxDB 3 Enterprise v3.11 and later embeds Explorer as a WebAssembly (WASM) component, requiring no separate container.
- InfluxDB 3 Core runs Explorer as a standalone Docker container.
- InfluxDB 3 Enterprise prior to v3.11 also requires standalone Docker; Docker remains an option on newer Enterprise versions.

Check the server version and corresponding Explorer installation guide before looking for the UI. Do not assume every InfluxDB 3 release has the same UI path or Explorer deployment model.

### 8.3. Query Language

In Data Explorer, select SQL or InfluxQL. You can browse databases/tables/columns in the schema panel, write queries, select a time range, and execute them. Flux is not a supported query language in InfluxDB 3 Core.

## 9. Creating Dashboards and Cells in InfluxDB 3 Explorer

### 9.1. Creating a Dashboard

1. Open Dashboards in Explorer.
2. Click Create New.
3. Enter a Dashboard Title.
4. Click Create Dashboard.
5. Create the first cell or import an existing dashboard JSON.

A dashboard is a grid of cells, each running a query and displaying a chart or table.

### 9.2. Adding a Cell from Data Explorer

1. Inside the dashboard, click Create cell.
2. Explorer opens Data Explorer in add-cell-to-dashboard mode.
3. Select the database and write SQL or InfluxQL.
4. Select a time range and run the query.
5. Choose the visualization type and chart options.
6. Name the cell.
7. Click Save to dashboard.

You can save an existing Data Explorer tab to a dashboard using Save to Dashboard. To edit a cell, open the cell menu and select Open in Data Explorer; after modifying the query, save it back to the cell.

### 9.3. SQL Example for a CPU-by-Host Cell

The example below uses the `$__dateBin(time)` macro to bin data according to the dashboard's selected interval:

~~~sql
SELECT
    $__dateBin(time) AS time,
    host,
    avg(usage_user) AS cpu
FROM cpu
GROUP BY 1, host
ORDER BY 1
~~~

Select a time range on the dashboard before using the macro. Explorer computes the interval from the time range and lets users pin a fixed interval if desired. The query returns a time column, a `host` dimension column, and a numeric `cpu` value, fitting a multi-series line chart.

If you need a raw table, you can query `time`/`host`/`value` columns directly and select the Table visualization. If you need top hosts, aggregate by host and sort/limit in SQL accordingly.

### 9.4. Editing Layout

Dashboards open in view mode to prevent accidental cell dragging. Click Edit layout to drag cells, resize them, add rows, and group cells by goal. Click Save to persist or Cancel to discard changes. You can add titles/descriptions to dashboards and cells so operators understand the content without opening queries.

## 10. Visualizations in InfluxDB 3 Explorer

### 10.1. Explorer Maps Columns to Roles

Explorer identifies column roles:
- **Time:** the time axis.
- **Value:** numeric column to plot.
- **Series:** tag/text column used to split lines or group data.
- **Ignored:** columns omitted from the chart.

If a query returns unclear column names, alias them explicitly in SQL and verify the Data/Chart options section. For example, `avg(usage_user) AS cpu_percent` is easier to read than a default expression name.

### 10.2. Choosing a Chart by Question

| Visualization | Use When | Required Data |
| --- | --- | --- |
| Table | Inspecting values, debugging, or exporting data | Any result set |
| Line | Viewing trends over time | Time and numeric columns |
| Area | Comparing trends with shaded areas | Time and numeric columns |
| Bar | Comparing groups/categories | Numeric column |
| Single Stat | Displaying a current or aggregated single value | Numeric column |
| Gauge | Displaying a value against a scale/thresholds | Numeric column |
| Pie | Proportions among groups | Numeric and at least two positive slices |
| Scatter | Relationship between two quantities | Two numeric columns |
| Ranking | Ranking series by value | Numeric |
| Histogram | Value distribution | Numeric |
| Heatmap | Density/values across time buckets and series | Time and numeric |
| Candlestick | Open/high/low/close per bucket | OHLC or a single value column |
| State timeline | States over time, e.g., ok/warning/down | Time and state |

Histogram, Heatmap, Candlestick, and State timeline are available in Explorer v1.12+. Check the Explorer version before instructing users to look for these newer chart types.

### 10.3. Customizing Charts

Chart options allow configuring:
- Column roles.
- Units and value formatting.
- Thresholds and threshold-based colors.
- X/Y axes, and a second Y axis when supported by the chart.
- Legend, series colors, and per-series overrides.
- Zooming, downloading chart PNGs, and copying chart options across cells.

Thresholds in a chart are solely a visual presentation of values. To receive notifications, separate alerts/checks must be configured.

### 10.4. Large Result Display Limits

To keep charts smooth, Explorer v1.12+ automatically downsamples certain charts when results exceed 1,500 rows per series or 50,000 rows total. Line, Bar, Area, Scatter, Single Stat, Gauge, Pie, and Ranking charts divide the time range into buckets and preserve the highest/lowest values to retain peaks.

Histogram, Heatmap, Candlestick, and State timeline render up to 50,000 rows and do not downsample with the mechanism above. For larger results, some charts suggest grouping by time in the query.

Downsampling in the visualization layer does not replace query optimization or database retention/downsampling. If a query scans billions of raw points, it can still take significant time before Explorer draws the result. Filter the time range, select only needed columns, and aggregate appropriately in SQL/InfluxQL.

## 11. Time Range, Refresh, and Cell Time in Explorer

### 11.1. Dashboard Time Control

Dashboards and Data Explorer share a common time control. You can select quick ranges or enter:
- Offset from now: `now-6h`.
- Rounded anchor: `now-1d/d` (start of yesterday).
- Duration: `13h`.
- Absolute time: a specific date/time.

Local or UTC timezone applies across Explorer. You can drag on a chart to zoom into a smaller range and double-click to zoom out.

For InfluxDB 3 Core, current documentation limits the maximum time range to 72 hours. When working with Core, do not design dashboards requiring a single query beyond this limit; split export ranges or use an appropriate aggregation layer. Do not assume the 72-hour limit applies identically to all Enterprise/Cloud deployments.

### 11.2. Linking to a View

A dashboard URL can preserve time range, timezone, refresh, interval, and comparison. Copy link captures an absolute time range by default; enable Keep relative to link if you want the link to reopen a relative range such as the last 6 hours. Set as default saves the range, refresh, and interval as defaults when opening the dashboard.

A view link does not equate to sharing the dashboard with other users. Explorer dashboards belong to the user who created them (or the browser on servers without sign-in); the link only opens the dashboard for that user. To send a dashboard to someone else, export the file and have them import it.

### 11.3. Auto-Refresh

Click Refresh to re-run cell queries. You can choose a fixed interval or Auto to match the time range. Explorer pauses auto-refresh in hidden tabs and only queries visible cells to reduce load.

When someone else updates a dashboard, Refresh does not automatically fetch the new dashboard configuration; a page reload is required. This differs from simply rerunning cell queries.

### 11.4. Per-Cell Time Ranges

By default, cells Follow dashboard and use the dashboard-wide time range. This can be changed to:
- **Relative range:** the cell uses its own range ending at now, e.g., last 24 hours.
- **Shift by:** shifts the dashboard window into the past, e.g., back by one day.
- **Ignore dashboard time:** the query runs using its own explicit time filter.

For example, the dashboard shows the current 6 hours while one cell uses Shift by 1d to compare the same time window from the previous day. Use clear descriptions or cell titles so viewers know the two charts do not share the same time range.

### 11.5. Compare and Interval

Compare lets you overlay Previous period, Previous day, Previous week, or a custom shift. Time-series charts plot the previous period behind the current period; Single Stat can show the change. Compare requires an explicit time range (not Default mode) and is not saved or exported with the dashboard.

Interval is the aggregation bucket width used by the chart. Explorer chooses it automatically from the time range; users can pin a specific interval. In SQL queries, use:
- `$__interval`: the currently selected interval value.
- `$__dateBin(column)`: expression binning the time column by the dashboard interval.

Example:

~~~sql
SELECT
    $__dateBin(time) AS time,
    host,
    avg(usage_user) AS cpu
FROM cpu
GROUP BY 1, host
ORDER BY 1
~~~

These macros require a dashboard time range. If the cell query contains its own time filter, choose compatible cell time behavior so the dashboard and query do not conflict.

## 12. Organizing, Searching, Sharing, and Restoring Explorer Dashboards

### 12.1. Organizing Cells and Annotations

Explorer v1.12+ supports rows to group cells, a shared cursor to read multiple charts at the same timestamp, consistent series colors, and annotations to mark events. Annotations can note deployments, restarts, configuration changes, or maintenance; they provide context when inspecting metric fluctuations.

Search cells, series, queries lets you search by cell name, query text, series, and units. Cells can be opened full screen, downloaded as PNG/CSV, or the dashboard can be printed.

### 12.2. Export and Import

Explorer exports dashboards as Grafana dashboard JSON. Files can be used to:
- Back up dashboards.
- Transfer dashboards to another Explorer instance.
- Exchange with Grafana.
- Import Grafana dashboards into Explorer.

When exporting for another instance, enable Share with another instance so that on import you can map the database to a database in the target environment. Supported queries, chart types, options, time range, auto-refresh, rows, shared cursor, and cell time can be preserved; settings that cannot be represented in Grafana will be listed.

After import, check queries and database mappings. Do not assume every Grafana panel transfers intact; panels with unrecognized query targets or unsupported chart types may be skipped or converted to Line charts.

### 12.3. Version History and Recently Deleted

Explorer v1.12+ saves a version whenever a dashboard changes and retains the most recent 50 versions. Go to the dashboard menu > Version history to view or restore a previous version. Restoring creates a new version, so it can be undone.

Deleted dashboards remain in Recently deleted for 30 days and can be restored from the Dashboards page. This is an in-Explorer recovery mechanism and does not replace periodic backups/exports.

## 13. Comparing InfluxDB 2.x UI and InfluxDB 3 Explorer

| Capability | InfluxDB 2.x UI | InfluxDB 3 Explorer |
| --- | --- | --- |
| Primary query language | Flux | SQL or InfluxQL |
| Dashboard structure | Dashboard + cells | Grid-based dashboard + cells |
| Query editor | Query Builder and Script Editor/Data Explorer | Data Explorer SQL/InfluxQL |
| Dashboard variables | `v.timeRangeStart`, `v.timeRangeStop`, `v.windowPeriod`, custom Map/Query/CSV | Dashboard time control and SQL macros |
| Time range | Selector, custom range, Local/UTC | Shared time control with Data Explorer, Local/UTC |
| Refresh | Manual, refresh dashboard or cell | Manual/auto; pauses on hidden tabs, queries visible cells only |
| Per-cell time | Custom-designed Flux queries/variables | Follow, Relative, Shift by, Ignore dashboard time |
| Period comparison | Built with Flux queries | Compare previous period/day/week/custom shift in Explorer v1.12+ |
| Charts | InfluxDB 2.x UI visualizations | 13 chart types; four new types in Explorer v1.12+ |
| Sharing | Export/import JSON, clone; URLs can carry variables | User-owned dashboards; export/import to share with other users/instances |
| Version history | Managed per respective UI/server features | Retains 50 versions; restore deleted within 30 days in v1.12+ |
| UI installation | Bundled with InfluxDB 2.x UI | Enterprise v3.11+ embeds WASM; Core uses standalone Docker |

The biggest difference when migrating a dashboard from 2.x to 3 Explorer is queries and variables. Convert Flux to SQL/InfluxQL, replace `v.*` with time controls/interval macros or appropriate literals/filters, and verify chart column roles and database mappings.

## 14. Lab: Building a Sensor and CPU Monitoring Dashboard

### 14.1. Sample Data and Questions

Assume the system has:
- Measurement/table `temperature`, field `value`, tags `site` and `sensor_id`.
- Measurement/table `cpu`, field `usage_user`, tag `host`.

The dashboard needs to answer:
1. What is the current temperature at the selected site?
2. How has temperature changed over 24 hours?
3. Which sensor has the highest value?
4. Are there CPU spikes per host?
5. How old is the latest data point?

### 14.2. Practice on InfluxDB 2.x

1. Create a dashboard named Plant and Host Overview.
2. Create custom variables `bucket` and `site`.
3. Create a Single Stat cell for the latest temperature value.
4. Create a Line chart cell for temperature over time.
5. Create a Table or Ranking cell for sensors/sites.
6. Create a Line chart cell for CPU by host.
7. Use `v.timeRangeStart`, `v.timeRangeStop`, and `v.windowPeriod`.
8. Select UTC or Local timezone per operational procedure.
9. Choose a refresh interval matching ingest cadence.
10. Add a note describing units, thresholds, and owner.
11. Test the dashboard with a site that has no data and a very old time range.

### 14.3. Practice on InfluxDB 3 Explorer

1. Connect Explorer to InfluxDB 3 Core or Enterprise.
2. Open Data Explorer and select the database containing the `temperature` and `cpu` tables.
3. Run an SQL/InfluxQL query for temperature, choosing Line or Single Stat.
4. Run a CPU query with `$__dateBin(time)` to aggregate by dashboard interval.
5. Select chart types and chart options, setting units/thresholds/legends.
6. Save each query as a dashboard cell.
7. Use Edit layout to organize cells into rows.
8. Set the time range to 24 hours and select auto-refresh.
9. Create a cell with Shift by 1d to compare against the same period the previous day.
10. Export the dashboard JSON, import it into a test instance, and verify database mapping.

### 14.4. Acceptance Criteria

- [ ] Dashboard has a clear title and goal description.
- [ ] Every cell has a name, unit, and suitable visualization.
- [ ] Time range and timezone are consistent.
- [ ] Queries filter site/host/sensor accurately.
- [ ] Empty data is explained and not displayed as 0 unless a rule dictates it.
- [ ] Refresh interval does not cause excessive load.
- [ ] Long-term charts have appropriate aggregation/downsampling.
- [ ] Import/export preserves queries and mappings.
- [ ] Dashboards are not mistaken for alert rules.
- [ ] Dashboard recipients have permissions for the required data.

## 15. Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Cell has no data | Wrong bucket/database, measurement/table, field, or time range | Test the query in Data Explorer and confirm data exists |
| Chart shows only one line despite multiple hosts | Query/grouping drops the `host` dimension or chart does not recognize the series column | Keep the `host` tag/column and verify the Series role |
| 2.x dashboard does not update when picking a host | Query does not use `v.host` or custom variable is misnamed | Check variable name and Flux reference |
| Query variable dropdown shows only partial hosts | Query variable returns multiple tables; UI only uses the first table | Use `group()` and return the list in `_value` |
| 2.x chart point density changes when zooming | `v.windowPeriod` adjusts window by range | Expected behavior; verify aggregation and pick appropriate resolution |
| Explorer reports unable to plot chart | Query lacks required time/numeric/state columns or column roles are wrong | Choose a compatible chart, alias columns, and adjust Data/Chart options |
| Explorer 3 fails to run Flux | InfluxDB 3 Explorer uses SQL/InfluxQL | Rewrite the query in SQL or InfluxQL |
| Dashboard link fails to open for colleagues | Explorer dashboards belong to the creator | Export the dashboard and let others import it |
| Imported dashboard has empty cells | Target environment has different database mapping or schema | Select the right database and fix table/column names in queries |
| Large chart gets downsampled | Explorer v1.12+ auto-downsamples some chart types above thresholds | Aggregate in the query or use table/export for full detail |
| Explorer auto-refresh stops in background tab | Explorer pauses refresh on hidden tabs | Bring tab to foreground or refresh manually when needed |
| Core query hits time range limit | InfluxDB 3 Core limits to max 72 hours per current docs | Split queries into smaller ranges or use aggregated data |
| Restored dashboard version differs from original | Restoring creates a new version | Check Version history and choose the right snapshot to restore |
| Threshold changes color but sends no notification | Thresholds are visualization settings | Create separate checks/alerts and notifications |

## 16. Self-Check Exercises

### Exercise 1 — What Is a Cell?

What visual components make up an InfluxDB 2.x dashboard?

**Answer:** A dashboard contains one or more dashboard cells. Each cell runs a query and displays the result using a visualization.

### Exercise 2 — Time Variables

In a Flux dashboard query, which variables pull start and stop from the time range selector?

**Answer:** `v.timeRangeStart` and `v.timeRangeStop`.

### Exercise 3 — Aggregation Width

Why do 2.x dashboards use `v.windowPeriod` instead of always setting `every: 1s`?

**Answer:** `v.windowPeriod` scales with the query range and cell dimensions, reducing point density when zooming out to long ranges.

### Exercise 4 — Query Variable

Which column and table of the output stream does a 2.x query variable use?

**Answer:** Only the `_value` column and the first table. Call `rename()` to `_value` and `group()` into one table if necessary.

### Exercise 5 — Variable Types

When a site list is static and does not require querying InfluxDB, which variable type should be used?

**Answer:** CSV variable. If you need to map human-readable names to technical IDs, use a Map variable.

### Exercise 6 — Explorer Query Language

Can Flux be run directly inside InfluxDB 3 Explorer?

**Answer:** No. Explorer uses SQL or InfluxQL; Flux is not supported in InfluxDB 3 Core.

### Exercise 7 — Explorer Time Interval

Which macro in Explorer bins a time column by the dashboard interval?

**Answer:** `$__dateBin(column)`. `$__interval` provides the current interval value. These macros require a dashboard time range.

### Exercise 8 — Cell Time Override

The dashboard displays the last 6 hours, and one cell needs to show the same timeframe from the previous day. Which setting should be used?

**Answer:** Cell settings > Shift by 1d.

### Exercise 9 — Sharing Explorer Dashboards

Why might sending Copy link alone not be enough for a colleague to open a dashboard?

**Answer:** Explorer dashboards belong to the creator; a view link does not grant a copy of the dashboard to another user. Export the dashboard and let the recipient import it.

### Exercise 10 — Dashboards and Alerts

Does a Gauge turning red upon exceeding a threshold automatically fire a webhook?

**Answer:** No. Colors/thresholds are visualization settings. Separate checks/alerts and notifications are needed to send alerts.

## 17. Pre-Production Dashboard Checklist

- [ ] Dashboard has a clear goal and target audience.
- [ ] Key KPIs are placed prominently.
- [ ] Cells have clear names, descriptions, units, and legends.
- [ ] Queries use appropriate time ranges and filter early.
- [ ] Raw points are used only when detailed investigation is required.
- [ ] 2.x dashboards use properly named variables in the right organization scope.
- [ ] Query variables return `_value` in a single table.
- [ ] Explorer 3 uses SQL/InfluxQL, not Flux.
- [ ] Timezone is standardized and explicitly noted.
- [ ] Refresh interval balances freshness and query load.
- [ ] Chart large-result/downsampling behavior is understood.
- [ ] Cells with custom time ranges are annotated to avoid misleading comparisons.
- [ ] Dashboard export/backup is taken before major changes.
- [ ] Dashboard recipients have permissions on the data.
- [ ] Alert notifications are configured separately if business operations require alerting.
- [ ] Tested empty queries, long time ranges, and disconnected sensors/hosts.

## 18. Key Takeaways

- A dashboard is a collection of cells; each cell has a query, visualization, title, and time behavior.
- InfluxDB 2.x UI uses Flux dashboard queries and `v.*` variables.
- `v.timeRangeStart`, `v.timeRangeStop`, and `v.windowPeriod` tailor queries to the time selector and appropriate resolution.
- 2.x custom variables include Map, Query, and CSV; query variables read `_value` from the first table.
- InfluxDB 3 Explorer uses SQL or InfluxQL, featuring Data Explorer and dashboard cells; it does not use Flux.
- Explorer v1.12+ includes time/interval controls, auto-refresh, cell time overrides, compare, chart types, version history, and import/export.
- Explorer dashboards are user-owned; export/import is the way to share dashboards with other users.
- Enterprise v3.11+ embeds Explorer; Core uses standalone Docker.
- Chart thresholds and annotations help explain data but do not replace alert rules/notifications.
- Optimize dashboards with sensible time ranges, early filters, aggregations, reasonable refresh rates, and appropriately sized query results.

## Official References

1. [InfluxDB OSS v2 — Get started visualizing data: dashboard, cells, and variables](https://docs.influxdata.com/influxdb/v2/get-started/visualize/)
2. [InfluxDB OSS v2 — Create a dashboard: create, import, clone, cells, and notes](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/create-dashboard/)
3. [InfluxDB OSS v2 — Control a dashboard: timezone, refresh, time range, and presentation mode](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/control-dashboard/)
4. [InfluxDB OSS v2 — Use and manage dashboard variables](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/)
5. [InfluxDB OSS v2 — Dashboard variable types: Map, Query, and CSV](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/variable-types/)
6. [InfluxDB 3 Explorer — Build dashboards: cells, layout, share, manage](https://docs.influxdata.com/influxdb3/explorer/dashboards/)
7. [InfluxDB 3 Explorer — Install Explorer: Core and Enterprise version requirements](https://docs.influxdata.com/influxdb3/explorer/install/)
8. [InfluxDB 3 Explorer — Query data in Data Explorer: SQL and InfluxQL](https://docs.influxdata.com/influxdb3/explorer/data-explorer/)
9. [InfluxDB 3 Explorer — Visualize data: chart types, column roles, and large results](https://docs.influxdata.com/influxdb3/explorer/visualize-data/)
10. [InfluxDB 3 Explorer — Chart options: units, thresholds, axes, colors, and legends](https://docs.influxdata.com/influxdb3/explorer/visualize-data/chart-options/)
11. [InfluxDB 3 Explorer — Set dashboard time and refresh](https://docs.influxdata.com/influxdb3/explorer/dashboards/time-and-refresh/)
12. [InfluxDB 3 Explorer — Import and export dashboards/Grafana JSON](https://docs.influxdata.com/influxdb3/explorer/dashboards/grafana/)
13. [InfluxDB 3 Explorer — Restore dashboard versions and deleted dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/versions/)
14. [InfluxDB OSS v2 — Use annotations in dashboards](https://docs.influxdata.com/influxdb/v2/visualize-data/annotations/)

*Content distinguishes between InfluxDB OSS/Cloud 2.x UI and InfluxDB 3 Explorer. Newer features such as Heatmap, Candlestick, State timeline, version history, and embedded Explorer depend on the Explorer version; cross-check against your actual release before operating. This lesson focuses on dashboards and visualizations; configuring alerts/checks/notifications is covered separately. Lesson has not yet passed the STEP 6 NEW specialist Content QA round.*