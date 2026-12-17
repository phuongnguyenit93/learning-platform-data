# Distinguishing one frame, multiple frames, and multiple series in the same result

A Grafana panel displays three lines on a chart. Did the backend necessarily return **three data frames**? Not necessarily. There are also cases where a query returns **two frames**, yet the panel displays only **one line** or displays a **table** with no lines at all. To design dashboards correctly and use transformations safely, we must separate three concepts: **query**, **data frame**, and **series**.

This lesson belongs to the **Data Modeling** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Grafana can query metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources and display them using panels, Explore, variables, transformations, and signal links. Understanding returned data structures helps choose visualizations, transform results, join data across sources, and avoid wrong conclusions during incident investigation.

> **Core principle:** **A data frame is a structure storing fields of equal row length; a series is a set of data points plottable along a dimension such as time.** One frame can represent **zero, one, or multiple series** depending on schema and visualization. A result containing multiple frames does not mean each frame corresponds to exactly one series.

## 1. Learning objectives

After this lesson, learners can:

1. Explain how **query**, **query result**, **data frame**, **field**, **row**, **label**, and **series** differ.
2. Visually distinguish **one frame with one series**, **one frame with multiple series**, **multiple frames each with one series**, and **one frame containing long-format data**.
3. Read results across **wide, long, and multi-frame time series** shapes; avoid inferring series count solely from frame count.
4. Inspect live data using **Inspect → Data / JSON**, distinguishing raw query results from post-transformation results when supported by the UI.
5. Choose **Time series, Table, Stat/Reduce**, and appropriate transformations without losing labels, misaligning timestamps, or misjoining series.
6. Diagnose common issues such as tables appearing instead of lines, frames missing a time field, duplicate series names, joins producing nulls, or changing line counts.

## 2. Foundational concepts: query, frame, field, and series

### 2.1. One query does not mean one frame or one series

In a panel, users can create queries **A, B, C**. Each query sends a request to a data source, while returned data may be packaged into **one or more data frames**. Afterward, the visualization uses suitable fields to render one or more series or show a table.

~~~mermaid
flowchart TD
    Q["Panel: Query A"] --> D["Data source<br/>Prometheus / Loki / SQL ..."]
    D --> R["Query result"]
    R --> F1["Frame 1<br/>Fields, rows, labels"]
    R --> F2["Frame 2<br/>Fields, rows, labels"]
    F1 --> T["Transformations (if any)"]
    F2 --> T
    T --> V["Visualization"]
    V --> C["0 / 1 / multiple time series lines<br/>or table, stat, heatmap ..."]
~~~

The diagram depicts **logical steps**. A source's output might have just one frame or many frames; transformations can alter frame count and shape before the panel renders. There is no fixed rule that “**each query = one frame = one line**”.

### 2.2. What is a data frame in Grafana?

A data frame is a tabular data structure with **a collection of fields (columns)**; each field has a **name**, **data type**, **array of values**, and optionally **labels** along with **display configuration/metadata**. Fields in the same frame have the **same number of elements**, corresponding to rows.

Example frame with three fields:

| Time (type time) | checkout (type number) | payment (type number) |
|---|---:|---:|
| 10:00:00 | 12 | 7 |
| 10:01:00 | 18 | 8 |
| 10:02:00 | 10 | 6 |

This frame has **3 fields**, **3 rows**, and (when rendered as Time series in the usual way) **2 numeric series**: checkout and payment. **Time** is the shared X coordinate, not a third line.

Common field types:

| Field type | Typical values | Common role |
|---|---|---|
| **Time** | Timestamps | Time axis or event timestamp |
| **Number** | 12, 0.8, 350 | Metric values, durations, counts |
| **String** | checkout, ERROR, /orders | Categories, attributes, log messages |
| **Boolean** | true, false | State or logical attributes |
| **Others** | Types supported by plugin/version | Requires compatible visualization to render |

