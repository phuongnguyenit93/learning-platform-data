# Pipeline Syntax, Variables, Functions, and the |> Operator

> **Chapter:** Flux Basics (2.x). **Scope:** foundational Flux syntax in InfluxDB 2.x: pipeline expressions, variables, functions, closures, records, arrays, and common operators. This lesson focuses on how to read, organize, and reuse a multi-step Flux query. Examples use the sensor bucket **telemetry**, measurement **env_sensor**, tags **site**/**device_id**, and fields **temperature_c**/**humidity_pct**.

Flux is an expression-based query and pipeline data-processing language. A query typically starts by reading data from a bucket, bounding the time range, filtering the required rows, and then transforming or aggregating the results. The **|>** operator connects those steps into a readable flow. Variables assign names to values or intermediate results; functions and closures encapsulate reusable conditions or transformations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize the structure of a Flux script and the data flow from source to result.
2. Explain stream of tables, records, and group keys at the level needed to understand pipelines.
3. Use **|>** to pass the result of the previous step as input to the next function.
4. Declare variables, use variables in function parameters, and reuse intermediate results.
5. Read function calls with named arguments and distinguish required from optional parameters.
6. Write functions using **(parameters) => expression** syntax and use closures in **filter()**/**map()**.
7. Understand records, arrays, updating records with **{r with ...}**, and accessing columns via **r.column**.
8. Distinguish assignment, comparison, logical, arithmetic, and pipe-forward operators.
9. Structure easy-to-verify pipelines, name results with **yield()**, and fix common syntax errors.

## 2. What Makes Up a Flux Query?

Minimal example for InfluxDB OSS 2.x:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

Read in order:

1. **from()** selects the bucket as the data source.
2. **range()** restricts the time span.
3. **filter()** keeps only rows matching the desired measurement and field.
4. The final result is a stream of Flux tables, not a single scalar or a JSON array.

A Flux script may contain multiple variable declarations, package imports, function calls, and result-producing expressions. Lines connected with **|>** form a pipeline; each function receives the output of the preceding step and returns output to the next step.

### 2.1 Stream of Tables

Flux processes data as a **stream of tables**. A stream can contain multiple tables; each table has columns such as **_time**, **_value**, **_field**, **_measurement**, and tags. Rows are typically partitioned into tables by group key.

For example, sensor data can be partitioned by measurement, field, and tag set. A table holds the time series for a given series combination; when filtering, grouping, aggregating, or pivoting, the number of tables and the group key can change.

| Concept | Meaning |
|---|---|
| Stream | Collection of tables passed between pipeline steps |
| Table | Rows sharing the same schema and group key |
| Record | The current row, typically bound to variable **r** inside a closure |
| Column | A data column such as **_time**, **_value**, **site**, **device_id** |
| Group key | Set of columns determining which rows belong to the same table |

Do not assume a Flux query always returns a single table. An aggregation can produce multiple tables if the group key still distinguishes by tag or field. When a site-wide result is needed, understand the grouping clearly before interpreting totals.

### 2.2 Records in Row-Processing Functions

In functions such as **filter()** and **map()**, the closure parameter is typically a record **r**:

```flux
filter(fn: (r) => r.site == "hcm")
```

**r.site** accesses the value of the **site** column in the current row. **r._value** accesses the field value in that row. If a column has a special name or contains characters invalid in an identifier, Flux supports bracket property access, such as **r["column-name"]**.

In Flux, a row in a table is a record; the closure is invoked per row according to the function's semantics. Thus **filter()** returns rows that satisfy the condition, while **map()** produces a new record from each input record.

## 3. The Pipe-Forward Operator |>

### 3.1 Meaning of Pipe-Forward

The **|>** operator passes the value on the left as the **first argument** to the function call on the right. For example:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
```

Conceptually, this is equivalent to a nested call:

```flux
range(
  tables: from(bucket: "telemetry"),
  start: -1h
)
```

The pipeline form is usually easier to read with multiple steps because data flows from top to bottom. Pipe-forward is not a logical OR, not string concatenation, and not a shell pipe operator.

### 3.2 Chaining Multiple Steps

```flux
from(bucket: "telemetry")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm")
  |> sort(columns: ["_time"])
```

Each **|>** line receives the stream from the immediately preceding step:

- **from()** produces the source stream.
- **range()** keeps rows within the time range.
- Subsequent **filter()** calls progressively narrow the data.
- **sort()** orders rows by timestamp within each table.

Conditions can be combined into a single **filter()**, though splitting them into separate steps sometimes makes debugging easier. Choose the style that maintainers can read and verify step by step.

### 3.3 Pipe-Forward and Named Arguments

Flux typically invokes functions using named arguments:

```flux
range(start: -1h)
filter(fn: (r) => r._value > 30.0)
aggregateWindow(every: 5m, fn: mean)
```

When using **|>**, the stream is injected into the first parameter of the function; other parameters are still passed by name:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._value > 30.0)
  |> aggregateWindow(every: 5m, fn: mean)
```

Do not write **|>** before an expression that is not a function call. Also do not pass the stream again via a **tables:** argument when pipe-forward already supplies it; avoid passing duplicate input parameters.

### 3.4 When |> Is Not Needed

Not every Flux expression requires a pipe. Variables, constants, scalar calculations, and standalone function calls can be written directly:

```flux
threshold = 30.0
window = 5m
fahrenheit = (celsius) => celsius * 1.8 + 32.0
```

Here there is no stream to pass through a pipeline. When calling functions that operate on tables or streams, **|>** is usually the most natural way to express the flow.

## 4. Variables and Scope in Flux

### 4.1 Declaring Variables with =

Flux uses **=** to bind an expression to a variable name:

```flux
bucketName = "telemetry"
lookback = -2h
threshold = 30.0

from(bucket: bucketName)
  |> range(start: lookback)
  |> filter(fn: (r) => r._value >= threshold)
```

Variable names can represent strings, durations, numbers, booleans, records, arrays, functions, or streams. Variable names are case-sensitive; use descriptive names rather than overly short ones.

**=** in variable declarations differs from **==** in comparison conditions. Flux does not use assignment to mutate an already-declared variable; create a different name if you need a different expression.

### 4.2 Naming Intermediate Pipelines

```flux
bucketName = "telemetry"
startTime = -6h

sensorData =
  from(bucket: bucketName)
    |> range(start: startTime)
    |> filter(fn: (r) => r._measurement == "env_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")

sensorData
  |> filter(fn: (r) => r.site == "hcm")
  |> yield(name: "hcm_temperature")
```

The variable **sensorData** names the stream after selecting measurement and field. The subsequent step reuses that stream and adds the site condition. This separates data preparation from specific analysis.

### 4.3 Reusing One Stream for Multiple Results

An intermediate stream can feed multiple query branches:

```flux
base =
  from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c"
    )

base
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> yield(name: "hourly_mean")

base
  |> aggregateWindow(every: 1h, fn: max, createEmpty: false)
  |> yield(name: "hourly_max")
```

Each branch applies a different transformation to the same source expression. **yield()** names each result so clients can distinguish output tables. When using multiple branches, ensure each **yield** has a distinct name and that the query client handles multiple result tables.

### 4.4 Variable Scope and Declaration Order

Declare variables before using them to keep scripts readable and avoid confusing references. Names in the same scope should not be redeclared with the intent to overwrite. Flux evaluates expressions declaratively; do not use **=** as a sequential imperative state update.

Configuration constants can be placed at the top of the script:

```flux
bucketName = "telemetry"
siteName = "hcm"
windowSize = 10m
minimumTemperature = 18.0
maximumTemperature = 35.0

from(bucket: bucketName)
  |> range(start: -12h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == siteName
  )
  |> filter(fn: (r) =>
    r._value >= minimumTemperature and
    r._value <= maximumTemperature
  )
  |> aggregateWindow(every: windowSize, fn: mean)
```

When changing query configuration, you only edit the variable values at the top of the script. Avoid duplicating the same literal in multiple places because it easily causes query branches to drift out of sync.

## 5. Functions, Function Calls, and Named Arguments

### 5.1 Functions as Callable Values

Flux includes many built-in functions for reading and transforming data: **from()**, **range()**, **filter()**, **map()**, **group()**, **sort()**, **aggregateWindow()**, **mean()**, **count()**, and **yield()**.

A function call has the general form:

```flux
functionName(requiredArgument: value, optionalArgument: value)
```

Parameter names make the query self-documenting. For example:

```flux
aggregateWindow(
  every: 5m,
  fn: mean,
  createEmpty: false
)
```

- **every** specifies the window duration.
- **fn** accepts an aggregate function, here **mean**.
- **createEmpty** controls whether empty windows are generated according to the function's behavior.

Do not confuse **fn: mean** with **fn: mean()**: here the **fn** parameter receives a **function value**, without calling the aggregate function immediately in place.

### 5.2 Parameterized Functions and => Expressions

Flux uses **=>** to define a function literal:

```flux
toFahrenheit = (celsius) => celsius * 1.8 + 32.0

toFahrenheit(celsius: 25.0)
```

The **toFahrenheit** function takes one parameter **celsius** and returns the numeric Fahrenheit expression. Using a scalar function inside **map()**:

```flux
toFahrenheit = (celsius) => celsius * 1.8 + 32.0

from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> map(fn: (r) => ({
    r with
    temperature_f: toFahrenheit(celsius: r._value)
  }))
```

**map()** takes a closure that processes each record. **r with** preserves existing columns and adds/updates the **temperature_f** column. The original **_value** remains in the record, allowing Celsius and Fahrenheit to be compared in the same result.

### 5.3 Closures as Functions That Reference Outer Variables

A closure can reference variables declared outside it:

```flux
minimumTemperature = 30.0

from(bucket: "telemetry")
  |> range(start: -2h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r._value >= minimumTemperature
  )
```

**filter()** invokes the closure for each record. The closure uses **minimumTemperature** for comparison; when the threshold changes, you update the variable in one place. This parameterizes conditions without repeating logic.

### 5.4 Named Arguments Clarify Intent

An example with named arguments clearly shows which parameter is being configured:

```flux
aggregateWindow(every: 5m, fn: mean)
```

For functions accepting multiple parameters, keep argument names explicit; this reduces confusion between durations, function values, boolean options, and column names.

Not every parameter shares the same defaults across all functions. When using an unfamiliar function or option, check the signature/documentation for the exact Flux version supported by InfluxDB 2.x.

## 6. Records, Arrays, and Data Access

### 6.1 Accessing Record Fields

Inside a closure, **r** is the current record:

```flux
filter(fn: (r) => r.site == "hcm")
```

You can access columns such as **r._time**, **r._value**, **r._field**, **r._measurement**, **r.host**. The column name must exist in the record at the current step. If an earlier pipeline step used **keep()** or **drop()** to remove a column, subsequent steps cannot access that column as before.

### 6.2 Updating Records with `with`

```flux
from(bucket: "telemetry")
  |> range(start: -30m)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> map(fn: (r) => ({
    r with
    temperature_f: (r._value * 1.8) + 32.0,
    is_hot: r._value >= 30.0
  }))
```

The **{r with ...}** syntax creates a record based on the previous record, then adds or replaces the listed properties. The new fields in the example are **temperature_f** and **is_hot**. Use **map()** to modify each record; if you only want to remove columns, use dedicated functions like **drop()**/**keep()** instead of rewriting the entire record.

