# Mapping Results to DTOs, Handling NULLs, and Preserving Numeric Types

> **Chapter:** Java Client. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson focuses on the data-reading layer: converting InfluxDB rows into cleanly typed Java DTOs, preserving the meaning of missing/NULL values, and avoiding rounding or overflow during type conversions. Three Java client generations return results in different structures: v1 has `QueryResult`/`Series`, v2 has `FluxTable`/`FluxRecord`, and v3 has Arrow Flight rows/`PointValues`/`VectorSchemaRoot`.

## 1. Objectives and Scope

A dashboard might read CPU, disk space, and device status from InfluxDB. A Java application often needs to convert results into DTOs to pass through the service layer, REST APIs, message queues, or reports. Without strict mapping rules, applications easily:

- Collapse NULL into 0 or false.
- Lose the distinction between an absent column and a column holding NULL.
- Force every number into `Double`, losing precision on large integers.
- Truncate fractional digits by calling `Number.longValue()`.
- Convert nanosecond timestamps as milliseconds unknowingly.
- Read only the first Flux table and drop remaining tag groups.
- Depend on SELECT column positions even after projection order changes.

After this lesson, learners can:

1. Describe query result structures across the three Java clients.
2. Choose built-in mappers or write manual mappers following a DTO contract.
3. Distinguish `0`, `false`, empty strings, `NULL`, columns absent from schema, and zero rows.
4. Use wrapper types to preserve NULL in DTOs.
5. Convert integers, floats, decimals, unsigned integers, and timestamps properly.
6. Read large results via streaming/batches without holding all data on the heap.
7. Design stable projections and aliases so DTOs do not rely on `SELECT *`.
8. Test mapping when schemas evolve or a tag/field does not appear on every point.

**Scope:** this lesson focuses on InfluxDB Java clients and DTO mapping. It does not replace guides on selecting clients, writing data, managing buckets/databases, or optimizing queries. Examples use CPU and temperature; dependencies/APIs must match the project's exact server/client versions.

## 2. The DTO Contract Starts at the Query

### 2.1. DTOs Are Contracts at Application Boundaries

DTOs should express the semantics the application needs, rather than copying client transport structures verbatim:

~~~java
import java.time.Instant;

public class CpuSample {
    private Instant time;
    private String host;
    private Double usageUser;
    private Long readBytes;
    private Boolean throttled;
    private String state;

    public CpuSample() {}

    public CpuSample(
        Instant time,
        String host,
        Double usageUser,
        Long readBytes,
        Boolean throttled
    ) {
        this.time = time;
        this.host = host;
        this.usageUser = usageUser;
        this.readBytes = readBytes;
        this.throttled = throttled;
    }

    public Instant getTime() { return time; }
    public void setTime(Instant time) { this.time = time; }
    public String getHost() { return host; }
    public void setHost(String host) { this.host = host; }
    public Double getUsageUser() { return usageUser; }
    public void setUsageUser(Double usageUser) { this.usageUser = usageUser; }
    public Long getReadBytes() { return readBytes; }
    public void setReadBytes(Long readBytes) { this.readBytes = readBytes; }
    public Boolean getThrottled() { return throttled; }
    public void setThrottled(Boolean throttled) { this.throttled = throttled; }
    public String getState() { return state; }
    public void setState(String state) { this.state = state; }
}
~~~

`Double`, `Long`, and `Boolean` are wrapper types capable of holding `null`. With primitives `double`, `long`, and `boolean`, Java cannot represent NULL; the mapper may throw errors or assign defaults, losing data meaning.

### 2.2. Lock Column Names and Aliases in the Query

Explicitly select the columns required by the DTO:

~~~sql
SELECT
  time,
  host,
  usage_user AS usage_user,
  read_bytes AS read_bytes,
  throttled AS throttled,
  state AS state
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time;
~~~

Actual queries may use InfluxQL or SQL depending on the server. What matters is that output column names and types are stable. Aliases decouple storage field names from Java property names.

Avoid `SELECT *` for public APIs. When schemas gain fields, rename columns, or change types, DTOs and consumers may receive unexpected data. Explicit projections make contracts testable and reduce transferred data.

### 2.3. Do Not Use One DTO for Every Query Shape

A raw point query, an aggregate query, and a join query have different shapes. For example:

- Raw CPU: `time`, `host`, `usage_user`, `read_bytes`.
- Aggregate: `_time`, `host`, `mean_usage`, `max_usage`, `sample_count`.
- Sensor join: `time`, `device_id`, `temperature`, `humidity`.

Define dedicated DTOs such as `CpuSample`, `CpuWindowSummary`, and `EnvironmentSample`. Do not force a single DTO filled with optional fields just to serve every query result.

## 3. Three Java Client Result Shapes

| Client | Result structure | How columns are accessed | Key caveats |
| --- | --- | --- | --- |
| InfluxDB 1.x — `influxdb-java` | `QueryResult` → `Result` → `Series` → `columns` and `values` | By column name or POJO mapper | One query can return multiple results and multiple series; tags live in series metadata |
| InfluxDB 2.x — `influxdb-client-java` | `List<FluxTable>` → `FluxRecord` | `getValueByKey()`, `getValues()`, `getTime()` | One Flux query can return multiple tables by group key |
| InfluxDB 3.x — `influxdb3-java` | `Stream<Object[]>`, `Stream<Map<String,Object>>`, `Stream<PointValues>`, or Arrow batches | By index, column name, typed getters, or Arrow vector | Streams must be closed; timestamps from row APIs may be represented in nanoseconds |