Not every data frame has a Time column. For example, an SQL result listing **service, owner, runbook_url** is still a valid frame for displaying a Table, but cannot produce a time line from those columns alone.

### 2.3. What is a series?

In a **Time series** context, a series is a set of **timestamp → value** points plus an **identifier**. The identifier is typically derived from field name, labels, and display name configuration.

Examples:

- **http_requests_total{service="checkout",region="apac"}**
- **http_requests_total{service="checkout",region="eu"}**

These are **two series** because the **region** label differs. They may appear in two independent frames or as two numeric fields inside one frame; what matters is **two distinct value sets to plot**, not the number of containers.

One series can have many points; **many points on the same line do not mean multiple series**. Conversely, multiple numeric columns sharing timestamps in one frame can produce multiple series.

### 2.4. Level comparison table

| Level | Identifying question | Example |
|---|---|---|
| **Query** | What request is sent to the backend? | A: PromQL **sum by (service) (...)** |
| **Query result** | What data does the backend/adapter return? | Two datasets for two service values |
| **Frame** | How is data packaged into fields/rows? | One frame Time, checkout, payment; or two frames Time, Value |
| **Field** | What type, name, and labels does a column have? | **Value** number with label service=checkout |
| **Series** | Which point sets does the visualization treat as independent series? | checkout line and payment line |
| **Panel** | How is the final data displayed? | Time series with two lines, or Table |

> **Looking only at the number of lines on a chart does not tell you the original frame count; looking only at frame count does not prove the final series count.** Inspect fields and transformations.

## 3. Case A — One frame with one series

Suppose a frame contains two fields, each with three values:

| Time | Value |
|---|---:|
| 10:00 | 5 |
| 10:01 | 8 |
| 10:02 | 6 |

If **Time** is of type time and **Value** is number, a Time series panel normally renders **one line** with three points. In Grafana, the line name can come from the field name or display name.

Illustrative data model (simplified to show structure, **not JSON exported directly from Grafana**):

~~~json
{
  "frame": "A",
  "fields": [
    {"name": "Time", "type": "time", "values": ["10:00", "10:01", "10:02"]},
    {"name": "Value", "type": "number", "values": [5, 8, 6]}
  ]
}
~~~

**Note:** Time values in the JSON example are strings for readability; when working with real data frames, Grafana uses an appropriate time/timestamp type. Three rows must have matching Time/Value elements. The **Value** field may carry labels, such as **service=checkout**; labels are metadata for naming and distinguishing series, **not necessarily a separate column**.

**When does this occur?** An aggregated query returning a single group, such as request rate for an entire service.

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

This query usually produces **one series** per query evaluation, assuming data exists. However, how many frames Grafana creates still depends on data source, query mode (**range/instant**), and result format.

## 4. Case B — One frame with multiple series (wide time series)

Suppose one frame has one shared Time field and two numeric fields:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 5 | 3 |
| 10:01 | 8 | 4 |
| 10:02 | 6 | 2 |

**Conclusion:** **1 frame, 3 fields, 3 rows, 2 series** when used as a wide Time series.

~~~json
{
  "frame": "wide",
  "fields": [
    {"name": "Time", "type": "time", "values": ["10:00", "10:01", "10:02"]},
    {"name": "checkout", "type": "number", "values": [5, 8, 6]},
    {"name": "payment", "type": "number", "values": [3, 4, 2]}
  ]
}
~~~

One way to visualize it:

~~~mermaid
flowchart LR
    F["1 frame<br/>Time | checkout | payment"] --> C["Series checkout<br/>5, 8, 6"]
    F --> P["Series payment<br/>3, 4, 2"]
    C --> V["Time series panel"]
    P --> V
~~~

This is **wide** format: series share **the same Time column**; each series lives in its own numeric field. Wide is very convenient for comparing multiple lines at matching timestamps.

### 4.1. Wide does not always have data in every cell

