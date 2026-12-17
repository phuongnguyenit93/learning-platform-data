# Floating-Point Precision, Type Casting, and Unit Conversion

> **Chapter:** Data Correctness  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Preserving numeric meaning from InfluxDB ingestion through querying and display. The lesson focuses on floating-point representation error, integer/float selection, type casting in InfluxQL, Flux, and InfluxDB 3 SQL, and unit conversion for metrics, sensors, and events.

## 1. Why Can a Syntactically Valid Number Still Be Wrong?

A temperature sensor sends 23.7 °C, and a dashboard displays 74.66 °F. An API logs latency as 1,250 ms, and a report intends to show 1.25 seconds. An energy meter sends 1250 Wh, yet the dashboard labels it kWh. Every value may be a valid number, yet if the system confuses units or casts types improperly, business results become wrong.

Three distinct categories of issues must be separated:

1. **Floating-point representation error:** a decimal number like 0.1 typically has no finite binary representation. Floating-point arithmetic can introduce tiny rounding discrepancies.
2. **Type casting:** converting float to integer can drop the fractional part; converting DOUBLE to FLOAT reduces precision; converting large numbers to smaller types can lose data or overflow representation bounds.
3. **Unit conversion:** multiplying/dividing by the wrong factor, confusing SI decimal units with binary units, or converting multiple times can corrupt values even when data types are completely valid.

In InfluxDB, correctness begins at the schema and line protocol. Afterward, the query engine may cast types, compute expressions, and convert units. If a field is written with the wrong type or unit, a syntactically valid SQL query cannot automatically infer the true meaning of the figure.

After this lesson, learners will be able to:

- Explain why FLOAT/DOUBLE cannot represent every decimal fraction exactly.
- Choose integer, unsigned integer, or float based on data nature.
- Recognize the consequences of converting among FLOAT32, DOUBLE, BIGINT, and BIGINT UNSIGNED.
- Cast types deliberately in SQL, Flux, and InfluxQL.
- Distinguish casting from rounding and unit conversion.
- Convert temperature, duration, storage size, pressure, and energy using exact factors.
- Detect errors caused by integer division, overflow, truncation, unit mismatch, and timestamp precision.
- Design consistent field names and unit conventions across Telegraf, applications, InfluxDB, and dashboards.
- Verify data using acceptable tolerances, reference samples, and reverse conversions.

## 2. Integers and Floating-Point Numbers in Time-Series Data

### 2.1. Choose Types Based on the Nature of the Quantity

Not every number should be stored as a float. Determine whether a quantity is a discrete count, a continuous measurement, or a fixed-unit value.

| Quantity | Example | Usually Suitable Type | Reason |
| --- | --- | --- | --- |
| Request count | 1250 requests | Integer | Whole count, no half-requests |
| Byte count | 1048576 bytes | Integer/unsigned | Base unit is integer |
| Errors in interval | 3 errors | Integer | Discrete quantity |
| Temperature | 23.7 °C | Float | Has fractional part |
| Latency | 12.45 ms | Float or integer in smaller unit | Depends on source resolution |
| Voltage | 3.302 V | Float | Continuous measured quantity |
| Incremental energy | 0.125 kWh | Float or integer Wh | Chosen by resolution and convention |
| Money or exact balances | 12345 cents | Scaled integer | Avoids binary floating-point rounding error |

Storage types must cover the required value range and resolution. Do not choose float merely because data "looks numeric"; counts, IDs, or exact byte quantities typically require exact unit preservation.

### 2.2. How Line Protocol Interprets Numbers

Line protocol uses suffixes to distinguish integer types:

~~~text
sensor_readings,device=s-17 temperature_c=23.7
system_metrics,host=node-01 request_count=1250i
system_metrics,host=node-01 bytes_sent=1048576u
~~~

In line protocol:

- Numbers without a suffix such as `23.7` or `1250` are parsed as float.
- Suffix `i` denotes a 64-bit signed integer.
- Suffix `u` denotes a 64-bit unsigned integer in versions supporting unsigned.
- String values must be enclosed in double quotes.
- Tag values are always strings, even when their contents look numeric.

For example, `request_count=1250` is float; `request_count=1250i` is integer. These two forms are not type-equivalent. For count data, write the integer suffix to avoid needlessly turning counts into floats.

Traditional InfluxDB OSS 1.x line protocol supports float, signed integer, string, and boolean. OSS 2.x and InfluxDB 3 Core added unsigned integer in line protocol. Verify the target version before sending the `u` suffix.

