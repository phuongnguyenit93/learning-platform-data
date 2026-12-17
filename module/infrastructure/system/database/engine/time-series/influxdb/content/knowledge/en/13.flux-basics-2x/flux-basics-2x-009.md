# map(), Arithmetic Operators, and Type Conversion

> **Chapter:** Flux Basics (2.x). **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson teaches how to transform individual Flux rows using `map()`, perform arithmetic on fields, and convert data types properly. The focus is on record structure, preserving columns with `with`, group key side effects, differences between `toFloat()` and `float()`, numeric type compatibility rules, and common pitfalls when processing metrics in InfluxDB OSS 2.x.

## 1. Objectives and Scope

In a Flux pipeline, data often needs normalization or derived calculations before display, aggregation, or export to external systems. For example:

- Converting temperature values from Celsius to Fahrenheit.
- Casting string-encoded counters to integers for arithmetic.
- Computing CPU utilization percentages from idle/user/system values.
- Converting byte throughput to KiB or MiB.
- Normalizing `0/1` status values into booleans.
- Adding new columns while retaining `_time`, tags, and original columns for reference.

Flux processes data as a **stream of tables**. Each table contains records; each record is a row with columns such as `_time`, `_measurement`, `_field`, `_value`, and tag columns. `map()` takes each record, applies a function, and returns a new record. Arithmetic operators act on values of compatible types; conversion functions bring values to matching types before computing.

After this lesson, learners will be able to:

1. Write `map(fn: (r) => ...)` to modify fields, add columns, and compute derived values.
2. Distinguish creating a new record from updating a record with `with`.
3. Explain why `map()` can drop columns or alter group keys.
4. Use `+`, `-`, `*`, `/`, `^`, `%` properly with numeric types.
5. Convert scalars using `float()`, `int()`, `uint()`, `bool()`, `string()`, `time()`, and `duration()`.
6. Choose `toFloat()`, `toInt()`, `toUInt()`, `toBool()`, `toString()`, or `toTime()` when converting the entire `_value` column.
7. Combine `filter()`, `pivot()`, and `map()` to compute from multiple fields in the same record.
8. Handle nulls, invalid values, division by zero, and precision loss during type conversions.

**Scope:** examples target Flux in InfluxDB OSS 2.x. This lesson focuses on `map()`, arithmetic, and type conversions; it does not cover `aggregateWindow`, multi-source joins, tasks/alerts, or overall schema design in depth.

## 2. Records, Tables, and Columns in Flux

### 2.1. A Record Is a Row

Suppose a query reads measurement `temperature`:

~~~flux
from(bucket: "iot")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and r._field == "celsius"
    )
~~~

A record might look like:

| _time | _measurement | _field | _value | site | sensor |
| --- | --- | --- | ---: | --- | --- |
| 2026-12-07T05:00:00Z | temperature | celsius | 26.7 | hn-01 | th-07 |

Inside `map()`, this record is passed into variable `r`:

- `r._time` is the row's timestamp.
- `r._value` is the measurement value.
- `r._field` is the field name stored in long/narrow format.
- `r.site`, `r.sensor` are tag columns.
- `r._measurement` is the source measurement.

Columns are accessed with dot notation, such as `r._value`. The column name must exist on the input record; otherwise direct access can raise an error.

### 2.2. Stream of Tables and Group Keys

`from()` usually returns multiple tables, each corresponding to a group key. The group key can contain `_measurement`, `_field`, and tags. Records sharing the same group key sit in the same table.

For example, data from two sensors may form two tables:

| Table | site | sensor | _field |
| --- | --- | --- | --- |
| 1 | hn-01 | th-07 | celsius |
| 2 | hn-01 | th-08 | celsius |

`map()` runs on each record of each table. It does not automatically merge two tables or look up another record sharing the same timestamp. When operations require multiple fields residing in separate records, reshape the data—typically using `pivot()`—before calling `map()`.

## 3. map(): Transforming Each Record

### 3.1. Basic Syntax

`map()` accepts a function taking a record parameter and must return a record:

~~~flux
data
    |> map(fn: (r) => ({r with _value: r._value * 2.0}))
~~~

Where:

- `data` is the input table stream.
- `fn` is the function invoked for each record.
- `r` represents the current record.
- `({r with ...})` builds a new record from `r` while updating or adding properties.

`map()` does not alter data stored in the bucket. It produces a new result stream during query execution. Writing transformed results back to InfluxDB requires an explicit write step; simply viewing query output leaves source data unchanged.