If checkout has no sample at 10:01, the data may look like:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 5 | 3 |
| 10:01 | null | 4 |
| 10:02 | 6 | 2 |

**null is not 0**: null means missing/no value at that cell; 0 is an actual measured value. Whether gaps are drawn, lines connect across null, or null is treated differently depends on panel settings and transformations. Do not automatically turn null into 0 when investigating incidents.

### 4.2. Wide and time synchronization issues

For series to share a Time field in a wide frame, they must be expressed over a **common set of timestamps** (possibly with nulls where a series lacks a sample). Two backends or targets with different sampling cadences may need an alignment step before being output in wide form.

Being in the same frame does not mean the measurements occurred **at the exact same instant in reality**; inspect timestamp origins and alignment methods.

## 5. Case C — Multiple frames, each with one series (multi-frame)

Suppose Grafana receives two independent frames:

**Frame A**

| Time | Value (label service=checkout) |
|---|---:|
| 10:00:00 | 5 |
| 10:01:00 | 8 |
| 10:02:00 | 6 |

**Frame B**

| Time | Value (label service=payment) |
|---|---:|
| 10:00:30 | 3 |
| 10:01:30 | 4 |
| 10:02:30 | 2 |

The result has **2 frames**, **each with two fields**, and typically **2 series** when the Time series visualization processes each frame as a Time + numeric field pair.

Illustrative logical JSON example:

~~~json
{
  "frames": [
    {
      "name": "checkout",
      "fields": [
        {"name": "Time", "type": "time", "values": ["10:00:00", "10:01:00", "10:02:00"]},
        {"name": "Value", "type": "number", "labels": {"service": "checkout"}, "values": [5, 8, 6]}
      ]
    },
    {
      "name": "payment",
      "fields": [
        {"name": "Time", "type": "time", "values": ["10:00:30", "10:01:30", "10:02:30"]},
        {"name": "Value", "type": "number", "labels": {"service": "payment"}, "values": [3, 4, 2]}
      ]
    }
  ]
}
~~~

**Major difference from wide:** Frame A and B **are not required to have the same row count or identical timestamps**. Each frame only guarantees its internal fields share the same element count.

When plotted, the Time series panel can render both lines on a shared time axis. However, a join transformation matching on **exact timestamps** will find no matching rows in the example above; that is a **join behavior**, not proof the backend lost data.

### 5.1. Multi-frame does not mean every frame always has one series

Each frame in the example had one numeric field. Yet a result could also contain:

- **Frame A:** Time, checkout, payment → two series.
- **Frame B:** Time, inventory → one series.

The result has **2 frames but 3 series**, and may also have string/metadata fields that add no lines. Thus **multi-frame** only describes how data is split into containers.

### 5.2. One query can still yield multiple frames

In Prometheus, a query across multiple label values can produce multiple series:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

If only **checkout** and **payment** exist in reality, the query returns two series by **service**. The plugin/data source and display mode may package them as **two frames** or convert them into wide/long after transformation; **do not assert a fixed frame count from PromQL syntax alone**.

Conversely, **two queries A and B** can be merged by transformations into **one final frame**. Query count is not frame count.

## 6. Case D — One long frame containing multiple series groups

Not all multi-series data arrives as separate numeric columns like wide. A **long** table can contain **Time**, a **category label**, and **Value**:

| Time | service | Value |
|---|---|---:|
| 10:00 | checkout | 5 |
| 10:00 | payment | 3 |
| 10:01 | checkout | 8 |
| 10:01 | payment | 4 |
| 10:02 | checkout | 6 |
| 10:02 | payment | 2 |

**One frame, three fields, six rows**. The **service** column indicates which group each row belongs to. When prepared/interpreted as time series by the category label, it corresponds to **two series**: checkout and payment. In a Table, it can remain **a single six-row table**.

Logical form:

~~~json
{
  "frame": "long",
  "fields": [
    {"name": "Time", "type": "time", "values": ["10:00", "10:00", "10:01", "10:01", "10:02", "10:02"]},
    {"name": "service", "type": "string", "values": ["checkout", "payment", "checkout", "payment", "checkout", "payment"]},
    {"name": "Value", "type": "number", "values": [5, 3, 8, 4, 6, 2]}
  ]
}
~~~

Long-format time series data usually needs to be **sorted by Time** and have suitable grouping columns for Grafana to convert/normalize into a chartable format. Depending on source and visualization, configure **format** or use **Prepare time series** / **Partition by values** (if available in your version).

**Note on labels:** The string column **service** in a long table is **not identical** to **labels** metadata on a numeric field in another frame. Both can identify series, yet how they are encoded and processed by transformations differs.

### 6.1. Comparing wide, long, and multi-frame

| Characteristic | Wide | Long | Multi-frame |
|---|---|---|---|
| Representation | Time + multiple numeric fields | Time + category field + numeric field | Multiple frames, typically Time + Value per frame |
| Frame count in example | 1 | 1 | 2 |
| Logical series count in example | 2 | 2 after appropriate grouping/conversion | 2 |
| Timestamps | One shared Time column | Time may repeat across groups | Independent timestamps across frames |
| Series identity | Name/labels of each numeric field | Grouping column values used to partition | Name/labels of numeric field in each frame |
| Best suited for | Lines aligned on a shared Time axis | SQL row/event data by group | Series with differing timestamps/point counts |
| Watch out for | null when samples are missing | Time ordering, group keys, reshaping | Joining on timestamps, duplicate labels, frame ordering |

In practice, Grafana can **convert data across shapes** at the datasource adapter or transformation layer. Therefore, always inspect frame shape **at the exact stage**: before or after transformations.

## 7. Case E — Multiple frames that do not produce multiple time lines

Suppose a query returns two frames:

- **Frame Logs:** Time, Level, Message.
- **Frame Metadata:** Service, Owner, RunbookURL.

These are still **two frames**. Yet there is no guarantee a Time series panel will draw two lines: Frame Logs has string fields, while Metadata has no Time. A **Table** panel can show these rows and columns more sensibly.

Similarly, a trace from **Tempo** typically represents **multiple spans** with parent–child relationships, start/end times, attributes, and statuses. The number of spans or frames containing trace data **does not equal** the number of metric time series. To visualize a trace, use **trace view**; to plot numeric series, you need a query/source returning appropriate metric results.

### Choosing visualization by structure

| Result | Usually suitable visualization | Reason |
|---|---|---|
| Time + one or more numeric fields | **Time series** | Has time axis and numeric values |
| Multiple Time + Value frames | **Time series** | Plots independent series if data is valid |
| Time, service, Value (long) | **Table** or **Time series** after normalization | Service needs to be interpreted as groups |
| Metric rows with service and latest value | **Table**, **Stat**, **Bar gauge** | Compares values at a point in time |
| Log events with Message, Level, timestamp | **Logs**, **Table**, Explore | Inspects event text, not numeric lines |
| Trace with spans | **Trace view / Explore Tempo** | Inspects span hierarchy and durations |
| Single scalar or reduced samples | **Stat** | Displays one/set of summary values |

There is no rule saying “multiple frames require a Table” or “one frame yields only one line”. The visualization must be able to read the **data types, Time field, and units**.

## 8. Observing actual structure in Grafana

The surest way to know the actual frames is to **inspect the data the panel receives**, not guess from chart visuals.

### 8.1. Inspect Data

1. Open the dashboard and locate the panel to check.
2. Open the panel menu and find **Inspect → Data** or the equivalent action in your Grafana version.
3. View tabular data and the **frame / data set** selector if available; select each frame to see its fields and row count.
4. If there is an option to view data **before transformations** or **after transformations**, check both to see how transformations altered the shape.
5. Verify which fields are **Time**, **number**, **string**, and which labels/field metadata exist. If Data view does not show enough metadata, open **JSON** or Query inspector.