Do not apply the same mapper across all three generations. Place a thin adapter between the client and DTOs so the rest of the application has no dependency on `QueryResult`, `FluxRecord`, `PointValues`, or Arrow vectors.

## 4. InfluxDB 1.x: QueryResult, Series, and the POJO Mapper

### 4.1. Understanding QueryResult Structure

An InfluxQL response typically has these layers:

1. `QueryResult` contains a list of `Result`s and any overall error.
2. Each `Result` corresponds to a statement in the query.
3. Each `Result` can contain multiple `Series`.
4. `Series` has `name`, `tags`, `columns`, and `values`.
5. Each row in `values` is a list of values ordered identically to `columns`.

For instance, a `cpu` measurement with two hosts produces two series with distinct tag sets. Do not assume `getSeries().get(0)` represents the entire result.

~~~text
QueryResult
  Result(statement_id=0)
    Series(name=cpu, tags={host=api-01})
      columns=[time, usage_user, read_bytes]
      values=[[2026-12-07T08:00:00Z, 12.5, 9000], ...]
    Series(name=cpu, tags={host=api-02})
      columns=[time, usage_user, read_bytes]
      values=[[2026-12-07T08:00:00Z, 18.0, 12000], ...]
~~~

`columns` provides metadata to read each row's columns accurately. Tag sets are stored separately in `Series.tags`, so DTOs must pull from both tags and field values.

### 4.2. Mapping with InfluxDBResultMapper

The v1 client provides `InfluxDBResultMapper` to convert `QueryResult` into POJOs. Example DTO:

~~~java
import java.time.Instant;

import org.influxdb.annotation.Column;
import org.influxdb.annotation.Measurement;
import org.influxdb.annotation.TimeColumn;

@Measurement(name = "cpu")
public class CpuRow {
    @TimeColumn
    private Instant time;

    @Column(name = "host", tag = true)
    private String host;

    @Column(name = "usage_user")
    private Double usageUser;

    @Column(name = "read_bytes")
    private Long readBytes;

    @Column(name = "throttled")
    private Boolean throttled;

    public Instant getTime() { return time; }
    public void setTime(Instant time) { this.time = time; }
    public String getHost() { return host; }
    public void setHost(String host) { this.host = host; }
    public Double getUsageUser() { return usageUser; }
    public void setUsageUser(Double usageUser) { this.usageUser = usageUser; }
    public Long getReadBytes() { return readBytes; }
    public void setReadBytes(Long readBytes) { this.readBytes = readBytes; }
    public Boolean getThrottled() { return throttled; }
    public void setThrottled(Boolean throttled) { this.throttled = throttled; }
}
~~~

Invoking the mapper:

~~~java
QueryResult result = influxDB.query(
    new Query("SELECT * FROM cpu WHERE time > now() - 1h", database)
);

if (result.getError() != null) {
    throw new IllegalStateException(result.getError());
}

InfluxDBResultMapper mapper = new InfluxDBResultMapper();
List<CpuRow> rows = mapper.toPOJO(result, CpuRow.class);
~~~

`TimeColumn` marks the timestamp; `Column(tag = true)` marks tags; column names can be specified with `name`. Per v1 client documentation, properties mapping tags must be `String`. Use wrapper types for fields that may be absent or NULL.

### 4.3. Mapper Limitations to Know

- Queries spanning multiple measurements or multiple SELECT clauses may require calling `toPOJO()` separately per measurement type.
- Multiple SELECT clauses for the same measurement can prevent the mapper from distinguishing which result belongs to which DTO.
- Tags must map to `String`; do not declare tags directly as `Long` or enums.
- The mapper does not replace checking `QueryResult.getError()` and `Result.getError()`.
- When queries use aliases or aggregates, output column names must match DTO annotations.

### 4.4. Manual Mapping by Column Name

When a query has a dynamic shape, read `columns` and resolve indices once:

~~~java
for (QueryResult.Result result : queryResult.getResults()) {
    if (result.getError() != null) {
        throw new IllegalStateException(result.getError());
    }

    if (result.getSeries() == null) {
        continue;
    }

    for (QueryResult.Series series : result.getSeries()) {
        List<String> columns = series.getColumns();
        int timeIndex = columns.indexOf("time");
        int usageIndex = columns.indexOf("usage_user");

        for (List<Object> values : series.getValues()) {
            Object rawUsage = usageIndex < 0 ? null : values.get(usageIndex);
            Double usage = rawUsage == null
                ? null
                : ((Number) rawUsage).doubleValue();

            // Map series.getTags(), timestamp and usage into the DTO.
        }
    }
}
~~~

This snippet demonstrates looking up columns by name. In production code, check for negative indices, verify row size, and validate runtime types before casting. Do not hard-code `usageIndex` if the query can change its projection.

### 4.5. When Using InfluxDB 2.x's InfluxQL Compatibility API

The v2 client provides `InfluxQLQueryApi` for the legacy endpoint. InfluxQL results produce `InfluxQLQueryResult`; CSV values may be supplied as strings. The API accepts a `ValueExtractor` allowing conversion of each `rawValue` by `columnName` to the desired type. Handle timestamps, integers, floats, booleans, and strings distinctly; do not parse every column with `Double.parseDouble()`.

## 5. InfluxDB 2.x: FluxTable, FluxRecord, and POJO Mapping

### 5.1. One Flux Query Can Return Multiple Tables

Flux returns a stream of tables. Each `FluxTable` has:

- `getColumns()`: describes the columns.
- `getGroupKey()`: columns defining the group; all records in a table share the same group key values.
- `getRecords()`: records belonging to that table.

If a query preserves `host`, each host can appear in its own table. Always iterate through all tables:

~~~java
List<FluxTable> tables = queryApi.query(flux);

for (FluxTable table : tables) {
    for (FluxRecord record : table.getRecords()) {
        String host = (String) record.getValueByKey("host");
        Instant time = record.getTime();
        Object raw = record.getValueByKey("_value");

        Double usage = raw instanceof Number
            ? ((Number) raw).doubleValue()
            : null;

        // Create CpuSample or send it to the next layer.
    }
}
~~~

`getValueByKey()` returns a nullable `Object`; `getTime()` returns a nullable `Instant`. Avoid directly casting `(Double) record.getValueByKey("_value")` because aggregates can alter types or the column may be NULL.

### 5.2. Using getValues() for Name-Based Mapping

`FluxRecord.getValues()` returns a map from column name to value. Values can be read by key:

~~~java
Map<String, Object> values = record.getValues();
Object rawUsage = values.get("_value");
boolean hasUsageColumn = values.containsKey("_value");

if (!hasUsageColumn) {
    // The query result schema does not contain this column.
} else if (rawUsage == null) {
    // The column exists, but this row has no value.
} else {
    // Convert the non-null value after checking its runtime type.
}
~~~

`Map.get()` returns `null` both when the key is missing and when the key's value is `null`; use `containsKey()` when business logic must distinguish the two states.

### 5.3. Pivot Before Mapping Wide DTOs

Flux queries normally return a long format with `_field` and `_value`. If a DTO has multiple fields, use `pivot()` to promote each field to its own column:

~~~flux
from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_user" or r._field == "read_bytes")
    )
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> keep(columns: ["_time", "host", "usage_user", "read_bytes"])
~~~

The DTO can map columns after pivoting:

~~~java
import java.time.Instant;
import com.influxdb.annotations.Column;
import com.influxdb.annotations.Measurement;

@Measurement(name = "cpu")
public class CpuFluxDto {
    @Column(timestamp = true)
    private Instant time;

    @Column(tag = true)
    private String host;

    @Column(name = "usage_user")
    private Double usageUser;

    @Column(name = "read_bytes")
    private Long readBytes;

    // getters and setters
}
~~~

The Query API can map Flux responses directly:

~~~java
List<CpuFluxDto> rows = queryApi.query(flux, CpuFluxDto.class);
~~~

This method returns the entire result in a `List`, so do not use it for very large queries. For large datasets, use the streaming overload with `onNext`, `onError`, and `onComplete`, or process each `FluxRecord` individually.

### 5.4. Data Types in Flux CSV

Flux annotated CSV describes datatypes, group keys, and default values via annotation rows. Basic Flux types include:

| Flux type | Meaning | Typical Java DTO type |
| --- | --- | --- |
| bool | Boolean | Boolean |
| int | Signed 64-bit integer | Long |
| uint | Unsigned 64-bit integer | `BigInteger` or numeric string if exceeding `Long` range |
| float | IEEE-754 64-bit float | Double |
| string | UTF-8 text | String |
| time | Instant with nanosecond precision | Instant |
| duration | Nanosecond duration | `Long` or dedicated duration type per contract |
| bytes | Binary data | `byte[]` or base64 representation |

`FluxRecord` exposes values as `Object`; use datatype annotations and runtime types to choose converters. Do not assume every number is a `Double`.

### 5.5. NULL in Flux CSV

Without a `#null` annotation in the CSV, an empty value in a column is interpreted as NULL. An empty string differs from NULL when the dialect defines a separate null marker. Therefore:

- An empty string can be a valid value.
- NULL indicates the absence of a value for that row/column.
- Do not automatically convert empty strings into `0` or the string `"null"`.
- If parsing `queryRaw()` manually, obey `#datatype`, `#group`, `#default`, and `#null` rather than only reading the first header line.

## 6. InfluxDB 3.x: Map Rows, PointValues, and Arrow Batches

### 6.1. Choosing an API by Mapping Need

| API | Return type | When to use |
| --- | --- | --- |
| `query()` | `Stream<Object[]>` | Simple queries, fixed projections, positional reading |
| `queryRows()` | `Stream<Map<String,Object>>` | DTO mapping by column/alias name; schema-friendly |
| `queryPoints()` | `Stream<PointValues>` | Reading measurement, tags, fields, and timestamp in point structure |
| `queryBatches()` | `Stream<VectorSchemaRoot>` | Large columnar data processing needing Arrow vector and batch control |

All streams must be closed. Use try-with-resources right where data is consumed to release Flight/Arrow resources.

### 6.2. queryRows(): Convenient Choice for Name-Based DTOs

~~~java
String sql =
    "SELECT time, host, usage_user, read_bytes " +
    "FROM cpu " +
    "WHERE time >= now() - INTERVAL '1 hour' " +
    "ORDER BY time";

try (Stream<Map<String, Object>> rows = client.queryRows(sql)) {
    rows.map(CpuRowMapper::fromSqlRow)
        .forEach(cpuRepository::save);
}
~~~

`queryRows()` returns a map keyed by column name. Keys match the SQL projection names/aliases, so keep aliases stable and unique. Values remain `Object`; the mapper must verify nullability and types before instantiating the DTO.

### 6.3. queryPoints(): Typed Getters for Standard Fields

~~~java
String sql =
    "SELECT time, host, usage_user, read_bytes, throttled " +
    "FROM cpu " +
    "WHERE time >= now() - INTERVAL '1 hour'";