### 3.2. Modifying _value

Example doubling each value:

~~~flux
from(bucket: "iot")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and r._field == "celsius"
    )
    |> toFloat()
    |> map(fn: (r) => ({r with _value: r._value * 2.0}))
~~~

If `_value` is an integer, `r._value * 2.0` can fail because one operand is integer and the other is float. The pipeline calls `toFloat()` first to unify types. This example illustrates numeric transformation rather than an actual temperature conversion formula.

### 3.3. Adding a New Column

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and r._field == "usage_idle"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        usage_busy: 100.0 - r._value
    }))
~~~

The output keeps `_time`, `_measurement`, `_field`, `_value`, and tags, while adding column `usage_busy`. The new column is computed per record. If `usage_idle` is 96.5, `usage_busy` is 3.5.

### 3.4. Renaming or Updating a Column

`with` can set new properties from existing columns:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        _value: r._value,
        _field: "temperature_f"
    }))
~~~

This example updates `_field` to a new name. Because `_field` usually belongs to the group key, changing it can cause records to regroup into different tables. Changing `_field` in a query does not overwrite the original field in InfluxDB.

### 3.5. Creating New Records and the Risk of Dropping Columns

Without `with`, only columns explicitly listed in the new record are preserved:

~~~flux
data
    |> map(fn: (r) => ({
        _time: r._time,
        host: r.host,
        scaled_value: r._value * 10.0
    }))
~~~

The resulting record retains only `_time`, `host`, and `scaled_value`. Columns such as `_measurement`, `_field`, `_value`, `_start`, `_stop`, or other tags are dropped unless listed.

This is a frequent mistake when writing `map()` to add a field and accidentally stripping tags or metadata. When updating part of a record, prefer:

~~~flux
map(fn: (r) => ({r with scaled_value: r._value * 10.0}))
~~~

### 3.6. Changing Group Keys

Resulting records are partitioned into tables according to the stream's group key. If `map()` changes the value of a group key column, records may move into tables matching the new group key. If the returned record omits a group key column, that column is dropped from the group key.

Example:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        site: "all-sites"
    }))
~~~

If `site` is in the group key, records previously split by site can be regrouped under the single value `all-sites`. This alters how tables are partitioned for downstream steps. Whenever changing group keys intentionally, verify with `keys()` or `group()` and re-sort if needed.

### 3.7. map() Is Not filter()

`map()` transforms records and typically emits one record per input record. `filter()` decides whether a record is kept:

~~~flux
data
    |> filter(fn: (r) => r._value >= 0.0)
    |> map(fn: (r) => ({r with _value: r._value / 100.0}))
~~~

Here `filter()` removes negative values; `map()` normalizes remaining records. Do not use `map()` in place of `filter` by returning empty records or placeholder values.

## 4. Arithmetic in Flux

### 4.1. Operators

| Operator | Meaning | Example |
| --- | --- | --- |
| `+` | Addition | `4.0 + 2.0` → `6.0` |
| `-` | Subtraction | `4.0 - 2.0` → `2.0` |
| `*` | Multiplication | `4.0 * 2.0` → `8.0` |
| `/` | Division | `5.0 / 2.0` → `2.5` |
| `^` | Exponentiation | `2.0 ^ 3.0` → `8.0` |
| `%` | Modulo | `10 % 3` → `1` |

Flux also provides comparison operators (`==`, `!=`, `<`, `<=`, `>`, `>=`), logical operators (`and`, `or`, `not`), and string concatenation `+`. Arithmetic operations require both operands to share the same numeric type; Flux does not implicitly coerce `int` to `float`.

### 4.2. Matching Numeric Types Are Required

Valid examples:

~~~flux
10 + 5
10.0 + 5.0
~~~

Type-incompatible example:

~~~flux
// Do not add int and float directly
10 + 5.0
~~~

When a field is an integer and a constant is a float, convert explicitly:

~~~flux
float(v: 10) + 5.0
~~~

Or convert `_value` upfront:

~~~flux
data
    |> toFloat()
    |> map(fn: (r) => ({r with _value: r._value + 5.0}))
~~~

### 4.3. Division and Units

For percentages or ratios, use floats to preserve fractional parts:

~~~flux
data
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 100.0
    }))
~~~

Dividing two integers follows integer division rules and drops fractional parts unlike float division. When computing rates, ratios, or percentages, convert operands to float before dividing.