**Do not conclude frame count from how Table shows a single view.** The Inspect table sometimes displays only the currently selected frame or post-transformation data.

### 8.2. Inspect JSON

In **Inspect → JSON** (or data export view depending on version), look for the structure holding frames and field lists, field names/types, labels, or values. The **actual** JSON structure may use a different schema and encoding than the simplified examples above; do not expect exact `frame` keys or string Time arrays to match the examples verbatim.

When inspecting, ask in order:

1. How many **frames** exist at the current moment?
2. Which **fields** does each frame have, and do they have the same element count?
3. Which field is **time**, which is **number**, and which is label/category?
4. Are **field labels** such as **service**, **job**, **instance** present?
5. Is a **transformation** needed so each group becomes its own series?
6. Which fields are ignored by the visualization due to differing types or missing Time?

### 8.3. Query inspector and transforms

Query inspector helps examine the query/request, error messages, received data, and execution duration. Inspector can distinguish **raw data** from **post-transformation** data depending on version, plugin, and query type.

A **Join by field** can turn **2 frames** into **1 combined table**, yet that is the **post-transformation shape**. To answer what the backend sent, inspect pre-transformation data. To explain what the final panel plots, inspect post-transformation results.

### 8.4. Repeatable diagnostic workflow

~~~mermaid
flowchart TD
    A["Panel renders unexpectedly"] --> B["Inspect Data / JSON"]
    B --> C{"Has Time field<br/>and number field?"}
    C -- "No" --> D["Check query Format<br/>and visualization"]
    C -- "Yes" --> E["Count frames and numeric fields<br/>check labels"]
    E --> F{"Has transformations?"}
    F -- "Yes" --> G["Compare data<br/>before / after transform"]
    F -- "No" --> H["Check legend, overrides,<br/>time range, nulls"]
    G --> H
    D --> I["Fix schema / format"]
    H --> I
    I --> J["Re-run query and verify"]
~~~

## 9. Examples from Prometheus, Loki, and SQL

### 9.1. Prometheus: one or many series depending on grouping

Two illustrative PromQL queries:

**A — One aggregated series:**

~~~promql
sum(rate(http_requests_total{env="prod"}[5m]))
~~~

**B — Multiple series by service:**

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

If three services have matching metrics, B can produce **three series labeled with `service`**. Still, the **frame** count in Grafana depends on how the Prometheus data source translates range/instant queries and **Time series / Table** formats; do not infer three series means three frames without inspecting.

With a Prometheus **range query**, we normally expect results over time; an **instant query** gives values at the evaluation timestamp, presentable via Table or Stat. Instant mode does not produce a historical line chart simply because the underlying metric is a time series.

### 9.2. Loki: log events vs. LogQL metric series

Log query:

~~~logql
{service="checkout"} | json | level="error"
~~~

The output consists mainly of **log events** with timestamps and corresponding content/fields. They are not equivalent to numeric metric series for plotting Time series.

If you want a series of **ERROR log lines/second**, use a LogQL **metric query**:

~~~logql
sum by (service) (
  rate({service=~"checkout|payment"} | json | level="error" [5m])
)
~~~

The result can produce series by **service** when the source has data. As with Prometheus, how the Grafana plugin packages frames depends on mode/format and transforms. A single log line may yield multiple string fields, yet **does not** automatically generate multiple Time series lines.

### 9.3. SQL: same data, different return shapes

Suppose a database contains an illustrative table **request_rates** with three columns: **ts**, **service**, **rps**.

**Long result (illustrative common SQL syntax):**

~~~sql
SELECT
  ts AS time,
  service,
  rps AS value
FROM request_rates
WHERE ts BETWEEN :from_time AND :to_time
ORDER BY ts, service;
~~~

The symbols **:from_time** and **:to_time** are merely **placeholders**; replace them with the time range mechanism supported by your actual SQL data source. The data itself may be a **long table** with `service` repeating across rows.