try (Stream<PointValues> points = client.queryPoints(sql)) {
    points.forEach(point -> {
        String host = point.getTag("host");
        Double usage = point.getFloatField("usage_user");
        Long readBytes = point.getIntegerField("read_bytes");
        Boolean throttled = point.getBooleanField("throttled");
        Number epochNanos = point.getTimestamp();

        // Map values into the application DTO.
    });
}
~~~

`PointValues`'s typed getters return nullable wrappers: `Double`, `Long`, `Boolean`, `String`. If a field is missing, the getter returns `null`; calling a getter of the wrong type may throw `ClassCastException`. `getFieldType()` and `getFieldNames()` help inspect the schema before reading.

When querying with SQL, `PointValues.getMeasurement()` may be `null`. Do not rely on the measurement name when a query performs an arbitrary SQL projection; use aliases and `queryRows()` when specific column names are needed.

### 6.4. query(): Positional Rows

`query()` returns `Object[]` whose indices match SELECT column order. The v3 client documentation specifies timestamps are returned as nanoseconds since the Unix epoch.

~~~java
String sql = "SELECT time, host, usage_user FROM cpu ORDER BY time";

try (Stream<Object[]> rows = client.query(sql)) {
    rows.forEach(row -> {
        Number timestampNanos = (Number) row[0];
        String host = (String) row[1];
        Object rawUsage = row[2];

        Instant time = timestampNanos == null
            ? null
            : Instant.ofEpochSecond(0L, asNullableLong(timestampNanos));
        Double usage = rawUsage instanceof Number
            ? ((Number) rawUsage).doubleValue()
            : null;
    });
}
~~~

This example assumes a fixed projection. If SELECT order changes, index-based code must change too. For long-lived DTOs, `queryRows()` is usually safer.

### 6.5. queryBatches(): Reading Arrow Column Vectors

Arrow holds schema and data in columnar form. Use the schema to locate names, types, and vectors; check for null before reading values:

~~~java
import org.apache.arrow.vector.FieldVector;
import org.apache.arrow.vector.VectorSchemaRoot;

try (Stream<VectorSchemaRoot> batches = client.queryBatches(sql)) {
    batches.forEach(batch -> {
        FieldVector usageVector = batch.getVector("usage_user");

        for (int rowIndex = 0; rowIndex < batch.getRowCount(); rowIndex++) {
            Object rawUsage = usageVector.isNull(rowIndex)
                ? null
                : usageVector.getObject(rowIndex);

            // Convert according to the Arrow field type.
        }
    });
}
~~~

Arrow vectors maintain a validity bitmap for NULLs. Do not call primitive getters while skipping null checks. For example, `BigIntVector` represents nullable 64-bit integers; `DecimalVector` returns `BigDecimal`; timestamp vectors may return Java time types depending on timezone/unit in the Arrow schema.

Read and convert values within the batch/stream lifetime. Do not retain references to vectors after the batch/stream is released. `queryBatches()` fits high-throughput workloads or when custom memory and type mapping control is needed.

## 7. Distinguishing NULL, Missing Columns, and Empty Data

### 7.1. Four Distinct States

| State | Example | Meaning |
| --- | --- | --- |
| Valid zero value | `usage_user = 0.0` | Measurement occurred and its result was 0 |
| NULL value | Column is in schema, row has no value | Field exists in result, but point/row provided no value |
| Absent column | DTO expects `voltage`, query schema lacks it | Source schema or projection does not contain the column |
| Zero rows | Query returns empty list | No records match the time range/filter |

Do not collapse all these states into `0`. A device that sent no data can mean something completely different from a device reporting `0`.

### 7.2. Java Wrappers vs. Primitives

| Meaning | Prefer | Avoid if NULL is valid |
| --- | --- | --- |
| 64-bit integer | `Long` | `long` |
| 64-bit float | `Double` | `double` |
| Boolean | `Boolean` | `boolean` |
| Timestamp | `Instant` | Primitive epoch without explicit unit |
| Exact decimal | `BigDecimal` | `double` |

If business rules require a value, validate after mapping and throw an explicit domain error. Do not silently substitute defaults for `null` inside converters.

### 7.3. Maps Require containsKey()

`Map.get(key)` returns `null` both when the key is missing and when the value is `null`. Use:

~~~java
if (!row.containsKey("read_bytes")) {
    throw new IllegalStateException("Query result has no read_bytes column");
}

Object raw = row.get("read_bytes");
if (raw == null) {
    // Column exists, but this row has no value.
}
~~~

When an API must distinguish schema drift from missing values, represent state explicitly:

~~~java
public enum ValueState {
    ABSENT_COLUMN,
    NULL_VALUE,
    PRESENT
}
~~~

### 7.4. InfluxDB 3 Does Not Write NULL Fields Like SQL Databases

In the v3 Java client, fields with `null` values in a `Point` are not written to InfluxDB. Subsequently querying directly for a field that has never existed in the table may return an error from the server rather than a column full of NULLs.

This differs from a SQL row with nullable columns. In time-series data, a point might omit a field; a table's schema emerges from the fields actually written. Verify field existence before constructing dynamic queries, and do not try writing `null` to delete or clear a field.

### 7.5. Empty String Is Not NULL

For string fields:

- `""` is an empty string value.
- `NULL` indicates no value.
- A column missing from the schema is another condition.

If business logic treats empty strings as unspecified, normalize that rule in the domain layer; do not rely on parsers turning empty strings into `null`.

