# Data Types, CAST, NULL, and Three-Valued Logic

## Objective: Read Column Types Accurately and Never Misinterpret Missing Data

A telemetry system may record temperature as floating-point numbers, restart counts as integers, relay states as booleans, line names as strings, and measurement times as timestamps. When querying, comparisons, arithmetic, aggregations, and type conversions are accurate only if you understand each column's type.

Another issue frequently arises when sensors only send a subset of fields on each reading—for instance, a point containing temperature without humidity. When reading the data as a table, the humidity column may have no value for that row. This is **NULL**: there is no value to evaluate. NULL is not 0, an empty string, or false.

In InfluxDB 3 SQL, a condition can take three states: `TRUE`, `FALSE`, or `UNKNOWN`. The third state appears when a comparison involves NULL. Without understanding this rule, filter queries can silently drop rows, or dashboards can turn unmeasured data into numbers that appear valid.

This lesson belongs to the **SQL Basics (3.x)** chapter of module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. It focuses on:

- SQL data types supported by InfluxDB 3 Core.
- Relationships between field/tag/time types in the table model.
- Using `CAST()` and `::` shorthand to convert types.
- Converting timestamps, signed/unsigned integers, and floating-point numbers.
- Distinguishing NULL from 0, false, empty strings, and NaN.
- Three-valued logic, `IS NULL`, `COALESCE`, `NULLIF`, and common filtering pitfalls.

Examples use **InfluxDB 3 Core** SQL per its Apache Arrow DataFusion implementation. Do not apply them verbatim to InfluxDB 1.x/2.x, where querying primarily uses InfluxQL or Flux. For InfluxDB 3 Enterprise/Cloud, check the documentation for the exact edition and version running.

After this lesson, you will be able to read schemas and literals with proper types, perform controlled type conversions, detect missing values, write filter conditions that do not accidentally drop rows, and interpret aggregate results safely.

## 1. Table Model and Data Types in InfluxDB 3

InfluxDB 3 exposes measurements as tables when queried with SQL. Tags, fields, and timestamps appear as columns:

| InfluxDB Component | Common SQL Column | Meaning |
|---|---|---|
| Measurement | Table name | Group of data sharing a structure, e.g., `environment` |
| Tag | String column | Identifying/filtering dimension such as `site`, `line`, `device` |
| Field | Typed column | Measured value or state such as `temperature_c`, `rpm`, `relay_on` |
| Timestamp | `time` | Point timestamp, nanosecond resolution |

Example `environment` table:

| time | site | device | temperature_c | humidity_pct | relay_on |
|---|---|---|---:|---:|---|
| 2026-12-07 08:00:00Z | plant-a | sensor-01 | 26.4 | 61.2 | true |
| 2026-12-07 08:01:00Z | plant-a | sensor-01 | 26.7 | 60.9 | true |
| 2026-12-07 08:02:00Z | plant-a | sensor-01 | 27.0 | NULL | true |
| 2026-12-07 08:03:00Z | plant-a | sensor-02 | 25.8 | 58.1 | false |

`site` and `device` are tags queried as string columns. `temperature_c`, `humidity_pct`, and `relay_on` are numeric or boolean fields. `time` is the timestamp.

At 08:02, the sensor did not send `humidity_pct`. Because the table has a humidity column, the value on that row is represented as NULL. It does not mean humidity was 0%.

### 1.1. Common SQL Data Types

InfluxDB 3 Core uses Apache Arrow DataFusion for SQL. SQL types map to Arrow types during execution:

| SQL Type | Arrow Type | Used For |
|---|---|---|
| `STRING`, `VARCHAR`, `CHAR`, `TEXT` | `UTF8` | Tags, names, codes, text content |
| `BIGINT` | `INT64` | 64-bit signed integers |
| `BIGINT UNSIGNED` | `UINT64` | 64-bit unsigned integers |
| `DOUBLE` | `FLOAT64` | 64-bit floating-point numbers |
| `FLOAT`, `REAL` | `FLOAT32` | 32-bit floating-point numbers |
| `BOOLEAN` | `Boolean` | `TRUE` or `FALSE` |
| `TIMESTAMP` | `Timestamp(Nanosecond, None)` | Points in time with nanosecond resolution |
| `INTERVAL` | `Interval(IntervalMonthDayNano)` | Time durations |