**Wide result** can be produced in SQL via conditional aggregation (exact syntax varies by database):

~~~sql
SELECT
  ts AS time,
  SUM(CASE WHEN service = 'checkout' THEN rps END) AS checkout,
  SUM(CASE WHEN service = 'payment' THEN rps END) AS payment
FROM request_rates
WHERE ts BETWEEN :from_time AND :to_time
GROUP BY ts
ORDER BY ts;
~~~

The wide output has **two numeric columns**. This pivot only makes sense if data is grouped properly by timestamp and the aggregation is meaningful; if multiple records share `ts/service`, **SUM** must be used intentionally.

With PostgreSQL/MySQL/MSSQL or compatible SQL data sources, **Format as Time series / Table** settings and time macros can alter the final shape. Both SQL examples above are meant to **illustrate structure**, not serve as copy-paste scripts for every Grafana instance.

## 10. Transformations can change frame count and series count

Transformations run on **returned query results**, and are normally applied in the **order** configured on the panel. They can add/remove fields, change schemas, convert wide/long, or join frames.

| Transformation / mechanism | Common effect | What to check |
|---|---|---|
| **Prepare time series** | Converts/prepares long, wide, or multi-frame time series when supported by version | Time field, numeric fields, label values, timestamps |
| **Labels to fields** | Turns series labels into fields; can produce tabular/wide data | Which labels are selected and whether timestamps align |
| **Join by field** | Joins frames on a shared field, potentially reducing frame count | Join type, key values, nulls, exact timestamp matches |
| **Merge series/tables** | Combines data across frames with similar fields | Merge criteria and duplicated/missing data |
| **Partition by values** | Splits a table by field value to handle as groups/frames | Whether the grouping field has reasonable cardinality |
| **Filter fields by name** | Hides or drops fields from data sent to the panel | Do not drop mandatory Time or numeric fields |
| **Organize fields** | Reorders, renames, or hides fields in supported scenarios | Does not necessarily change logical series count |
| **Reduce** | Summarizes series using Last, Mean, Max… | May drop the time dimension into scalar/summary fields |

Transformation names/options can vary across Grafana versions and plugins. The table describes **typical semantics**; it does not claim every transform always alters frame count or works on every frame type.

### 10.1. Example: join with mismatched timestamps

**Frame A:**

| Time | checkout |
|---|---:|
| 10:00:00 | 5 |
| 10:00:15 | 6 |

**Frame B:**

| Time | payment |
|---|---:|
| 10:00:05 | 3 |
| 10:00:20 | 4 |

If joining on **Time** requiring exact matching keys, **no timestamps match**. The result may be empty or contain rows with missing values depending on join type. That does not mean backend data is wrong; it simply proves **the join keys do not match**.

To plot both lines on one chart, you can **keep the two frames independent** without joining. If you truly need a shared wide table, define a time-alignment rule and missing-value handling; do not stitch by row position, as 10:00:15 and 10:00:20 are not the same instant.

### 10.2. Example: labels lost after transformation

Suppose two series both have field name **Value** with different labels:

- **Value {service="checkout"}**
- **Value {service="payment"}**

If a transformation strips labels or an override forces both to the same display name **Value**, viewers may see **two lines with the exact same name**. The line count can still be two, yet **legend identity becomes ambiguous**.

Fix: preserve field labels, or configure display names purposefully using labels. Avoid assigning one identical arbitrary name to semantically distinct series.

### 10.3. Avoiding invalid calculations across frames

To compute error ratio = errors / total requests, ensure:

- Both sides measure the same **request type**, same service, env, and scope.
- Both values share the same **time window** or a valid alignment rule.
- The denominator is greater than 0 and no series is missing.
- Label handling does not accidentally divide checkout's errors by payment's requests.
- Post-transform series have clear **units** and definitions.

Successfully putting two numeric fields into one frame **does not prove division between them is meaningful**.