### 2.3. Numeric Tags Are Still Strings

Example:

~~~text
machine_metrics,device=m-01,plant_id=42 temperature_c=23.7
~~~

`plant_id=42` is a string tag value, not an integer field. You cannot use a tag as a measured quantity for SUM or AVG. If a value must be used in arithmetic, record it as a field with an appropriate numeric type; reserve tags for filtering, grouping, and series identification.

### 2.4. Check Types Before Changing Schemas

If a field was initially written as integer and the application begins sending float, the server may reject writes or produce differences depending on engine/shard. Never change the type of an existing field with data merely by switching `125i` to `125.5`.

A safe migration path usually involves:
1. Identifying the current type and InfluxDB version.
2. Choosing the target type and conversion rules.
3. Writing to a new field whose name reflects the new schema/unit, e.g., `duration_ms_float` or `energy_wh`.
4. Validating new data with queries.
5. Switching consumers/dashboards after reconciliation.
6. Retiring the old field only under proper migration and retention procedures.

Casting in a query does not rewrite stored raw data.

## 3. Floating-Point Representation Error

### 3.1. Why Is 0.1 Not Stored Exactly?

Computers typically represent floating-point numbers using IEEE-754. A decimal fraction has a finite binary representation only if its reduced denominator contains solely factors of 2. Numbers like 0.5 or 0.25 are represented exactly; 0.1 or 0.2 have infinitely repeating binary bit patterns and must be rounded to the nearest storable value.

Consequently, the calculation:

~~~text
0.1 + 0.2
~~~

can display near `0.30000000000000004` instead of exact decimal `0.3`. This tiny discrepancy is not necessarily an InfluxDB bug; it is a property of binary floating-point arithmetic.

### 3.2. How Do FLOAT32 and FLOAT64 Differ?

| Type | Width | Approximate Significant Digits | Use When |
| --- | ---: | ---: | --- |
| FLOAT / FLOAT32 | 32 bits | ~7 digits | Data does not require high precision |
| DOUBLE / FLOAT64 | 64 bits | ~15–16 digits | Most floating-point measurements and calculations |
| BIGINT / INT64 | 64 bits | Exact integers in signed range | Integer counters, scaled integer values |
| BIGINT UNSIGNED / UINT64 | 64 bits | Exact non-negative integers in unsigned range | Non-negative counters that may exceed signed range |

In InfluxDB 3 Core SQL, `FLOAT` is 32-bit and `DOUBLE` is 64-bit. An important detail: float field values are stored internally by InfluxDB as FLOAT64; casting to SQL `FLOAT` narrows query output to 32-bit and can lose precision. Do not assume `FLOAT` in SQL Core is an alias for double precision as in some other database engines.

### 3.3. Significant Digits Are Not Decimal Places

A number can be very large or very small yet still have a specific number of significant digits:

- `1234567.0` has seven significant digits.
- `0.0001234567` also has seven significant digits.
- `1234567890123456` has 16 significant digits.

FLOAT32 holds roughly 7 significant digits; DOUBLE holds roughly 15–16. Casting a value with 12 significant digits to FLOAT32 can drop lower digits, even if there are few digits after the decimal point.

### 3.4. Absolute Error and Relative Error

- **Absolute error:** `|computed value - reference value|`.
- **Relative error:** absolute error divided by magnitude of reference value (when reference value is non-zero).

For example, a sensor reference is 100.0 and a query returns 100.0001:
- Absolute error is 0.0001.
- Relative error is 0.0001 / 100 = 0.000001, or 0.0001%.

With the same absolute error of 0.0001 against a reference of 0.001, relative error is far larger. When defining tolerances, account for both magnitude and required instrument accuracy.

### 3.5. Error Can Accumulate Across Operations

When summing millions of float values, each addition can round intermediate results. The final sum may differ slightly from the ideal mathematical sum. Results can also depend on summation order and parallel engine execution.

For metrics, tiny discrepancies are usually acceptable if within business tolerance. For balances, currency, inventory quantities, or counters requiring exactness, store in the smallest integer unit or use fixed-point modeling instead of relying on floats.

## 4. Preserving Exact Counts and Quantities Requiring Precision

### 4.1. Use Integers for Counts

Line protocol:

~~~text
api_metrics,service=checkout request_count=1250i,error_count=3i
~~~

SQL Core query:

~~~sql
SELECT
    SUM(request_count) AS total_requests,
    SUM(error_count) AS total_errors