Not every common SQL type is supported. Current InfluxDB 3 Core documentation lists unsupported types including `UUID`, `BLOB`, `CLOB`, `BINARY`, `VARBINARY`, `ARRAY`, `ENUM`, `SET`, `DATETIME`, and `BYTEA`. When you need a specialized type, check the supported types list for your version rather than assuming DataFusion/SQL provides every type from another RDBMS.

### 1.2. Signed and Unsigned Integers

`BIGINT` range:

- Minimum: `-9223372036854775808`.
- Maximum: `9223372036854775807`.

`BIGINT UNSIGNED` range:

- Minimum: `0`.
- Maximum: `18446744073709551615`.

For non-negative counters such as bytes transferred, request counts, or encoder pulses, unsigned types provide a larger positive range. For scaled integer temperatures or calibration offsets that may be negative, signed `BIGINT` is more suitable.

Do not pick unsigned simply because "values are usually positive". If data can go negative due to calibration offsets or delta calculations, use a signed type to preserve that meaning.

### 1.3. FLOAT vs. DOUBLE in InfluxDB SQL

This is a common surprise when migrating from PostgreSQL or other SQL systems:

| Type | Width | Approximate Precision | Guidance |
|---|---:|---:|---|
| `FLOAT` / `REAL` | 32 bit | ~7 significant digits | Use only when reduced precision is acceptable |
| `DOUBLE` | 64 bit | ~15–16 significant digits | Suitable for most floating-point calculations |

InfluxDB stores float field values internally as 64-bit (`FLOAT64`). In InfluxDB SQL, casting to `FLOAT` narrows values to 32-bit and can lose precision. Floating-point literals such as `23.8` default to double precision.

Example:

```sql
SELECT
    3.141592653589793::FLOAT AS single_precision,
    3.141592653589793::DOUBLE AS double_precision;
```

Illustrative output:

| single_precision | double_precision |
|---:|---:|
| 3.1415927 | 3.141592653589793 |

Do not cast high-precision measurements to `FLOAT` just to make type names shorter. For sensor data, consider instrument accuracy, scale, resolution, and measurement error.

### 1.4. BOOLEAN, TIMESTAMP, and INTERVAL

- `BOOLEAN` stores `TRUE` or `FALSE` states, such as switches, relays, or fault flags.
- `TIMESTAMP` represents a point in time with nanosecond resolution. The Arrow type is documented as a timestamp without an attached timezone offset; InfluxDB time data is referenced in UTC.
- `INTERVAL` represents a duration such as `INTERVAL '10 minutes'`, `INTERVAL '2 days 1 hour'`, or `INTERVAL '1 month'`.

A timestamp is **a point in time**, whereas an interval is **the length of a duration**. Do not substitute an arbitrary integer for a timestamp without knowing the epoch unit of that integer.

## 2. Literals, Identifiers, and Writing Column Names

SQL separates object names from literal values:

- Use single quotes for strings and timestamp literals.
- Use double quotes for identifiers needing case sensitivity or containing spaces/special characters.
- Integers, floats, and booleans are written directly.

Example:

```sql
SELECT
    "temperature_c",
    'plant-a' AS site_name,
    26.4 AS sample_temperature,
    TRUE AS sensor_enabled
FROM "environment"
LIMIT 5;
```

Unquoted identifiers are typically case-insensitive. If a table has two columns `ph` and `pH`, writing unquoted `pH` may match under case-insensitive resolution. Use `"pH"` when you want to reference the uppercase-containing column specifically.

Timestamp literals should use RFC3339 format with `Z` or an explicit offset:

```sql
SELECT time, temperature_c
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z';
```

`Z` denotes UTC. Avoid ambiguous time strings when querying across timezones or reconciling events.

## 3. CAST: Deliberate Type Conversion

`CAST()` converts an expression to a target SQL type. InfluxDB 3 also supports the `::` shorthand syntax.

The following two forms are equivalent:

```sql
SELECT CAST(1234.5 AS BIGINT);

SELECT 1234.5::BIGINT;
```

You can CAST literals, columns, or expressions:

```sql
SELECT
    CAST('1234' AS DOUBLE) AS parsed_value,
    '1234'::DOUBLE AS parsed_value_short,
    temperature_c::BIGINT AS temperature_truncated
FROM environment
LIMIT 5;
```

