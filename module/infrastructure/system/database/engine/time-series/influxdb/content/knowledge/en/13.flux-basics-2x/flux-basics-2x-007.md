# group(), sort(), limit(), and Per-Table Impact

> **Chapter:** Flux Basics (2.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson explains how Flux partitions a data stream into tables using group keys, how rows are sorted within each table, and how row counts are limited. The focus is on pipeline ordering impact: `group()`, `sort()`, and `limit()` are not three independent operations on a flat list.

When querying metrics across multiple hosts, Flux results are usually not a single table. A stream can contain multiple tables, each representing a group of tags/field/time range. `sort()` orders rows inside each table; `limit()` takes a limited number of rows from **each input table**. Consequently, queries to "get the 3 highest points per host" and "get the 3 highest points system-wide" require different grouping.

Understanding **group keys** and table boundaries is essential to avoid dashboards showing wrong top-N values, missing hosts, or returning the wrong first rows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain streams, tables, and group keys in Flux.
2. Predict output tables when using `group(columns:, mode:)` in `by` or `except` mode.
3. Use `group()` to clear the group key and merge tables into one table.
4. Use `sort(columns:, desc:)` to sort rows by one or more columns within each table.
5. Use `limit(n:, offset:)` to retrieve the first rows after an offset from each table.
6. Combine these functions in the right order for per-host or global top-N queries.
7. Diagnose bugs caused by unexpected group keys, sort order disrupted after grouping, and `limit` running on the wrong number of tables.
8. Optimize queries by filtering data and reducing columns prior to expensive operations.

## 2. Stream, Table, and Group Key Model

### 2.1. Flux Does Not Process All Results as a Single List

A Flux query typically produces a **stream of tables**. A stream is a collection of tables; each table has a schema and a group key. Every row in the same table shares identical values across the columns belonging to its group key.

Example CPU data with columns:

| _time | _measurement | _field | host | region | _value |
| --- | --- | --- | --- | --- | ---: |
| 10:00 | cpu | usage_pct | web01 | hcm | 20 |
| 10:01 | cpu | usage_pct | web01 | hcm | 35 |
| 10:00 | cpu | usage_pct | web02 | hcm | 40 |
| 10:01 | cpu | usage_pct | web02 | hcm | 55 |

If the group key is `[_measurement, _field, host, region]`, Flux creates two tables:

- A table with `host=web01` holding web01's rows.
- A table with `host=web02` holding web02's rows.

Values in the group key stay constant within a table. Other columns can vary from row to row.

### 2.2. What Is a Group Key?

A group key is the list of columns used to identify a table. For example:

~~~text
[_start, _stop, _field, _measurement, host]
~~~

This means every row in the table shares the same `_start`, `_stop`, `_field`, `_measurement`, and `host` values. Two rows with different hosts belong to different tables whenever `host` is in the group key.

A group key is not a table name or a unique value stored in the raw data. It is metadata describing how Flux partitions the stream. When a transformation alters the group key, output table boundaries and table counts can also change.

In a `from() |> range()` query, the group key typically includes the time-range columns, measurement, field, and tags. Thus, a measurement with many tag combinations can produce many tables before you call `group()`.

### 2.3. Tables and Group Keys Directly Affect Downstream Functions

Imagine a stream containing two tables:

~~~text
Stream
  +-- Table A: group key [host=web01]
  |     20, 35, 50
  +-- Table B: group key [host=web02]
        40, 55, 60
~~~

If you call `sort()` then `limit(n: 2)`, each table is processed separately. The output contains two rows from web01 and two rows from web02. If you first call `group()` to merge the stream into one table, the exact same two downstream functions return only two rows for the entire stream.

This principle runs throughout the lesson:

- **The number of input tables determines how many times `limit` is applied.**
- **The group key determines which rows belong to the same table.**
- **The sort order of rows within a table determines which rows `limit` keeps.**

### 2.4. Inspecting Group Keys in Results

When running a query in Data Explorer or CLI, output typically displays each table alongside its group key, for example:

~~~text
Table: keys: [host]
host:string  _time:time  _value:float
web01        10:00       20
web01        10:01       35

Table: keys: [host]
host:string  _time:time  _value:float
web02        10:00       40
web02        10:01       55
~~~

If you look only at the rows and skip the `Table: keys` line, you might mistakenly think the data was already merged. When debugging `group`/`sort`/`limit` queries, check the table count and group key list before interpreting results.

## 3. Preparing the Practice Dataset

### 3.1. CPU Data Across Three Hosts

The examples use bucket `ops`, measurement `cpu`, field `usage_pct`, and tag `host`. Suppose the data over a time window has these values:

| host | _time | _value (usage_pct) |
| --- | --- | ---: |
| web01 | 10:00 | 20 |
| web01 | 10:01 | 50 |
| web01 | 10:02 | 35 |
| web01 | 10:03 | 70 |
| web02 | 10:00 | 30 |
| web02 | 10:01 | 60 |
| web02 | 10:02 | 40 |
| web02 | 10:03 | 55 |
| web03 | 10:00 | 45 |
| web03 | 10:01 | 25 |
| web03 | 10:02 | 65 |
| web03 | 10:03 | 50 |

The goal is to retrieve:

- The two highest CPU values for **each host**.
- The three highest CPU values across **all hosts**.
- The two most recent samples chronologically for each host.

### 3.2. Baseline Pipeline

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
~~~

In InfluxDB OSS 2.x, `from()` reads data from the bucket, `range()` bounds time, and `filter()` selects the measurement and field. With this data, the initial stream typically has one table per existing group key combination; because the `host` tag differs, there is at least a separate table for each host.

Do not assume there are always exactly three tables: if additional tags such as `region`, `cpu`, `service`, or other group key columns exist, a single host may have multiple tables. The hands-on steps below explicitly adjust the group key to establish the exact desired scope.

### 3.3. Using Sample Data Without Modifying the Database

You can test operations on a sample stream in Flux with `array.from()`:

~~~flux
import "array"

sample = array.from(rows: [
    {_time: time(v: "2025-01-01T10:00:00Z"), host: "web01", _value: 20.0},
    {_time: time(v: "2025-01-01T10:01:00Z"), host: "web01", _value: 50.0},
    {_time: time(v: "2025-01-01T10:02:00Z"), host: "web01", _value: 35.0},
    {_time: time(v: "2025-01-01T10:03:00Z"), host: "web01", _value: 70.0},
    {_time: time(v: "2025-01-01T10:00:00Z"), host: "web02", _value: 30.0},
    {_time: time(v: "2025-01-01T10:01:00Z"), host: "web02", _value: 60.0},
    {_time: time(v: "2025-01-01T10:02:00Z"), host: "web02", _value: 40.0},
    {_time: time(v: "2025-01-01T10:03:00Z"), host: "web02", _value: 55.0},
    {_time: time(v: "2025-01-01T10:00:00Z"), host: "web03", _value: 45.0},
    {_time: time(v: "2025-01-01T10:01:00Z"), host: "web03", _value: 25.0},
    {_time: time(v: "2025-01-01T10:02:00Z"), host: "web03", _value: 65.0},
    {_time: time(v: "2025-01-01T10:03:00Z"), host: "web03", _value: 50.0},
])

sample
~~~

The sample data starts as a single table. To simulate separate tables per host, call `group(columns: ["host"])`. The next section explains why that step changes the results of `sort()` and `limit()`.

## 4. group(): Changing How Tables Are Partitioned

### 4.1. Syntax and Parameters

~~~flux
data
    |> group(columns: ["host"])
~~~

General signature:

~~~text
group(
    columns: ["columnA", "columnB"],
    mode: "by"
)
~~~

| Parameter | Meaning | Default |
| --- | --- | --- |
| `columns` | List of columns used to form the group key | `[]` |
| `mode` | Determines whether to keep or exclude listed columns from group key | `"by"` |
| `tables` | Input stream, usually passed via pipe | Required by context |

Two primary modes:

- `mode: "by"`: the group key consists of the exact columns listed in `columns`.
- `mode: "except"`: the group key consists of all existing columns except the listed columns.

### 4.2. Grouping by One Tag

~~~flux
data
    |> group(columns: ["host"])
~~~

With the three-host dataset, the result has three tables with corresponding group keys:

~~~text
Table 1: [host=web01]
Table 2: [host=web02]
Table 3: [host=web03]
~~~

If the earlier stream had group keys such as `_start`, `_stop`, `_field`, `_measurement`, `region`, and `host`, calling `group(columns: ["host"])` replaces the group key with just `[host]`. Rows from earlier tables sharing the same host are combined into one new table.

This is useful when computing over all series of the same host, such as CPU across multiple cores when you want per-host top-N. However, if results must remain separated by region or core, include those columns in the list:

~~~flux
data
    |> group(columns: ["host", "region", "cpu"])
~~~

The group key is now `[host, region, cpu]`. Each host-region-cpu combination is a separate table. Omitting a dimension from the group key means values of that dimension can appear together in the same table; if distinction is no longer needed, that is intentional, whereas if reporting still needs that dimension, the grouping is too broad.

### 4.3. Grouping by Multiple Columns

For example, keeping each host within each region:

~~~flux
data
    |> group(columns: ["region", "host"])
~~~

The order of column names inside `columns` does not change grouping semantics; what matters is the set of columns kept in the group key and their values on each row.

When a tag has high cardinality, table count can grow with the combinations of selected tags. Grouping by `host`, `region`, and `cpu` can yield many more tables than grouping only by `host`. Select only the business dimensions needed rather than adding every tag mechanically.

### 4.4. Grouping by All Columns Except Specified Ones

`except` mode is useful when you want to retain most grouping dimensions while dropping a few columns from the group key:

~~~flux
data
    |> group(columns: ["_time"], mode: "except")
~~~

Here the group key includes all table columns except `_time`. Rows sharing values across all remaining columns belong to the same table; timestamps can vary across rows in that table.

Another example is excluding `_start` and `_stop` to merge different windows when the pipeline and business rules permit:

~~~flux
data
    |> group(columns: ["_start", "_stop"], mode: "except")
~~~

Do not use `except` merely to "get fewer tables." Inspect the schema and group key first, because columns excluded from the group key remain data columns whose values can vary across rows within the same table.

### 4.5. Ungrouping: Merging All Tables into One Table

When `columns` is an empty list, `group()` clears the group key and merges data into a single table:

~~~flux
data
    |> group()
~~~

Equivalent to:

~~~flux
data
    |> group(columns: [])
~~~

Result:

~~~text
Before group():
  Table [host=web01]
  Table [host=web02]
  Table [host=web03]

After group():
  Table []
    rows from web01
    rows from web02
    rows from web03
~~~

The `host` columns remain data columns on the rows, but are no longer part of the group key. Thus, ungrouping does not delete the `host` column and does not merge rows sharing a timestamp into one point; it only changes how the stream is partitioned into tables.

**Warning:** `group()` does not guarantee row order after regrouping. If downstream steps require ordered data, call `sort()` after `group()`.

### 4.6. Grouping Is Not Aggregation

`group(columns: ["host"])` does not compute an average, sum, or count. It only places rows sharing the same `host` value into the same table. To compute an average per host, follow it with an aggregate function:

~~~flux
data
    |> group(columns: ["host"])
    |> mean()
~~~

Distinguish the two operations:

- `group()` determines which rows belong to the same table.
- `mean()` computes an aggregate value within each table.

Similarly, `count()` after `group` counts rows per host, while `sum()` totals values per host. The group key defines the scope over which the aggregate operates.


## 5. sort(): Ordering Rows Inside Each Table

### 5.1. Syntax and Parameters

~~~flux
data
    |> sort(columns: ["_value"])
~~~

General signature:

~~~flux
sort(
    columns: ["_value"],
    desc: false
)
~~~

| Parameter | Meaning | Default |
| --- | --- | --- |
| `columns` | List of columns to sort by | `["_value"]` |
| `desc` | Sort descending if `true`, ascending if `false` | `false` |
| `tables` | Input stream | Passed via pipe |

Example ascending by CPU:

~~~flux
data
    |> sort(columns: ["_value"])
~~~

Example descending, with highest values first in each table:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
~~~

### 5.2. sort() Sorts Only Within Each Table

Suppose a stream has group key `[host]` and two tables:

~~~text
Table [host=web01]
_time  _value
10:00  20
10:01  50
10:02  35
10:03  70

Table [host=web02]
_time  _value
10:00  30
10:01  60
10:02  40
10:03  55
~~~

After:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
~~~

Result:

~~~text
Table [host=web01]
_time  _value
10:03  70
10:01  50
10:02  35
10:00  20

Table [host=web02]
_time  _value
10:01  60
10:03  55
10:02  40
10:00  30
~~~

Each table remains separate, and schemas stay unchanged. Flux does not compare web01's 70 against web02's 60 to establish a combined order. That is why sorting descending on a multi-table stream is not yet a global sort.

### 5.3. Sorting by Multiple Columns

The `columns` list defines priority from left to right:

~~~flux
data
    |> sort(columns: ["_value", "_time"], desc: true)
~~~

Flux prioritizes `_value`; when two rows share the same `_value`, `_time` breaks ties. The `desc` parameter applies to the sort direction of all listed columns; it is not a separate per-column ascending/descending list.

Example sorting by most recent timestamp:

~~~flux
data
    |> sort(columns: ["_time"], desc: true)
~~~

If you want to sort by host and then by value, remember that `host` may be in the group key and constant within each table. When every row in a table has the same host, putting `host` in `columns` adds no meaningful ordering inside the table; pick columns that actually vary across rows, such as `_time` or `_value`.

### 5.4. Nulls in sort

`sort()` orders null values according to direction:

- `desc: false` (ascending): nulls come last.
- `desc: true` (descending): nulls come first.

If nulls should not appear in rankings, filter them out before sorting:

~~~flux
data
    |> filter(fn: (r) => exists r._value)
    |> sort(columns: ["_value"], desc: true)
~~~

For time-series data, null or missing field values often mean "no measurement." Filtering out nulls before ranking is a business decision; never replace them with 0 if 0 is a valid measurement.

### 5.5. group() Can Disrupt Prior Ordering

Flux documentation explicitly notes that `group()` does not guarantee row order after changing the group key. Thus, the pipeline:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> group(columns: ["host"])
~~~

does not guarantee that host tables remain sorted descending. The right approach is:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
~~~

Practical rule: **sort after the final `group`** whenever downstream steps rely on row order.

## 6. limit(): Limiting Row Count Per Table

### 6.1. Syntax and Parameters

~~~flux
data
    |> limit(n: 10)
~~~

General signature:

~~~flux
limit(
    n: 10,
    offset: 0
)
~~~

| Parameter | Meaning | Default |
| --- | --- | --- |
| `n` | Maximum number of rows to return from each table | Required |
| `offset` | Number of rows to skip at the start of each table before taking `n` rows | `0` |
| `tables` | Input stream | Passed via pipe |

**Important point:** `limit(n: 10)` takes up to 10 rows from **each input table**, not 10 rows across the entire stream. With 5 tables each having at least 10 rows, the output can have up to 50 rows.

### 6.2. Example of limit Across Multiple Tables

~~~flux
data
    |> limit(n: 2)
~~~

With the two tables web01 and web02 above, Flux returns the first two rows of web01 and the first two rows of web02. Without sorting first, "first two rows" depends on each table's existing order; do not interpret them as the two largest, smallest, or latest values.

To retrieve the two most recent points chronologically, sort first:

~~~flux
data
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

This still retrieves the two newest points **for each current table**. If the stream's group key still includes host and other dimensions, the result is two points per group key combination, not necessarily two points per host.

### 6.3. Offset Is Applied Per Table

~~~flux
data
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 5, offset: 10)
~~~

