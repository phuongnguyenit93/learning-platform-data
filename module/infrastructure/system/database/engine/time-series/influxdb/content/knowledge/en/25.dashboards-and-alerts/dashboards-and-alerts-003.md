# Dashboard Variables, Tag Filters, and Dynamic Time Ranges

> **Chapter:** Dashboards and Alerts  
> **Scope:** InfluxDB OSS 2.x and InfluxDB Cloud (TSM), using the dashboard UI and Flux. This lesson focuses on custom dashboard variables, Query/Map/CSV variables, filtering tags by user selection, and the three built-in time variables. Syntaxes for Chronograf/InfluxDB 1.x, Grafana, and InfluxDB 3 are distinguished separately to prevent misuse.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain which parts of a Flux query a dashboard variable modifies and why variables should be used instead of manually editing queries.
2. Distinguish custom variables from the built-in variables `v.timeRangeStart`, `v.timeRangeStop`, and `v.windowPeriod`.
3. Create Query variables that fetch tag values from a bucket using `schema.tagValues()` or `schema.measurementTagValues()`.
4. Create Map variables to display human-friendly labels while passing IDs or technical values into queries.
5. Create CSV variables for static lists without querying the database.
6. Reference variables in Flux using `v.variableName` or `v["variableName"]`.
7. Combine tag, measurement, field, and time range filters in a single dashboard cell.
8. Use `v.windowPeriod` to automatically adjust data granularity based on time range and cell dimensions.
9. Organize multi-cell dashboards sharing a common filter, share URLs with variables, and select an appropriate timezone.
10. Diagnose empty variables, queries that do not update on selection changes, truncated time-range data, and slow dashboards.
11. Distinguish InfluxDB 2.x dashboard variable syntax from Chronograf, Grafana, and InfluxDB 3.

## 2. What Problem Do Dashboard Variables Solve?

A dashboard often has multiple cells showing data from a group of devices, regions, or metric types. If each cell hard-codes its own tag value, operators must edit multiple queries when switching from plant A to plant B or from one sensor to another.

Dashboard variables allow parts of a query to be changed via dropdowns on the dashboard. Cell queries reference the selected value; when the user changes a selection, cells using that variable rerun with the new context.

For example, a temperature monitoring dashboard might share these variables:

| Variable | Role | Example Value |
|---|---|---|
| `v.site` | Select plant | `plant-a` |
| `v.sensorId` | Select sensor | `s-017` |
| `v.timeRangeStart` | Start of query range | timestamp set by the time picker |
| `v.timeRangeStop` | End of query range | timestamp set by the time picker |
| `v.windowPeriod` | Aggregation interval for charts | auto-computed from time range and cell width |

Cells can share `v.site` while each cell filters a different measurement or field. Operators only need to change the site once for the entire dashboard to switch to the new site.

### 2.1. Dashboard Variables Are Not Tags or Fields

Tags and fields are data written into InfluxDB. A dashboard variable is a UI parameter passed to a query.

- The `site` tag might contain `plant-a`, `plant-b`.
- The `site` dashboard variable holds the user's current selection, e.g., `plant-a`.
- The Flux filter compares tag column `r.site` against variable value `v.site`.

Creating a variable does not create tags, write data, or alter the schema in a bucket.

### 2.2. Version Scope

The `v.variableName`, `v.timeRangeStart`, `v.timeRangeStop`, and `v.windowPeriod` syntaxes in this lesson are dashboard variables of the InfluxDB OSS 2.x UI and InfluxDB Cloud (TSM). Do not assume these variables work in every InfluxData product or every dashboarding tool.

## 3. How InfluxDB 2.x Injects Variables into Flux Queries

The InfluxDB UI stores predefined variables and custom variables in a `v` record attached to the dashboard. Flux cell queries reference them using dot notation or bracket notation.

Example:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.site)
~~~

When the user selects `plant-a`, `v.site` supplies that value to the query. When switched to `plant-b`, the same query reruns with the new selection.

### 3.1. Dot Notation and Bracket Notation

Both ways below reference a custom variable:

~~~flux
v.site
~~~

~~~flux
v["site"]
~~~

Dot notation is concise and readable. Bracket notation is useful when the variable name is accessed via an expression or when keeping consistent syntax with record keys that have special characters.

Variable names must start with a letter or underscore. Do not use names matching Flux reserved keywords such as `and`, `import`, `not`, `return`, `option`, `test`, `empty`, `in`, `or`, `package`, or `builtin`. Variable names must be unique within the organization's managed scope.