Casting from floating-point to integer **truncates the fractional part** rather than rounding to nearest. The alias `temperature_truncated` reflects this behavior.

### 3.1. CAST to String

Numbers, booleans, and timestamps can be cast to string types:

```sql
SELECT
    temperature_c::STRING AS temperature_text,
    relay_on::VARCHAR AS relay_text,
    time::TEXT AS time_text
FROM environment
LIMIT 5;
```

`STRING`, `CHAR`, `VARCHAR`, and `TEXT` all map to UTF8 in Arrow. Choose string types for formatting, concatenation, or export. For calculations, keep columns as numeric/boolean rather than converting to strings and casting back repeatedly.

### 3.2. CAST String to Number

If source data stored numbers as text, you can convert them to `DOUBLE` or `BIGINT`:

```sql
SELECT
    '26.45'::DOUBLE AS temperature_c,
    '1200'::BIGINT AS energy_wh,
    '1.25E+3'::DOUBLE AS scientific_value;
```

`DOUBLE` accepts standard numeric strings as well as forms like scientific notation, `Inf`, and `NaN`. `BIGINT` accepts integer strings. Non-numeric strings or out-of-range values can cause CAST to fail; do not assume CAST silently skips malformed rows.

With heterogeneous text data, clean/normalize at ingest or filter valid values before casting. For example, if `raw_temperature` contains `'26.4'`, `'27.1'`, and `'sensor_error'`, do not CAST everything without checking format:

```sql
SELECT
    raw_temperature,
    CAST(raw_temperature AS DOUBLE) AS temperature_c
FROM sensor_import
WHERE raw_temperature ~ '^[+-]?[0-9]+([.][0-9]+)?$';
```

The regex above illustrates simple decimal numbers. If your data includes scientific notation, decimal commas, or embedded units, extend validation rules and test on real data. Regex filtering also does not replace checking for overflow or valid sensor ranges.

### 3.3. CAST Floating-Point to Integer

InfluxDB SQL truncates the fractional part when converting floating-point numbers to integers:

```sql
SELECT
    CAST(26.9 AS BIGINT) AS positive_value,
    CAST(-26.9 AS BIGINT) AS negative_value;
```

Results are `26` and `-26`, not `27` and `-27`. If business logic requires rounding, use `ROUND()` before casting and verify rounding rules for negative numbers and halves.

Do not cast to integer to hide precision noise or force continuous measurements into artificial exact integers. Keep `DOUBLE` for temperature, pressure, voltage, or latency when fractional values matter.

### 3.4. CAST to BOOLEAN

InfluxDB SQL supports these conversions:

- Strings `'true'`, `'t'`, `'1'` (case-insensitive for true/t) become `TRUE`.
- Strings `'false'`, `'f'`, `'0'` become `FALSE`.
- Non-zero positive integers become `TRUE`; `0` becomes `FALSE`.

Example:

```sql
SELECT
    'true'::BOOLEAN AS enabled_from_text,
    '0'::BOOLEAN AS disabled_from_text,
    1::BOOLEAN AS enabled_from_number,
    0::BOOLEAN AS disabled_from_number;
```

Do not cast a measurement column like `temperature_c` to boolean just to test "whether data exists". Use `IS NULL`/`IS NOT NULL` for presence checks and numeric comparisons for business thresholds.

### 3.5. CAST to TIMESTAMP: Pay Close Attention to Epoch Units

InfluxDB 3 Core supports converting date/time strings to `TIMESTAMP`, using RFC3339/RFC3339-like formats described in the docs. Example:

```sql
SELECT
    '2026-12-07T08:30:00Z'::TIMESTAMP AS event_time,
    CAST('2026-12-07 08:30:00' AS TIMESTAMP) AS local_style_time;
```

When converting integers to timestamps, **the unit differs by signedness**:

| Input Value | Interpretation When CAST to TIMESTAMP |
|---|---|
| Signed `BIGINT` | Unix timestamp in seconds |
| `BIGINT UNSIGNED` | Unix timestamp in nanoseconds |
| InfluxDB `time` column | Nanosecond timestamp; `time::BIGINT` gives nanosecond epoch |

Example converting epoch seconds:

```sql
SELECT
    CAST(1796632200 AS BIGINT)::TIMESTAMP AS time_from_seconds;
```

Example converting epoch nanoseconds:

```sql
SELECT
    1796632200000000000::BIGINT UNSIGNED::TIMESTAMP AS time_from_nanoseconds;
```

You can also use `to_timestamp_seconds()`, `to_timestamp_millis()`, `to_timestamp_micros()`, or `to_timestamp_nanos()` when the source unit is known:

```sql
SELECT
    to_timestamp_seconds(1796632200) AS from_seconds,
    to_timestamp_nanos(1796632200000000000) AS from_nanoseconds;
```

**Dangerous pitfall:** taking a nanosecond epoch number, casting it directly to signed `BIGINT`, and then casting to `TIMESTAMP`. SQL interprets the signed integer as seconds, shifting the timestamp dramatically. For nanosecond epochs, cast to `BIGINT UNSIGNED` before `TIMESTAMP` or use `to_timestamp_nanos()`.

### 3.6. Inspecting Actual Data Types

InfluxDB 3 Core provides `arrow_typeof()` to inspect an expression's Arrow type:

```sql
SELECT
    arrow_typeof(temperature_c) AS temperature_type,
    arrow_typeof(relay_on) AS relay_type,
    arrow_typeof(time) AS time_type
FROM environment
LIMIT 1;
```

If you need to cast to a specific Arrow type, `arrow_cast(expression, datatype)` is available. In normal SQL queries, prefer casting to SQL types such as `DOUBLE`, `BIGINT`, `BOOLEAN`, or `TIMESTAMP`; use `arrow_cast()` only when you explicitly need an Arrow type identifier.

## 4. What Is NULL in Time-Series Data?

NULL represents **no value to evaluate**. In a table with multiple field columns, a point may not write every field. For example, a temperature point without humidity will have `humidity_pct` set to NULL on that row.

Common points of confusion:

| Value | Meaning | Is It NULL? |
|---|---|---|
| `0` | A numeric value equal to zero | No |
| `FALSE` | Off/false boolean state | No |
| `''` | Empty string | No |
| `'unknown'` | String containing text unknown | No |
| `NULL` | Missing/undefined value | Yes |
| `NaN` | Special floating-point value | Not SQL NULL |

Example:

```sql
SELECT
    0 IS NULL AS zero_is_null,
    FALSE IS NULL AS false_is_null,
    '' IS NULL AS empty_string_is_null,
    NULL IS NULL AS null_is_null;
```

Only the last expression returns `TRUE`. If a sensor reports a temperature of exactly 0°C, that is still a valid measurement. Only when the sensor omits the temperature field is the value missing.

### 4.1. Distinguishing Missing Fields from Default Values

Suppose one device sends only `temperature_c`, while another sends both `temperature_c` and `humidity_pct`. When querying both:

```sql
SELECT
    time,
    device,
    temperature_c,
    humidity_pct
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
ORDER BY time;
```

Rows without humidity will have `humidity_pct = NULL`. Do not use `COALESCE(humidity_pct, 0)` unless business rules explicitly define "humidity not sent" as 0%. In most cases, 0% is a completely different reading from no reading.

### 4.2. Checking for NULL

Use:

```sql
SELECT *
FROM environment
WHERE humidity_pct IS NULL;
```

and:

```sql
SELECT *
FROM environment
WHERE humidity_pct IS NOT NULL;
```

Do not write `humidity_pct = NULL` or `humidity_pct <> NULL`. Equality/inequality comparisons with NULL do not yield normal boolean results; use `IS NULL` and `IS NOT NULL`.

## 5. Three-Valued Logic: TRUE, FALSE, and UNKNOWN

In SQL, a comparison condition can return:

- `TRUE`: the expression is confirmed true.
- `FALSE`: the expression is confirmed false.
- `UNKNOWN`: truth cannot be determined because at least one operand is NULL.

Example:

```sql
SELECT
    26.4 > 25 AS known_true,
    20 > 25 AS known_false,
    NULL > 25 AS unknown_result;
```

`NULL > 25` is not false. It is unknown because there is no value to compare.

### 5.1. AND and OR Truth Tables

Let `U` denote `UNKNOWN`:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | U | U | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | U | FALSE | U |
| U | TRUE | U | TRUE |
| U | FALSE | FALSE | U |
| U | U | U | U |

For `NOT`:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| U | U |