Flux skips the first 10 rows of **each table**, then takes up to the next 5 rows. This is per-table pagination, not global stream-wide pagination.

If a table has fewer than `offset + n` rows, the function returns all remaining rows after the offset. For example, for a table with 12 rows, `limit(n: 5, offset: 10)` returns the last two rows.

### 6.4. limit() Does Not Sort Automatically

`limit()` simply keeps rows in the order received. It does not invoke `sort()`, does not pick largest values, and does not guarantee latest timestamps. These patterns mean different things:

~~~flux
// First two rows in each table's current order
data
    |> limit(n: 2)

// Two largest values in each table
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)

// Two newest timestamps in each table
data
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

Before calling `limit`, state clearly what "first" means: ascending time, descending time, ascending value, or descending value.

## 7. Combining group(), sort(), and limit() for the Right Goal

### 7.1. Top 2 Highest CPU Values Per Host

Requirement: each host must have its two highest CPU points in the time range.

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Pipeline execution order:

1. `from` and `range` read one hour of data.
2. `filter` keeps the CPU measurement and usage field.
3. `group(columns: ["host"])` creates one table per host.
4. `sort(desc: true)` puts the highest values at the top of each table.
5. `limit(n: 2)` keeps the first two rows of each table.

Output on the sample dataset:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web01 | 10:01 | 50 |
| web02 | 10:01 | 60 |
| web02 | 10:03 | 55 |
| web03 | 10:02 | 65 |
| web03 | 10:03 | 50 |