## 11. Common data-modeling pitfalls

| Misconception | Why it is wrong | How to identify and fix |
|---|---|---|
| “One query returns only one frame” | Adapters can return multiple frames from one query | Inspect frame list and query format |
| “One frame produces only one line” | A wide frame can hold many numeric fields | Count Time and each numeric field/series |
| “Two frames definitely mean two lines” | Frames may hold only text or multiple numeric fields | Check schema and visualization |
| “Two queries A/B mean two series” | Each query may return many or zero series | Check labels and actual point sets |
| “One Time field and one Value field guarantee data” | There may be zero rows or all-null values | Check row count and values |
| “A frame with 100 rows has 100 series” | Rows are samples/entities, not automatically series | Distinguish rows from field/label groups |
| “Two identically named series are the same” | Labels may differ or display names were forced identical | Check label metadata and field names |
| “Join on Time auto-syncs two sources” | Timestamps may be offset or data missing | Verify join keys and timestamps |
| “Null equals zero” | Null can mean missing observation; zero is a value | Check gap/null options and data meaning |
| “Table always has just one frame” | Table may display a selected frame or multiple data frames | Inspect frame selector/JSON |
| “Mixed auto-joins sources” | Mixed only selects the backend per query | Inspect frame outputs and transformations |
| “Logs/traces have Time so they are time series” | Numeric values and proper schema are still needed | Use Logs/Trace view or compute proper metrics |

### Special case: multiple numeric fields with different units

A wide frame can contain **CPU (%)** and **latency (ms)**. Structurally, a panel can plot **two lines**. Yet sharing a single Y-axis easily distorts intuition. Use **field overrides**, clearly labeled axes, or two separate panels. Frame structure shows how data is organized; it **does not guarantee comparisons are sensible**.

## 12. Hands-on practice with Grafana

This lab can use any Grafana instance configured with **Prometheus** containing the **up** metric. No scrape config edits or extra plugins are needed.

### 12.1. Experiment 1 — Inspect one aggregated series

1. Open Grafana **Explore**, select the Prometheus data source.
2. Choose **Time series / Range** (if the version provides Range/Instant toggle) and time range **Last 1 hour**.
3. Run:

~~~promql
sum(up)
~~~

4. Observe the chart result: normally there is **one series** if targets and data exist in range.
5. Use **Inspect** in a practice panel/dashboard or the data/JSON view in Explore to examine generated fields and frames. Do not infer frame count from a single line.
6. Record the observed **series count**, **frame count**, and schema.

**Note:** **up** is a scrape-status metric generated by Prometheus; **sum(up)** is the count of successful target scrapes at each timestamp, not the overall health of every service. If No data appears, check the source and targets before concluding.

### 12.2. Experiment 2 — Multiple series by label

Run:

~~~promql
sum by (job) (up)
~~~

If the source has **multiple jobs** with the `up` metric, you may see **multiple lines** by job. If there is only one job, only one series appears; that is a valid result, not a failed lab.

Perform:

1. Compare **line count** against **sum(up)**.
2. Open Inspect Data/JSON and count actual **frames, fields, and labels**.
3. Note the packaging shape returned by this instance: single or multiple frames, wide or multi-frame (if observable).
4. Try switching visualization between **Time series** and **Table** or changing query format (if supported); observe how fields/rows change.
5. If data is processed by transformations, temporarily disable transformations in your practice copy and inspect raw data.

**Question:** If series count increases, must frame count **necessarily** increase? — **No**; it depends on schema and how Grafana converts/transforms results.

### 12.3. Experiment 3 — Illustrate wide and multi-frame on paper

Without needing a backend to emit exact schemas, use the two datasets from Sections 4 and 5:

- Draw the wide frame **Time | checkout | payment** with three rows.
- Draw the two **Time | Value** frames with timestamps offset by 30 seconds.
- State the number of frames, fields, and logical series in each layout.
- To join the two frames on Time, explain why timestamps and nulls must be handled.