FROM api_metrics
WHERE time >= now() - INTERVAL '1 hour';
~~~

Counts are stored as integers to avoid floating-point representation. Before using `SUM`, verify the total range will not exceed integer type limits.

### 4.2. Use Scaled Integers for Decimals Requiring Exactness

If a value requires precision to 0.01 units, store an integer in the smallest unit:

- 123.45 units stored as 12345 centi-units.
- 12.345 kWh can be stored as 12345 Wh if source resolution is 1 Wh.
- 3.275 V can be stored as 3275 mV if resolution is 1 mV.

Field names must reflect the stored unit, such as `price_cents`, `energy_wh`, or `voltage_mv`. On display, divide by the scale factor in the query or application layer.

Example:

~~~sql
SELECT
    SUM(energy_wh)::DOUBLE / 1000.0 AS energy_kwh
FROM meter_samples
WHERE time >= now() - INTERVAL '24 hours';
~~~

This keeps summation in integer Wh units, then converts to kWh on read. Choose a scale that avoids exceeding BIGINT bounds and does not claim higher precision than the device actually provides.

### 4.3. Integer and Unsigned Bounds

Signed 64-bit spans -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807. Unsigned 64-bit spans 0 to 18,446,744,073,709,551,615.

Never cast an unsigned number larger than signed maximum to signed BIGINT without checking. Likewise, the sum of multiple individually valid values can still exceed the result type's limit.

When handling byte counters, packet counters, or sequence numbers, verify:
- Maximum value per point.
- Growth rate and accumulation period.
- Whether resets or rollovers can occur.
- Result type of `SUM`.
- How downstream systems read unsigned numbers.

## 5. Type Casting in InfluxDB 3 Core SQL

### 5.1. Two Ways to Write CAST

SQL Core supports the `CAST()` function and the `::` shorthand syntax:

~~~sql
SELECT
    CAST(1234.5 AS BIGINT) AS integer_value,
    1234.5::BIGINT AS integer_value_short,
    CAST('1234.5' AS DOUBLE) AS double_value,
    '1234.5'::DOUBLE AS double_value_short;
~~~

Use `CAST(expression AS type)` for readability; use `expression::type` for concise queries. Both express query-time casting and do not change types stored on disk.

### 5.2. Converting Integer to DOUBLE

~~~sql
SELECT
    request_count,
    request_count::DOUBLE AS request_count_double
FROM api_metrics
WHERE time >= now() - INTERVAL '15 minutes';
~~~

Casting integer to DOUBLE is useful when dividing for ratios or performing decimal arithmetic. However, DOUBLE represents all integers exactly only up to 2^53; larger integers may lose single-unit distinguishability when converted to double.

### 5.3. Converting DOUBLE to FLOAT

~~~sql
SELECT
    voltage::DOUBLE AS voltage_double,
    voltage::FLOAT AS voltage_float
FROM sensor_readings
WHERE time >= now() - INTERVAL '10 minutes';
~~~

`FLOAT` in SQL Core is 32-bit. Values with more than roughly seven significant digits can be rounded when cast. Use only if downstream systems require FLOAT32 or accept lower precision; do not cast every field to FLOAT merely to unify types.

### 5.4. Converting FLOAT/DOUBLE to BIGINT Truncates Fractional Parts

~~~sql
SELECT
    12.99::BIGINT AS positive_truncated,
    (-12.99)::BIGINT AS negative_truncated;
~~~

Casting float to integer in SQL Core **truncates** the fractional part rather than rounding to the nearest integer. Thus 12.99 becomes 12; -12.99 becomes -12.

If business logic requires rounding, apply explicit rounding rules prior to casting. Do not use casting as a rounding method.

### 5.5. Converting Numeric Strings to DOUBLE

~~~sql
SELECT
    CAST('23.75' AS DOUBLE) AS temperature_value,
    CAST('1.25E+3' AS DOUBLE) AS scientific_value;
~~~

Core supports casting valid numeric string representations to DOUBLE, including scientific notation. Non-numeric strings like `'23.75 C'` are not clean numeric data. Standardize units and decimal separators at ingestion; do not mix unit characters into numeric fields.

### 5.6. Converting Timestamps to Integer

In SQL Core, casting the `time` column to BIGINT returns the Unix epoch in nanoseconds:

~~~sql
SELECT
    time,
    time::BIGINT AS epoch_nanoseconds
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 minute'
LIMIT 5;
~~~

