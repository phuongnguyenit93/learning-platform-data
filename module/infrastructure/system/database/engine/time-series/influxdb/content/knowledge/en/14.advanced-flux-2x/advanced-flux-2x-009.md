# Custom Functions, reduce(), and Conditional Logic

> **Chapter: Advanced Flux (2.x).** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module on organizing and querying time-series data for metrics, sensors, and events. It focuses on three programming tools in Flux 2.x: **custom functions** for logic reuse, **`reduce()`** for accumulating across rows within each table, and **`if / then / else` conditional expressions** for classification or controlling transformations. The emphasis is knowing when to process row by row, when to accumulate per table, and how to preserve data types and group keys.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Define Flux functions using function literals, pass named arguments, and set default parameter values.
2. Write scalar functions returning a single value and transformation functions receiving a stream via pipe-receive `tables=<-`.
3. Use block scope and `return` when a function needs intermediate variables.
4. Use `if / then / else` with branches returning compatible types, multi-level conditions, and `null` values.
5. Use `map()` to transform each row while preserving existing columns via record update `{r with ...}`.
6. Use `reduce()` to compute sum, count, average, min/max, and threshold-exceeding sample counts.
7. Explain the role of `identity`, accumulator types, row processing order, and group keys in `reduce()`.
8. Group properly before `reduce()` to compute per host/device or system-wide.
9. Combine custom functions, conditionals, `map`, and `reduce` into readable, testable, and maintainable pipelines.

## 2. Choosing the Right Tool: Function, map, reduce, or if?

These tools are related but solve distinct problems:

| Tool | Processing Scope | When to Use? | Output |
|---|---|---|---|
| Custom function | Depends on function body | Want to name and reuse a rule | Value, record, or stream |
| `if / then / else` | Single expression at evaluation time | Choose one of several values/outcomes | A single value of a defined type |
| `map()` | Each row in each table | Add/modify columns from row data | Tables with new row structure |
| `reduce()` | Each table, row by row | Compute accumulated values like sum/count/min/max | One result row per input table |

Example with a temperature metric:

- A `classify()` function can accept a number and return `"normal"`, `"warning"`, or `"critical"`.
- `map()` invokes that function on each measurement point to add a `level` column.
- `reduce()` iterates through points in a table to count how many are `critical`.
- `if` decides whether to increment the counter or leave it unchanged.

**Do not use `reduce` merely to classify individual rows.** If each row can determine its own outcome independently, `map()` is usually clearer. Use `reduce` when the result depends on state accumulated from preceding rows.

## 3. Custom Function Syntax in Flux

### 3.1. Function literals and calling with named arguments

Basic syntax:

```flux
functionName = (parameterA, parameterB) => expression
```

Example:

```flux
square = (n) => n * n
multiply = (x, y) => x * y

square(n: 4)
multiply(x: 6, y: 7)
```

Result:

| Expression | Value |
|---|---:|
| `square(n: 4)` | 16 |
| `multiply(x: 6, y: 7)` | 42 |

Flux requires arguments to be passed by **parameter name**; positional calls like `multiply(6, 7)` are not allowed. Parameter names are also part of a function's type: when passing a function into another function parameter, parameter names must match.

### 3.2. Default parameters

Assign default values directly in the parameter declaration:

```flux
power = (base, exponent=2) => base ^ exponent

power(base: 5)
power(base: 2, exponent: 3)
```

- `power(base: 5)` uses the default exponent of 2 and returns 25.
- `power(base: 2, exponent: 3)` overrides the default and returns 8.
- Parameters without defaults are required.

Default parameters standardize calls in dashboards/query templates. Do not use defaults to hide mandatory business parameters such as a bucket name or safety threshold that the system must configure explicitly.

### 3.3. Expression vs. block function bodies

When a function is a single expression, write it concisely:

```flux
celsiusToFahrenheit = (c) => c * 9.0 / 5.0 + 32.0
celsiusToFahrenheit(c: 25.0)
```

When intermediate steps are needed, use a block `{ ... }` with `return`:

```flux
alertLevel = (value, warning=80.0, critical=95.0) => {
    level = if value >= critical then
        "critical"
    else if value >= warning then
        "warning"
    else
        "normal"

    return level
}

alertLevel(value: 87.3)
```

The result is `"warning"`. Variable `level` is scoped inside the function block; `return` specifies the returned value.