### 6.3 Arrays and Value Lists

Flux uses square brackets for array literals:

```flux
sites = ["hcm", "hn", "dn"]
thresholds = [25.0, 30.0, 35.0]
```

An array is an ordered list whose elements must have compatible types. Arrays can be passed as arguments to certain functions, but do not confuse an array in a script with the stream of tables returned by **from()**.

For example, an array helps store a set of configuration values; if you need to filter against a list of tags, you can use a suitable helper function from the standard package, while understanding the column and input parameter types. Do not write SQL-style **r.site in sites** if the corresponding Flux function is not being used.

### 6.4 Record Literals and Structured Configuration

Record literals use curly braces:

```flux
sensorInfo = {
  site: "hcm",
  device: "s-01",
  critical: true
}
```

Properties are accessed with dot notation, such as **sensorInfo.site**. Records are useful for grouping related configuration settings; they differ from an InfluxDB table because they do not represent a multi-row stream.

## 7. Flux Operator Groups

### 7.1 Assignment and Comparison

| Operator | Meaning | Example |
|---|---|---|
| **=** | Variable declaration/binding | **threshold = 30.0** |
| **==** | Equal to | **r.site == "hcm"** |
| **!=** | Not equal to | **r.site != "test"** |
| **>** / **>=** | Greater than / greater than or equal to | **r._value >= 30.0** |
| **<** / **<=** | Less than / less than or equal to | **r._value < 40.0** |
| **=~** | Matches regex | **r.device_id =~ /^s-/** |
| **!~** | Does not match regex | **r.device_id !~ /^test/** |

A common mistake is using **=** inside a condition expression instead of **==**. **=** is for variable declarations; equality comparison uses **==**.

### 7.2 Logical Operators

Flux uses **and**, **or**, and **not**:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    (r.site == "hcm" or r.site == "hn")
  )
```

- **and**: all conditions must be true.
- **or**: at least one branch is true.
- **not**: negates a boolean expression.

Use parentheses when combining multiple branches so the intent is clear and easy to review.

### 7.3 Arithmetic Operators

Common arithmetic operators include addition (**+**), subtraction (**-**), multiplication (*), and division (**/**):