A condition containing NULL can still resolve if the other operand determines the outcome. For example, `FALSE AND UNKNOWN` is definitely false; `TRUE OR UNKNOWN` is definitely true. However, `TRUE AND UNKNOWN` remains unknown.

### 5.2. WHERE Retains Only Rows Where the Condition Is TRUE

Suppose:

| device | temperature_c |
|---|---:|
| sensor-01 | 26 |
| sensor-02 | 31 |
| sensor-03 | NULL |

Query:

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c < 30;
```

The result contains only `sensor-01`:

- `26 < 30` is TRUE, so the row is kept.
- `31 < 30` is FALSE, so the row is excluded.
- `NULL < 30` is UNKNOWN, so the row is also excluded.

That does not prove `sensor-03` had a temperature of 30°C or higher. The system simply does not know the temperature value for that row.

If the requirement is "get all devices below 30°C, including devices with no measurement yet", write it explicitly:

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c < 30
   OR temperature_c IS NULL;
```

If the requirement is "get only devices with a measurement below 30°C", use:

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c IS NOT NULL
  AND temperature_c < 30;
```

These two queries answer different questions. Decide explicitly how to treat missing data rather than letting NULLs be dropped implicitly.

### 5.3. NOT and the Common NOT IN Pitfall

`NOT` flips TRUE/FALSE, but does not turn UNKNOWN into TRUE:

```sql
SELECT device, temperature_c
FROM environment
WHERE NOT (temperature_c > 30);
```

Rows where `temperature_c = NULL` are still excluded because `NOT UNKNOWN` remains UNKNOWN.

Another trap is `NOT IN` when the list or subquery contains NULL:

```sql
-- Suppose the list includes a NULL value:
SELECT *
FROM environment
WHERE device NOT IN ('sensor-01', NULL);
```

For a device not matching `'sensor-01'`, the remaining comparison against NULL produces UNKNOWN; the `NOT IN` result becomes UNKNOWN and the row is not kept. If an exclusion list comes from another table, filter out NULLs from the list or use `NOT EXISTS` with an explicit join condition.

## 6. Comparing NULL Safely

Besides `IS NULL` and `IS NOT NULL`, InfluxDB 3 Core supports:

- `IS DISTINCT FROM`: null-safe comparison returning TRUE/FALSE.
- `IS NOT DISTINCT FROM`: null-safe equality.

Example:

```sql
SELECT
    0 IS DISTINCT FROM NULL AS zero_vs_missing,
    NULL IS DISTINCT FROM NULL AS missing_vs_missing,
    NULL IS NOT DISTINCT FROM NULL AS both_missing;
```

Result:

| zero_vs_missing | missing_vs_missing | both_missing |
|---|---|---|
| TRUE | FALSE | TRUE |

Unlike `=`, `IS NOT DISTINCT FROM` treats two NULLs as equal in comparison. Use it when comparing two nullable columns and you always want a TRUE/FALSE result instead of UNKNOWN.

## 7. Functions for Handling NULL: COALESCE, NULLIF, and CASE

### 7.1. COALESCE: Pick the First Non-NULL Value

`COALESCE(a, b, c)` returns the first expression that is not NULL. If all are NULL, the result is NULL.

Example:

```sql
SELECT
    device,
    coalesce(humidity_pct, fallback_humidity_pct) AS humidity_for_report
FROM environment;
```

If primary humidity is missing, the query uses a fallback value. Do this only if the fallback has a clear origin and meaning. If no reliable substitute exists, keeping NULL is more honest.

Setting a default display label:

```sql
SELECT
    device,
    coalesce(status_text, 'not_reported') AS status_for_display
FROM device_status;
```

`COALESCE` does not write defaults back into the raw data; it only alters representation in the query output.

### 7.2. NULLIF: Turn a Specific Value into NULL

`NULLIF(a, b)` returns NULL if `a = b`; otherwise, it returns `a`.

A common use is preventing division by zero:

```sql
SELECT
    successful_requests,
    total_requests,
    successful_requests::DOUBLE
        / NULLIF(total_requests, 0) AS success_ratio