## 8. Preserving Numeric Types

### 8.1. Do Not Cast Every Number to Double

IEEE-754 `Double` only represents all integers exactly up to $2^{53}$. A 64-bit integer above this threshold can be rounded if converted to `Double`.

Integer example:

~~~java
long exact = 9_007_199_254_740_993L;
double rounded = (double) exact;

System.out.println(exact);   // 9007199254740993
System.out.println(rounded); // 9007199254740992
~~~

Therefore:

- Use `Long` for signed int64.
- Use `BigInteger` or numeric strings for unsigned 64-bit values exceeding `Long` range.
- Use `Double` for float64 fields.
- Use `BigDecimal` when SQL/Arrow returns decimal and scale/precision must be preserved.
- Do not call `Number.doubleValue()` on IDs, counters, or large integer byte counts.

### 8.2. Number.longValue() Can Silently Truncate Data

`Number.longValue()` can truncate fractional digits or overflow if the source lies outside the `long` range. For exact conversions, check types and use exact methods:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;

static Long asNullableLong(Object value) {
    if (value == null) {
        return null;
    }
    if (value instanceof Long) {
        return (Long) value;
    }
    if (value instanceof Integer) {
        return ((Integer) value).longValue();
    }
    if (value instanceof BigInteger) {
        return ((BigInteger) value).longValueExact();
    }
    if (value instanceof BigDecimal) {
        return ((BigDecimal) value).longValueExact();
    }
    if (value instanceof Number) {
        return new BigDecimal(value.toString()).longValueExact();
    }
    if (value instanceof String) {
        return new BigInteger((String) value).longValueExact();
    }
    throw new IllegalArgumentException(
        "Expected an integer value, got " + value.getClass().getName()
    );
}
~~~

`longValueExact()` throws if there is a fractional part or overflow. For uint64 exceeding `Long.MAX_VALUE`, do not call this converter; keep `BigInteger` or a numeric string.

Place converter helpers in the mapper class or a shared utility class before calling them from DTO mappers. Code snippets in this lesson are split to explain each conversion rule.

### 8.3. Intentional Float Conversion

~~~java
static Double asNullableDouble(Object value) {
    if (value == null) {
        return null;
    }
    if (value instanceof Number) {
        return ((Number) value).doubleValue();
    }
    if (value instanceof String) {
        return Double.valueOf((String) value);
    }
    throw new IllegalArgumentException(
        "Expected a floating point value, got " + value.getClass().getName()
    );
}
~~~

This converter is only appropriate when the target DTO field is genuinely float64. If SQL returns `DECIMAL` and the application needs exact decimal precision, use `BigDecimal` instead of converting to `Double`. If the source is already `Double`, `BigDecimal.valueOf(doubleValue)` only reflects the existing `Double` value and cannot recover precision already lost.

### 8.4. Decimal and BigDecimal

~~~java
static BigDecimal asNullableBigDecimal(Object value) {
    if (value == null) {
        return null;
    }
    if (value instanceof BigDecimal) {
        return (BigDecimal) value;
    }
    if (value instanceof BigInteger) {
        return new BigDecimal((BigInteger) value);
    }
    if (value instanceof Byte || value instanceof Short ||
        value instanceof Integer || value instanceof Long) {
        return BigDecimal.valueOf(((Number) value).longValue());
    }
    if (value instanceof String) {
        return new BigDecimal((String) value);
    }
    throw new IllegalArgumentException(
        "Expected an exact decimal value, got " + value.getClass().getName()
    );
}
~~~

Do not construct `BigDecimal` with `new BigDecimal(double)` if you want a clean decimal representation; that constructor reflects the exact binary value of the double and often introduces unexpected trailing digits.

### 8.5. Unsigned 64-Bit in Flux

Flux has `uint` as an unsigned 64-bit integer, whereas Java `long` is signed 64-bit. Their ranges differ:

- Java `long`: from $-2^{63}$ to $2^{63}-1$.
- Flux `uint`: from $0$ to $2^{64}-1$.

If values can exceed `Long.MAX_VALUE`, do not map into `Long`. Retain the decimal string from raw CSV or parse as `BigInteger` from the numeric string. If the current server/client parser does not preserve the full unsigned range, test boundary values before deploying.

## 9. Timestamps and Time Precision

### 9.1. Use Instant as the Default DTO Type

Time-series timestamps should be kept as `Instant`, avoiding locale-formatted strings or unitless epoch numbers.

| Client | How time is retrieved | Type to watch |
| --- | --- | --- |
| V1 POJO mapper | `TimeColumn` | `Instant` |
| V1 raw QueryResult | `time` column | Typically ISO timestamp string; parse with `Instant.parse()` |
| V2 FluxRecord | `getTime()` | Nullable `Instant` |
| V3 query/queryPoints | `getTimestamp()` or `time` column | Nanoseconds `Number` per `PointValues`/`query` API |
| V3 Arrow batch | Timestamp vector | Inspect schema/time unit/timezone before converting to `Instant` |

### 9.2. Converting Nanoseconds to Instant

V3 `PointValues.getTimestamp()` and `query()` timestamps return nanoseconds since Unix epoch. Use:

~~~java
static Instant fromEpochNanos(Number value) {
    if (value == null) {
        return null;
    }
    long nanos = asNullableLong(value);
    return Instant.ofEpochSecond(0L, nanos);
}
~~~

`Instant.ofEpochSecond(0, nanos)` normalizes the nanosecond value into seconds and nano-of-second. Do not divide by 1,000,000 and call `Instant.ofEpochMilli()` when nanosecond precision must be preserved.