**Note:** Flux does not use `return` for single-expression function bodies. Once a block body is opened, `return` is required to return a result.

### 3.4. Closures and outer-scope variables

A function can reference variables declared in its enclosing scope:

```flux
warningLimit = 80.0
criticalLimit = 95.0

classify = (value) =>
    if value >= criticalLimit then "critical"
    else if value >= warningLimit then "warning"
    else "normal"

classify(value: 91.0)
```

This works well when one query shares thresholds across multiple transformations. If thresholds vary by dashboard or environment, make them function parameters to avoid implicit reliance on global variables.

## 4. Writing Stream Transformation Functions with Pipe-Receive

### 4.1. Meaning of `tables=<-`

A transformation function needs to receive data from a pipeline. Declare a parameter whose default value is pipe-receive `<-`:

```flux
functionName = (tables=<-) => tables |> transformation()
```

Example scaling every metric value by a factor:

```flux
scaleValues = (tables=<-, factor=1.0) =>
    tables
        |> map(fn: (r) => ({r with _value: r._value * factor}))

from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> scaleValues(factor: 0.01)
```

Here:

- `tables` receives the stream piped from the prior step.
- `factor` is a parameter supplied by the caller or defaulted.
- `map()` transforms each row in the tables.
- `{r with _value: ...}` preserves other columns and updates only `_value`.

### 4.2. Transformation functions can be reused across multiple pipelines

One function can be invoked multiple times with different arguments:

```flux
scaleValues = (tables=<-, factor=1.0) =>
    tables
        |> map(fn: (r) => ({r with _value: r._value * factor}))

cpu = from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")

cpu
    |> scaleValues(factor: 0.01)
    |> yield(name: "ratio")

cpu
    |> scaleValues(factor: 1.0)
    |> yield(name: "percent")
```

Both branches share the `cpu` definition, each with its own parameters. Choose descriptive `yield()` names so readers know the unit of each output.

### 4.3. Custom functions do not persist state across requests

Variables and function definitions in a script exist for that single query execution. Never treat a custom function as permanently installed in InfluxDB or automatically shared across other queries. To share logic across dashboards/scripts, manage shared query fragments in your application, templates, or query deployment workflow.

## 5. if / then / else: Conditional Logic

### 5.1. Basic syntax

```flux
if condition then valueIfTrue else valueIfFalse
```

Example:

```flux
temperature = 31.5
status = if temperature >= 30.0 then "hot" else "normal"
```

Flux evaluates the condition; if true it returns the `then` branch, otherwise the `else` branch. Only the selected branch is evaluated. Conditions can be chained:

```flux
level = if temperature >= 40.0 then
    "critical"
else if temperature >= 35.0 then
    "warning"
else if temperature >= 30.0 then
    "elevated"
else
    "normal"
```

Conditions are evaluated top to bottom. Once a branch matches, Flux returns its value without evaluating remaining branches. Therefore, place the highest threshold first so `"critical"` is not swallowed by a broader condition.

### 5.2. Branches must return compatible data types

An `if` expression yields a value of a defined type. For example, string classification must return strings in every branch:

```flux
level = if value >= 95.0 then "critical"
    else if value >= 80.0 then "warning"
    else "normal"
```

Never write one branch returning a string and another returning a boolean or incompatible record. If multiple output attributes are needed, return identical record structures in every branch or compute each column separately in `map()`.

### 5.3. Compound conditions with AND, OR, and parentheses

Example:

```flux
isHotAndHumid = temperature >= 35.0 and humidity >= 80.0
isUnsafe = temperature >= 40.0 or humidity >= 90.0
```

When mixing `and`, `or`, and `if`, use parentheses to express intent unambiguously:

```flux
shouldAlert = (temperature >= 40.0 or humidity >= 90.0)
    and equipmentState == "running"
```

Extract complex conditions into well-named boolean variables. This simplifies testing individual conditions and prevents operator-precedence mistakes.

### 5.4. Nulls and missing columns

In Flux, an absent column or missing value can evaluate to `null`. Never check for null using `r._value == null` or `r._value != null`, because comparing against `null` can itself return `null`.

Use the `exists` operator:

```flux
from(bucket: "sensors")
    |> range(start: -30m)
    |> filter(fn: (r) => exists r._value)
```