FROM service_metrics;
```

If `total_requests = 0`, the denominator becomes NULL so the ratio is not computed as an invalid number. A NULL result indicates the ratio is undefined when there are zero requests.

### 7.3. CASE WHEN: Categorizing with NULL Awareness

Temperature classification example:

```sql
SELECT
    device,
    temperature_c,
    CASE
        WHEN temperature_c IS NULL THEN 'missing'
        WHEN temperature_c >= 80 THEN 'critical'
        WHEN temperature_c >= 65 THEN 'warning'
        ELSE 'normal'
    END AS temperature_state
FROM environment;
```

Put the `IS NULL` branch first so missing data receives its own state. In `CASE WHEN`, a branch is taken only when its condition evaluates to TRUE; UNKNOWN conditions are not treated as TRUE and fall through to subsequent branches.

Do not write:

```sql
CASE
    WHEN temperature_c < 65 THEN 'normal'
    ELSE 'warning'
END
```

if you want to separate missing data into its own state. With `temperature_c = NULL`, `< 65` evaluates to UNKNOWN and execution falls into `ELSE 'warning'`, mislabeling a sensor with missing data as a temperature warning.

## 8. NULL in Calculations and Aggregate Functions

### 8.1. Arithmetic Operations Typically Propagate NULL

If a required operand is NULL, the expression result is usually NULL:

```sql
SELECT
    temperature_c + calibration_offset AS calibrated_temperature
FROM environment;
```

If `calibration_offset` is NULL, calibrated temperature cannot be computed. Do not replace offset with 0 automatically without confirming that "no offset" means "zero offset".

If business rules allow defaulting offset to 0:

```sql
SELECT
    temperature_c + coalesce(calibration_offset, 0.0)
        AS calibrated_temperature
FROM environment;
```

Retain a column or flag indicating whether an offset was supplied if that distinction matters for auditing.

### 8.2. COUNT in InfluxDB 3 Core

This is a detail worth reading carefully in InfluxDB 3 Core documentation. Current documentation describes `count(expression)` as counting rows in the specified column and **including NULL values**. To count only rows that have a value, filter NULL in `WHERE`:

```sql
-- Count all rows in range
SELECT COUNT(*) AS row_count
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z';

-- Count rows with temperature present
SELECT COUNT(*) AS temperature_present_count
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL;
```

Do not assume `COUNT(column)` in InfluxDB 3 Core matches non-NULL counting behavior from every other SQL engine. Check the aggregate docs for your exact engine/edition before using count results as a data quality metric.

### 8.3. AVG and SUM Do Not Replace Data Coverage Checks

An average can look reasonable even if a large portion of devices failed to report. When analyzing metrics, inspect together:

- Number of rows in the time span.
- Number of rows containing the field of interest.
- Number of reporting devices.
- Average and extreme values.

Example counting rows with temperature:

```sql
SELECT
    site,
    COUNT(*) AS rows_with_temperature
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
GROUP BY site;
```

To count distinct devices, use the distinct/aggregate function supported by your version; do not infer device counts from point counts because one device can emit many points in the same window.

## 9. Hands-On Example: Normalizing and Filtering Telemetry

### Scenario

A legacy gateway writes temperatures into a `temperature_text` field as strings. Some rows contain valid numbers like `'26.4'`, `'27.1'`, some contain `'sensor_error'`, and some omit the field. A newer gateway writes `temperature_c` as floating-point numbers. A dashboard needs one unified numeric temperature column and must identify missing rows.

### 9.1. Inspect Types and Data Volume

```sql
SELECT
    arrow_typeof(temperature_text) AS legacy_type,
    arrow_typeof(temperature_c) AS current_type
FROM environment
LIMIT 1;
```

Then inspect missing rows:

```sql
SELECT time, device, temperature_text
FROM environment
WHERE temperature_text IS NULL
ORDER BY time DESC
LIMIT 20;
```

### 9.2. Convert Valid Numeric Strings to DOUBLE

```sql
SELECT
    time,
    device,
    CAST(temperature_text AS DOUBLE) AS temperature_c
FROM environment
WHERE temperature_text IS NOT NULL
  AND temperature_text ~ '^[+-]?[0-9]+([.][0-9]+)?$'
ORDER BY time DESC
LIMIT 100;
```

The query selects only numeric strings matching a simple pattern. NULL rows and `'sensor_error'` are excluded before CAST. If strings use scientific notation or other formats, update the regex/cleaning logic accordingly.

### 9.3. Combining Legacy and New Data

If both columns share the same unit and meaning, prefer the new value and fall back to the legacy value when the new one is absent:

```sql
SELECT
    time,
    device,
    coalesce(
        temperature_c,
        CASE
            WHEN temperature_text ~ '^[+-]?[0-9]+([.][0-9]+)?$'
            THEN CAST(temperature_text AS DOUBLE)
            ELSE NULL
        END
    ) AS normalized_temperature_c