```flux
temperatureOffset = 1.5

from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> map(fn: (r) => ({
    r with
    adjusted_temperature: r._value + temperatureOffset
  }))
```

Operations must have compatible data types. For example, **_value** may be an integer or a float; if you need to compute with a float constant, normalize the type intentionally, such as **float(v: r._value)**. Do not assume every field in a bucket has the same type simply because they are returned in the **_value** column.

### 7.4 Pipe-Forward Is Not a Logical Operator

**|>***s role is to pass a stream to the next function:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._value > 30.0)
```

Meanwhile, **and**/**or** combine boolean expressions inside a closure. Do not replace **and** with **|>**; they operate at two different levels: pipes connect **stream processing steps**, while logical operators connect **conditions**.

## 8. Common Pipeline Functions and How to Combine Them

This lesson does not cover every Flux function in depth; the following table summarizes common functions to illustrate syntax:

| Function | Role | Example Arguments |
|---|---|---|
| **from()** | Read a bucket | **bucket: "telemetry"** |
| **range()** | Filter by time | **start: -1h** |
| **filter()** | Filter rows with a closure | **fn: (r) => r.site == "hcm"** |
| **map()** | Transform each record | **fn: (r) => ({r with ...})** |
| **group()** | Change group key | **columns: ["site"]** |
| **sort()** | Sort rows within a table | **columns: ["_time"]** |
| **aggregateWindow()** | Partition into windows and apply an aggregate function | **every: 5m, fn: mean** |
| **yield()** | Name a result | **name: "result_name"** |

Example combined pipeline:

```flux
from(bucket: "telemetry")
  |> range(start: -12h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> map(fn: (r) => ({
    r with
    _value: (float(v: r._value) * 1.8) + 32.0
  }))
  |> group(columns: ["site"])
  |> aggregateWindow(every: 15m, fn: mean, createEmpty: false)
  |> sort(columns: ["_time"])
  |> yield(name: "hcm_temperature_f")
```

The pipeline has an intentional order: select source, bound time, filter measurement/field/site, convert Celsius to Fahrenheit in **_value**, group by site, aggregate over 15 minutes, sort, and name the result. Because **aggregateWindow()** aggregates the **_value** column, the conversion is performed on that column prior to aggregation.

## 9. Variables and Multiple Result Branches

Configuration variables can be created and reused across multiple measurements:

```flux
bucketName = "telemetry"
window = 10m
siteName = "hcm"

base =
  from(bucket: bucketName)
    |> range(start: -24h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c" and
      r.site == siteName
    )

base
  |> aggregateWindow(every: window, fn: mean, createEmpty: false)
  |> yield(name: "mean_temperature")

base
  |> aggregateWindow(every: window, fn: max, createEmpty: false)
  |> yield(name: "max_temperature")
```

Two branches produce two separately named results. **mean** returns the average in each window, and **max** returns the highest value. Clients must process both results rather than reading only the first result.

If only one result is needed, the final **yield()** can be omitted because Flux automatically returns the result of the last expression; however, explicit naming makes dashboards and debugging easier.

## 10. filter() and map() — Two Easily Confused Closures

**filter()** decides whether to **keep or drop** a record:

```flux
|> filter(fn: (r) => r._value >= 30.0)
```

**map()** creates a new record or updates specific columns:

```flux
|> map(fn: (r) => ({
  r with
  above_limit: r._value >= 30.0
}))
```

Do not use **map()** merely to filter, because that forces the query to produce new records without removing rows. Do not use **filter()** to create new columns. Keeping these two responsibilities distinct keeps pipelines clear and avoids unintended side effects.

### 10.1 Guarding Potentially Missing Columns

Some pipelines drop columns before a closure runs, or tables may have differing schemas. Check column existence using **exists** when needed:

```flux
|> filter(fn: (r) => exists r._value)
```

**exists** is special syntax to check whether a property is present in a record. Use it when data may lack a column; do not substitute it with a comparison against the string **"null"**.

## 11. Organizing and Debugging Pipelines

### 11.1 Write Each Step on Its Own Line

This layout makes troubleshooting easier than a single long expression:

```flux
data =
  from(bucket: "telemetry")
    |> range(start: -2h)
    |> filter(fn: (r) => r._measurement == "env_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")

data
  |> filter(fn: (r) => r.site == "hcm")
  |> yield(name: "temperature_hcm")
```

When a query behaves unexpectedly, inspect from the source downward:

1. Does **from()** specify the right bucket?
2. Does **range()** cover the data timestamps?
3. Does **filter()** match the right measurement/field/tag and data types?
4. Do transformation functions preserve columns needed by subsequent steps?
5. Does **group()** reshape tables as expected?
6. Does **yield()** name and emit the right branch?

### 11.2 Debug by Pausing at Each Step

You can run a pipeline incrementally by stopping after a function and inspecting the resulting tables. For example, start with only **from()** and **range()**, then add one **filter()** at a time. If the query starts returning empty after a step, check that step's condition instead of rewriting the entire script.

### 11.3 Name Results with yield

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> yield(name: "raw_temperature")
```

The yield name describes the emitted result. When there are multiple branches, use distinct names so raw tables are not confused with aggregated results. **yield()** does not write data to a bucket; it emits query results to the client.

## 12. Common Syntax and Logic Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Parse error near **|>** | Missing function call on the right or unmatched parentheses | Check each pipeline step and parentheses |
| **undefined identifier** | Using an undeclared variable or wrong casing | Check variable names and declaration order |
| Incorrect comparison | Using **=** instead of **==** | Use **==** inside predicates |
| Closure type error | Referencing a nonexistent column or comparing mismatched types | Check schema and **_value** type |
| **map()** drops columns | Returning a new record without **r with** | Use **{r with ...}** when existing columns must be kept |
| Result contains multiple tables | Group key still splits by tag/field | Inspect group key; use **group()** intentionally |
| Empty result | Range or filter too narrow or wrong value | Check source and add filters one by one |
| Two branches show only one result | Missing **yield()** on a branch or client reads only the first result | Assign distinct yield names and inspect all results |
| Function unavailable | Missing package import or function unsupported in version | Check package and supported Flux version |
| Arithmetic failure | Field is integer/string or contains null | Cast types explicitly and guard missing columns |

## 13. Practice: Building a Pipeline from Requirements

**Context:** Bucket **telemetry** stores environmental sensor data. Each point has tags **site**, **device_id** and fields **temperature_c** and **humidity_pct**. Retrieve temperatures in HCM over the last 6 hours, convert Celsius to Fahrenheit, and aggregate into 10-minute windows.

### Step 1 — Declare Variables

```flux
bucketName = "telemetry"
siteName = "hcm"
lookback = -6h
windowSize = 10m
```

### Step 2 — Read and Filter Data

```flux
sensorData =
  from(bucket: bucketName)
    |> range(start: lookback)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c" and
      r.site == siteName
    )
```

### Step 3 — Convert Values to Fahrenheit

```flux
fahrenheitData =
  sensorData
    |> map(fn: (r) => ({
      r with
      _value: (float(v: r._value) * 1.8) + 32.0
    }))
```

### Step 4 — Aggregate and Yield Results

```flux
fahrenheitData
  |> aggregateWindow(
    every: windowSize,
    fn: mean,
    createEmpty: false
  )
  |> yield(name: "mean_temperature_f")
```

The result contains one mean Fahrenheit value per 10-minute window and per remaining series group after grouping. Because the prior step replaced **_value** with Fahrenheit values, **mean** aggregates in the desired display unit.

### Step 5 — Compare Against a Threshold

You can use a threshold variable and a separate branch:

```flux
hotThreshold = 86.0

fahrenheitData
  |> filter(fn: (r) => r._value >= hotThreshold)
  |> yield(name: "hot_samples_f")
```

This branch returns samples exceeding 86°F (equivalent to 30°C). It reuses the normalized stream without repeating the bucket read, range, and filters.

## 14. Self-Check Exercises

### Exercise A — Reading a Pipeline

Given the query:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
```

State the role of each step.

**Answer:** **from()** reads the bucket; **range()** limits to one hour; **filter()** keeps only rows with the **temperature_c** field.

### Exercise B — Distinguishing = and ==

In Flux, how do **threshold = 30.0** and **r._value == threshold** differ?

**Answer:** **=** declares/binds a variable; **==** compares values to produce a boolean.

### Exercise C — Writing a Closure

Write a function that accepts a Celsius value and returns Fahrenheit.

**Answer:**

```flux
toFahrenheit = (celsius) => celsius * 1.8 + 32.0
```

### Exercise D — Using Pipe-Forward

Why is **from(bucket: "telemetry") |> range(start: -1h)** easier to read than nested calls?

**Answer:** The source output is automatically passed as the first argument to the next step; the processing order is read from top to bottom.

### Exercise E — Updating a Record

Add a column **is_hot** that is true when **_value** is greater than or equal to 30.0, keeping existing columns.

**Answer:**

```flux
|> map(fn: (r) => ({
  r with
  is_hot: r._value >= 30.0
}))
```

### Exercise F — Why Are There Multiple Tables?

A query filters **env_sensor** and **temperature_c**, yet the result still contains multiple tables. Give one reason.

**Answer:** Tags or columns in the group key still distinguish series; each table can correspond to a tag combination. Inspect the group key and use **group()** intentionally if you need to change grouping.

### Exercise G — Identifying an Error

Writing predicate **r.site = "hcm"** causes an error. How do you fix it?

**Answer:** Use **r.site == "hcm"** because a comparison condition requires the **==** operator.

## 15. Checklist for Writing Maintainable Flux

- [ ] Select the right bucket and time range in **from()**/**range()**.
- [ ] Use **|>** to express the processing flow from source to result.
- [ ] Name variables for bucket, time range, thresholds, and intermediate pipelines.
- [ ] Use named arguments to clearly specify function parameters.
- [ ] Use closures **(r) => ...** for row-level conditions and transformations.
- [ ] Use **filter()** to filter rows; use **map()** to create/update records.
- [ ] Use **{r with ...}** when existing columns must be preserved.
- [ ] Distinguish **=** from **==**, and **and**/**or** from **|>**.
- [ ] Check the data type of **_value** before performing arithmetic.
- [ ] Understand group keys when results produce multiple tables.
- [ ] Assign **yield()** names to each result branch.
- [ ] Test the pipeline step by step when results are empty or parse errors occur.

## 16. Conclusion

Flux combines expressions and functions into a pipeline processing a stream of tables. **|>** passes the output of one step into the next function, allowing queries to be read in execution order. Variables name configuration and intermediate results; functions and closures encapsulate conditions or transformations; records and arrays represent structured data; arithmetic, comparison, and logical operators govern filtering and calculations. By understanding group keys and maintaining a clear boundary between **filter()** and **map()**, you can build structured, reusable, and easily debuggable Flux 2.x queries.

### Official Documentation

- [InfluxDB OSS 2.x — Get started with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/).
- [Flux — Pipe-forward operator](https://docs.influxdata.com/flux/v0/spec/operators/#pipe-forward-operator).
- [Flux — Variables](https://docs.influxdata.com/flux/v0/spec/variables/).
- [Flux — Functions](https://docs.influxdata.com/flux/v0/spec/functions/).
- [Flux — Basic types, arrays and records](https://docs.influxdata.com/flux/v0/spec/data-model/).
- [Flux — filter()](https://docs.influxdata.com/flux/v0/stdlib/universe/filter/).
- [Flux — map()](https://docs.influxdata.com/flux/v0/stdlib/universe/map/).
- [Flux — yield()](https://docs.influxdata.com/flux/v0/stdlib/universe/yield/).