### 3.2. Variables Used in Dashboard Cell Queries

When opening the Script Editor, the Variables tab sits next to the Functions tab. Select a variable from this tab to insert the exact reference into the query and view the currently selected value.

On the dashboard, variable dropdowns appear in the control bar at the top. Changing a selection affects cells whose queries reference that variable.

### 3.3. Variables Do Not Filter Queries Automatically

Declaring a `site` variable does not automatically add a site condition to queries. The query must explicitly reference the variable:

~~~flux
|> filter(fn: (r) => r.site == v.site)
~~~

If a cell does not use `v.site`, changing the site dropdown will not change that cell's results. This is a common cause when a dashboard updates only some charts after changing a filter.

## 4. Three Types of Custom Variables

InfluxDB 2.x supports three custom dashboard variable types: Query, Map, and CSV. Choose the type based on the source of values to supply.

| Type | Value Source | Use When |
|---|---|---|
| Query | Flux query result, read from `_value` column | Tag values, measurements, or data-driven lists |
| Map | Key/value pairs defined in CSV | Displaying friendly labels while the query needs IDs or technical values |
| CSV | Static CSV list | Environments, device groups, or statuses with a fixed set of choices |

These types differ only in how they build the list of choices. Referencing them in dashboard cells is still `v.variableName`.

## 5. Query Variable: Fetching Tag Values from a Bucket

Query variables are best suited when the selection list is generated from data currently stored in InfluxDB, such as lists of plants, rooms, hosts, or sensor IDs.

### 5.1. Creating the site Variable with schema.tagValues()

Suppose bucket `factory-raw` contains measurement `sensor_reading` with tag `site`. Create a Query variable named `site` using Flux:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: -30d,
)
~~~

`schema.tagValues()` returns unique values of a tag in a bucket. The result is a table with a `_value` column; the Query variable uses this column to populate the dropdown list.

Key parameters:

- `bucket`: the bucket to inspect.
- `tag`: the tag key to fetch values for.
- `predicate`: optional metadata filter, e.g., restricting by measurement.
- `start`: earliest time considered; function default is `-30d`.
- `stop`: end time; defaults to `now()` and excludes the exact stop timestamp.

### 5.2. Fetching Tag Values Within a Specific Measurement

If a tag key is used across multiple measurements, `schema.measurementTagValues()` narrows the lookup to a single measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory-raw",
    measurement: "sensor_reading",
    tag: "sensor_id",
    start: -30d,
)
~~~

This function returns the list of tag values for the specified measurement, also as a `_value` column. Use it to create the `sensorId` variable.

Functions in the `schema` package retrieve metadata from the InfluxDB context and do not run in the standalone Flux REPL. Test them in Data Explorer / InfluxDB query context rather than treating a REPL error as proof the bucket lacks tags.

### 5.3. Choosing the Historical Range for Variable Lists

Schema functions look back over the last 30 days by default. This means a sensor that stopped sending data over 30 days ago may not appear in the dropdown unless `start` is changed.

Choose the range based on business needs:

~~~flux
// List only tag values seen within the last 90 days.
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: -90d,
)
~~~

Or scan from the Unix epoch if you need every value still discoverable in the bucket:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: time(v: 0),
)
~~~

Querying the entire history can be more expensive on large buckets. Only do so when a historical inventory list is required; if the selection list should reflect active devices, a shorter window is usually appropriate.

### 5.4. Query Variables Must Return a `_value` Column

Query variables only read values from the `_value` column. If a query produces a differently named column, rename or map that column to `_value`.

Example fetching bucket names:

~~~flux
buckets()
    |> rename(columns: {name: "_value"})
    |> keep(columns: ["_value"])
~~~

If a query returns multiple Flux tables, the variable only uses the first table. Use `group()` to merge tables into a single table before returning results if the query logic requires it:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -30d)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> keep(columns: ["site"])
    |> distinct(column: "site")
    |> rename(columns: {site: "_value"})
    |> group()
~~~

Do not use predefined dashboard variables in a Query variable definition. Query variables are evaluated to build selection lists; InfluxDB documentation states not to reference predefined dashboard variables inside variable-generating queries.

## 6. Map Variable: Human-Friendly Labels and Technical Values

A Map variable uses a list of key/value pairs in CSV format. The key is displayed in the dropdown; the value is used when the query evaluates the variable.

For example, to display friendly region names while filtering on site codes:

~~~csv
Northern Plant,plant-north
Southern Plant,plant-south
Data Center,dc-central
~~~