FROM environment
ORDER BY time DESC
LIMIT 100;
```

Before using this query, verify both columns are in Celsius, share the same calibration, and measure the same quantity. `COALESCE` handles only NULL values; it will not automatically catch unit mismatches, scaling differences, or faulty numeric values.

## 10. Common Traps When Using CAST and NULL

| Symptom | Cause | Resolution |
|---|---|---|
| Casting string to number errors out | Non-numeric strings or out-of-range values | Filter/clean strings before CAST; check range |
| Floating-point loses decimals | Casting to `BIGINT` truncates fractions | Keep `DOUBLE` or use `ROUND()` if rounding is needed |
| Floating-point loses precision | Casting `DOUBLE` to 32-bit `FLOAT` | Use `DOUBLE` when precision matters |
| Large counter turns negative or overflows | Wrong signedness or exceeded range | Check range and use `BIGINT UNSIGNED` where appropriate |
| Timestamp shifted wildly | Confusing epoch seconds with nanoseconds | Signed integer to TIMESTAMP is seconds; unsigned is nanoseconds |
| Rows with NULL temperature vanish | `temperature_c < ...` evaluates to UNKNOWN | Add `OR temperature_c IS NULL` if missing rows should be kept |
| `temperature_c = NULL` finds no rows | Using equality operator instead of NULL check | Use `IS NULL` |
| Missing rows classified as warning | CASE lacks NULL branch; UNKNOWN hits ELSE | Check `IS NULL` before threshold branches |
| Division by zero | Denominator can be zero | Use `NULLIF(denominator, 0)` |
| Ratio calculated as 0 when no samples exist | COALESCE turns NULL into 0 inappropriately | Keep NULL or return an explicit unknown state |
| `NOT IN` drops many rows | List/subquery contains NULL | Exclude NULL from the exclusion set or use `NOT EXISTS` |
| COUNT differs from expectations | Assuming COUNT(column) always skips NULLs | Per InfluxDB 3 Core docs, filter `IS NOT NULL` to count present values |
| Average looks normal despite missing sensors | Viewing aggregate without coverage | Track reporting rows/devices alongside aggregates |
| Empty string treated as NULL | Confusing `''` with NULL | Check `column = ''` and `column IS NULL` separately |

## 11. Design and Operational Rules

1. **Choose types right at ingest.** Temperatures should be written as floats; relay states as booleans; device IDs as strings/tags. CAST in queries is a conversion tool, not a permanent schema fix.
2. **Use DOUBLE for measurements requiring precision.** `FLOAT` in InfluxDB SQL is 32-bit, unlike some SQL engines where FLOAT means double precision.
3. **Separate signed and unsigned.** Non-negative counters can use unsigned; deltas or calibration offsets that can go negative require signed.
4. **Keep timestamps as TIMESTAMP.** Filter time directly on the `time` column; cast to integer only when epoch integration or specific formatting is needed.
5. **Do not substitute NULL with zero arbitrarily.** Missing values and zero measurements are two distinct states.
6. **Write NULL conditions explicitly.** When filtering thresholds, decide whether missing rows should be kept or dropped.
7. **Use COALESCE with justification.** Replace NULL only with a business-valid fallback.
8. **Verify types after conversion.** Use `arrow_typeof()` and inspect sample rows.
9. **Be careful with COUNT.** Verify exact engine behavior; InfluxDB 3 Core docs currently describe count as including NULL.
10. **Verify version and edition.** InfluxDB 3 Core SQL is based on DataFusion; syntax/functions/types can differ across Core, Enterprise, Cloud, and earlier InfluxDB generations.

## 12. Practice Exercises and Answers

### Exercise A — Choosing Data Types

Select suitable SQL types for the columns:

| Data | Suggested Type | Reason |
|---|---|---|
| Temperature `27.35` | `DOUBLE` | Preserves floating-point precision |
| Restart count `1200` | `BIGINT` | Integer count |
| Very large non-negative byte counter | `BIGINT UNSIGNED` | Larger unsigned range |
| Relay on/off state | `BOOLEAN` | Two states |
| Production line name | `STRING` | Text label |
| Point timestamp | `TIMESTAMP` | Nanosecond point in time |

### Exercise B — Type Conversion

Write expressions converting string `'230.75'` to 64-bit float and float `230.75` to integer.

**Answer:**

```sql
SELECT
    CAST('230.75' AS DOUBLE) AS voltage_double,
    CAST(230.75 AS BIGINT) AS voltage_integer;