### 4.4. Division by Zero

Integer division by 0 or modulo with a 0 divisor causes an error. Float division by 0 follows IEEE-754 rules and can produce `+Inf` or `-Inf`. For metrics, infinite values are rarely helpful in dashboards or alerts.

Filter for nonzero denominators before computing:

~~~flux
data
    |> filter(fn: (r) => r.denominator != 0.0)
    |> map(fn: (r) => ({
        r with
        ratio: r.numerator / r.denominator
    }))
~~~

If columns can be null, check `exists` before comparing or computing. Do not replace a 0 denominator with an arbitrary number if that alters business meaning.

### 4.5. Operator Precedence and Parentheses

Flux gives precedence to function calls/member access first, followed by exponentiation, multiplication/division/modulo, addition/subtraction, comparisons, and logical operators. Use parentheses to make formulas clear:

~~~flux
// Convert Celsius to Fahrenheit
(r.temp_c * 9.0 / 5.0) + 32.0
~~~

Explicit parentheses help readers verify formulas and prevent mistakes when adding conditions.

## 5. Type Conversion: Scalar Functions vs. Column Functions

Flux distinguishes two groups of type conversion functions:

| Group | Representative Functions | Input | Scope |
| --- | --- | --- | --- |
| Scalar conversion | `float(v:)`, `int(v:)`, `uint(v:)`, `bool(v:)`, `string(v:)`, `time(v:)`, `duration(v:)` | One value | Converts a single scalar in expressions or inside `map()` |
| Column conversion | `toFloat()`, `toInt()`, `toUInt()`, `toBool()`, `toString()`, `toTime()` | Table stream | Converts the entire `_value` column across records |

For example, `float(v: r.temperature)` converts one record property; `toFloat()` converts the `_value` column in a stream. Mixing up the two groups is a common cause of type errors or failing to convert the intended column.

### 5.1. float(): Convert to Floating-Point

`float(v:)` converts basic types such as numeric strings, integers, unsigned integers, and booleans to float:

~~~flux
float(v: "26.7")     // 26.7
float(v: 12)         // 12.0
float(v: true)       // 1.0
float(v: false)      // 0.0
float(v: "1.2e+3")   // 1200.0
~~~

Strings must represent valid numbers or scientific notation. A string like `"26.7 C"` is not a valid number and cannot be converted directly with `float()`. Parse/clean strings at the source or strip suffixes before converting.

### 5.2. int(): Convert to Signed Integer

`int(v:)` converts numeric strings, bool, duration, time, float, and uint to integer:

~~~flux
int(v: "42")          // 42
int(v: true)          // 1
int(v: false)         // 0
int(v: 12.98)         // 12
int(v: -12.98)        // -12
int(v: 1m)            // 60000000000
~~~

When converting a float, the fractional part is **truncated toward zero**; this is not nearest-integer rounding. For instance, `int(v: -12.98)` evaluates to `-12`, not `-13`. If rounding is needed, use functions from the `math` package such as `math.round()` before converting when appropriate.

`int` is a 64-bit signed integer. If values can exceed signed 64-bit bounds, choose another type or representation.

### 5.3. uint(): Convert to Unsigned Integer

`uint(v:)` converts a value to an unsigned integer. It suits counters, byte counts, or sequence numbers that are never negative:

~~~flux
uint(v: "42")        // 42
uint(v: 12.98)       // 12
uint(v: true)        // 1
~~~

**Warning:** converting a negative number to `uint` can yield a huge unsigned value due to numeric representation rules rather than silently fixing a business bug. For example, `uint(v: -1)` produces a value near the `uint64` limit. Never use `uint` for temperatures, deltas, balances that can go negative, or signed metrics.

### 5.4. bool(): Convert to Boolean

`bool(v:)` accepts booleans, strings `"true"`/`"false"`, and numeric values `0` or `1`:

~~~flux
bool(v: "true")   // true
bool(v: "false")  // false
bool(v: 1)        // true
bool(v: 0)        // false
bool(v: 1.0)      // true
bool(v: 0.0)      // false
~~~

Do not assume every nonzero number converts to true. For counters that can be 2, 5, or 100, define explicit business conditions such as `r.status_code == 200` rather than calling `bool()` directly.

### 5.5. string(): Convert to String

`string(v:)` converts boolean, bytes, duration, float, int, uint, and time values to string:

~~~flux
string(v: 42)                       // "42"
string(v: true)                     // "true"
string(v: 1m)                       // "1m"
string(v: now())                   // current timestamp string
~~~

Strings are useful for display labels or concatenation. Once converted to string, values can no longer be used in numeric calculations without parsing back.

### 5.6. time(): Convert to Time

`time(v:)` converts an RFC3339 string or integer/uint to type `time`. Numbers are interpreted as Unix epoch **nanoseconds**:

~~~flux
time(v: "2026-12-07T05:00:00Z")
time(v: 1796619600000000000)
~~~

Do not pass seconds or milliseconds into `time()` expecting Flux to guess the unit. If a source stores epoch seconds, multiply by the exact factor to convert to nanoseconds first, or parse RFC3339 strings at the source.

### 5.7. duration(): Convert to Duration

`duration(v:)` converts duration strings such as `"1h30m"` or integer/uint values (interpreted as nanoseconds) to type `duration`:

~~~flux
duration(v: "1h30m")
duration(v: 1000000)  // 1ms
~~~

Flux does not support duration-typed columns in tables. To place a duration in an output column, convert it to string:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        elapsed_text: string(v: duration(v: r.elapsed_ns))
    }))
~~~

Here `elapsed_ns` must be an integer/uint representing nanoseconds. Do not write a scalar `duration` directly into a record column; `map` only supports column types such as float, integer, unsigned integer, string, boolean, and time.

## 6. Converting the Entire _value Column with to* Functions

`to*()` functions are designed to convert the `_value` column across an entire stream:

| Function | _value Type After Conversion | Notes |
| --- | --- | --- |
| `toFloat()` | float | Accepts numeric strings, bool, int, uint |
| `toInt()` | int | Floats truncate fractional parts; bool becomes 0/1 |
| `toUInt()` | uint | Beware when data contains negative numbers |
| `toBool()` | bool | Numeric accepts only 0/1; strings true/false |
| `toString()` | string | Converts `_value` to text |
| `toTime()` | time | Numeric is interpreted as epoch nanoseconds |

Example converting `_value` from integer to float:

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "network" and r._field == "bytes_sent"
    )
    |> toFloat()
~~~

`toFloat()` affects only `_value`; it does not convert other columns such as `bytes_recv`, `retry_count`, or `duration_ns`.

### 6.1. Converting a Column Other Than _value

To convert a different column, use `map()` combined with scalar conversions:

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "jobs")
    |> map(fn: (r) => ({
        r with
        retry_count_int: int(v: r.retry_count),
        duration_seconds: float(v: r.duration_ns) / 1000000000.0
    }))
~~~

Here `retry_count_int` and `duration_seconds` are new columns; source columns are retained via `with`. To overwrite the old column in place, reuse the same property name on the left:

~~~flux
map(fn: (r) => ({r with retry_count: int(v: r.retry_count)}))
~~~

### 6.2. Convert Before or Inside map?

Convert before `map` when most calculations share the same type:

~~~flux
data
    |> toFloat()
    |> map(fn: (r) => ({r with _value: r._value * 1.1}))
~~~

Convert inside `map` when only one column needs conversion:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        bytes_mib: float(v: r.bytes) / 1048576.0
    }))
~~~

Do not cast all of `_value` to float merely to process a single tag or auxiliary column if downstream steps rely on the original type.

## 7. map() with Multiple Fields: Use pivot When Needed in One Record

### 7.1. Default Data Layout Is Usually Narrow

InfluxDB normally emits each field as its own record:

| _time | _field | _value | host |
| --- | --- | ---: | --- |
| 05:00:00Z | usage_idle | 96.0 | app-01 |
| 05:00:00Z | usage_user | 3.0 | app-01 |
| 05:00:00Z | usage_system | 1.0 | app-01 |

Each record holds only a single `_value`. Thus, you cannot write `r.usage_idle + r.usage_user` right after `from()` while fields remain in separate records.

### 7.2. Pivot to Turn Fields into Columns

`pivot()` turns `_field` values into columns, creating records with multiple fields at the same timestamp/tags:

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_idle" or
         r._field == "usage_user" or
         r._field == "usage_system")
    )
    |> toFloat()
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

After `pivot()`, each row can hold `usage_idle`, `usage_user`, and `usage_system`, provided all fields have data for the same `_time` and group key. Then `map()` can compute across multiple columns in the same record.