In a conditional expression, if the condition evaluates to `null`/unknown, Flux takes the `else` branch. Thus, if a column might be missing, check `exists` before classifying; otherwise, missing data can be mislabeled `"normal"`.

Safe example:

```flux
classifyRow = (r) =>
    if not exists r._value then "unknown"
    else if r._value >= 95.0 then "critical"
    else if r._value >= 80.0 then "warning"
    else "normal"
```

## 6. map(): Per-Row Conditionals and Transformations

### 6.1. Adding a classification column

Suppose measurement `mem` has field `used_percent`. To add a `level` column:

```flux
from(bucket: "factory_metrics")
    |> range(start: -10m)
    |> filter(fn: (r) =>
        r._measurement == "mem" and
        r._field == "used_percent"
    )
    |> map(fn: (r) => ({r with
        level: if r._value >= 95.0 then "critical"
            else if r._value >= 85.0 then "warning"
            else "normal",
    }))
```

Sample output:

| _time | host | _value | level |
|---|---|---:|---|
| 10:00 | app-01 | 72.0 | normal |
| 10:01 | app-01 | 88.0 | warning |
| 10:02 | app-01 | 97.0 | critical |

Each row is evaluated independently. `map()` does not need to remember previous rows to classify.

### 6.2. Preserving existing columns with `{r with ...}`

Record update `{r with ...}` constructs a new record from `r` while adding or updating the specified fields. Use this whenever you just want to add a column:

```flux
|> map(fn: (r) => ({r with
    temperature_f: r._value * 9.0 / 5.0 + 32.0,
}))
```

If you return a record containing only `{level: ...}`, all unmapped columns are dropped. When `_time`, tags, measurement, or other columns are needed, use `{r with ...}` or explicitly list every column to retain.

### 6.3. map can affect the group key

`map()` output is partitioned into tables based on the input stream's group key:

- If the output preserves group key values, the row remains in its corresponding group.
- If `map` alters the value of a group key column, the row moves into the table matching the new group key.
- If `map` drops a group key column, that column is removed from the group key.

Example normalizing a `site` tag:

```flux
|> map(fn: (r) => ({r with
    site: if r.site == "HCM" then "hcm" else r.site,
}))
```

When multiple tag values normalize to the same value, rows may end up sharing a target group key. If two input tables produce identical target group keys after transformation, verify table structure and call `group()` explicitly to merge or normalize results if needed.

### 6.4. map is not filter

`map()` transforms rows and retains input rows according to the mapping; it does not drop rows just because `level` is `"critical"`. To keep only alerts, add `filter()`:

```flux
data
    |> map(fn: (r) => ({r with
        level: if r._value >= 95.0 then "critical" else "normal",
    }))
    |> filter(fn: (r) => r.level == "critical")
```

If you only need to select rows by condition without adding a new column, use `filter()` directly. If you want to keep all rows with status labels attached, use `map()`.

## 7. Building Reusable Classification Functions for Metrics

### 7.1. Scalar function accepting value and thresholds

```flux
classifyUsage = (value, warning=80.0, critical=95.0) => {
    level = if value >= critical then
        "critical"
    else if value >= warning then
        "warning"
    else
        "normal"

    return level
}

classifyUsage(value: 88.5)
classifyUsage(value: 96.2, warning: 75.0, critical: 90.0)
```

Outputs are `"warning"` and `"critical"` respectively. This centralizes classification rules in one place; multiple queries can share the logic by copying or embedding the definition in a managed query template.

### 7.2. Using a scalar function inside map

```flux
classifyUsage = (value, warning=80.0, critical=95.0) =>
    if value >= critical then "critical"
    else if value >= warning then "warning"
    else "normal"

from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "mem" and
        r._field == "used_percent"
    )
    |> map(fn: (r) => ({r with
        level: classifyUsage(
            value: r._value,
            warning: 80.0,
            critical: 95.0,
        ),
    }))
```

Benefits:

- Thresholds and state precedence are defined once.
- The function can be tested on boundary values before plugging into pipelines.
- Multiple dashboards can apply the exact same classification rules instead of re-implementing them differently.

### 7.3. Writing a transformation function to reduce pipeline repetition