```

The integer result is `230` because CAST truncates the fractional part.

### Exercise C — Epoch

One source sends `1704067200` as Unix seconds. Another sends `1704067200000000000` as Unix nanoseconds. Convert both to timestamps.

**Answer:**

```sql
SELECT
    1704067200::BIGINT::TIMESTAMP AS from_seconds,
    1704067200000000000::BIGINT UNSIGNED::TIMESTAMP AS from_nanoseconds;
```

### Exercise D — Three-Valued Logic

A row has `temperature_c = NULL`. Determine the results:

| Expression | Result |
|---|---|
| `temperature_c > 30` | UNKNOWN |
| `temperature_c = 0` | UNKNOWN |
| `temperature_c IS NULL` | TRUE |
| `NOT (temperature_c > 30)` | UNKNOWN |
| `(temperature_c > 30) OR temperature_c IS NULL` | TRUE |

### Exercise E — Filtering Missing Data

Write a query returning all devices with temperature under 30°C or that have not sent temperature yet.

**Answer:**

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c < 30
   OR temperature_c IS NULL;
```

### Exercise F — Avoiding Division by Zero

Write a query calculating error rate `failed_requests / total_requests`, returning NULL when there are no requests.

**Answer:**

```sql
SELECT
    failed_requests::DOUBLE
        / NULLIF(total_requests, 0) AS error_ratio
FROM service_metrics;
```

## 13. Pre-Production SQL Checklist

- [ ] Verified exact InfluxDB edition/version and running SQL engine.
- [ ] Inspected actual data types of fields/tags/time.
- [ ] String literals use single quotes; special/case-sensitive identifiers use double quotes.
- [ ] Distinguished 32-bit `FLOAT` from 64-bit `DOUBLE`.
- [ ] Chosen `BIGINT` or `BIGINT UNSIGNED` based on value range.
- [ ] CAST applied only after verifying source data and target type range.
- [ ] Timestamp casts confirmed whether epoch is seconds or nanoseconds.
- [ ] Used `IS NULL`/`IS NOT NULL`, never `= NULL`.
- [ ] Explicitly decided whether NULL rows should be retained in WHERE.
- [ ] `CASE` includes a separate branch for missing data where needed.
- [ ] `COALESCE` uses only business-valid fallbacks.
- [ ] Checked COUNT behavior against InfluxDB 3 Core documentation.
- [ ] Cross-checked sample rows against ingest sources before publishing dashboards.

## Official Reference Documentation

1. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — SQL types, Arrow mapping, integer ranges, FLOAT/DOUBLE, TIMESTAMP, and INTERVAL.
2. [InfluxDB 3 Core — Cast values to different types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/) — `CAST()`, `::`, converting strings/numbers/booleans/timestamps, and epoch units.
3. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — literals, identifiers, operators, and SQL syntax.
4. [InfluxDB 3 Core — SQL comparison operators](https://docs.influxdata.com/influxdb3/core/reference/sql/operators/comparison/) — comparisons and null-safe operators `IS DISTINCT FROM`.
5. [InfluxDB 3 Core — SQL conditional functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/conditional/) — `COALESCE`, `NULLIF`, `NVL`, and NULL handling.
6. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/) — aggregates, COUNT, and summary operations.
7. [InfluxDB 3 Core — Miscellaneous SQL functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/misc/) — `arrow_cast()` and `arrow_typeof()`.

**Remember:** data types dictate which operations are valid and how precise results are. `CAST()` converts expressions within a query without modifying stored data. NULL means there is no value to evaluate; comparing against NULL yields UNKNOWN, and WHERE keeps only TRUE conditions. Use `IS NULL`, `COALESCE`, `NULLIF`, and CASE to handle missing data deliberately. With InfluxDB 3 Core, pay special attention to COUNT rules and epoch units before interpreting results.