### 7.3. Computing Total Busy CPU from Multiple Fields

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_idle" or
         r._field == "usage_user" or
         r._field == "usage_system")
    )
    |> toFloat()
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> filter(fn: (r) =>
        exists r.usage_idle and
        exists r.usage_user and
        exists r.usage_system
    )
    |> map(fn: (r) => ({
        r with
        usage_busy: r.usage_user + r.usage_system,
        usage_check: 100.0 - r.usage_idle
    }))
~~~

`usage_busy` sums the two busy fields; `usage_check` computes the complement of idle. Both results can be compared to spot discrepancies caused by missing data or plugin semantics. The `exists` filter ensures all required columns have values before computing.

### 7.4. Why Pivot Is Not Always Necessary

- If calculating solely from `_value` on each record, use `map()` directly.
- If calculating from multiple fields currently in separate records, use `pivot()` first.
- `pivot` can widen tables and increase memory usage; select only required fields and appropriate time ranges.
- Fields without matching timestamps/tag groups can produce `null` after `pivot`; guard with `exists` before calculating.

## 8. Nulls, Invalid Strings, and Anomalous Data

### 8.1. Null Differs from Empty String

Null represents a missing or unknown value; an empty string `""` is still a valid string. Use `exists` to check for column presence:

~~~flux
data
    |> filter(fn: (r) => exists r._value)
~~~

For post-pivot records:

~~~flux
data
    |> filter(fn: (r) =>
        exists r.numerator and exists r.denominator
    )
~~~

Without null checks, accessing or computing on missing columns can error or produce unexpected results.

### 8.2. Non-Numeric Strings

For instance, `float(v: "unknown")` cannot produce a float. Never assume conversion functions silently turn invalid strings into 0. Instead:

1. Normalize data at the producer/parser.
2. Filter valid values before converting whenever identifiable by schema.
3. Route malformed data to a separate investigation branch instead of silently substituting 0.

Numeric strings with consistent formatting can be converted with `float()` or `int()`. If strings include units like `"26.7C"`, strip suffixes with string logic first; never parse by guessing.

### 8.3. Avoiding Precision Loss

| Conversion | Consequence to Know |
| --- | --- |
| float → int | Truncates fractional part toward zero |
| float → uint | Truncates fractional part; negative values become huge unsigned numbers |
| large int → float | Can lose precision for very large integers |
| seconds → time | Wrong units because `time()` interprets numbers as nanoseconds |
| duration → int | Returns nanoseconds |
| duration → string | Preserves human-readable duration representation |

For byte counters, request counts, or large sequences, keep integer/uint if fractional math is unnecessary. For ratios, rates, or percentages, convert to float when decimals matter.

### 8.4. Intentional Rounding

`int()` truncates fractional parts rather than rounding. To round a float to the nearest integer:

~~~flux
import "math"

data
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        rounded_value: math.round(x: r._value)
    }))
~~~

If a fixed number of decimal places is required, use suitable rounding functions in the `math` package or scale factors, accounting for floating-point precision error. Do not use `int()` in place of rounding when business rules call for rounding.

## 9. Real-World Example: Normalizing Sensor Metrics

Suppose bucket `factory` holds measurement `environment` with fields:

- `temperature_c`: Celsius measurement.
- `humidity_pct`: humidity percentage.
- `battery_mv`: battery voltage as integer millivolts.
- `sensor_ok`: status boolean or integer 0/1.

### 9.1. Converting Celsius to Fahrenheit

~~~flux
from(bucket: "factory")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: (r._value * 9.0 / 5.0) + 32.0,
        _field: "temperature_f"
    }))
~~~

The query filters to one field before casting, ensuring all `_value` entries in the stream share a consistent numeric type. `_field` is updated to `temperature_f` to reflect the new unit in query output. This remains a result stream; it does not modify stored Celsius fields.

### 9.2. Converting Millivolts to Volts

~~~flux
from(bucket: "factory")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "battery_mv"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 1000.0,
        _field: "battery_v"
    }))
~~~

`toFloat()` ensures division preserves fractional parts. Keeping integer division when converting to volts can discard fractions below one volt depending on how arithmetic is written.

### 9.3. Normalizing Non-_value Auxiliary Columns

If data is already pivoted or comes from a wide table with `battery_mv` and `retry_count` columns, use scalar conversions inside `map()`:

~~~flux
wideData
    |> map(fn: (r) => ({
        r with
        battery_v: float(v: r.battery_mv) / 1000.0,
        retry_count_int: int(v: r.retry_count)
    }))