Create a variable named `siteCode`. Users choose `Northern Plant`, while the query receives the mapped value `plant-north`.

Flux cell:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.siteCode)
~~~

Map variables are ideal when:

- Tags contain long or hard-to-remember IDs.
- Display names for operators need business terminology.
- Environment names need mapping to internal configuration values.
- The set of options is small and changes under controlled processes.

Map variables do not query buckets to update keys/values automatically. When inventory changes, administrators must update the map list.

## 7. CSV Variable: Static Lists

A CSV variable uses a CSV list as its selection source. For example, a dashboard with only two or three environments:

~~~csv
development,staging,production
~~~

Or one value per line:

~~~text
development
staging
production
~~~

In the query:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r.environment == v.environment)
~~~

CSV variables are useful when the list is not stored in InfluxDB, such as:

- Deployment environments.
- Service groups defined by the operations team.
- Fixed display modes.
- Small value sets used within a single dashboard.

If the list comes from tag values that change frequently, prefer a Query variable to avoid manual updates.

## 8. Creating and Managing Variables in the UI

There are two common flows to create variables:

### 8.1. Creating a Query Variable from Data Explorer

1. Open Data Explorer in the InfluxDB UI.
2. Use Query Builder or Script Editor to write a Flux query returning the selection list.
3. Select Table visualization or View Raw Data to inspect the `_value` column clearly.
4. Click Save As in the top corner.
5. Select Variable.
6. Enter the variable name, e.g., `site`.
7. Click Create.

This is convenient when the variable query has already been tested and returns the expected results.

### 8.2. Creating a Variable in Settings

1. Open Settings in the navigation menu.
2. Select the Variables tab.
3. Enter the variable name.
4. Choose Query, Map, or CSV type.
5. Enter the corresponding Flux query, map pairs, or CSV list.
6. Click Create.

Variable names must be unique and follow Flux naming rules. Never use Flux reserved keywords as variable names.

### 8.3. Viewing, Updating, Exporting, and Importing

- View variables under Settings > Variables or in the Variables tab of Script Editor.
- Click a variable to update its name, type, and content.
- Export variables to JSON to move configurations between environments.
- Import JSON when creating variables in another organization or restoring configurations.

Variables are scoped per organization. When moving a dashboard to another organization, verify the variables exist in the target organization; do not assume variables are automatically created just because cell queries reference the same names.

### 8.4. Attaching Variable Values to Dashboard URLs

When a variable is applied, the InfluxDB UI appends parameters such as:

~~~text
&vars[site]=plant-a
~~~

The URL can be shared so others open the dashboard with the preselected options. Verify dashboard and data access permissions before sharing. Never put tokens or secrets into variables or URLs.

## 9. Three Predefined Dashboard Variables Controlling Time

The InfluxDB UI provides three built-in variables for dashboard cells:

| Variable | Value Source | Used For |
|---|---|---|
| **v.timeRangeStart** | Time Range selector | **start** parameter of **range()** |
| **v.timeRangeStop** | Time Range selector, defaults to **now** | **stop** parameter of **range()** |
| **v.windowPeriod** | Computed from query duration and cell width | **every** or **period** of window/aggregate functions |

These three variables are controlled by the UI. You do not need to create custom variables with similar names, and you should not hard-code them as static time strings in cell queries.

### 9.1. v.timeRangeStart

**v.timeRangeStart** is the lower bound of the time range chosen in the time picker. Use it in **range(start: ...)** so queries adapt when users choose Past 15m, Past 24h, or a Custom Time Range.

### 9.2. v.timeRangeStop

**v.timeRangeStop** is the upper bound. By default, it is the current time; when users choose an absolute range, it reflects the selected end timestamp.

In Flux, `stop` in **range()** is an exclusive upper bound—points with a timestamp equal to stop are excluded. Always pass both `start` and `stop` so queries honor the full dashboard time range.

### 9.3. v.windowPeriod

**v.windowPeriod** is the window interval used to group data. The UI computes this value based on query duration and the pixel width of the cell. When users widen the time range, the window usually grows so the chart does not try to render too many points.

Use this variable in **aggregateWindow()**:

~~~flux
|> aggregateWindow(
    every: v.windowPeriod,
    fn: mean,
    createEmpty: false,
)
~~~

Do not use **v.windowPeriod** in place of **range()**. It controls aggregation resolution, while `timeRangeStart`/`Stop` bound the input data.

## 10. Dynamic Tag Filtering in Flux