**Takeaway:** The same number of series can be represented with different frame layouts; this affects transformations without necessarily changing the line count on the panel.

### 12.4. Experiment 4 — Observe transformation effects

If permitted to create a draft dashboard with multiple time series queries:

1. Create a Time series panel with two Prometheus queries A and B returning numeric data over time.
2. Use Inspect to note frames/fields before transformation.
3. Try an appropriate transformation like **Join by field** when both queries share a Time field.
4. Check the schema and missing rows after transformation; verify whether lines remain complete and accurate.
5. Remove the transformation if it makes data confusing or does not serve the question.
6. To keep changes, click **Apply** then **Save dashboard**, then reopen to verify.

**Do not try to force “two frames”** if the data source already returns wide data. Focus instead on observing differences between the logical diagram and the actual received structure.

## 13. Self-check questions

**Question 1.** A frame has fields **Time**, **requests**, and **errors**, each with 60 values. How many numeric lines can a Time series panel create?

**Question 2.** A PromQL query with **sum by (service)** returns three service values. Can you assert the plugin returned exactly three frames?

**Question 3.** There are two frames: A contains Time and Value for checkout; B contains Time and Value for payment. B's timestamps are shifted by 10 seconds. The panel can draw two lines; does an exact join on Time guarantee a complete table of values?

**Question 4.** A frame has columns Time, service, Value. The `service` field repeats across rows. Is this wide or long? Does one frame automatically mean only one series?

**Question 5.** A Loki query returns 200 ERROR lines with timestamps. Can we say there are 200 metric series?

**Question 6.** A table after transformation has only one frame, whereas Inspector before transformation showed three frames. Did the source data change?

### Suggested answers

1. **Two** numeric series: requests and errors. Time is the X-axis, not a third line.
2. **No**. There may be three logical series packaged into different frame layouts.
3. **No**. An exact-match timestamp join can produce nulls or fail to pair rows; keeping frames independent plots fine.
4. **Long**; it must be grouped/reshaped by service to form suitable series. One frame can represent multiple series groups.
5. **No**. Those are 200 **log events**; plotting metric series requires an appropriate LogQL metric query/aggregation.
6. **Not necessarily**. Transformations can reshape structures **after querying**, making output frame count differ from what the data source returned.

## 14. Checklist before designing a dashboard

- [ ] I can distinguish **query**, **frame**, **field**, **row**, **label**, and **series**.
- [ ] I do not use query count or frame count as a formula to count series.
- [ ] I inspect Time, Number, and string fields using **Inspect Data/JSON**.
- [ ] I recognize **wide**, **long**, and **multi-frame** formats in time-based data.
- [ ] I understand **one frame can hold multiple numeric series** and **multiple frames may produce zero lines**.
- [ ] I verify data types against the visualization before adding transformations.
- [ ] I distinguish metadata labels from categorical string columns in long tables.
- [ ] I check timestamps/join keys and treat **null differently from 0** when joining.
- [ ] I verify that transformations can change frame, field, and row counts.
- [ ] I preserve accurate units, series names, and labels to avoid misreading charts.
- [ ] I check actual schemas when using Prometheus, Loki, Tempo, or compatible sources.
- [ ] I saved and reopened the practice panel/dashboard if configuration changes were made.

## 15. Key takeaways

A **frame** is a container holding **fields of equal length**; a **series** is a set of points/values independently identified and visualized; a **query** is a request sent to a data source. **One frame can hold multiple series**, **multiple frames can hold one or more series**, and **multiple frames containing tables/logs do not imply multiple metric lines**.

With Grafana, identify **field types**, **wide/long/multi-frame schemas**, **labels**, **timestamps**, and **transformations** before drawing conclusions about series count or joining data. Reliable verification means **inspecting data at the right processing stage**, then selecting panels and transformations suited to the operational question.