```flux
addUsageLevel = (tables=<-, warning=80.0, critical=95.0) =>
    tables
        |> map(fn: (r) => ({r with
            level: if not exists r._value then "unknown"
                else if r._value >= critical then "critical"
                else if r._value >= warning then "warning"
                else "normal",
        }))

from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "mem" and r._field == "used_percent")
    |> addUsageLevel(warning: 82.0, critical: 96.0)
```

The function accepts a stream via `tables=<-` and returns the mapped stream. Parameters `warning` and `critical` have defaults that callers can override per pipeline.

## 8. Dynamic Conditions in filter

A dashboard may let users pick a metric type. Conditionals can select the target measurement/field:

```flux
metricChoice = "Memory"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        if metricChoice == "Memory" then
            r._measurement == "mem" and r._field == "used_percent"
        else if metricChoice == "CPU" then
            r._measurement == "cpu" and r._field == "usage_user"
        else if metricChoice == "Disk" then
            r._measurement == "disk" and r._field == "used_percent"
        else
            false
    )
```

The final `false` branch ensures an invalid selection never accidentally widens the query to every measurement. You can substitute a dashboard variable like `v.metric` for `metricChoice` when running in an environment supporting dashboard variables.

## 9. reduce(): Accumulating Rows Within Each Table

### 9.1. Reducer structure

`reduce()` requires two arguments:

- `identity`: a record initializing the accumulator, defining both field names and types.
- `fn`: a function invoked for each row; it takes the current row `r` and the prior `accumulator`, returning a new accumulator record.

Syntax:

```flux
data
    |> reduce(
        identity: {sum: 0.0, count: 0},
        fn: (r, accumulator) => ({
            sum: accumulator.sum + float(v: r._value),
            count: accumulator.count + 1,
        }),
    )
```

Visualizing the reducer:

```mermaid
flowchart TD
    A["identity<br/>sum=0.0, count=0"] --> B["Row 1<br/>updates accumulator"]
    B --> C["Row 2<br/>uses new accumulator"]
    C --> D["Row 3<br/>uses new accumulator"]
    D --> E["... remaining rows"]
    E --> F["Output record<br/>sum, count"]
```

A reducer does not mutate the accumulator in place. Each call returns a brand-new record that becomes the accumulator for the next row.

### 9.2. reduce runs per table, not across the entire stream

If the input stream has five tables, `reduce()` executes once per table and emits one result row per table. Each table's group key is preserved in the output.

For example, total bytes per host:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_bytes"
    )
    |> reduce(
        identity: {total_bytes: 0.0, samples: 0},
        fn: (r, accumulator) => ({
            total_bytes: accumulator.total_bytes + float(v: r._value),
            samples: accumulator.samples + 1,
        }),
    )
```

If the group key retains `host`, the result is one row per host. To get a system-wide total, change the group key before reducing:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_bytes"
    )
    |> group(columns: [])
    |> reduce(
        identity: {total_bytes: 0.0, samples: 0},
        fn: (r, accumulator) => ({
            total_bytes: accumulator.total_bytes + float(v: r._value),
            samples: accumulator.samples + 1,
        }),
    )
```

Changing the group key before `reduce` changes the meaning of the result. Dropping `host` sums across all hosts remaining in the filtered dataset.

### 9.3. identity determines accumulator types

Example:

```flux
identity: {sum: 0.0, count: 0}
```

- `sum` is initialized as float `0.0`; addition must yield a float.
- `count` is initialized as integer `0`; increments must use integers.
- All branches inside the reducer must return a record with fields and types matching `identity`.

If `identity.sum` is an integer while the addition returns a float, Flux can raise a type error. Pick `identity` types matching input fields and operations. When values may arrive as int or float across sources, cast explicitly with `float(v: ...)` or `int(v: ...)` after validating value ranges.

### 9.4. Which columns remain after reduce?

The output of `reduce()` consists of the input table's group key and the columns produced by the accumulator record. Any other input columns not in the group key and not mapped in `identity`/reducer are dropped.

For example, if the input has `_time`, `_value`, `host`, and `region`, where `host` and `region` are in the group key, the output keeps those two tags plus `sum`/`count`. Row-level `_time` and `_value` are not automatically retained.

If you need first/last timestamps, add a dedicated accumulator field to the record and update it according to an explicit rule. Never assume `reduce` keeps the last row's timestamp unless your reducer tracks it.

### 9.5. Avoid overwriting the group key

