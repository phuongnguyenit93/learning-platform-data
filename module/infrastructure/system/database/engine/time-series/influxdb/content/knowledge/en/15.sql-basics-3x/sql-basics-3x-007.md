# Math, String Functions, and CASE Expressions

> **Chapter:** SQL Basics (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — understand how to organize and query time-series data for metrics, sensors, and events; distinguish tags, fields, timestamps, and InfluxDB generations; practice collecting with Telegraf, retaining data, and optimizing operations.

## 1. Transforming Data Directly in the SELECT Clause

InfluxDB 3 Core implements SQL on Apache Arrow DataFusion. A measurement is represented as a table; timestamps, tags, and fields appear as columns. Therefore, SQL can compute directly on these columns to produce derived values, display labels, and operational classifications.

For example, an `environment` table has:

| time | site | device | temperature_c | humidity_pct | target_c |
| --- | --- | --- | ---: | ---: | ---: |
| 10:00 | hn | sensor-01 | 31.2 | 72.0 | 28.0 |
| 10:01 | hn | sensor-01 | 29.4 | 65.0 | 28.0 |
| 10:02 | hcm | sensor-08 | 26.1 | 58.0 | 27.0 |

From the same row, you can:

- Convert Celsius to Fahrenheit with an arithmetic expression.
- Compute the deviation from the target temperature.
- Normalize device labels with string functions.
- Use `CASE` to assign alert levels by threshold.
- Use `COALESCE`/`NULLIF` to handle nulls and zero denominators.

These expressions produce **query result columns**. They do not modify fields/tags stored in the database. Persisting derived results as new data requires a separate write workflow.

```mermaid
flowchart TD
    A["Columns: time / tags / fields"] --> B["SELECT expressions"]
    B --> C["Arithmetic + math functions"]
    B --> D["String functions / concatenation"]
    B --> E["CASE / COALESCE / NULLIF"]
    C --> F["Derived columns"]
    D --> F
    E --> F
    F --> G["Result set for dashboard / API / report"]
```

## 2. Data Types and Casting Before Computing

Before applying operators, verify each operand's type. InfluxDB 3 SQL uses SQL/Arrow types; common types include:

| SQL Type | Purpose | Example |
| --- | --- | --- |
| `BIGINT` | 64-bit signed integer | Request count, codes, counters |
| `BIGINT UNSIGNED` | 64-bit unsigned integer | Non-negative count values |
| `DOUBLE` | 64-bit floating-point | Temperature, latency, ratios |
| `FLOAT` | 32-bit floating-point | Measurements when lower precision is acceptable |
| `STRING` / `VARCHAR` / `TEXT` | Character string | Tags host, site, device |
| `BOOLEAN` | True/false | Status flags |
| `TIMESTAMP` | Nanosecond timestamp | `time` column |

InfluxDB stores float fields in 64-bit format; casting to 32-bit `FLOAT` can reduce precision. For metric calculations, typically keep `DOUBLE` to preserve precision. <sup>[1]</sup>

### 2.1. Two Ways to CAST

You can use the standard `CAST(expression AS type)` function or the shorthand `expression::TYPE` syntax:

```sql
SELECT
  CAST('12.75' AS DOUBLE) AS parsed_float,
  '42'::BIGINT AS parsed_integer,
  23.8::STRING AS temperature_text
```

Common examples:

```sql
-- Convert integer to float to compute a ratio
SELECT request_count::DOUBLE AS request_count_float
FROM service_metrics
LIMIT 5;

-- Convert timestamp to epoch nanoseconds
SELECT time::BIGINT AS time_ns
FROM environment
LIMIT 5;

-- Convert numeric tag/field to string for label concatenation
SELECT concat('sensor-', device_id::STRING) AS sensor_label
FROM sensor_status
LIMIT 5;
```

Casting an invalid string to a number can raise a runtime error. Do not assume every string field contains numeric text; filter/validate source data or normalize at ingest.

### 2.2. Choosing Appropriate Literal Types

`10` is an integer literal; `10.0` is a floating-point literal. When computing ratios, use floating-point literals so the expression has the appropriate type:

```sql
SELECT
  requests::DOUBLE / 60.0 AS requests_per_second
FROM service_metrics;
```

If both operands are integers, the result may follow integer division rules. Explicitly use `DOUBLE` when decimal precision is needed and verify the query's return type.

## 3. Arithmetic Operators

InfluxDB 3 Core SQL supports five basic arithmetic operators:

| Operator | Meaning | Example | Result |
| --- | --- | --- | ---: |
| `+` | Addition | `12 + 3` | 15 |
| `-` | Subtraction | `12 - 3` | 9 |
| `*` | Multiplication | `12 * 3` | 36 |
| `/` | Division | `12 / 3` | 4 |
| `%` | Modulo (remainder) | `14 % 5` | 4 |

### 3.1. Computing Derived Values from Metrics

Example converting temperature from Celsius to Fahrenheit and computing deviation from target:

```sql
SELECT
  time,
  site,
  device,
  temperature_c,
  temperature_c * 9.0 / 5.0 + 32.0 AS temperature_f,
  temperature_c - target_c AS target_delta_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
```

Conversion formula:

\[
F = C \times \frac{9}{5} + 32
\]

`temperature_f` is an alias for an expression evaluated at query time; no new field is written into the measurement.

### 3.2. Computing Usage Percentage

Suppose `used_bytes` and `capacity_bytes` are both in bytes:

```sql
SELECT
  time,
  host,
  used_bytes,
  capacity_bytes,
  used_bytes::DOUBLE * 100.0
    / NULLIF(capacity_bytes, 0) AS used_percent
FROM disk_metrics
WHERE time >= now() - INTERVAL '30 minutes'
ORDER BY time DESC;
```

`NULLIF(capacity_bytes, 0)` turns a zero denominator into null to prevent invalid division. When capacity is 0, `used_percent` becomes null; consumers should decide whether to display "unknown" or a configuration error.

### 3.3. Modulo for Cycles and Integer Bucketing

The `%` operator returns the remainder:

```sql
SELECT
  sequence_id,
  sequence_id % 10 AS shard_slot
FROM event_metrics
LIMIT 20;
```

Modulo can be used to create logical buckets or check periodicity. However, this is purely a value calculation; it does not mean InfluxDB physically shards data by the modulo result.

### 3.4. Parentheses and Order of Operations

Use parentheses when a formula contains multiple operations:

```sql
SELECT
  (bytes_sent + bytes_received) * 8.0
    / duration_seconds AS throughput_bps
FROM network_transfer;
```

The formula converts total bytes to bits and divides by seconds. Without parentheses, operator precedence could alter how the expression is evaluated. Explicit formulas help reviewers verify units and logic.

### 3.5. Division by Zero, Nulls, and Overflow

- **Zero denominator:** use `NULLIF(denominator, 0)` or `CASE` to prevent division by zero.
- **Null operand:** arithmetic usually produces null; handle with `COALESCE` if a valid substitute exists.
- **Integer overflow:** adding or multiplying large counters may exceed the `BIGINT` range; cast to `DOUBLE` if floating-point representation and precision are acceptable.
- **Unit mismatch:** a calculation may be syntactically valid yet semantically wrong, such as adding bytes to milliseconds.

Never replace all nulls with 0 automatically. Null may mean the sensor sent no data, whereas 0 is an actual measured or counted value.

## 4. Math Functions

Beyond operators, InfluxDB 3 Core provides math functions. Common ones include:

| Function | Effect | Example |
| --- | --- | --- |
| `abs(x)` | Absolute value | `abs(temp - target)` |
| `round(x)` | Round to nearest integer | `round(temp)` |
| `ceil(x)` | Round up | `ceil(latency_ms)` |
| `floor(x)` | Round down | `floor(temperature_c)` |
| `sqrt(x)` | Square root | `sqrt(variance)` |
| `power(x, y)` / `pow(x, y)` | Exponentiation | `power(voltage, 2)` |
| `ln(x)` | Natural logarithm | `ln(positive_value)` |
| `log10(x)` | Base-10 logarithm | `log10(positive_value)` |
| `signum(x)` | Returns -1 for negative; +1 for 0 or positive | `signum(delta)` |
| `isnan(x)` | Check for NaN | `isnan(metric_value)` |

Example computing absolute deviation and ceiling:

```sql
SELECT
  time,
  host,
  round(abs(cpu_percent - target_percent)) AS deviation_pct,
  ceil(latency_ms) AS latency_ceiling_ms
FROM service_metrics
WHERE time >= now() - INTERVAL '15 minutes';
```

### 4.1. Domain Constraints

- `sqrt(x)` requires a non-negative value.
- `ln(x)` and `log10(x)` require a positive value.
- `acos(x)` and `asin(x)` require inputs in [-1, 1].
- Trigonometric functions expect angles in radians; use `radians(degrees)` or `degrees(radians)` when converting units.

Do not let a few anomalous data points fail a query or yield meaningless results. Use `WHERE`/`CASE` to constrain input domains before invoking functions.

## 5. String Operators and Functions

In InfluxDB 3, tags are typically identifying strings like `host`, `site`, `region`; fields can be descriptive strings like `status`, `firmware_version`, or `event_type`. String functions normalize, concatenate, and extract components from these values.

### 5.1. Concatenating Strings with ||, concat(), and concat_ws()

Three common approaches:

```sql
SELECT
  site || '-' || device AS source_key,
  concat('sensor: ', device) AS label,
  concat_ws(' / ', site, device, region) AS display_name
FROM sensor_status
LIMIT 20;
```

| Expression | Meaning |
| --- | --- |
| `a || '-' || b` | Concatenate strings with the `||` operator |
| `concat(a, b, c)` | Concatenate multiple arguments into one string |
| `concat_ws(' / ', a, b, c)` | Concatenate multiple values with a separator |

If a column can be null, consider `COALESCE` to produce predictable labels:

```sql
SELECT
  concat_ws(
    '/',
    COALESCE(site, 'unknown-site'),
    COALESCE(device, 'unknown-device')
  ) AS source_label
FROM sensor_status;
```

### 5.2. Normalizing Case and Whitespace

```sql
SELECT
  site,
  lower(site) AS site_normalized,
  upper(status) AS status_upper,
  trim(device) AS device_trimmed
FROM sensor_status;
```

- `lower()` converts a string to lowercase.
- `upper()` converts a string to uppercase.
- `trim()` strips leading and trailing whitespace.
- `ltrim()` / `rtrim()` strip only one side.
- `initcap()` capitalizes the first letter of each word.

These transformations apply at query time. If raw tags have `"Hanoi"` and `"hanoi"`, `lower()` can unify grouping/display in query results, though it does not merge or alter the two tag values in storage.

### 5.3. Replacing and Splitting Strings

Example normalizing device names:

```sql
SELECT
  device,
  replace(device, ' ', '_') AS device_key,
  split_part(device, '-', 1) AS device_family,
  split_part(device, '-', 2) AS device_number
FROM sensor_status;
```

Given `gateway-07-east`, `split_part(device, '-', 1)` returns `gateway` and the second part returns `07`. `split_part` indexes parts starting at 1; verify inputs since strings may lack delimiters or segments.

Useful string functions:

| Function | Purpose |
| --- | --- |
| `replace(str, old, new)` | Replace all occurrences of a substring |
| `split_part(str, delimiter, position)` | Split a string and return the segment at position |
| `left(str, n)` / `right(str, n)` | Extract n characters from left/right |
| `length(str)` | Count characters |
| `instr(str, substr)` | Find first occurrence position; 1-based, returns 0 if not found |
| `starts_with(str, prefix)` | Check prefix |
| `ends_with(str, suffix)` | Check suffix |
| `contains(str, search)` | Check substring, case-sensitive |
| `reverse(str)` | Reverse character order |

Example:

```sql
SELECT
  device,
  left(device, 8) AS short_name,
  right(device, 2) AS suffix,
  length(device)::BIGINT AS char_count,
  instr(device, '-')::BIGINT AS first_dash_position
FROM sensor_status;
```

`length()` and `instr()` return 32-bit integers; cast to `BIGINT` when 64-bit integer compatibility with other InfluxDB operations or outputs is needed.

### 5.4. Casting Before String Concatenation

Not all types can be concatenated directly with strings. Cast numbers, booleans, or timestamps to `STRING`:

```sql
SELECT
  concat(
    'temperature=',
    temperature_c::STRING,
    ' C at ',
    time::STRING
  ) AS event_description
FROM environment
LIMIT 10;
```

Use double quotes for identifiers and single quotes for string literals. For example, `"deviceName"` is a column name, whereas `'deviceName'` is a literal string.

### 5.5. Character Length vs. Byte Length

`length(str)` counts characters; `octet_length(str)` counts bytes. For Unicode strings, character count can differ from byte count. When bounding display labels, character count usually applies; when checking payload sizes, byte count may be more relevant.

## 6. CASE: Conditional Classification and Labeling

`CASE` returns a value based on `WHEN` branches. Two common forms:

- **Searched CASE:** each `WHEN` is a boolean condition.
- **Simple CASE:** compares an expression against values in each `WHEN`.

### 6.1. Searched CASE for Alert Thresholds

```sql
SELECT
  time,
  site,
  device,
  temperature_c,
  CASE
    WHEN temperature_c IS NULL THEN 'unknown'
    WHEN temperature_c >= 35.0 THEN 'critical'
    WHEN temperature_c >= 30.0 THEN 'warning'
    ELSE 'normal'
  END AS temperature_status
FROM environment
WHERE time >= now() - INTERVAL '30 minutes'
ORDER BY time DESC;
```

Branches are evaluated top-to-bottom. Once a condition holds, its value is returned and later branches are skipped. Therefore, place the highest thresholds first so broader branches do not shadow them.

If temperature is null, the label is `unknown`. Never default everything to `ELSE 'normal'` without handling null first; otherwise missing data could be misreported as healthy status.

### 6.2. Simple CASE for Status Codes

When classifying one column by exact equality:

```sql
SELECT
  device,
  state_code,
  CASE state_code
    WHEN 0 THEN 'closed'
    WHEN 1 THEN 'open'
    WHEN 2 THEN 'maintenance'
    ELSE 'unknown'
  END AS state_label
FROM door_sensor;
```

This form is concise when every branch tests equality. When you need greater-than/less-than conditions, multi-column checks, or null handling, use searched CASE.

### 6.3. Classifying Across Multiple Conditions

You can combine columns in a condition:

```sql
SELECT
  host,
  cpu_percent,
  memory_percent,
  CASE
    WHEN cpu_percent IS NULL OR memory_percent IS NULL
      THEN 'incomplete'
    WHEN cpu_percent >= 95 OR memory_percent >= 95
      THEN 'critical'
    WHEN cpu_percent >= 80 OR memory_percent >= 80
      THEN 'warning'
    ELSE 'healthy'
  END AS host_health
FROM host_metrics;
```

Branch order expresses priority. The `incomplete` branch comes first so missing data is not misclassified as healthy.

### 6.4. CASE Producing Numeric Values

CASE does not only return strings. It can also output weights or scores:

```sql
SELECT
  device,
  temperature_c,
  CASE
    WHEN temperature_c IS NULL THEN NULL
    WHEN temperature_c >= 35 THEN 3
    WHEN temperature_c >= 30 THEN 2
    WHEN temperature_c >= 27 THEN 1
    ELSE 0
  END AS alert_level
FROM environment;
```

`THEN` and `ELSE` branches must return compatible types so SQL can infer a common result type. Do not mix strings and numbers arbitrarily in the same CASE; return all strings for labels, or all numbers for numeric levels.

### 6.5. CASE Inside Arithmetic Expressions

CASE can guard calculations against zero denominators or apply special rules:

```sql
SELECT
  host,
  bytes_sent,
  duration_seconds,
  CASE
    WHEN duration_seconds IS NULL OR duration_seconds = 0
      THEN NULL
    ELSE bytes_sent::DOUBLE / duration_seconds
  END AS bytes_per_second
FROM network_transfer;
```

Here, throughput is computed only when duration is valid. `NULLIF(duration_seconds, 0)` offers a shorter form, while CASE makes the guard explicit and easy to extend with extra business branches.

## 7. Combining CASE with COALESCE and NULLIF

`CASE` classifies by conditions; `COALESCE` and `NULLIF` are two handy functions for handling nulls in expressions.

### 7.1. COALESCE: Pick the First Non-Null Value

`COALESCE(a, b, c, ...)` returns the first non-null argument. If all arguments are null, the result remains null.

```sql
SELECT
  device,
  COALESCE(display_name, device, 'unknown-device') AS device_label
FROM sensor_status;
```

Argument order matters: if `display_name` is present, use it; if null, fall back to `device`; if both are null, use the default string.

### 7.2. NULLIF: Turn a Specific Value into Null

`NULLIF(a, b)` returns null when `a = b`; otherwise it returns `a`:

```sql
SELECT
  host,
  bytes_sent::DOUBLE / NULLIF(duration_seconds, 0) AS bytes_per_second
FROM network_transfer;
```

If duration equals 0, the denominator becomes null and rate is not computed. This is a concise way to guard against division by zero.

### 7.3. CASE vs. COALESCE

| Tool | Use When | Example |
| --- | --- | --- |
| `CASE` | Multiple conditional branches or threshold comparisons | Classify CPU as healthy/warning/critical |
| `COALESCE` | Selecting the first non-null fallback value | Use display_name, or device if missing |
| `NULLIF` | Treating a sentinel value as null | Avoid dividing when duration is 0 |

Do not replace null with 0 merely so a query outputs a number. If 0 is a genuine value, substitution may make sense; if null represents an offline sensor or missing measurement, preserve an unknown state.

### 7.4. Distinguishing NULL and NaN

`NULL` means missing/unknown in SQL; `NaN` is a special floating-point value. They are not equivalent:

- `COALESCE(value, 0.0)` handles null, not NaN.
- `isnan(value)` checks whether a value is NaN.
- `nanvl(value, fallback)` returns value if not NaN, or fallback if NaN.

Example:

```sql
SELECT
  metric_value,
  CASE
    WHEN metric_value IS NULL THEN 'missing'
    WHEN isnan(metric_value) THEN 'not-a-number'
    ELSE 'numeric'
  END AS value_quality,
  nanvl(metric_value, 0.0) AS nan_replaced
FROM derived_metrics;
```

Use numeric fallbacks only when business rules allow them. Replacing NaN with 0 can cause dashboards and alerts to evaluate the metric as a valid zero measurement.

## 8. Combined Example: Computing Metrics and Assigning Alert Levels

Suppose `host_metrics` contains `cpu_percent`, `memory_percent`, `requests`, `duration_seconds`, `host`, and `region`. One query can compute derived metrics, normalize labels, and classify health:

```sql
SELECT
  time,
  host,
  region,
  cpu_percent,
  memory_percent,
  requests,
  CASE
    WHEN cpu_percent IS NULL OR memory_percent IS NULL
      THEN 'unknown'
    WHEN cpu_percent >= 95 OR memory_percent >= 95
      THEN 'critical'
    WHEN cpu_percent >= 80 OR memory_percent >= 80
      THEN 'warning'
    ELSE 'healthy'
  END AS health_status,
  abs(cpu_percent - 70.0) AS cpu_distance_from_target,
  requests::DOUBLE
    / NULLIF(duration_seconds, 0) AS requests_per_second,
  concat_ws('/', region, host) AS host_label
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 500;
```

Output:

- `health_status` is a threshold-based classification label.
- `cpu_distance_from_target` is the absolute deviation from an illustrative 70% target.
- `requests_per_second` avoids division by zero; invalid duration returns null.
- `host_label` builds a combined region/host label for dashboards.

The numbers 70, 80, and 95 are illustrative thresholds only. Production systems must derive thresholds from SLO requirements, baselines, and operational policies. SQL does not know what CPU level is abnormal for every workload.

### 8.1. Generating Labels from Device States

```sql
SELECT
  time,
  device,
  state_code,
  CASE state_code
    WHEN 0 THEN 'stopped'
    WHEN 1 THEN 'running'
    WHEN 2 THEN 'maintenance'
    ELSE 'unknown'
  END AS state_label,
  concat(
    COALESCE(site, 'no-site'),
    ':',
    COALESCE(device, 'no-device'),
    ' [',
    COALESCE(state_code::STRING, 'null'),
    ']'
  ) AS status_message
FROM device_state
WHERE time >= now() - INTERVAL '1 day'
ORDER BY time DESC;
```

This query retains the raw state and adds two derived columns. If downstream consumers filter by state code, continue filtering on the numeric `state_code` column rather than comparing the `state_label` text.

## 9. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Cannot add or divide two columns | Operands have incompatible types | Use deliberate `CAST` or `::DOUBLE`/`::BIGINT` |
| Ratio result lacks decimal places | Evaluated with integer division | Cast at least one operand to `DOUBLE` |
| Query errors when duration is 0 | Division with zero denominator | Use `NULLIF(duration, 0)` or `CASE` |
| Null result despite existing data | One operand in expression is null | Inspect columns; use `COALESCE` only when a valid default exists |
| NaN remains after COALESCE | NaN is not null | Use `isnan()` or `nanvl()` |
| CASE always returns warning label | Low-threshold branch placed before high-threshold branch | Order conditions from highest priority down |
| CASE fails with inconsistent return types | THEN/ELSE branches return incompatible types | Standardize all branches to a single compatible type |
| String concatenation type error | Concatenating number or timestamp directly with string | Cast with `::STRING` |
| Labels have inconsistent casing | Source values differ in casing | Use `lower()` or `upper()` in expressions |
| split_part returns empty or unexpected text | String missing delimiter or segment | Check `instr()`, `starts_with()`, or source schema |
| Alias unusable inside same SELECT expression | Aliases apply to output projection, not reusable variables | Repeat the expression or split with a subquery/CTE |
| Column name matches keyword or wrong case | Identifier needs quoting | Use double quotes for identifiers; single quotes for string literals |

## 10. Self-Check Exercises with Answers

**Question 1.** Write an expression converting 25°C to Fahrenheit.  
**Answer:** `25 * 9.0 / 5.0 + 32.0`, resulting in 77°F.

**Question 2.** Why cast `requests` to `DOUBLE` when dividing by duration?  
**Answer:** So the calculation yields a fractional rate instead of being constrained by integer division.

**Question 3.** Which function turns a zero denominator into null?  
**Answer:** `NULLIF(denominator, 0)`.

**Question 4.** What does `COALESCE(a, b, 'unknown')` return if `a` is null and `b` is `'sensor-01'`?  
**Answer:** `'sensor-01'`, as it is the first non-null argument.

**Question 5.** Write a CASE classifying latency: null is unknown, >= 500 ms is critical, >= 200 ms is warning, otherwise normal.  
**Answer:**

```sql
CASE
  WHEN latency_ms IS NULL THEN 'unknown'
  WHEN latency_ms >= 500 THEN 'critical'
  WHEN latency_ms >= 200 THEN 'warning'
  ELSE 'normal'
END
```

**Question 6.** Which form is `CASE state_code WHEN 1 THEN 'running' ...`?  
**Answer:** Simple CASE, because it compares one expression against specific values.

**Question 7.** How does `length(device)` differ from `octet_length(device)`?  
**Answer:** `length` counts characters; `octet_length` counts bytes.

**Question 8.** Does `COALESCE(value, 0.0)` replace NaN with 0?  
**Answer:** No. COALESCE handles null; use `nanvl()` or `isnan()` for NaN.

**Question 9.** Which function joins site and device with a slash?  
**Answer:** `concat_ws('/', site, device)` or `site || '/' || device` if both operands are non-null.

**Question 10.** Can a CASE return a number in THEN and a string in ELSE?  
**Answer:** You should not. Branches must have compatible result types; split into two expressions if both a label and a numeric code are needed.

## 11. Pre-Dashboard Expression Checklist

- [ ] Verified types of each column and literal before adding, multiplying, or dividing.
- [ ] Used `DOUBLE` for ratios needing decimals; avoided casts that lose precision.
- [ ] Checked measurement units of operands, e.g., bytes/second, Celsius/Fahrenheit, milliseconds/second.
- [ ] Used `NULLIF()` or `CASE` whenever a denominator can be 0.
- [ ] Distinguished null from 0 and NaN; substituted only with explicit business rules.
- [ ] Ordered `CASE` branches by priority, typically from most severe threshold down.
- [ ] Kept return types compatible across all `THEN`/`ELSE` branches.
- [ ] Cast numbers/timestamps to `STRING` before concatenating labels.
- [ ] Used `lower()`/`upper()` to normalize casing when needed without confusing it with altering stored tags.
- [ ] Used `length()` for character count and `octet_length()` for byte count.
- [ ] Gave derived columns clear aliases; did not assume aliases can be referenced inside other expressions in the same SELECT.
- [ ] Tested expressions on real data including null, zero, empty strings, boundary values, and anomalous types.
- [ ] Persisted derived data only via a separate write workflow; SELECT expressions do not update measurements.

## 12. Support Scope and Reference Documentation

Examples in this lesson target **InfluxDB 3 Core SQL**. InfluxDB 3 Core uses Apache Arrow DataFusion SQL; do not assume every function or syntax available in PostgreSQL or another SQL engine is supported identically.

Function lists and behaviors may vary across InfluxDB 3 products and services (Core, Enterprise, Cloud Serverless, Cloud Dedicated). During deployment, check the documentation page for your exact product and test expressions against the same server version. Functions sharing a name across SQL engines may also differ in argument count, return type, or null handling.

### Official Documentation

1. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): operators, CASE/COALESCE/NULLIF conditional expressions, syntax, and identifier/literal rules.
2. [InfluxDB 3 Core — SQL arithmetic operators](https://docs.influxdata.com/influxdb3/core/reference/sql/operators/arithmetic/): addition, subtraction, multiplication, division, and modulo.
3. [InfluxDB 3 Core — SQL math functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/math/): abs, round, ceil, floor, sqrt, power, log, isnan, and math functions.
4. [InfluxDB 3 Core — SQL string functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/string/): concat, concat_ws, lower, upper, trim, replace, split_part, length, and string functions.
5. [InfluxDB 3 Core — SQL conditional functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/conditional/): COALESCE, NULLIF, NVL, GREATEST, LEAST, and null handling.
6. [InfluxDB 3 Core — Cast values to different data types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/): CAST, `::` syntax, numeric and string types.
7. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): SQL/Arrow types, BIGINT, DOUBLE, STRING, BOOLEAN, and TIMESTAMP.

**Remember:** Arithmetic operators compute derived values; string functions normalize and build labels; CASE classifies by conditions. CAST controls types, while COALESCE/NULLIF handle nulls and special denominators. Keep units, data types, and missing-value semantics accurate; expressions in SELECT only transform query outputs and never modify underlying data in InfluxDB.