Suppose data is written with the following schema:

~~~text
sensor_reading,site=plant-a,sensor_id=s-017 temperature_c=28.4,humidity_pct=62.1 1796630400000
~~~

Where:

- **site** and **sensor_id** are tags.
- **temperature_c** and **humidity_pct** are fields.
- **_measurement** is **sensor_reading**.
- **_time** is the timestamp.

### 10.1. Querying a Single Tag

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.site)
    |> filter(fn: (r) => r._field == "temperature_c")
~~~

Changing the **site** selection changes the tag value used in the filter. The measurement and field remain fixed.

### 10.2. Combining Multiple Tag Filters

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site and
        r.sensor_id == v.sensorId
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "temperature_mean")
~~~

This query can use two Query variables: **site** and **sensorId**. Conditions within a predicate are joined with **and**; if you want one of two fixed tag values, use **or** per your query logic.

### 10.3. Bracket Notation When Referencing Columns

Flux allows accessing columns with dot notation or bracket notation:

~~~flux
|> filter(fn: (r) => r.site == v.site)
~~~

~~~flux
|> filter(fn: (r) => r["site"] == v["site"])
~~~

Bracket notation is useful when queries are generated programmatically or when column names are represented as strings. For simple tag names, dot notation is usually more readable.

### 10.4. Field Filtering Can Also Be Dynamic

The field key is the **_field** column, not a tag. You can create a Query/CSV variable **field** and use:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.site)
    |> filter(fn: (r) => r._field == v.field)
    |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
~~~

Only use field lists whose data types are compatible with the chosen aggregate function. For instance, **mean** suits numeric fields; do not mix float readings with string or boolean statuses in the same field variable and apply `mean`.

## 11. Building a Multi-Cell Sensor Dashboard Sharing Variables

Example plant dashboard cells:

| Cell | Measurement | Field | Variables |
|---|---|---|---|
| Average Temperature | sensor_reading | temperature_c | site, sensorId, time range |
| Average Humidity | sensor_reading | humidity_pct | site, sensorId, time range |
| Battery Voltage | sensor_status | battery_v | site, sensorId, time range |
| Active Sensors Count | sensor_status | online | site, time range |

Cells share **v.site** and **v.timeRangeStart/Stop**, while selecting their respective measurements/fields. When switching sites, operators view the full status of the new plant without opening each cell to edit queries.

### 11.1. Temperature Cell Query

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "temperature_mean")
~~~

### 11.2. Humidity Cell Query

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "humidity_pct" and
        r.site == v.site
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "humidity_mean")
~~~

### 11.3. Per-Sensor Cell Query

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site and
        r.sensor_id == v.sensorId
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "sensor_temperature")
~~~

If the **sensorId** variable does not belong to the selected site, the query may return empty. This is a valid filter outcome; pick a sensor that exists at that site or design sensor lists to match operational workflows.

## 12. Dynamic Time Ranges and Chart Resolution

### 12.1. Always Bind `range` to the Time Picker

Do not hard-code **-1h** in a dashboard cell if users need to control the time range from the dashboard:

~~~flux
// Fixed range: does not change with the time picker.
from(bucket: "factory-raw")
    |> range(start: -1h)
~~~

~~~flux
// Dynamic range: follows the dashboard time picker.
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
~~~

Using a fixed range can be useful for a specialized cell, but it will not reflect all user time range selections.

### 12.2. Automatically Adjusting Point Count with `v.windowPeriod`

If a query returns all raw points across multiple days, a cell a few hundred pixels wide can receive too many points to display clearly. Use `aggregateWindow` with the UI-computed window period:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
~~~

When the user selects one hour, the window can be small; when selecting thirty days, the window automatically grows. This balances detail and the volume of data sent to the visualization.

### 12.3. Choosing Aggregate Functions by Metric Meaning

| Metric | Common Function | Meaning |
|---|---|---|
| Temperature, humidity | mean | Average value within each window |
| CPU peak or maximum temperature | max | Highest value in the window |
| Minimum voltage | min | Lowest value in the window |
| Monotonic counter | last or difference/increase per counter logic | Final state or increment |
| Events in window | count | Number of observed points/events |

Do not use `mean` for every field just because it is an easy-to-remember default. Choose aggregations based on business semantics and verify results against raw data.

### 12.4. `createEmpty`

**createEmpty: false** ensures windows with no data points are omitted from the aggregate output. This generally produces cleaner charts when sensors report irregularly.