~~~

`battery_v` and `retry_count_int` are new columns; input columns remain via `with`. If `retry_count` is already an integer, no extra conversion is needed.

### 9.4. Normalizing Status to Boolean

If `sensor_ok` is an integer taking only 0 or 1:

~~~flux
wideData
    |> map(fn: (r) => ({
        r with
        is_healthy: bool(v: r.sensor_ok)
    }))
~~~

If the source can send 2 or 3, do not call `bool()` directly. Replace it with a business condition such as `r.sensor_ok == 1`, or explicit enum mapping.

## 10. Strings and the + Operator

In Flux, `+` concatenates two strings:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        sensor_label: r.site + "/" + r.sensor
    }))
~~~

This example produces label `hn-01/th-07` from two tags. Both operands must be strings; if a column is non-string, convert explicitly:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        label: r.host + "-" + string(v: r.port)
    }))
~~~

Do not use `+` to concatenate a string directly with a number. Convert numbers to string via `string(v:)` before joining.

## 11. Lab: map(), Arithmetic, and Type Conversion

This lab uses the `sampledata` package to generate sample data, requiring no real bucket or token.

### Step 1. Add Columns While Keeping Original Records

~~~flux
import "sampledata"

sampledata.int()
    |> map(fn: (r) => ({
        r with
        doubled: r._value * 2,
        squared: r._value * r._value
    }))
~~~

Output preserves `_time`, `_value`, tags, and adds `doubled` and `squared`. Verify that the two tag groups remain separated.

### Step 2. Observe map Dropping Columns

~~~flux
import "sampledata"

sampledata.int()
    |> map(fn: (r) => ({
        _time: r._time,
        result: r._value * 2
    }))
~~~

Output keeps only `_time` and `result`. Tags and `_value` are dropped because the new record omitted them. Compare with Step 1 to see the effect of `with`.

### Step 3. Convert Float to Int

~~~flux
import "sampledata"

sampledata.float()
    |> toInt()
~~~

Observe how values such as `10.92` become `10` and `-3.75` become `-3`. The conversion truncates fractional parts toward zero.

### Step 4. Convert Int to Float Before Dividing

~~~flux
import "sampledata"

sampledata.int()
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        half_value: r._value / 2.0
    }))
~~~

Verify values such as 7 becoming 3.5. Removing `toFloat()` causes a type mismatch between integer and float literals.

### Step 5. Convert a Column Other Than _value

Create a simple wide stream:

~~~flux
import "array"

array.from(rows: [
    {host: "app-01", retry_text: "3", port: 8086},
    {host: "app-02", retry_text: "12", port: 8087},
])
    |> map(fn: (r) => ({
        r with
        retry_count: int(v: r.retry_text),
        endpoint: r.host + ":" + string(v: r.port)
    }))
~~~

Output keeps `host`, `retry_text`, `port`, and adds `retry_count` and `endpoint`. This shows `int()` and `string()` operating on specific columns in a record without modifying `_value`.

### Step 6. Test Invalid Input Data

Change one `retry_text` to `"many"` and re-run Step 5. `int()` cannot parse this string as a number. Note the error and restore valid data; never treat invalid strings as 0.

### Lab Completion Criteria

- Created two derived numeric columns using `map()`.
- Explained why omitting `with` drops columns.
- Converted `_value` using `toInt()`/`toFloat()`.
- Converted a non-`_value` column via scalar conversion inside `map()`.
- Recognized the failure mode on non-numeric strings.

## 12. Symptom-Based Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `map()` reports missing column | Record lacks accessed property | Check input schema, filter right measurement/field, use `exists` |
| Output loses tags or metadata | New record drops unlisted columns | Use `{r with ...}` or list all columns to keep |
| Type error on add/multiply | One operand int, one float, or mismatched types | Convert explicitly prior to calculation |
| `toFloat()` fails to convert target column | Function acts only on `_value` | Use `map()` + `float(v:)` for other columns |
| `int()` drops fractional part | Truncation behavior by design | Use `math.round()` if rounding is needed |
| `uint()` produces huge numbers | Negative input cast to unsigned | Never use `uint` for potentially negative metrics |
| `bool()` fails on number 2 | Numeric bool conversion accepts only 0 or 1 | Use business condition or enum mapping |
| `time()` produces wrong timestamp | Epoch seconds/ms interpreted as nanoseconds | Normalize timestamps to nanoseconds or parse RFC3339 |
| `duration()` cannot create a column | Flux does not support duration columns | Convert duration to string if an output column is needed |
| Pivot creates null columns | Field absent at some timestamps/groups | Check `exists` before `map` |
| Division produces Inf or errors | Divisor equals 0 | Filter nonzero divisors before computing |
| Tables regroup unexpectedly | `map` modified a group key column | Inspect group key; only alter tags/group key intentionally |