If epoch seconds are needed:

~~~sql
SELECT
    time::BIGINT::DOUBLE / 1000000000.0 AS epoch_seconds
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 minute'
LIMIT 5;
~~~

Do not confuse epoch nanoseconds with milliseconds or seconds. A timestamp with many digits does not self-identify its unit; write-time precision and data types must be documented explicitly.

## 6. Type Casting in Flux and InfluxQL

### 6.1. Flux: toFloat(), toInt(), and toUInt()

In InfluxDB OSS 2.x Flux, `toFloat()`, `toInt()`, and `toUInt()` cast the `_value` column.

Example converting duration to float before dividing:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 1000.0
    }))
~~~

`toInt()` and `toUInt()` truncate fractional parts when converting from float. For example, 12.99 becomes 12; -12.99 becomes -12 with `toInt()`. `toUInt()` is suitable only for non-negative data; never use it to convert negative numbers to unsigned.

These functions operate on `_value`. To convert another column, use `map()` and the appropriate scalar conversion function; verify the output schema so tags or timestamps are not unintentionally converted.

### 6.2. InfluxQL: Numeric Casting with ::

InfluxQL supports casting numeric fields between float and integer in TSM versions:

~~~sql
SELECT "water_level"::float
FROM "h2o_feet"
WHERE time > now() - 1h;
~~~

~~~sql
SELECT "water_level"::integer
FROM "h2o_feet"
WHERE time > now() - 1h;
~~~

InfluxQL casting has a narrower scope than SQL Core. Do not assume SQL syntax like `CAST(value AS DOUBLE)` can be copied verbatim into InfluxQL. In InfluxDB 3, InfluxQL also has its own casting contract: numeric fields can be cast to other numeric types; float to integer/unsigned truncates rather than rounds.

### 6.3. Casting Does Not Fix Written Data Types

There are three distinct layers:

- **Write-time type:** field type declared by line protocol.
- **Query-time cast:** expression type returned in query output.
- **Display formatting:** decimal places shown by a dashboard or client.

If a query casts integer to float, stored data remains integer. If a dashboard displays two decimal places, that does not mean stored values carry two-decimal precision. Keep write type, calculation type, and display formatting clearly separated.

## 7. Division, Overflow, and Casting Order

### 7.1. Do Not Rely on Integer Division to Produce Ratios

When computing ratios, cast to DOUBLE before dividing and use decimal literals:

~~~sql
SELECT
    request_errors::DOUBLE / request_total::DOUBLE AS error_ratio
FROM service_summary;
~~~

For example, 1 divided by 4 expects 0.25. If evaluated under integer arithmetic, the fractional part can be lost. Explicit casting clarifies ratio intent in the query.

Multiply by 100 to produce percentages:

~~~sql
SELECT
    100.0 * request_errors::DOUBLE /
    NULLIF(request_total::DOUBLE, 0.0) AS error_percent
FROM service_summary;
~~~

`NULLIF(..., 0)` prevents division by zero. Returning NULL when the denominator is 0 is preferable to producing a meaningless ratio.

### 7.2. Cast Before Multiplying If Integer Multiplication Can Overflow

Suppose `bytes_sent` is BIGINT and needs converting to bits:

~~~sql
SELECT
    bytes_sent::DOUBLE * 8.0 AS bits_sent
FROM network_metrics;
~~~

Cast operands before multiplying so the expression evaluates in DOUBLE. If integer multiplication happens first and casting afterward, the intermediate value could overflow integer bounds.

However, DOUBLE no longer represents every integer above 2^53 exactly. When absolute exactness is needed, keep integer arithmetic within safe bounds or scale/divide using a controlled integer design; do not view DOUBLE as a cure-all for every overflow.

### 7.3. Early Type Conversion Can Distort Aggregations

If a field is an integer count, keep integer through `SUM` while the result type still fits. Convert to DOUBLE only when ratios or decimal calculations are required.

If you cast each point from DOUBLE to BIGINT before `SUM`, fractional parts are truncated per point. For example, three points 0.9 + 0.9 + 0.9:
- SUM raw float = 2.7.
- Cast each point to integer then SUM = 0 + 0 + 0 = 0.
- SUM first then cast = 2.

These three results reflect three different processing rules. Choose operation order based on business logic, not syntactic convenience.

## 8. Unit Conversion: Standardize Before Comparing

### 8.1. Every Field Must Have an Explicit Unit