If you need to represent missing data periods as gaps on the timeline, do not fill gaps with 0 if 0 has no physical meaning. Choose visualization settings and empty-window handling so viewers can distinguish true zero from missing data.

## 13. Tag Filters and Query Performance

### 13.1. Narrow Data Early

A dashboard query should have:

1. **from()** pointing to the right bucket.
2. **range()** bounding time via the time picker.
3. Measurement filter.
4. Field filter.
5. Tag filters via variables.
6. Aggregation when the visualization does not need raw points.

Example:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r.site == v.site)
    |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
~~~

The wider the time range and the higher the series count, the more data the query must process. Do not default to the entire history on an overview dashboard if viewers typically only need a few hours or days.

### 13.2. Choosing Appropriate Tags to Filter

Tags commonly suited for dropdowns:

- **site**, **building**, **room**, **line**.
- **host**, **cluster**, **namespace**.
- **sensor_id** when inventory is bounded and users need to drill down.
- **device_type** or **sensor_model** with a moderate number of values.

Do not build variables from tags with millions of values such as per-event or per-request UUIDs. Overly large dropdowns are hard to use and metadata queries become expensive.

### 13.3. Using `measurementTagValues` to Trim Lists

If the same tag key exists in multiple measurements, use **schema.measurementTagValues()** instead of listing all tag values in the bucket. For example, fetching only sensor IDs in **sensor_reading**:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory-raw",
    measurement: "sensor_reading",
    tag: "sensor_id",
    start: -30d,
)
~~~

This binds the variable list to a specific measurement, reducing irrelevant entries.

### 13.4. Avoiding Uncontrolled Tag Cardinality

Dashboard variables do not increase cardinality. Cardinality increases from the write schema, especially when putting nearly unique per-point values into tags.

If you need to filter by an attribute with too many values:

- Assess whether a dropdown listing every value is truly necessary.
- Split dashboards by inventory group.
- Use a higher-level tag to narrow scope.
- Do not add a new UUID tag per reading just to filter individual records.

## 14. Multi-Condition Filters and Selection Logic

You can combine a variable with static conditions:

~~~flux
|> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r._field == "temperature_c" and
    r.site == v.site and
    r.sensor_type == "thermocouple"
)
~~~

Or combine multiple variables:

~~~flux
|> filter(fn: (r) =>
    r.site == v.site and
    r.building == v.building and
    r.sensor_id == v.sensorId
)
~~~

When multiple variables have dropdowns, make selection relationships clear. For example, **sensorId** may exist across sites; if the user picks a sensor belonging to a different site, the result will be empty. The dashboard should have clear titles/notes so operators know which filters are active.

### 14.1. Do Not Assume Variables Automatically Create Dependencies

Query variables are computed from their own queries. Do not assume selecting **site** will automatically update the **sensorId** dropdown unless the variable configuration contains corresponding filter logic. For site-dependent lists, design queries and variables within the capabilities supported by your UI/server release; test the resulting list directly before putting it into a dashboard.

### 14.2. Do Not Confuse Display Values with Query Values

With a Map variable, users see the key while the query uses the value. When debugging, inspect the actual variable value in the Script Editor/Variables tab, especially when keys are localized labels and values are site codes.

## 15. Controlling Time Range, Timezone, and Refresh on a Dashboard

The time picker and dashboard refresh are two distinct controls:

- The time picker changes the queried data interval via **v.timeRangeStart** and **v.timeRangeStop**.
- Refresh re-runs cells using the current time range and variables.

### 15.1. Selecting a Time Range

Users can pick a relative range from the dropdown or select Custom Time Range. Custom ranges allow entering start and end timestamps down to nanosecond precision.

When cell queries use both predefined time variables, results follow the chosen range. If only **range(start: v.timeRangeStart)** is used, Flux defaults `stop` to `now`; thus an absolute range with a past stop time may not be respected as expected. For dashboard cells, pass both `start` and `stop`.

### 15.2. Selecting a Timezone

The dashboard UI allows choosing Local or UTC. Timezone controls how times are displayed/entered on the dashboard and custom time range; stored timestamps should still be understood as a consistent instant in time.

For teams operating across multiple timezones:

- Choose UTC for dashboards shared across multiple regions.
- Choose Local for single-site monitoring displays if viewers need to cross-reference local wall-clock time.
- Document the timezone in a dashboard note or cell title when using absolute ranges.
- Never manually add/subtract offsets to timestamps in Flux just because viewers change the display timezone.

### 15.3. Manual and Automatic Refresh