If the source is a `LocalDateTime` without a timezone, do not assume UTC automatically. Inspect the Arrow schema or cast SQL to a timezone-aware timestamp/ISO string per your contract.

### 9.3. Checking for Unit-Skewed Timestamps

Common mistakes:

- Nanoseconds interpreted as milliseconds.
- Query timestamps returned in nanoseconds while the DTO stores seconds.
- Using `System.currentTimeMillis()` for a point expecting nanosecond resolution and labeling it as a nanosecond source.
- Converting `LocalDateTime` to `Instant` without specifying a timezone.

Test with a known timestamp containing non-zero nanoseconds and verify round-trip fidelity after mapping.

## 10. Manual Mapper for InfluxDB 3 queryRows

### 10.1. Alias-Based DTO Mapper

Suppose SQL returns columns `time`, `host`, `usage_user`, `read_bytes`, `throttled`:

~~~java
import java.time.Instant;
import java.util.Map;

public final class CpuRowMapper {
    private CpuRowMapper() {}

    public static CpuSample fromSqlRow(Map<String, Object> row) {
        requireColumn(row, "time");
        requireColumn(row, "host");

        return new CpuSample(
            asInstant(row.get("time")),
            asNullableString(row.get("host")),
            asNullableDouble(row.get("usage_user")),
            asNullableLong(row.get("read_bytes")),
            asNullableBoolean(row.get("throttled"))
        );
    }

    private static void requireColumn(Map<String, Object> row, String name) {
        if (!row.containsKey(name)) {
            throw new IllegalStateException(
                "Query result is missing required column: " + name
            );
        }
    }

    private static String asNullableString(Object value) {
        if (value == null || value instanceof String) {
            return (String) value;
        }
        throw new IllegalArgumentException("Expected String");
    }

    private static Boolean asNullableBoolean(Object value) {
        if (value == null || value instanceof Boolean) {
            return (Boolean) value;
        }
        throw new IllegalArgumentException("Expected Boolean");
    }

    private static Instant asInstant(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Instant) {
            return (Instant) value;
        }
        if (value instanceof Number) {
            return Instant.ofEpochSecond(0L, asNullableLong(value));
        }
        if (value instanceof String) {
            return Instant.parse((String) value);
        }
        throw new IllegalArgumentException(
            "Unsupported time representation: " + value.getClass().getName()
        );
    }
}
~~~

This is an illustrative mapping skeleton. If the driver returns timestamps as `OffsetDateTime`, `LocalDateTime`, or Arrow-specific temporal objects, add dedicated converters based on the known schema and timezone; never cast blindly.

### 10.2. DTOs Can Retain Schema State

If an application must distinguish an absent column from a NULL column, map state explicitly instead of storing only a `Double`:

~~~java
public final class ColumnValue<T> {
    private final boolean columnPresent;
    private final T value;

    public ColumnValue(boolean columnPresent, T value) {
        this.columnPresent = columnPresent;
        this.value = value;
    }

    public boolean isColumnPresent() { return columnPresent; }
    public T getValue() { return value; }
}

public final class ColumnValueMapper {
    private ColumnValueMapper() {}

    public static ColumnValue<Double> readUsage(Map<String, Object> row) {
        if (!row.containsKey("usage_user")) {
            return new ColumnValue<>(false, null);
        }
        Object raw = row.get("usage_user");
        if (raw != null && !(raw instanceof Number)) {
            throw new IllegalArgumentException("Expected numeric usage_user");
        }
        Double value = raw == null
            ? null
            : ((Number) raw).doubleValue();
        return new ColumnValue<>(true, value);
    }
}
~~~

This is useful for schema-compatible APIs where one server version lacks a new field while another version includes it.

## 11. Designing Queries for Stable Mapping

### 11.1. Clear and Unique Aliases

Define aliases matching the DTO contract:

~~~sql
SELECT
  time AS time,
  host AS host,
  usage_user AS usage_user,
  read_bytes AS read_bytes
FROM cpu
WHERE time >= now() - INTERVAL '1 hour';
~~~

Avoid two columns sharing the same name after joins or calculations. When needed, use `cpu_host`, `disk_host`, or clear domain names.

### 11.2. Preserve Required Tags

If `host` is omitted from the projection or Flux `keep()`/`drop()`, the DTO cannot recover that tag after the query. If aggregating by host, retain the tag in `GROUP BY`/group key so each host remains a distinct group.

### 11.3. Pivot or Keep Long Format?

| Result shape | Best suited for |
| --- | --- |
| Long: `_field`, `_value` | Generic handling of many fields, flexible pipelines |
| Wide: one column per field | Fixed DTOs, REST responses, and reports |

Long format may need a DTO carrying `fieldName` and `Object value`; wide format enables strongly typed DTOs but requires pivoting and column management as fields are added.

### 11.4. Do Not Assume All Series Share the Same Tag Set

One host may lack a `region` tag; one sensor may not yet have sent a `humidity` field. Mappers must accept nullable tags or define clear domain rules. Do not fabricate empty strings or `0` to fill missing entries unless required.

## 12. Schema Evolution and DTO Versioning

### 12.1. New Fields

When adding a field to a measurement:

- Old DTOs can ignore the new column if the mapper supports it and the query projection does not request it.
- New DTOs must handle older servers that do not yet have the field.
- SQL queries selecting a field that does not exist yet may fail; use deployment/version-aware queries or verify schema beforehand.