Name fields with unit suffixes or document external schema metadata:

| Field Name | Unit | Meaning |
| --- | --- | --- |
| `temperature_c` | °C | Temperature in Celsius |
| `temperature_f` | °F | Temperature in Fahrenheit |
| `duration_ms` | ms | Latency in milliseconds |
| `duration_s` | s | Latency in seconds |
| `bytes_sent` | byte | Size in bytes |
| `memory_mib` | MiB | Size in 2^20 bytes |
| `pressure_kpa` | kPa | Pressure in kilopascals |
| `energy_wh` | Wh | Energy in watt-hours |
| `energy_kwh` | kWh | Energy in kilowatt-hours |
| `voltage_mv` | mV | Voltage in millivolts |

Do not write the same field sometimes in milliseconds and sometimes in seconds. One field name must carry one consistent meaning and unit. If changing storage units, introduce a new field or an explicit migration.

### 8.2. Choose a Canonical Unit

In multi-source systems, pick one canonical unit per quantity, such as:
- Temperature: °C.
- Processing duration: ms or ns depending on resolution.
- Storage/data size: byte.
- Pressure: Pa or kPa.
- Energy: Wh or J per business convention.

Standardize at a single accountable boundary, usually the collector/ingestion layer or a shared query layer. Avoid letting every dashboard apply its own custom conversion formula; that creates multiple interpretations for the same field.

### 8.3. Time Conversions

| From | To | Formula |
| --- | --- | --- |
| Millisecond | Second | ms / 1,000 |
| Microsecond | Second | µs / 1,000,000 |
| Nanosecond | Second | ns / 1,000,000,000 |
| Second | Millisecond | s × 1,000 |
| Minute | Second | min × 60 |
| Hour | Second | h × 3,600 |

SQL Core example:

~~~sql
SELECT
    duration_ms::DOUBLE / 1000.0 AS duration_s,
    duration_ms::DOUBLE AS duration_ms_original
FROM http_requests
WHERE time >= now() - INTERVAL '15 minutes';
~~~

If the source writes duration in microseconds, divide by 1,000,000 instead of 1,000. Do not guess units solely from column names; verify the producer's data contract.

### 8.4. Temperature Conversions

Celsius to Fahrenheit:

\[
°F = (°C \times 9/5) + 32
\]

Celsius to Kelvin:

\[
K = °C + 273.15
\]

SQL Core:

~~~sql
SELECT
    temperature_c,
    temperature_c::DOUBLE * 9.0 / 5.0 + 32.0 AS temperature_f,
    temperature_c::DOUBLE + 273.15 AS temperature_k
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour';
~~~

Do not convert Celsius to Fahrenheit merely by multiplying by 9/5; you must add 32. Do not treat temperature conversion as a simple proportional scale because Celsius and Fahrenheit have an offset.

### 8.5. Pressure Conversions

| From | To | Factor |
| --- | --- | ---: |
| kPa | Pa | × 1,000 |
| bar | Pa | × 100,000 |
| hPa | Pa | × 100 |
| psi | Pa | × 6,894.757293 |

Example:

~~~sql
SELECT
    pressure_kpa,
    pressure_kpa::DOUBLE * 1000.0 AS pressure_pa
FROM pressure_sensors;
~~~

For psi, use a conversion factor matching sensor accuracy and system standards. Do not record unitless `pressure` if multiple sources may send different units.

### 8.6. Storage Size Conversions

Distinguish decimal and binary prefixes:

| Unit | Bytes |
| --- | ---: |
| kB | 1,000 |
| MB | 1,000,000 |
| GB | 1,000,000,000 |
| KiB | 1,024 |
| MiB | 1,048,576 |
| GiB | 1,073,741,824 |

Converting bytes to MiB:

~~~sql
SELECT
    bytes_sent::DOUBLE / 1048576.0 AS mebibytes_sent
FROM network_metrics;
~~~

Do not use 1,000,000 if the dashboard labels it MiB. MB and MiB are different; labels must match the divisor used.

### 8.7. Energy Conversions

| From | To | Formula |
| --- | --- | --- |
| Wh | kWh | Wh / 1,000 |
| kWh | Wh | kWh × 1,000 |
| J | Wh | J / 3,600 |
| kWh | J | kWh × 3,600,000 |

SQL Core:

~~~sql
SELECT
    energy_wh::DOUBLE / 1000.0 AS energy_kwh
FROM energy_intervals;
~~~