The InfluxDB OSS 2.x UI provides actions to refresh the entire dashboard or an individual cell. InfluxDB Cloud (TSM) documentation also describes Set Auto Refresh with a refresh interval and inactivity timeout; depending on deployment/UI release, automatic options may vary.

Auto refresh reruns queries on a configured schedule; it does not alter the meaning of tag filters. Choose the refresh interval based on data freshness cadence and InfluxDB capacity. For example, a sensor dashboard ingesting every 10 seconds does not necessarily need to query every second. If many kiosk displays refresh too often simultaneously, aggregate query load can grow substantially.

### 15.4. Presentation Mode

Presentation mode displays the dashboard full screen, hiding navigation, suited for fixed monitoring displays. Before enabling it, set the desired time range, timezone, variables, and supported refresh behavior so viewers do not have to interact frequently.

## 16. Sharing Dashboards and Managing Variable Configurations

### 16.1. Sharing Links with Variables

When a variable is applied, the URL may contain query parameters such as:

~~~text
?orgID=...&vars[site]=plant-a
~~~

When sending the link to others, verify:

- Recipients have access to the InfluxDB organization and dashboard.
- Variable values are still valid.
- Queried buckets still exist.
- The selected time range fits the viewing purpose.

A URL with variables only shares UI selections; it does not grant bucket permissions and does not replace tokens.

### 16.2. Export/Import for Environment Promotion

Variables can be exported to JSON from Settings > Variables, then imported into a target organization. After importing:

1. Check for variable name collisions.
2. Check that buckets/measurements/tags in Query variables exist in the new environment.
3. Check that Map variable values match site codes in the target environment.
4. Open dashboard cells and verify all variable references remain valid.

Do not import variables and forget to migrate the dashboard cell queries; queries must still reference the exact variable names.

### 16.3. Naming Conventions

Use short, stable, meaningful names:

| Variable Name | Purpose |
|---|---|
| site | Plant/region |
| building | Building |
| sensorId | Sensor ID |
| host | Host server |
| environment | Deployment environment |
| measurement | Measurement if the dashboard needs dynamic selection |
| field | Field key if choices share compatible data types |

Avoid overly generic names like `value`, `data`, or `x` when a dashboard has multiple filters. Clear names make queries easier to read and troubleshoot.

## 17. Distinguishing Syntax Across InfluxDB UI, Chronograf, and Grafana

Different tools interpolate templates differently. Do not copy a query verbatim from one tool to another without updating the syntax.

| Tool/Version | Variable Syntax | Notes |
|---|---|---|
| InfluxDB OSS 2.x UI / Cloud TSM | **v.site**, **v.timeRangeStart**, **v.windowPeriod** | Dashboard variables injected into the Flux `v` record |
| Chronograf with InfluxQL | **:host:** or corresponding template syntax | Chronograf template variables |
| Chronograf with Flux | **dashboardTime**, **upperDashboardTime**, **autoInterval** | Differs from InfluxDB 2.x predefined variables; Chronograf does not support custom template variables in Flux queries |
| Grafana | **$site**, **${site}**, and Grafana time macros | Syntax managed by Grafana/data source |
| InfluxDB 3 Explorer | Per running release Explorer docs | Do not assume v2 dashboard `v.*` has the same behavior |

### 17.1. Chronograf and InfluxDB 1.x

Chronograf uses its own template variables. For Flux dashboard cells in Chronograf:

- **dashboardTime** is the lower bound of the time range.
- **upperDashboardTime** is the upper bound when using an absolute time range.
- **autoInterval** controls the window interval based on refresh/time range.

Chronograf recommends passing both `dashboardTime` and `upperDashboardTime` into `range()` to honor the selected upper bound. Chronograf does not support custom template variables in Flux queries; this differs from the InfluxDB 2.x UI.

Flux example in Chronograf:

~~~flux
from(bucket: "telegraf/autogen")
    |> range(start: dashboardTime, stop: upperDashboardTime)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> aggregateWindow(every: autoInterval, fn: mean)
~~~

### 17.2. Running Flux Queries Outside Dashboards

Variables **v.site** and **v.timeRangeStart** are supplied by the dashboard UI. When running the same query in the CLI or API, there is no automatic dashboard context.

To test outside the UI, substitute concrete values or declare Flux variables in the script:

~~~flux
site = "plant-a"
startTime = -1h
stopTime = now()

from(bucket: "factory-raw")
    |> range(start: startTime, stop: stopTime)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == site)
~~~

If a query works in the dashboard but fails when called via API, check whether the query references `v.*` without an external caller substituting them.