Do not name an accumulator field after a tag/group key column unless you intend to overwrite it. If the reducer record shares a field name with a group key column, the group key value can be altered. If two distinct tables end up with the same target group key after `reduce`, `reduce()` can fail with an error.

For example, avoid using `host` as an accumulator field:

```flux
// Avoid: accumulator field collides with the host tag.
identity: {host: "", total: 0.0}
```

Use distinct names like `total_bytes`, `sample_count`, or `max_temperature` to avoid collisions.

## 10. Computing sum, count, and average with reduce

### 10.1. A single reducer computing sum and count

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> reduce(
        identity: {total: 0.0, sample_count: 0},
        fn: (r, accumulator) => ({
            total: accumulator.total + float(v: r._value),
            sample_count: accumulator.sample_count + 1,
        }),
    )
```

Suppose a table has three values `28.0`, `30.0`, `32.0`:

| Row | `total` before | `sample_count` before | `total` after | `sample_count` after |
|---|---:|---:|---:|---:|
| identity | — | — | 0.0 | 0 |
| 28.0 | 0.0 | 0 | 28.0 | 1 |
| 30.0 | 28.0 | 1 | 58.0 | 2 |
| 32.0 | 58.0 | 2 | 90.0 | 3 |

The table result is `total=90.0` and `sample_count=3`. If the stream has multiple tables, each table yields its own result.

### 10.2. Computing average after reduce

Use `map()` after `reduce` to compute the average:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> reduce(
        identity: {total: 0.0, sample_count: 0},
        fn: (r, accumulator) => ({
            total: accumulator.total + float(v: r._value),
            sample_count: accumulator.sample_count + 1,
        }),
    )
    |> map(fn: (r) => ({r with
        average: if r.sample_count > 0 then
            r.total / float(v: r.sample_count)
        else
            0.0,
    }))
```

In practice, a table produces a `reduce` output row only if it had at least one row. Guarding `sample_count > 0` is still good defensive practice if queries change or records are reused from other sources. When there are zero samples, do not present `0.0` as an actual reading; filter the result or represent missing data explicitly.

### 10.3. When to use mean() instead of reduce()?

If you only need the mean of a single numeric column, the built-in `mean()` is shorter and usually better optimized:

```flux
data |> mean()
```

Use `reduce` when you need multiple results simultaneously or custom accumulation logic, such as:

- Sum and count in a single pass.
- Min, max, and count in one reducer.
- Counting samples matching complex conditions.
- Computing a multi-field accumulator that built-in aggregates do not provide.

Do not re-implement standard aggregates with `reduce` without a business reason; custom reducers are harder to read and more error-prone on types.

## 11. Using Conditionals Inside reduce to Count Samples Above a Threshold

Example counting how many times CPU usage exceeded 85% per host:

```flux
threshold = 85.0

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> reduce(
        identity: {above_threshold: 0, total_samples: 0},
        fn: (r, accumulator) => ({
            above_threshold: if r._value >= threshold then
                accumulator.above_threshold + 1
            else
                accumulator.above_threshold,
            total_samples: accumulator.total_samples + 1,
        }),
    )
```

Each row does two things:

1. If `_value` is greater than or equal to the threshold, increment `above_threshold`.
2. Regardless of threshold, always increment `total_samples`.

After `reduce`, compute the percentage:

```flux
|> map(fn: (r) => ({r with
    above_threshold_pct: if r.total_samples > 0 then
        100.0 * float(v: r.above_threshold) / float(v: r.total_samples)
    else
        0.0,
}))
```

For instance, 3 out of 12 samples above the threshold gives 25%. To count across all hosts, add `group(columns: [])` before `reduce()`; to count per host, keep `host` in the group key.

## 12. Computing min, max, sum, and count in One Reducer

One reducer can track multiple accumulator fields:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> reduce(
        identity: {
            sample_count: 0,
            total: 0.0,
            min_value: 0.0,
            max_value: 0.0,
        },
        fn: (r, accumulator) => ({
            sample_count: accumulator.sample_count + 1,
            total: accumulator.total + float(v: r._value),
            min_value: if accumulator.sample_count == 0 then
                float(v: r._value)
            else if float(v: r._value) < accumulator.min_value then
                float(v: r._value)
            else
                accumulator.min_value,
            max_value: if accumulator.sample_count == 0 then
                float(v: r._value)
            else if float(v: r._value) > accumulator.max_value then
                float(v: r._value)
            else
                accumulator.max_value,
        }),
    )
    |> map(fn: (r) => ({r with
        average: r.total / float(v: r.sample_count),
    }))