Distinguish energy (Wh/kWh) from power (W/kW). Power is the rate of energy transfer; never convert W to kWh using a fixed factor without knowing the time duration. For average power P (kW) sustained over t hours, energy is P × t (kWh).

## 9. Avoiding Timestamp Unit and Precision Confusion on Write

Timestamps in line protocol are Unix epochs in the declared precision. The default is usually nanoseconds. An integer timestamp can represent the exact same instant across different units:

| Precision | Illustrative Value for 2026-12-07T08:00:00Z |
| --- | ---: |
| Seconds | 1796630400 |
| Milliseconds | 1796630400000 |
| Microseconds | 1796630400000000 |
| Nanoseconds | 1796630400000000000 |

If millisecond timestamps are sent while declaring nanosecond precision, points land far in the wrong era. This is not a floating-point error; it is a timestamp unit mismatch.

When writing via the HTTP API, declare precision matching the payload. Do not cast nanosecond timestamps to DOUBLE for arithmetic if single-nanosecond precision must be preserved; DOUBLE cannot distinguish every integer in this large range. Use 64-bit integers to hold epoch nanoseconds and convert to DOUBLE seconds only for display or approximation.

## 10. Conversions in Flux and InfluxQL

### 10.1. Flux: Converting duration_ms to Seconds

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 1000.0
    }))
~~~

The pipeline preserves timestamps and tags, replacing only `_value` with seconds. Label the original field and unit in the query/dashboard so readers do not mistake the converted result for milliseconds.

### 10.2. InfluxQL: Converting Numeric Fields in SELECT

Example computing duration in seconds:

~~~sql
SELECT "duration_ms" / 1000.0 AS "duration_s"
FROM "http_requests"
WHERE time > now() - 1h;
~~~

InfluxQL supports arithmetic operators on numeric fields. For casting, use InfluxQL syntax like `"field"::float` or `"field"::integer` when specifying numeric types. Do not use SQL Core syntax `CAST(... AS DOUBLE)` inside an InfluxQL query.

### 10.3. SQL Core: Expressions with Unit Aliases

~~~sql
SELECT
    time,
    duration_ms::DOUBLE / 1000.0 AS duration_s,
    bytes_sent::DOUBLE / 1048576.0 AS mebibytes_sent,
    temperature_c::DOUBLE * 9.0 / 5.0 + 32.0 AS temperature_f
FROM http_sensor_metrics
WHERE time >= now() - INTERVAL '1 hour';
~~~

Aliases describe output units. This prevents downstream consumers from confusing a converted column with the raw field.

## 11. Rounding, Formatting, and Tolerance

### 11.1. Round Only at Needed Boundaries

You may need to round 23.74 °C to 23.7 °C for display or report energy to 2 decimal places. However, do not round individual samples prematurely if downstream steps require higher precision.

For example, three values 0.146, 0.146, and 0.146:
- Round each sample to one decimal place first: 0.1 + 0.1 + 0.1 = 0.3.
- Sum first then round: 0.438 rounded to one decimal place = 0.4.

Results differ due to rounding order. Establish rounding policy at the business level and apply it consistently. Retain raw values if investigation or recomputation is needed.

### 11.2. Do Not Compare Floats with Exact Equality

When validating floating-point calculations, use a tolerance:

~~~sql
SELECT
    ABS(measured_value - expected_value) <= 0.0001 AS within_tolerance
FROM validation_samples;
~~~

The 0.0001 threshold is only an example. Tolerance must reflect:
- Instrument accuracy.
- Units and value range.
- Business error margins.
- Conversion and algorithmic rounding error.
- Reporting or SLO requirements.

When comparing near 0, use absolute tolerance; when comparing very large values, relative tolerance may also be needed.

### 11.3. Keep Raw and Derived Values Separate

If both source and converted values must be stored, use separate fields:
- `temperature_c` — canonical value.
- `temperature_f` — converted value.
- `duration_ms` — source value.
- `duration_s` — converted value.

Do not overwrite source data with a converted number without changing the field name or schema version. Store both only when there is a clear usage reason; otherwise keep one canonical field and compute conversions at query time to avoid out-of-sync duplicates.

## 12. Controlling Correctness at Ingestion Boundaries

### 12.1. Data Contract for Each Field

For every field, document:

| Attribute | Example |
| --- | --- |
| Name | `temperature_c` |
| Type | float64 |
| Unit | degree Celsius |
| Valid range | -40 to 125 |
| Source resolution | 0.1 °C |
| Cadence | 10 seconds |
| Missing rule | Do not write a point if sensor has no sample |
| Conversion rule | Convert to °F only at presentation |