## 18. Security and Limitations of Dashboard Variables

Dashboard variables are query filtering/control tools, not data authorization mechanisms.

- Do not use a `site` dropdown as a substitute for bucket authorization.
- Do not assume hiding a variable prevents users from querying other tag values.
- Token/API authorization still dictates which buckets a user can read.
- Do not place API tokens, passwords, secret keys, or sensitive information inside CSV/Map variables.
- Do not share URLs containing internal information that should not be public.

If users must only view a specific set of sites, enforce restrictions at the authorization layer, bucket/organization structure, and user identity. Dashboard filters only scope within data that the querying identity already has permission to read.

## 19. Troubleshooting Dashboard Variables

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Dropdown has no options | Query variable does not return `_value`, wrong bucket/tag, or default time range too short | Inspect query in Data Explorer; check bucket/tag and `start` |
| Only partial tag values appear | Query variable returns multiple tables; UI uses only the first table | Add `group()` or use a `schema` function returning one table |
| Changing `site` does not change charts | Cell query does not reference `v.site` | Check the filter predicate of each cell |
| Query returns empty after picking a sensor | `sensorId` does not exist in the selected site/time range | Pick a valid sensor; inspect variable list |
| Custom absolute time range still includes data outside bounds | Query does not pass `v.timeRangeStop` | Use `range(start: v.timeRangeStart, stop: v.timeRangeStop)` |
| Chart has too many points | No aggregation or fixed window too small | Use `aggregateWindow(every: v.windowPeriod, ...)` |
| Chart is too coarse when viewing 5 minutes | Hard-coded window is too large | Use `v.windowPeriod` or reduce window as needed |
| Variable works in one organization but missing in another | Variables are scoped per organization | Create/import variables into the target organization |
| Variable name causes Flux error | Name matches a reserved keyword or violates naming rules | Rename starting with a valid letter or underscore, avoiding Flux keywords |
| Map variable displays correctly but filter yields no data | Incorrect key/value mapping or query compares label against code | Check the mapped value and actual tag value |
| Query works in UI but fails via CLI/API | `v.*` is not provided outside dashboard context | Replace with literals or declare Flux variables |
| Dashboard lags when opening dropdown | Variable query scans a broad bucket or high-cardinality tag | Narrow measurement, tag, start/stop, and option count |

### 19.1. Step-by-Step Debugging Order

1. Open Data Explorer and run the Query variable on its own.
2. Verify the result has a `_value` column and the expected options.
3. If the query returns multiple tables, check the group key and add `group()` when appropriate.
4. Open the dashboard Script Editor and verify the exact variable name in the Variables tab.
5. Run the cell query with a literal tag value to verify the schema.
6. Replace the literal with `v.variableName`.
7. Verify both `v.timeRangeStart` and `v.timeRangeStop`.
8. Check the aggregate window and resulting point count.
9. Verify bucket access permissions separately from variable filters.

## 20. Hands-On Exercise: Temperature Dashboard by Site and Sensor

### Step 1 — Prepare Data

Bucket `factory-raw` has measurement `sensor_reading` and columns:

| Kind | Name | Example |
|---|---|---|
| Tag | site | plant-a |
| Tag | sensor_id | s-017 |
| Field | temperature_c | 28.4 |
| Field | humidity_pct | 62.1 |
| Timestamp | _time | sensor measurement time |

### Step 2 — Create the `site` Query Variable

In Settings > Variables, create a Query variable named `site`:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: -30d,
)
~~~

### Step 3 — Create the `sensorId` Query Variable

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory-raw",
    measurement: "sensor_reading",
    tag: "sensor_id",
    start: -30d,
)
~~~

This variable lists sensor IDs within the measurement. If the dashboard covers multiple sites, users must pick a sensor belonging to the site; the query will return empty if the two selections do not match.

### Step 4 — Create a Dashboard Cell

Add a cell named Average Temperature using Flux:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site and
        r.sensor_id == v.sensorId
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "temperature_mean")
~~~

### Step 5 — Add a Humidity Cell

Clone the cell or create a new cell, switch `_field` to `humidity_pct`, and rename the cell to Average Humidity. Keep the same `site`/`sensorId` variables and predefined time variables for consistent dashboard behavior.

### Step 6 — Test the Time Picker

- Select Past 15m and verify cells use the short interval.
- Select Past 24h and observe the window period grow.
- Select a Custom Time Range with a past stop timestamp; verify queries return no data after `stop`.
- Toggle Local/UTC timezone and verify time formatting.