There are three output tables, each with at most two rows, for up to six rows total.

To get top 2 separately per host and CPU core, change the group key to `["host", "cpu"]`. To combine cores into one set per host, group only by `["host"]`. This choice directly determines table count and `limit` output.

### 7.2. Top 3 Highest CPU Values System-Wide

Requirement: ignore host boundaries and take exactly the three highest values across all data.

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
    |> group()
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

The difference lies in `group()` with no columns: all tables are ungrouped into a single table. Then `sort()` ranks every row in that table, and `limit(n: 3)` returns exactly three rows for the entire stream.

Output on the sample dataset:

| Rank | host | _time | _value |
| ---: | --- | --- | ---: |
| 1 | web01 | 10:03 | 70 |
| 2 | web03 | 10:02 | 65 |
| 3 | web02 | 10:01 | 60 |

The `host` column remains in the data so you know which host each value came from. It is simply no longer in the group key after ungrouping.

### 7.3. Two Most Recent Samples Per Host

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

The result contains the last two samples chronologically for each host. This differs from value-based top-N: one query sorts by `_time`, while the other sorts by `_value`.

### 7.4. Keeping Top-N by Host and Region

If data is partitioned by region, top 2 for each host-region combination:

~~~flux
data
    |> group(columns: ["region", "host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Each table is a region-host pair. Grouping only by `host` puts data from multiple regions of the same host into one table. Choose the group key matching the exact reporting scope required.

### 7.5. Why Can't You Skip group() When You Want Global Top-N?

If a stream has 3 hosts and each host is a table:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

The output can reach 9 rows (3 rows per table) rather than 3 rows system-wide. `sort` does not merge tables, nor does `limit`. You must ungroup before sorting and limiting:

~~~flux
data
    |> group()
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

This is the core distinction between **per-group top-N** and **global top-N**.


## 8. Pipeline Ordering: Common Mistakes

### 8.1. Sorting Before Grouping

Pipeline:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> group(columns: ["host"])
    |> limit(n: 2)
~~~

This is misleading because the author sorted before splitting tables by host. However, `group()` does not guarantee row order preservation. Output after `group` is not guaranteed to remain descending, so `limit` may keep two rows that are not the top 2.

Fix:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

### 8.2. Limiting Before Sorting

Pipeline:

~~~flux
data
    |> limit(n: 2)
    |> sort(columns: ["_value"], desc: true)
~~~

This merely takes the first two rows in each table's input order and then sorts those two selected rows. Higher values residing in the discarded rows never have a chance to appear. To get the top 2, sort the entire eligible set first, then limit:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

If the goal is global top 2, you still need to ungroup before sorting and limiting.

### 8.3. Using limit While Forgetting the Initial Group Key

A query might carry group key `[_start, _stop, _field, _measurement, host, cpu]`. Calling:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

returns up to two rows for **each current group key combination**, which may be each host-core-field-window. If you expect two rows per host, merge cores and unrequired dimensions:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Do not compensate by raising or lowering `n`. Fix the group key so each table corresponds to exactly one reporting unit.

### 8.4. Ungrouping Too Early or Too Broadly

`group()` merges all tables into one table. This fits global top-N, yet is wrong if per-host or per-region statistics are required. Ungrouping before generating a per-host report and then calling `limit` leaves the query without host table boundaries.

Retain the group key for the reporting dimension. Only ungroup when you intentionally compare rows across groups within one table, such as global ranking.

### 8.5. Sorting the Wrong Column or Wrong Data Type

- For CPU values, sort `_value` after filtering to the right `_field`.
- For newest samples, sort `_time` with `desc: true`.
- If the sort column no longer exists in the schema after `keep()`, `drop()`, or `pivot()`, verify schema before sorting.
- If numeric values were stored as strings, sorting follows lexicographical order rather than numeric order. Normalize types before ranking.

For example, strings `"100"` and `"20"` sort differently lexicographically than numbers 100 and 20. Do not use string sorting to build numeric rankings.

### 8.6. Tied Values at the Top-N Boundary

If the second and third rows share the same `_value`, `limit(n: 2)` still returns only two rows. For more repeatable tie-breaking, add a secondary sort column:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value", "_time"], desc: true)
    |> limit(n: 2)
~~~

Here `_value` is the primary ranking key; `_time` breaks ties. If both columns still match, either choose another meaningful dimension to break ties or accept that order among tied rows is unspecified by the query.

## 9. Performance Optimization and Readability

### 9.1. Filter Early Before Grouping and Sorting

A well-structured query restricts time and selects measurement/field upfront:

~~~flux
from(bucket: "ops")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct" and
        r.region == "hcm"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 5)
~~~

Early filtering reduces the number of rows that must be regrouped and sorted. If a dashboard only needs the last 30 minutes, do not query an entire year before limiting results.

### 9.2. Choose a Minimal Yet Sufficient Group Key

More dimensions in the group key can create more tables. Too few dimensions erase business boundaries.

Examples:

- Top 5 per host: `["host"]`.
- Top 5 per host and region: `["host", "region"]`.
- Top 5 per host-core: `["host", "cpu"]`.
- Top 5 system-wide: `group()` to create one table.

There is no single "best" group key for every query. Start from the reporting question: should each output table represent one host, one host-core, or the whole system?

### 9.3. Global Sort Can Be Resource-Intensive

When calling `group()`, all tables merge into one table. Then `sort()` must sort a larger row set before `limit()` keeps top-N. With millions of points, ungrouping and sorting across a wide time window consumes substantial memory and time.

Ways to reduce cost:

1. Bound `range()` to the necessary time span.
2. Filter measurement, field, and tags early.
3. Keep only columns needed for ranking and display.
4. Ungroup only when global ranking is truly required.
5. When solving per-group top/bottom, preserve the group key and limit each table independently.
6. Measure runtime on production-like data volume; a tiny dataset does not reflect system-wide cost.

`limit(n: 10)` after a global sort does not imply the engine reads or sorts only 10 points. To see how far a query optimizes, inspect the execution plan/trace and the behavior of your Flux version.

### 9.4. When to Consider top() or bottom()?

Flux provides `top()` and `bottom()` to select the highest/lowest values in each table. They are concise options when the requirement is strictly top/bottom by one column. Still, understanding `group()`, `sort()`, and `limit()` remains essential because:

- `top()`/`bottom()` remain governed by the group key and per-table scope.
- When sorting by multiple columns or adding an offset, a `sort`/`limit` pipeline expresses the logic more clearly.
- When global top-N is required, you must still merge the stream into one table before selecting top rows.

Do not alter a group key just to make a query shorter; define each table's scope first, then pick the appropriate function.

## 10. Lab Exercise: Running Three Requirements on the Same Dataset

Use the `sample` variable from Section 3.3 in the same Flux script. Each query can run independently by placing the pipeline after `sample`.

### Step 1: Inspect the Initial Stream

~~~flux
sample
~~~

Confirm there are 12 rows, columns `_time`, `host`, `_value`, and a single input table. This table is not yet partitioned by host.

### Step 2: Partition Tables by Host

~~~flux
sample
    |> group(columns: ["host"])
~~~

Expect three tables with group key `[host]`, four rows each. This is the scope for computing per-host top-N.

### Step 3: Get Top 2 Per Host

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Result:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web01 | 10:01 | 50 |
| web02 | 10:01 | 60 |
| web02 | 10:03 | 55 |
| web03 | 10:02 | 65 |
| web03 | 10:03 | 50 |

Three tables, two rows each.

### Step 4: Get Global Top 3

~~~flux
sample
    |> group()
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

Result:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web03 | 10:02 | 65 |
| web02 | 10:01 | 60 |

One single table, three rows. The `host` column remains intact to identify each point's source.

### Step 5: Get the Two Newest Timestamps Per Host

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

Result:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web01 | 10:02 | 35 |
| web02 | 10:03 | 55 |
| web02 | 10:02 | 40 |
| web03 | 10:03 | 50 |
| web03 | 10:02 | 65 |

These are the two chronologically latest points, not the two highest values. web03 has value 65 at 10:02, which happens to be its max as well; web01 has value 50 at 10:01, which is excluded from its two newest timestamps.

### Step 6: Verify Per-Table Offset

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> limit(n: 1, offset: 2)
~~~

The result is one row at the third chronological position for each host: web01 10:02/35, web02 10:02/40, and web03 10:02/65. Offset 2 applies independently to each table.

## 11. Decision Table: Which Pipeline to Choose?

| Goal | Pipeline | Max Rows |
| --- | --- | --- |
| First two arbitrary points of each table | `limit(n: 2)` | 2 × number of tables |
| Two highest-value points per host | `group(host) → sort(_value desc) → limit(2)` | 2 × number of hosts |
| Three highest points system-wide | `group() → sort(_value desc) → limit(3)` | 3 |
| Two newest points per host | `group(host) → sort(_time desc) → limit(2)` | 2 × number of hosts |
| Five points after the first 10 per host | `group(host) → sort(_time) → limit(n: 5, offset: 10)` | 5 × number of hosts |
| Two highest points per host-core | `group(host, cpu) → sort(_value desc) → limit(2)` | 2 × number of host-core pairs |

Read the "Max Rows" column to verify whether the query matches requirements. If the requirement asks for strictly 3 rows system-wide while the query can return 3 × number of hosts, ungroup before sorting and limiting.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Top-N result has more than N rows | Stream has multiple tables; `limit` runs per table | Ungroup first if global top-N is needed |
| One host returns more than N rows | Group key still includes dimensions like `cpu`, `region`, or `field` | Regroup to the exact reporting dimension |
| Highest values are missing | `limit` ran before `sort`, or `sort` was disrupted after `group` | Run final `group`, `sort` after `group`, `limit` after `sort` |
| Data is not time-ordered | Sorting by `_value` or `_time` was never sorted | Sort by `_time` with appropriate `desc` |
| Output contains arbitrary input rows | Used `limit` without `sort` | Choose sort column and direction before `limit` |
| Merged into one table but top-N is still wrong | `sort` was called before ungrouping or `filter` missed right field | Ungroup, sort, limit in exact order; filter field first |
| More tables than expected | Group key keeps extra tags/fields/windows | Inspect group key, re-select `columns` |
| Row order changes after `group` | `group()` does not guarantee sort order | Call `sort()` after `group()` |
| Nulls appear first when sorting descending | Null rule of `sort(desc: true)` | Filter out nulls if they should not be ranked |
| Numeric values sort like strings | Field has string type | Normalize to numeric type before sorting |

### Pre-Dashboard Top-N Checklist

- [ ] Verified measurement and field are filtered accurately.
- [ ] Determined whether each output table represents a host, host-core, region, or the whole system.
- [ ] Checked group key before calling `sort` and `limit`.
- [ ] Placed the final `group` before `sort`.
- [ ] Sorted by the right column and ascending/descending direction.
- [ ] Called `limit` after `sort`.
- [ ] Checked whether table count × n matches the desired row count.
- [ ] Handled nulls and tie values according to business rules.

## 13. Self-Check Exercises

### Exercise 1 — limit Across Three Tables

A stream has three tables, 20 rows each. How many rows at most does `data |> limit(n: 5)` return?

**Answer:** 15 rows (5 rows per table), assuming all three tables have at least five rows. `limit` applies independently to each table.

### Exercise 2 — Top 2 Per Host

There are four hosts, and you need the two highest CPU values per host. Which group key and pipeline order should you use?

**Answer:** `group(columns: ["host"])`, followed by `sort(columns: ["_value"], desc: true)`, then `limit(n: 2)`. Up to eight rows across four tables.

### Exercise 3 — Global Top 5

With the same four hosts, you need strictly the five highest values system-wide. Why can `sort() |> limit(n: 5)` return 20 rows?

**Answer:** Because the stream still has four tables. Each table can return five rows. You need `group()` to merge them into one table before sorting and limiting.

### Exercise 4 — group After sort

A query sorts descending by `_value` and then groups by host. Why should you not trust that the result remains descending?

**Answer:** `group()` changes the group key and does not guarantee row order. You must group first, then sort the resulting tables.

### Exercise 5 — Newest Samples

You need the three newest timestamps per host. Should you sort by `_value` or `_time`? Which direction?

**Answer:** Sort `_time` with `desc: true`, then `limit` 3 after grouping by host. Sorting by value selects highest values, not newest timestamps.

### Exercise 6 — offset

Each table has 15 rows. How many rows per table does `limit(n: 4, offset: 10)` return?

**Answer:** Four rows at positions 11 through 14 (1-based); the 15th row is not taken. `offset` skips the first 10 rows and then takes up to the next 4 rows.

### Exercise 7 — Grouping by host and cpu

A host has 8 CPU cores. Grouping by `["host", "cpu"]` then limiting to 2 returns up to how many rows for that host?

**Answer:** 16 rows if each core has at least two rows, because there are eight core tables and each yields two rows. If two rows are required for the entire host, group only by `["host"]`.

### Exercise 8 — Nulls and Descending Sort

A table has values `10`, `null`, and `30`. With `sort(columns: ["_value"], desc: true)`, where does `null` sit?

**Answer:** `null` sits first when sorting descending. If `null` indicates a missing measurement and should not be ranked, filter out nulls before sorting.

## 14. Key Takeaways

- Flux processes a stream of multiple tables; each table has a group key specifying columns with shared values.
- `group(columns: [...], mode: "by")` keeps listed columns in the group key; `mode: "except"` keeps all columns except listed ones.
- `group()` or `group(columns: [])` clears the group key and merges tables into one table. It does not aggregate or delete data columns.
- `group()` does not guarantee sort order. When ordering matters, always sort after the final `group`.
- `sort()` orders rows inside each table rather than creating a global order across tables. Column order in `columns` sets tie-break priority; `desc` sets sort direction.
- `limit(n, offset)` takes `n` rows after `offset` from **each table**. Without sorting, "first" has no guaranteed meaning.
- Top-N per host: group by host → sort descending by value → limit.
- Global top-N: ungroup → sort all rows → limit.
- Filter time, measurement, field, and tags before grouping/sorting; global sorting on large streams can be resource-heavy.
- Inspect the group key and output table count before concluding a query returns too many or too few rows.

## Official Documentation References

1. [Flux — group() function: columns, mode by/except, ungroup, and sort-order caveat](https://docs.influxdata.com/flux/v0/stdlib/universe/group/)
2. [Flux — sort() function: per-table sort, columns, desc, and null ordering](https://docs.influxdata.com/flux/v0/stdlib/universe/sort/)
3. [Flux — limit() function: n and offset applied per table](https://docs.influxdata.com/flux/v0/stdlib/universe/limit/)
4. [InfluxDB OSS 2.x — Group data in InfluxDB with Flux: group keys and changing table structure](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/)
5. [InfluxDB OSS 2.x — Sort and limit data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/sort-limit/)

*Examples focus on Flux in InfluxDB OSS 2.x and compatible Flux environments. Verify your server's Flux version and actual schema before applying. InfluxDB 3 uses SQL/InfluxQL for queries; do not assume these Flux pipelines run natively on InfluxDB 3. Note: This lesson has not yet undergone the STEP 6 NEW subject-matter Content QA pass.*