```

On the first row, the accumulator's `sample_count` is still 0, so both `min_value` and `max_value` are initialized to the current value. Subsequent rows update them only when a smaller or larger value appears.

This initialization avoids magic sentinel constants like `999999` or `-999999` that break if the data domain shifts. The query already filtered field and time range before the reducer; if a table has zero rows, there is no output row to divide.

## 13. Combining Custom Functions and reduce

You can wrap a reducer in a reusable transformation function:

```flux
summarizeValues = (tables=<-) =>
    tables
        |> reduce(
            identity: {total: 0.0, sample_count: 0},
            fn: (r, accumulator) => ({
                total: accumulator.total + float(v: r._value),
                sample_count: accumulator.sample_count + 1,
            }),
        )
        |> map(fn: (r) => ({r with
            average: r.total / float(v: r.sample_count),
        }))

from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> summarizeValues()
```

`summarizeValues()` can be called after other queries that share the same numeric `_value` structure. With string or boolean fields, `float(v: r._value)` is invalid; filter to the proper field/type before calling.

You can add parameters to the reducer wrapper, such as `threshold` for counting threshold breaches or `scale` for normalizing values. Choose clear parameter names and document units so callers do not pass incompatible values.

## 14. Reducing Per Time Window

To count samples exceeding a threshold within each five-minute window, pass a custom reducer function into `aggregateWindow()`:

```flux
threshold = 85.0

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        createEmpty: false,
        fn: (column, tables=<-) =>
            tables
                |> reduce(
                    identity: {above_threshold: 0, sample_count: 0},
                    fn: (r, accumulator) => ({
                        above_threshold: if r._value >= threshold then
                            accumulator.above_threshold + 1
                        else
                            accumulator.above_threshold,
                        sample_count: accumulator.sample_count + 1,
                    }),
                ),
    )
```

Here `aggregateWindow()` partitions into windowed groups, and the reducer runs on each window table's data. `column` is the column name provided by `aggregateWindow`, while `tables=<-` receives the window's stream for the reducer to process.

To compute percentages, add `map()` after `aggregateWindow()`. Verify window start/end timestamps via `timeSrc`/`timeDst` and output group keys, since the aggregate's time label is not necessarily the timestamp of any original sample.

## 15. Common Errors with Functions and Reducers

| Symptom | Cause | Resolution |
|---|---|---|
| Flux reports missing argument | Required parameter was not supplied | Call function with all required named arguments. |
| Stream function cannot be piped into | Missing `tables=<-` parameter | Use pipe-receive on the stream parameter. |
| Block function returns nothing | Missing `return` | Add `return` to block bodies. |
| `map()` drops tags/columns | Returned a new record without preserving existing columns | Use `{r with ...}`. |
| `if` throws a type error | Branches return incompatible types | Ensure all branches return the same type. |
| Missing values labeled `normal` | Did not check `exists` | Check column existence before classifying. |
| `reduce()` throws a type error | Types in `identity` differ from returned accumulator | Match `identity` types; cast explicitly. |
| Sum emits one result per host | `reduce` runs separately per table group key | Regroup before `reduce` if a global result is needed. |
| `reduce` output lacks `_time` | Row-level columns are not retained automatically | Track time in the accumulator if needed. |
| Result overwrote a tag/group key | Reducer field name collides with a group key | Use distinct accumulator field names. |
| `reduce` reports group key collision | Multiple tables mapped into the same target group key | Check group keys and avoid overwriting grouping columns. |
| Wrong min/max on negative values or large domains | Used an unsuitable hardcoded sentinel | Initialize from the first row using a count check. |
| Wrong average division | `count` not incremented or improper casting | Track sum/count and cast count to float before dividing. |
| Result depends unexpectedly on row order | Reducer relies on prior row state with unsorted input | Sort by time column before reducing. |
| `reduce` emits nothing for empty groups | No input rows for reducer to run | Handle missing data separately; never assume sum is 0. |

## 16. Testing Functions and Reducers

Before running against large buckets, test functions on small datasets—for example created with `array.from()`:

```flux
import "array"