### Step 7 — Share State

Select `plant-a` and `s-017`, then copy the dashboard URL. Open it with a user who has access and verify variable selections are preserved. Verify bucket permissions independently; the URL does not grant data access.

## 21. Self-Assessment Questions

1. How are dashboard variables in InfluxDB 2.x referenced in Flux?  
   **Answer:** Record `v`, e.g., `v.site` or `v["site"]`.

2. Which column does a Query variable pull values from?  
   **Answer:** The `_value` column.

3. If a Query variable returns multiple Flux tables, what does the UI use?  
   **Answer:** Only the first table; use `group()` when results need to be combined into one table.

4. What are the three predefined dashboard variables?  
   **Answer:** `v.timeRangeStart`, `v.timeRangeStop`, and `v.windowPeriod`.

5. What does `v.windowPeriod` control?  
   **Answer:** The window duration for aggregation/windowing, auto-computed from query duration and cell width.

6. When is a Map variable used?  
   **Answer:** When you want to display friendly keys while passing technical values into queries.

7. What historical range does `schema.tagValues()` query by default?  
   **Answer:** The last 30 days if `start` is not specified.

8. Why should both `start` and `stop` be passed to `range()`?  
   **Answer:** So the query honors both bounds of the time picker, especially for custom absolute ranges.

9. Are dashboard variables a tag/site authorization mechanism?  
   **Answer:** No. Authorization/tokens control bucket read permissions.

10. Why does a query using `v.site` run in a dashboard but fail in the CLI?  
    **Answer:** The CLI does not automatically provide dashboard context; replace with literals or declare Flux variables.

## 22. Pre-Production Dashboard Checklist

- [ ] Verified the dashboard runs on InfluxDB OSS 2.x or Cloud TSM.
- [ ] Distinguished v2 UI syntax from Chronograf, Grafana, and InfluxDB 3.
- [ ] Variable names are valid, unique, and do not collide with Flux keywords.
- [ ] Query variables return the `_value` column.
- [ ] Query variables produce results within an appropriate start/stop range.
- [ ] If a query variable returns multiple tables, group keys are handled properly.
- [ ] Tag variables are scoped by measurement where needed.
- [ ] Cell queries explicitly reference every variable meant to filter them.
- [ ] Queries use both `v.timeRangeStart` and `v.timeRangeStop`.
- [ ] Aggregate queries use `v.windowPeriod` when reducing point density.
- [ ] Field variables only include fields compatible with the chosen aggregation.
- [ ] Dropdown lists are not excessively large and cardinality is controlled.
- [ ] Map variable keys/values are verified against actual tag values.
- [ ] Variables exist in the target organization.
- [ ] Dashboard timezone and refresh interval fit operator needs.
- [ ] Shared URLs contain no tokens or secrets.
- [ ] Bucket authorization is configured independently of dashboard filters.
- [ ] Tested changing variables, time range, timezone, and refresh.
- [ ] Checked query latency and returned point counts over large ranges.

## 23. Official References

1. [Use and manage dashboard variables — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/).
2. [Dashboard variable types — Query, Map and CSV](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/variable-types/).
3. [Create a dashboard variable](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/create-variable/).
4. [Common variable queries](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/common-variables/).
5. [Control an InfluxDB dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/control-dashboard/).
6. [Control an InfluxDB Cloud (TSM) dashboard](https://docs.influxdata.com/influxdb/cloud/visualize-data/dashboards/control-dashboard/).
7. [Get started visualizing data with the InfluxDB UI](https://docs.influxdata.com/influxdb/v2/get-started/visualize/).
8. [schema.tagValues() function](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/tagvalues/).
9. [schema.measurementTagValues() function](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/measurementtagvalues/).
10. [Filter fields and tags with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/).
11. [Use Flux in Chronograf dashboards](https://docs.influxdata.com/influxdb/v1/flux/guides/flux-in-dashboards/).
12. [Chronograf dashboard template variables](https://docs.influxdata.com/chronograf/v1/guides/dashboard-template-variables/).

**Key Takeaway:** Dashboard variables let you reuse Flux queries with operator-selected tags and time ranges. In the InfluxDB 2.x UI, use Query/Map/CSV to build option lists, `v.timeRangeStart`/`v.timeRangeStop` to bound time, and `v.windowPeriod` to adjust resolution. Keep tag cardinality under control, verify query variables return `_value`, and always treat dashboard filters as interactive tools rather than a data authorization mechanism.