This contract keeps producers, Telegraf, InfluxDB, queries, and dashboards aligned on one definition.

### 12.2. Validate Data Before Writing

At the collector or application:
- Verify the numeric type parses cleanly.
- Check values fall within physically plausible bounds.
- Confirm the source unit is defined.
- Do not strip unit suffixes from strings arbitrarily to convert them to numbers.
- Detect NaN or Infinity if downstream systems do not support/accept them.
- Emit separate logs or metrics on conversion failure.

Never replace bad data with 0 automatically. Preserve explicit missing/invalid states so statistics are not skewed.

### 12.3. Changing Field Types Requires Deliberate Migration

InfluxDB OSS 1.x/2.x TSM enforces field types per shard; a field generally cannot arbitrarily take multiple types within the same shard. InfluxDB 3 has its own SQL/Arrow type model and requires verifying schemas with `SHOW COLUMNS` or running-version docs.

When switching from integer to float, or changing units from ms to s:
1. Create a new field or versioned measurement/table.
2. Write new data with the finalized type and unit.
3. Reconcile the same time range between old and new fields.
4. Migrate dashboards, alerts, and consumers.
5. Document the migration mapping and cutover timestamp.

Casting in `SELECT` is not a migration and does not alter history.

## 13. Differences Matrix Across InfluxDB Generations

| Product | Write Numeric Types | Query-Time Casting | Notes |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | Float by default, signed integer with `i` suffix | InfluxQL casts between float and integer | Field types are shard-scoped; unsigned is not a traditional line protocol type |
| InfluxDB OSS 2.x | Float, signed integer `i`, unsigned integer `u` | Flux `toFloat()`, `toInt()`, `toUInt()`; InfluxQL via v1 compatibility API has its own casts | Flux conversion to integer truncates fractional parts |
| InfluxDB 3 Core | Float64 default, integer `i`, unsigned `u`, string, boolean | SQL `CAST`/`::`; InfluxQL has its own cast contract | SQL FLOAT is 32-bit; DOUBLE is 64-bit; float-to-integer cast truncates |

Do not mix syntax across query languages:
- SQL Core uses `CAST(value AS DOUBLE)` or `value::DOUBLE`.
- Flux uses `toFloat()` on the `_value` column.
- InfluxQL uses `field::float` or `field::integer` in `SELECT`.
- Line protocol uses `i` and `u` suffixes at write time.

Before porting queries across generations, verify storage types, return types, and cast rules for the specific endpoint.

## 14. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Counts show decimal places | Producer wrote numbers without `i` suffix | Write integers properly in line protocol |
| Large values lose trailing digits | Casting BIGINT to DOUBLE above 2^53 | Keep integer or scaled integer |
| 23.7 °C converts to wrong Fahrenheit | Forgot to add 32 or wrong factor | Use (C × 9/5) + 32 |
| 1250 ms becomes 1250 s | Forgot to divide by 1,000 | Standardize unit and alias |
| MiB displays lower than expected | Used 1,000,000 instead of 1,048,576 | Distinguish MB and MiB |
| Float-to-integer loses fractional part | Cast truncates instead of rounding | Apply explicit rounding before casting if needed |
| Queried values differ from source data | Query casting or unit conversion | Reconcile raw field and expression |
| Write rejected with type conflict | Same field received different types | Use a new field and migrate |
| Ratio is always 0 | Integer division | Cast to DOUBLE before dividing |
| Counter sum is huge | Summing absolute counters or overflow | Compute deltas, verify type bounds |
| Timestamps off by years | Confused ns, µs, ms, or s | Check write API precision |
| Dashboard panels show different values | Each panel applies different conversions | Use canonical units and shared queries |

## 15. Practice Exercises with Answers

**Exercise 1 — Choosing Write Type.** A collector sends 1,250 requests in one minute. Should line protocol write `request_count=1250` or `request_count=1250i`?

**Answer:** `request_count=1250i` if it is a whole count. Without the `i` suffix, numeric values default to float.

**Exercise 2 — FLOAT vs. DOUBLE.** A field requires roughly 12 significant digits. In SQL Core should you cast to FLOAT or DOUBLE?

**Answer:** 64-bit DOUBLE provides roughly 15–16 significant digits. 32-bit FLOAT provides only about 7 digits and can lose precision.