testData = array.from(rows: [
    {_time: 2026-12-07T10:00:00Z, host: "app-01", _value: 70.0},
    {_time: 2026-12-07T10:01:00Z, host: "app-01", _value: 85.0},
    {_time: 2026-12-07T10:02:00Z, host: "app-01", _value: 97.0},
])
```

### 16.1. Boundary threshold tests

With `warning=80.0` and `critical=95.0`, test:

| Input | Expected Output |
|---:|---|
| 79.9 | normal |
| 80.0 | warning |
| 94.9 | warning |
| 95.0 | critical |
| 100.0 | critical |

Exact boundary values catch off-by-one mistakes between `>` and `>=`.

### 16.2. Testing reducers with known inputs

Values `70.0`, `85.0`, `97.0` yield:

- `total = 252.0`.
- `sample_count = 3`.
- `min_value = 70.0`.
- `max_value = 97.0`.
- `average = 84.0`.
- With threshold `90.0`, `above_threshold = 1`.

Compare Flux results against hand calculations before applying to production data.

### 16.3. Testing group keys

Run the reducer on data containing two hosts:

- Without regrouping: should output one result per table/host.
- `group(columns: [])` before `reduce`: should output one combined result across the filtered set.
- Group by `site`: should output one result per site.

If output row counts differ from expectations, inspect the group key before `reduce` and verify no accumulator field collides with a tag name.

## 17. Practice Exercises with Solutions

### Exercise 1 — Write a scalar CPU classification function

Requirement: write `cpuLevel(value, warning, critical)` with defaults warning 75 and critical 90.

**Solution:**

```flux
cpuLevel = (value, warning=75.0, critical=90.0) =>
    if value >= critical then "critical"
    else if value >= warning then "warning"
    else "normal"

cpuLevel(value: 92.0)
```

Result: `"critical"`.

### Exercise 2 — Add a state label to each row

Requirement: add a `state` column to memory metrics; >= 95% is `critical`, >= 80% is `warning`.

**Solution:**

```flux
from(bucket: "factory_metrics")
    |> range(start: -10m)
    |> filter(fn: (r) => r._measurement == "mem" and r._field == "used_percent")
    |> map(fn: (r) => ({r with
        state: if r._value >= 95.0 then "critical"
            else if r._value >= 80.0 then "warning"
            else "normal",
    }))
```

### Exercise 3 — Count samples exceeding 30°C

Requirement: within each table, count temperature samples >= 30°C and total sample count.

**Solution:**

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_environment" and r._field == "temperature_c")
    |> reduce(
        identity: {hot_count: 0, sample_count: 0},
        fn: (r, accumulator) => ({
            hot_count: if r._value >= 30.0 then accumulator.hot_count + 1
                else accumulator.hot_count,
            sample_count: accumulator.sample_count + 1,
        }),
    )
```

### Exercise 4 — Compute plant-wide average

The reducer in Exercise 3 outputs one result per table. You need a single overall average across all devices. What step should you add?

**Answer:** place `group(columns: [])` after `filter` and before `reduce()`. All remaining rows then belong to one group, and the accumulator runs over the entire set.

### Exercise 5 — Why did map drop _time?

The function uses `map(fn: (r) => ({level: "warning"}))` and the output has only `level`.

**Answer:** the new record maps only one field; unmapped columns are dropped. Use `{r with level: "warning"}` to preserve input columns.

### Exercise 6 — Handling nulls

A row has no `_value`. How can `if r._value >= 95.0 then "critical" else "normal"` mislabel it?

**Answer:** the condition evaluates to `null`/unknown and Flux takes the `else` branch. To prevent missing data from being labeled `normal`, check `exists r._value` first and return `"unknown"` or filter out missing rows.

### Exercise 7 — Why doesn't the reducer keep timestamps?

The reducer returns only `total` and `count`. Output lacks per-row timestamps.

**Answer:** `reduce` outputs only group keys and accumulator fields; row-level columns are not kept automatically. If first/last timestamps are needed, add accumulator fields such as `first_time`/`last_time` and update them according to explicit time rules, after sorting if logic depends on order.

## 18. Design Principles for Queries with Custom Logic