## 13. Checklist for Writing map and Calculations

- [ ] Filtered right measurement/field before transforming.
- [ ] Verified data types of all operands.
- [ ] Ensured both numeric operands share matching types before computing.
- [ ] Used `toFloat()`/`toInt()` for `_value`, or scalar conversions for other columns.
- [ ] Used `with` whenever original columns must be preserved.
- [ ] Checked whether `map` alters the group key.
- [ ] Used `pivot` if calculations require multiple fields currently in separate records.
- [ ] Checked `exists` on potentially null or missing columns.
- [ ] Handled zero divisors.
- [ ] Verified timestamp and duration units.
- [ ] Evaluated precision loss across float/int/uint conversions.
- [ ] Verified query output before deploying into dashboards or automated tasks.

## 14. Self-Check Questions

1. **What does `map()` accept and return?** Accepts each record and returns a new record.
2. **Why use `with`?** To update/add properties while retaining existing columns.
3. **If a new record contains only `_time` and `result`, what happens?** All other columns are dropped from the result.
4. **Does `map()` automatically merge two fields from two records?** No; use `pivot()` to turn fields into columns first.
5. **Which column does `toFloat()` convert?** Only the `_value` column.
6. **What should you use to convert `retry_count`?** `map()` combined with `int(v: r.retry_count)` or the appropriate conversion function.
7. **Why is `10 + 5.0` invalid?** The two numeric operands have mismatched types (integer and float).
8. **What does `int(v: -12.98)` return?** `-12`, due to truncation toward zero.
9. **Is `bool(v: 2)` valid?** No; numeric boolean conversion accepts only 0 or 1.
10. **Which unit does `time(v: 1700000000)` assume?** Nanoseconds, not seconds.
11. **Can `map()` create a duration-typed column?** No; convert duration to string if an output column is needed.
12. **When is an `exists` filter needed after `pivot`?** When not every timestamp/group has all fields required for the calculation.

## 15. Official References

- [map() function](https://docs.influxdata.com/flux/v0/stdlib/universe/map/): mapping records, keeping columns with `with`, output types, and group keys.
- [Flux operators](https://docs.influxdata.com/flux/v0/spec/operators/): arithmetic, comparison, string operators, and precedence.
- [float() function](https://docs.influxdata.com/flux/v0/stdlib/universe/float/): converting scalars to float.
- [int() function](https://docs.influxdata.com/flux/v0/stdlib/universe/int/): converting scalars to integer and truncation behavior.
- [uint() function](https://docs.influxdata.com/flux/v0/stdlib/universe/uint/): converting scalars to unsigned integer.
- [bool() function](https://docs.influxdata.com/flux/v0/stdlib/universe/bool/): converting scalars to boolean.
- [string() function](https://docs.influxdata.com/flux/v0/stdlib/universe/string/): converting scalars to string.
- [time() function](https://docs.influxdata.com/flux/v0/stdlib/universe/time/): converting values to time and epoch nanosecond rules.
- [duration() function](https://docs.influxdata.com/flux/v0/stdlib/universe/duration/): converting scalars to duration and duration column limitations.
- [toFloat()](https://docs.influxdata.com/flux/v0/stdlib/universe/tofloat/), [toInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/toint/), [toUInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/touint/), [toBool()](https://docs.influxdata.com/flux/v0/stdlib/universe/tobool/), [toString()](https://docs.influxdata.com/flux/v0/stdlib/universe/tostring/), [toTime()](https://docs.influxdata.com/flux/v0/stdlib/universe/totime/): converting the `_value` column.
- [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/): stream of tables, records, group keys, and nulls.
- [group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/): regrouping tables and ordering notes.

**Key Takeaway:** `map()` is the tool for row-by-row transformation; `with` preserves existing columns; changing group keys can cause tables to regroup. Arithmetic operators require compatible types. Use `to*()` for `_value`, scalar conversions inside `map()` for other columns, and verify nulls, units, and type bounds before deploying results to dashboards or automated tasks.