**Exercise 3 — Casting Without Rounding.** What does SQL Core return when casting 12.99 to BIGINT?

**Answer:** 12. Casting truncates the fractional part rather than rounding up to 13.

**Exercise 4 — Converting Latency.** A request took 1,250 ms. What is the value in seconds?

**Answer:** 1,250 / 1,000 = 1.25 seconds.

**Exercise 5 — Celsius to Fahrenheit.** What is 20 °C in °F?

**Answer:** (20 × 9/5) + 32 = 68 °F.

**Exercise 6 — Bytes to MiB.** How many MiB is 10,485,760 bytes?

**Answer:** 10,485,760 / 1,048,576 = 10 MiB. Dividing by 1,000,000 yields decimal MB, not MiB.

**Exercise 7 — Error Rate.** There are 3 errors out of 200 requests. Why cast to DOUBLE before dividing?

**Answer:** To ensure the expression returns a decimal ratio of 0.015 instead of undergoing integer arithmetic. Use 3.0 / 200.0 or cast both operands.

**Exercise 8 — Monetary Totals.** You need exact amounts down to cents. Should you store 12.34 as float or 1234 cents as integer?

**Answer:** Scaled integer 1234 cents is generally better if values fit within integer bounds. Divide by 100 only at presentation.

**Exercise 9 — Timestamps.** A timestamp value 1,796,630,400,000 is sent as nanoseconds when it is actually milliseconds. What is the issue?

**Answer:** Wrong precision declared. Millisecond values are interpreted as nanoseconds, shifting timestamps far off; declare `ms` precision on write.

**Exercise 10 — Float Precision.** Why shouldn't you assert exact equality `actual = expected` after a chain of float operations?

**Answer:** Binary representation and arithmetic can introduce tiny rounding discrepancies. Use absolute/relative tolerances aligned with sensor accuracy and business needs.

## 16. Pre-Write and Conversion Checklist

| Item | Question | Passing Criteria |
| --- | --- | --- |
| Semantics | Is the field a count, gauge, delta, or counter? | Right type and calculation chosen |
| Type at write | Float, integer, or unsigned? | Line protocol uses proper suffix |
| Precision | How many significant digits are needed? | No premature FLOAT32 cast |
| Range | Could values or sums exceed type bounds? | No overflow |
| Cast | Is casting truncating or rounding? | Rule explicitly documented |
| Arithmetic | Does division need decimal output? | Cast to DOUBLE when needed |
| Unit | Does the field have clear unit and suffix? | Producer/consumer aligned |
| Conversion | Are factor and offset right? | Verified with hand-calculated example |
| Timestamp | Does ns/us/ms/s precision match? | Points land at the right time |
| Tolerance | What error margin is acceptable? | Verification threshold defined |
| Migration | Does changing type/unit get a new field? | Historical data stays unambiguous |
| Validation | Are raw and converted values reconciled? | Results are reproducible |

## 17. Official Reference Documentation

1. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — BIGINT, BIGINT UNSIGNED, FLOAT32, DOUBLE/FLOAT64, and precision.
2. [InfluxDB 3 Core — Cast values to different data types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/) — CAST, `::` syntax, truncation, and numeric conversion.
3. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — float, integer `i`, unsigned `u`, and timestamp precision.
4. [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — field types and numeric suffixes.
5. [Flux — toFloat()](https://docs.influxdata.com/flux/v0/stdlib/universe/tofloat/) — converting `_value` to float.
6. [Flux — toInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/toint/) — converting `_value` to integer and truncation behavior.
7. [Flux — toUInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/touint/) — converting `_value` to unsigned integer.
8. [InfluxDB OSS 1.x — InfluxQL data types and cast operations](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — numeric casting syntax in InfluxQL.
9. [InfluxDB 3 Core — InfluxQL SELECT and casting](https://docs.influxdata.com/influxdb3/core/reference/influxql/select/) — numeric casting and truncation behavior in InfluxQL Core.
10. [InfluxDB 3 Core — SQL arithmetic operators](https://docs.influxdata.com/influxdb3/core/reference/sql/operators/arithmetic/) — addition, subtraction, multiplication, division, and modulo.

> **Correctness Principle:** keep types accurate from ingestion; cast only with clear intent; do not confuse truncation with rounding; convert using explicitly named units; preserve exact timestamp precision; and verify floats using tolerances rather than demanding exact equality. A value only has meaning when its type, unit, precision, and timestamp are all well-defined.