### 12.2. Changing Field Types

Do not change a field from integer to string expecting old DTOs to adapt automatically. Instead:

1. Create a new field with a clear name/meaning or perform a controlled data migration.
2. Update query aliases and converters.
3. Support both in parallel during a transition window if necessary.
4. Remove the compatibility path only after all producers/consumers have upgraded.

### 12.3. DTOs Should Not Leak Transport Details

Do not embed `FluxRecord`, `PointValues`, `VectorSchemaRoot`, or `QueryResult.Series` in the domain model. Those are client transport types. Adapters should convert them into plain Java DTOs for testability, serialization, and painless client/version upgrades.

## 13. Common Errors When Mapping DTOs

| Symptom | Cause | Fix |
| --- | --- | --- |
| NULL turns into 0 | Using primitives or unconditional default values | Use wrappers and validate post-mapping |
| `ClassCastException` reading numbers | Assuming `Object` is always `Double`/`Long` | Check `instanceof`, schema, and typed getters |
| Large integers off by a few units | Casting int64 to `Double` | Keep `Long`/`BigInteger`, avoid intermediate `double` |
| Fractional part silently truncated | Using `Number.longValue()` | Use `longValueExact()` and handle overflow |
| Timestamp off by years or milliseconds | Confusing ns/ms/s | Declare precision explicitly and test with fixed timestamps |
| Only one host appears in DTOs | Reading only the first `FluxTable` | Iterate all `FluxTable`s and group keys |
| Host/region becomes null | Query dropped tag or Flux `keep`/`drop` omitted it | Keep tags in projection/group key |
| New field breaks query | SQL selects a column that does not yet exist | Inspect schema or use version-aware projections |
| Empty string treated as NULL | Violating Flux CSV null annotations | Read `#null` and keep empty strings distinct |
| V3 query errors selecting a NULL field | Null fields are not written as existing columns | Check schema/field names; do not assume writing null creates a column |
| Large queries cause high heap | Using APIs returning an entire `List` | Use async streaming, `queryRows` stream, or Arrow batches |
| Errors after stream closes | Retaining references to rows/vectors beyond lifecycle | Map to DTOs inside the stream and close stream afterward |

## 14. Testing Mapping and Edge Cases

### 14.1. Required Test Cases

| Case | Sample value | Expected outcome |
| --- | --- | --- |
| Zero float | 0.0 | `Double.valueOf(0.0)` |
| NULL | null | Wrapper retains `null` |
| Missing column | Key absent | Schema error or `ABSENT_COLUMN` |
| Empty string | `""` | Empty string, not `null` |
| False | `false` | `Boolean.FALSE`, not `null` |
| Signed int64 max | 9223372036854775807 | Exact `Long` |
| Number above $2^{53}$ | 9007199254740993 | Never passes through `Double` |
| Unsigned 64-bit max | 18446744073709551615 | `BigInteger`/string, not `Long` |
| Decimal | 1234567890.123456789 | `BigDecimal` retains scale/precision if source is decimal |
| Nano timestamp | 2026-12-07T08:00:00.123456789Z | `Instant` retains nanos |
| Negative epoch | Before 1970 | `Instant` stays accurate after conversion |

### 14.2. Unit Testing Converters

Test converters with null, invalid types, overflow, and decimals with fractional parts. Example:

~~~java
assertEquals(42L, asNullableLong(42));
assertNull(asNullableLong(null));
assertThrows(
    ArithmeticException.class,
    () -> asNullableLong(new BigDecimal("42.5"))
);
assertThrows(
    ArithmeticException.class,
    () -> asNullableLong(new BigInteger("9223372036854775808"))
);
~~~

### 14.3. Integration Tests per Server Version

- V1: verify multiple series, tags, `QueryResult.error`, values with NULL, and mapper annotations.
- V2: verify multiple `FluxTable`s/group keys, `getTime()`, `getValueByKey()`, `pivot()`, and POJO mapping.
- V3: verify `queryRows`, `queryPoints`, nanosecond timestamps, SQL NULLs, absent fields, and Arrow batch validity.

Do not merely mock a `Map`. Integration tests must confirm the server and client actually return the exact types and null semantics expected by converters.

## 15. Lab: Mapping CPU Queries to DTOs Across Three Generations

### Step 1. Define the DTO Contract

Use `CpuSample` with `Instant`, `String`, `Double`, `Long`, and `Boolean`. Nullable fields use wrappers.

### Step 2. V1 — QueryResult Mapper

1. Run InfluxQL `SELECT time, host, usage_user, read_bytes FROM cpu`.
2. Annotate time/tag/field using v1 client annotations.
3. Call `InfluxDBResultMapper.toPOJO()`.
4. Test a host missing `read_bytes` and confirm the DTO retains `null`.
5. Test a query returning multiple hosts and verify the mapper captures all series.

### Step 3. V2 — FluxRecord and POJO

1. Query raw Flux with `host`, `_time`, `_field`, `_value`.
2. Iterate all `FluxTable`s and read `getValues()`.
3. Use `pivot()` to create `usage_user` and `read_bytes` columns.
4. Map with `QueryApi.query(flux, CpuFluxDto.class)` or a manual converter.
5. Test NULL and empty strings in the CSV response.

### Step 4. V3 — queryRows and PointValues

1. Run SQL with stable aliases.
2. Read via `queryRows()` and map by column name.
3. Re-read the same data via `queryPoints()` and typed getters.
4. Compare nanosecond timestamps and numeric types.
5. Close streams with try-with-resources.

### Step 5. Test Edge Cases