1. **Prefer built-in functions:** use `mean()`, `count()`, `min()`, and `max()` whenever they meet the requirement.
2. **Extract logic into functions:** move repeated classification or transformation rules into named functions with clear parameters.
3. **Use `map` vs. `reduce` for the right job:** `map` transforms rows; `reduce` accumulates tables.
4. **Preserve records with `with`:** avoid losing `_time`, tags, and metadata needed downstream.
5. **Type `identity` properly:** initial field values dictate accumulator and output types.
6. **Never overwrite group keys accidentally:** use accumulator field names distinct from tags and grouping columns.
7. **Set groups before `reduce`:** decide whether you want per-device or system-wide results.
8. **Check nulls safely:** use `exists`, not direct comparisons with `null`.
9. **Test boundaries:** test exact thresholds, negative values, extreme values, missing data, and unexpected field types.
10. **Never rely on implicit order:** sort before reducing if logic depends on prior/next rows.
11. **Keep reducers simple:** multiple accumulator fields can share one pass, provided they remain readable and share one schema.
12. **Measure on real data:** custom reducers can cost more than built-in aggregates; monitor query execution time and table counts.

## 19. Version Scope

This lesson uses Flux syntax in **InfluxDB 2.x OSS**: function literals, pipe-receive, `map()`, `reduce()`, and conditional expressions. Verify the Flux version bundled with your InfluxDB 2.x release when using newer functions or syntax.

InfluxDB 1.x InfluxQL uses a different language and function model; do not copy Flux code directly into InfluxQL. InfluxDB 3 Core uses SQL/InfluxQL for its query engine and does not support Flux; when migrating workloads, rewrite custom function/reduce logic in SQL or application-layer processing and cross-check results.

## 20. Pre-Deployment Checklist

- [ ] Function has a clear name, parameters, and defaults.
- [ ] Arguments are passed by name, not positionally.
- [ ] Stream transformation functions declare pipe-receive via `tables=<-`.
- [ ] Block bodies end with `return`.
- [ ] `if` branches return compatible types.
- [ ] Nulls and missing columns are guarded with `exists`.
- [ ] `map()` uses `{r with ...}` when existing columns must be kept.
- [ ] Distinguished row-wise `map` from table-wise `reduce`.
- [ ] `reduce()` defines a complete, properly typed `identity` record.
- [ ] Reducer returns the exact same accumulator structure on all branches.
- [ ] Group keys are finalized prior to `reduce`.
- [ ] No accumulator field unintentionally collides with a group key column.
- [ ] Accounted for `reduce` dropping unmapped row-level columns.
- [ ] Order-dependent logic includes explicit sorting.
- [ ] Tested boundary values, nulls, empty groups, and expected output.
- [ ] Verified query on the target InfluxDB 2.x version.

## 21. Conclusion

Custom functions let you name and reuse logic; `if / then / else` selects outcomes conditionally; `map()` transforms individual rows; `reduce()` accumulates rows within each table into a single result record. Choosing the right tool keeps queries concise, testable, and free of duplicated rules.

With reducers, the three critical decisions are **`identity`**, **group key**, and **accumulator types**. `identity` sets initial state and output types; the group key defines the scope of accumulation; the reducer function updates the accumulator row by row. When combining with conditionals, guard nulls, preserve columns with `{r with ...}`, and verify outputs on sample data before deploying.

## Official InfluxData References

1. InfluxDB 2.x — *Create custom Flux functions*, function syntax, default parameters, pipe-receive, and scoped variables: https://docs.influxdata.com/influxdb/v2/query-data/flux/custom-functions/
2. Flux — *Define custom functions*: https://docs.influxdata.com/flux/v0/define-functions/
3. Flux — *reduce() function*, identity, accumulator, group key, and output columns: https://docs.influxdata.com/flux/v0/stdlib/universe/reduce/
4. InfluxDB 2.x — *Query using conditional logic*, if/then/else, map, and reduce: https://docs.influxdata.com/influxdb/v2/query-data/flux/conditional-logic/
5. Flux — *map() function*, row transformation and preserving columns: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/map/
6. Flux — *Expressions*, function literals and conditional expressions: https://docs.influxdata.com/flux/v0/spec/expressions/
7. Flux — *Work with null types*, exists and missing values: https://docs.influxdata.com/flux/v0/data-types/basic/null/
8. Flux — *Data model*, stream of tables and group keys: https://docs.influxdata.com/flux/v0/spec/data-model/
9. Flux — *aggregateWindow() function*, custom aggregate functions and time windows: https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/