Run tests for integers above $2^{53}$, null, false, empty strings, nanosecond timestamps, and fields absent from schema. Confirm DTOs neither round numbers nor substitute wrong defaults.

### Step 6. Completion Criteria

- Explain the structures of `QueryResult`, `FluxTable`/`FluxRecord`, and v3 row APIs.
- Map tags, fields, and timestamps to DTOs.
- Distinguish null, absent columns, empty strings, and empty rows.
- Preserve `Long`/`BigInteger`/`BigDecimal` per schema.
- Use streaming for large results and close resources properly.
- Have converter unit tests and integration tests for the right server version.

## 16. Production Readiness Checklist for Mappers

- [ ] Query projections and aliases form an explicit contract.
- [ ] DTOs use wrappers for nullable values.
- [ ] Mappers check query errors before reading rows.
- [ ] V1 iterates all `Result` and `Series` objects.
- [ ] V2 iterates all `FluxTable`s and handles group keys.
- [ ] V3 selects `queryRows`/`queryPoints`/`queryBatches` matching data shape.
- [ ] Maps use `containsKey()` when absent vs. null must be distinguished.
- [ ] Empty strings stay distinct from NULL.
- [ ] Numbers are not blindly cast to `Double`.
- [ ] Integers use `Long`/`BigInteger`; decimals use `BigDecimal` when needed.
- [ ] Unsigned 64-bit integers are not forced into signed `Long`.
- [ ] Timestamps have clear units/timezones and preserve nanoseconds when needed.
- [ ] Arrow vectors check validity/null before reading.
- [ ] Stream/Flight/Arrow resources are closed.
- [ ] Schema evolution and new fields have a compatibility strategy.
- [ ] Unit/integration tests cover edge values, NULL, and multiple series/groups.

## 17. Self-Check Questions

1. **What layers make up a V1 `QueryResult`?** `QueryResult` → `Result` → `Series` → `columns`/`values`.
2. **Where do tags live in a V1 `Series`?** In the `Series.tags` map, separate from row field values.
3. **Which annotation does the V1 `ResultMapper` use for timestamps?** `TimeColumn`.
4. **Why use `Long` instead of `long` in DTOs?** `Long` can represent NULL.
5. **How does `FluxTable` differ from `FluxRecord`?** `FluxTable` is a table group sharing a group key; `FluxRecord` is one row/tuple inside the table.
6. **What type does `FluxRecord.getValueByKey()` return?** Nullable `Object`.
7. **Why must every `FluxTable` be iterated?** Different group keys can produce multiple tables.
8. **How does Flux CSV represent NULL?** Empty value is NULL unless a separate null annotation is present; an empty string can still be a valid value.
9. **What does V3 `queryRows()` return?** A `Stream` of `Map`s from column name to `Object`.
10. **What does V3 `queryPoints()` return?** A `Stream` of `PointValues` with typed getters for tags, fields, and timestamp.
11. **What unit is the timestamp in V3 `query()`?** Nanoseconds since Unix epoch.
12. **Why not convert int64 to `Double`?** `Double` cannot accurately represent all integers above $2^{53}$.
13. **Why is `Number.longValue()` risky?** It can silently truncate fractional digits or overflow without throwing.
14. **Why does a `queryRows` Map need `containsKey()`?** To distinguish an absent column from a column whose value is `null`.
15. **How do Arrow vectors check for NULL?** Check validity, e.g., `isNull(index)`, before reading the value.
16. **Does InfluxDB 3 write null fields like SQL NULL?** No; null fields in a `Point` are skipped on write.
17. **When should streaming be used?** When results are large, to avoid holding all rows in the heap.

## 18. Official References

- [InfluxDB v1 Java client — QueryResult mapper to POJO](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md): `InfluxDBResultMapper`, `Measurement`, `Column`, `TimeColumn`, and mapping limitations.
- [InfluxDB v1 Java client — Repository](https://github.com/influxdata/influxdb-java): `QueryResult` structure, synchronous/streaming queries, and v1 API.
- [InfluxDB 2 Java client — QueryApi](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html): querying Flux into `FluxTable`, POJO mapping, and async streams.
- [InfluxDB 2 Java client — FluxRecord](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxRecord.html): nullable getters, `Instant` time, `getValues`/`getRow`.
- [InfluxDB 2 Java client — FluxTable](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxTable.html): columns, group key, and records.
- [Flux annotated CSV specification](https://github.com/influxdata/flux/blob/master/docs/SPEC.md): datatype, group/default/null annotations, and Flux types.
- [InfluxDB 3 Java client — InfluxDBClient API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html): `query`, `queryRows`, `queryPoints`, `queryBatches`, and stream lifecycle.
- [InfluxDB 3 Java client — PointValues API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/PointValues.html): typed getters, nullable fields, nanosecond timestamps, and field types.
- [InfluxDB 3 Java client — Java guide](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): SQL/InfluxQL query examples, `Object[]`, and `PointValues`.
- [Apache Arrow Java vectors](https://arrow.apache.org/java/current/reference/org.apache.arrow.vector/org/apache/arrow/vector/package-summary.html): vector types, nullable values, and decimal/timestamp vectors.

**Key takeaway:** DTOs must reflect the query contract accurately and preserve missing-data states. Use wrappers for NULL, read by column name when schemas may evolve, keep integers/decimals in exact types, convert timestamps in the right unit, and iterate all series/tables/batches. V1, v2, and v3 have distinct result shapes; write a dedicated adapter per client and return plain Java DTOs.
