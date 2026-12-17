# Mapping Instant, Duration, and Timestamp Precision

> **Chapter:** Java Client  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Accurately convert Java points in time and time spans into InfluxDB timestamps. This lesson distinguishes `Instant` from `Duration`, explains epochs and the four precision levels, how to use `WritePrecision` in the InfluxDB 2.x Java client, how `Point.setTimestamp(Instant)` in the InfluxDB 3.x Java client serializes nanoseconds, and common errors when rounding, converting timezones, or creating duplicate timestamps.

## 1. Two Java Concepts That Cannot Be Substituted for One Another

When writing metrics or events, an application typically handles two different kinds of temporal data:

- **Point in time (Instant):** a specific position on the timeline, for example a sensor measurement taken at `2025-01-01T00:00:00.123456789Z`.
- **Time span (Duration):** the length between two points in time, for example a 5-minute aggregation window or a 30-second query timeout.

In Java, these two concepts are represented by different types:

| Type | Meaning | Example | Usage with InfluxDB |
|---|---|---|---|
| `Instant` | UTC point in time on the timeline | `Instant.now()` | Point timestamp, query start/stop bounds |
| `Duration` | Exact time span in seconds and nanos | `Duration.ofMinutes(5)` | Computing query windows, client timeouts, wait intervals |
| `LocalDateTime` | Calendar date-time without timezone/offset | `2025-01-01T07:00` | Insufficient information to determine a timestamp |
| `ZonedDateTime` | Date-time attached to a timezone | `2025-01-01T07:00+07:00[Asia/Ho_Chi_Minh]` | Convert to `Instant` before writing |

Do not pass a `Duration` where a timestamp is expected. Also do not store an `Instant` as milliseconds and then assume it is nanoseconds.

## 2. How Does InfluxDB Represent Time?

A point's timestamp is Unix time: the number of time units elapsed since the epoch `1970-01-01T00:00:00Z`. InfluxDB stores timestamps at nanosecond resolution; the write precision specifies **the unit of the input timestamp integer**, without changing the internal storage type.

Four commonly used precision levels in the Java clients:

| `WritePrecision` | Unit | Conversion factor to nanoseconds |
|---|---|---:|
| `S` | Seconds | 1,000,000,000 |
| `MS` | Milliseconds | 1,000,000 |
| `US` | Microseconds | 1,000 |
| `NS` | Nanoseconds | 1 |

Example for the same point in time `2025-01-01T00:00:00.123456789Z`:

| Precision | Epoch integer passed in |
|---|---:|
| S | `1735689600` |
| MS | `1735689600123` |
| US | `1735689600123456` |
| NS | `1735689600123456789` |

An integer does not carry unit information on its own. The value `1735689600123` can be interpreted as milliseconds or nanoseconds depending on the accompanying precision. If you send milliseconds while declaring `NS`, the data point falls very close to the year 1970.

### 2.1. Precision Is the Unit, Not Clock Accuracy

Choosing `NS` does not make a sensor or OS clock accurate to the nanosecond. It only allows representing the timestamp in nanosecond units. Actual accuracy still depends on:

- The device and server clocks.
- Time synchronization sources such as NTP/PTP.
- Hardware and driver resolution.
- When the application captures the timestamp relative to when the measurement occurred.
- Whether the timestamp was rounded before sending.

If a sensor only samples once per second, sending nanosecond timestamps whose sub-second nanosecond part is always zero adds no measurement information. Choose the coarsest precision that still distinguishes valid observations.

### 2.2. Observation Time vs. Ingest Time

For delayed or batched data, the measurement time and the time the server receives the data can differ:

- **Observation time:** when the sensor actually recorded the value.
- **Ingest time:** when the application/server received or wrote the point.

If the goal is time-series analysis of the measurement, write observation time. If you need to measure ingest latency, store ingest time in a separate field or an appropriate data stream. Do not replace the measurement timestamp with `Instant.now()` at batch send time if that distorts history.

If you omit the timestamp from line protocol, InfluxDB uses the server's current UTC time. This works when recording server receipt time, but not for preserving historical measurement timestamps.

## 3. Safely Converting Instant to Epoch

`Instant` stores two components:

- `getEpochSecond()`: whole seconds from the epoch.
- `getNano()`: nanosecond fraction within the second, from 0 to 999,999,999.

It can be converted to epoch nanoseconds with the formula:

\[
epochNanos = epochSecond \times 1{,}000{,}000{,}000 + nano
\]

Java function:

~~~java
import java.time.Instant;

static long toEpochNanos(Instant instant) {
    long wholeSeconds = Math.multiplyExact(
        instant.getEpochSecond(), 1_000_000_000L);
    return Math.addExact(wholeSeconds, instant.getNano());
}
~~~

Use `Math.multiplyExact` and `Math.addExact` to detect overflow rather than silently wrapping around. InfluxDB's signed 64-bit nanosecond timestamp range has limits; not every `Instant` representable in Java can be converted into a valid `long` nanosecond value.

### 3.1. Converting to Milliseconds and Microseconds

Java provides `Instant.toEpochMilli()`:

~~~java
long epochMillis = instant.toEpochMilli();
~~~

This method discards sub-millisecond precision. For example, `.123456789` seconds becomes `.123` seconds; the remaining 456,789 nanoseconds are lost.

To produce epoch microseconds, explicitly divide the nano portion by 1,000:

~~~java
static long toEpochMicros(Instant instant) {
    long wholeSeconds = Math.multiplyExact(
        instant.getEpochSecond(), 1_000_000L);
    return Math.addExact(wholeSeconds, instant.getNano() / 1_000L);
}
~~~

For milliseconds, microseconds, and nanoseconds, make an explicit decision on rounding/truncation. Do not convert via `double` because floating-point numbers cannot accurately represent all large integers at this resolution.

### 3.2. Converting Epoch Nanoseconds Back to Instant

The InfluxDB 3 Java client returns query timestamps as nanoseconds since Unix epoch. Convert back to `Instant` as follows:

~~~java
static Instant fromEpochNanos(long epochNanos) {
    long seconds = Math.floorDiv(epochNanos, 1_000_000_000L);
    long nanos = Math.floorMod(epochNanos, 1_000_000_000L);
    return Instant.ofEpochSecond(seconds, nanos);
}
~~~

Use `floorDiv` and `floorMod` to handle pre-epoch timestamps properly. Standard integer division with negative numbers can yield a negative remainder, which does not match the nano-of-second parameter expected by `Instant.ofEpochSecond`.

## 4. Timezones: Convert to Instant Before Writing

InfluxDB stores timestamps as Unix time in UTC. `Instant` carries no timezone because it already pinpoints a single moment in time. By contrast, `LocalDateTime` only holds calendar date/time without indicating whether it is UTC or a local timezone.

Example:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime local = ZonedDateTime.of(
    2025, 1, 1, 7, 0, 0, 0,
    ZoneId.of("Asia/Ho_Chi_Minh"));

Instant observedAt = local.toInstant();
// 2025-01-01T00:00:00Z
~~~

If the input is `OffsetDateTime`, call `toInstant()`. If the input is `LocalDateTime`, you must supply the business `ZoneId`:

~~~java
LocalDateTime localTime = LocalDateTime.of(2025, 1, 1, 7, 0);
Instant instant = localTime
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toInstant();
~~~

Do not call `LocalDateTime.atZone(ZoneId.systemDefault())` in a service running across multiple machines if the OS timezone is not fixed. The same date-time string could be converted into different instants on hosts in different timezones.

To send a timestamp as text in queries or logs, use `DateTimeFormatter.ISO_INSTANT`:

~~~java
String rfc3339 = DateTimeFormatter.ISO_INSTANT.format(instant);
~~~

A trailing `Z` indicates UTC. When displaying local time to users, convert `Instant` to `ZonedDateTime` in the UI layer; do not alter the instant value stored in the database.

## 5. Duration: Computing Time Windows and Timeouts

`Duration` represents a time span in seconds and nanos. It fits fixed intervals such as 30 seconds, 5 minutes, or 2 hours:

~~~java
import java.time.Duration;
import java.time.Instant;

Duration window = Duration.ofMinutes(5);

Instant stop = Instant.now();
Instant start = stop.minus(window);
~~~

With a `start` and `stop` pair, the application can construct a time range for queries. Maintain the half-open interval convention `[start, stop)`: inclusive of the start bound, exclusive of the stop bound. This prevents adjacent windows from double-counting points on the boundary.

Example constructing a Flux query for InfluxDB 2.x:

~~~java
String flux = "from(bucket: \"telemetry\")"
    + " |> range(start: " + DateTimeFormatter.ISO_INSTANT.format(start)
    + ", stop: " + DateTimeFormatter.ISO_INSTANT.format(stop) + ")";
~~~

Example constructing a SQL query for InfluxDB 3.x:

~~~java
String sql = "SELECT time, device, temp_c FROM sensor_readings "
    + "WHERE time >= TIMESTAMP '" + DateTimeFormatter.ISO_INSTANT.format(start)
    + "' AND time < TIMESTAMP '" + DateTimeFormatter.ISO_INSTANT.format(stop) + "'";
~~~

When a query accepts user-supplied parameters, prefer query parameters/binding supported by the client and server. Do not concatenate arbitrary user input into SQL or Flux strings.

### 5.1. Duration Is Not Period

`Duration.ofDays(1)` is always 24 hours. `Period.ofDays(1)` represents one calendar day. Across a Daylight Saving Time (DST) transition, a calendar day in some timezones can be 23 or 25 hours long.

For fixed metric windows, use `Duration`. For business calendars by local day/month, compute using `ZonedDateTime`/`LocalDate` and then convert each boundary to `Instant`.

### 5.2. Duration Is Not Timestamp Precision

Do not pass `Duration.ofMillis(100)` into a timestamp field, and do not interpret `WritePrecision.MS` as a time span. The three types have distinct roles:

- `Instant`: point in time.
- `Duration`: length of a time span.
- `WritePrecision`: unit of the integer epoch timestamp when serializing writes.

For example, `Duration.ofSeconds(5)` can compute `stop = start.plus(duration)`, while `WritePrecision.NS` determines that the integer timestamp is interpreted as nanoseconds when writing line protocol.

### 5.3. Duration in InfluxDB 3 Java Client Configuration

The InfluxDB 3 Java client uses `java.time.Duration` to set timeouts for the REST Write API and Query API:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("http://localhost:8181")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .writeTimeout(Duration.ofSeconds(10))
    .queryTimeout(Duration.ofSeconds(30))
    .build();
~~~

- `writeTimeout` limits the wait time for the REST Write API; client documentation states a default of 10 seconds.
- `queryTimeout` is used to compute the gRPC deadline for the Query API; the default is `null`, meaning a query can wait/run indefinitely if the application does not set a timeout.
- The old `timeout` property was deprecated in Java client 3 v1.4.0; use the clearer `writeTimeout` and `queryTimeout`.

A timeout is a client wait limit—not how long a point is stored in the database, not retention, and not timestamp precision.

## 6. InfluxDB Java Client 2.x: WritePrecision Paired with Epoch Number

Java client 2.x uses artifact `com.influxdb:influxdb-client-java` and works with InfluxDB 2.x/Flux. The examples below use the v8.0.0 API of client 2.x.

### 6.1. Writing a Point with Milliseconds

~~~java
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import java.time.Instant;

Instant observedAt = Instant.parse("2025-01-01T00:00:00.123456789Z");

Point point = Point.measurement("temperature")
    .addTag("device", "s07")
    .addField("temp_c", 28.4)
    .time(observedAt.toEpochMilli(), WritePrecision.MS);

WriteApiBlocking writeApi = client.getWriteApiBlocking();
writeApi.writePoint(point);
~~~

Here `toEpochMilli()` has already discarded the microsecond and nanosecond portions. `WritePrecision.MS` tells the server that the integer passed in is milliseconds.

### 6.2. Writing a Point Preserving Nanoseconds

~~~java
long epochNanos = toEpochNanos(observedAt);

Point point = Point.measurement("temperature")
    .addTag("device", "s07")
    .addField("temp_c", 28.4)
    .time(epochNanos, WritePrecision.NS);

writeApi.writePoint(point);
~~~

Do not pass `observedAt.toEpochMilli()` paired with `WritePrecision.NS`. The two valid options are:

- Epoch milliseconds + `WritePrecision.MS`.
- Epoch nanoseconds + `WritePrecision.NS`.

### 6.3. Writing a POJO with an Instant Timestamp

Client 2.x supports mapping a timestamp from a POJO field annotated with `@Column(timestamp = true)`:

~~~java
@Measurement(name = "temperature")
public class Temperature {
    @Column(tag = true)
    public String device;

    @Column
    public Double tempC;

    @Column(timestamp = true)
    public Instant time;
}
~~~

When writing the measurement, pick the precision matching the mapped data:

~~~java
Temperature value = new Temperature();
value.device = "s07";
value.tempC = 28.4;
value.time = observedAt;

writeApi.writeMeasurement(WritePrecision.NS, value);
~~~

Specifying precision explicitly on the write call lets readers of the code see the timestamp unit being sent. If an application has multiple producers using different precisions, specify it at each call rather than relying on an implicit default.

### 6.4. Writing Line Protocol

With `writeRecord`, precision is passed directly:

~~~java
writeApi.writeRecord(
    WritePrecision.NS,
    "temperature,device=s07 temp_c=28.4 1735689600123456789");
~~~

If the line protocol has no timestamp, the server uses the current time. If it includes a numeric timestamp, the unit must match `WritePrecision`.

## 7. InfluxDB Java Client 3.x: Instant and Point Precision

Java client 3.x is a separate artifact `com.influxdb:influxdb3-java`, package `com.influxdb.v3.client`. Do not use `com.influxdb.client.*` imports from client 2.x for this API.

According to client 3 v1.11.0 documentation, Point examples use `java.time.Instant` directly:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;
import java.time.Instant;

Instant observedAt = Instant.parse("2025-01-01T00:00:00.123456789Z");

Point point = Point.measurement("temperature")
    .setTag("device", "s07")
    .setField("temp_c", 28.4)
    .setTimestamp(observedAt);

client.writePoint(point);
~~~

### 7.1. Point Is Always Sent with Nanosecond Precision

In Java client 3.x:

- `Point.setTimestamp(Instant)` accepts a Java instant and converts it to nanosecond epoch.
- `client.writePoint(point)` serializes the Point with nanosecond precision.
- `ClientConfig.Builder.writePrecision(...)` does not change precision when writing `Point` objects; this setting applies to write APIs using line protocol records.
- Java client 3 v1.10.0 release notes explicitly state the change ensuring nanosecond precision when writing `Point`.

Therefore, do not try setting `writePrecision(MS)` to round a `Point` that already has an `Instant`. If you need intentional rounding, round the `Instant` before assigning it to the Point; or use line protocol with an explicitly chosen precision.

### 7.2. Writing Raw Line Protocol with Configured Precision

`ClientConfig.Builder.writePrecision` takes effect for line protocol records:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.config.ClientConfig;
import com.influxdb.v3.client.write.WritePrecision;

ClientConfig config = new ClientConfig.Builder()
    .host("http://localhost:8181")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .writePrecision(WritePrecision.MS)
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    client.writeRecord(
        "temperature,device=s07 temp_c=28.4 1735689600123");
}
~~~

Here `writePrecision(MS)` indicates that `1735689600123` in the line protocol is milliseconds. If writing a `Point`, the client still sends nanosecond timestamps.

### 7.3. Precision Enums in the Two Clients

Both Java clients have the common values `S`, `MS`, `US`, `NS`, but in different packages:

| Client | Import |
|---|---|
| InfluxDB 2.x | `com.influxdb.client.domain.WritePrecision` |
| InfluxDB 3.x | `com.influxdb.v3.client.write.WritePrecision` |

Do not import the wrong enum just because the class names match. Verify the dependency and package before copying examples from documentation of another generation.

## 8. Timestamps in Java Query Results

### 8.1. InfluxDB 2.x Flux Results

Java client 2.x returns Flux results via `FluxTable`/`FluxRecord`. `FluxRecord.getTime()` returns the point in time as an `Instant`:

~~~java
for (FluxTable table : queryApi.query(flux)) {
    for (FluxRecord record : table.getRecords()) {
        Instant time = record.getTime();
        System.out.println(DateTimeFormatter.ISO_INSTANT.format(time));
    }
}
~~~

Keep `Instant` throughout the business layer. Only convert to `long` when integrating with APIs or formats that require a specific epoch unit.

### 8.2. InfluxDB 3.x Flight SQL Results

The Java client 3.x Query API uses Arrow Flight SQL. The API documentation specifies that timestamps in `Stream<Object[]>` are returned as nanoseconds since Unix epoch.

~~~java
String sql = "SELECT time, temp_c FROM temperature ORDER BY time DESC LIMIT 10";

try (Stream<Object[]> rows = client.query(sql)) {
    rows.forEach(row -> {
        long epochNanos = ((Number) row[0]).longValue();
        Instant time = fromEpochNanos(epochNanos);
        double temperature = ((Number) row[1]).doubleValue();

        System.out.println(time + " => " + temperature);
    });
}
~~~

Do not call `Instant.ofEpochMilli(epochNanos)`: the query value is nanoseconds. Use `fromEpochNanos` to convert with the right unit.

When processing Arrow vectors or `queryBatches`, a column's physical type depends on the schema/result vector; inspect the schema instead of forcing every time column to `String`.

## 9. Choosing the Right Precision for Each Data Source

| Data source | Usually sufficient precision | What to verify |
|---|---|---|
| Room temperature every 10 seconds | S or MS | Two samples from the same device do not fall in the same second |
| CPU metric every 1 second | S | One series does not emit multiple samples within the same second |
| Gateway emitting millisecond events | MS | The source actually distinguishes milliseconds |
| Microsecond measurement device | US | Drivers/clocks preserve microseconds |
| Transactions or events needing nanoseconds | NS | The source genuinely supplies this resolution without prior rounding |

InfluxDB recommends using the coarsest precision that meets requirements. Finer precision produces longer timestamp payloads and can increase ingest cost; overly coarse precision can cause multiple samples in the same series to collide on the same timestamp.

Do not use `NS` merely because it is the default. Conversely, do not force all data down to `S` just to reduce digit count.

## 10. Duplicate Timestamps and Overwrite Behavior

InfluxDB identifies a point by its table/measurement, tag set, and timestamp. If two writes share the same identity, they are treated as duplicate points.

### 10.1. Consequences of Rounding Too Coarsely

Suppose a device sends two measurements within the same millisecond:

~~~text
temperature,device=s07 temp_c=28.4 1735689600123456000
temperature,device=s07 temp_c=28.6 1735689600123456500
~~~

If the application truncates both timestamps to the same millisecond, the two points end up with the same measurement/table, tag set, and timestamp. Then you no longer have two independent observations as intended.

Before lowering precision, check the maximum frequency of each series and whether two events can occur within the same time unit.

### 10.2. Duplicate Behavior Differs Between InfluxDB 2.x and 3 Core

- **InfluxDB 2.x:** field sets of points with identical identity are merged; if the same field key is written again, the new value overwrites the old one.
- **InfluxDB 3 Core:** writes with identical identity are also merged, but if the same field key conflicts, which value is kept is not guaranteed to be deterministic. Do not rely on resending the same timestamp to update a "last value".

If you need to store both events, ensure timestamps or tag sets distinguish them or design an appropriate identity. If you need the latest state in InfluxDB 3, consider an append-only model and querying the latest value instead of relying on non-deterministic overwrites.

### 10.3. Adding a Field Does Not Make a Point Unique

Two points with the same table, tag set, and timestamp still share the same identity even if their field sets differ. Adding a `version=2` field does not create a new point. To keep two events independent, distinguish their identity using the timestamp or a meaningful business tag; do not add random tags if doing so causes uncontrolled cardinality growth.

## 11. Common Time Conversion Errors

| Error | Consequence | Fix |
|---|---|---|
| Using `System.currentTimeMillis()` with `WritePrecision.NS` | Wrong timestamp unit, falls near epoch | Use `MS` or convert properly to ns |
| Using `Instant.toEpochMilli()` when nano is needed | Loses sub-millisecond fraction | Use `toEpochNanos()` |
| Using `Instant.getEpochSecond()` with `MS` | Timestamp is 1,000x too small | Multiply/convert with the right unit |
| Sending ns value with `MS` precision | Timestamp shifts far into the future | Match the numeric value with precision |
| Using `LocalDateTime` without ZoneId | Cannot determine a unique instant | Attach timezone/offset then call `toInstant()` |
| Using host default timezone | Timestamps diverge across environments | Specify `ZoneId` explicitly |
| Using `Duration` as a timestamp | No epoch origin | Compute relative to a base `Instant` |
| Using `Duration.ofDays(1)` for calendar days across DST | Window shifts by local time | Compute via `ZonedDateTime`/`Period` |
| Using overly coarse precision | Multiple points in the same series collide on timestamp | Choose finer precision or distinct identity |
| Thinking v3 Point obeys `writePrecision(MS)` | Point is still sent in nanoseconds | Round `Instant` beforehand or use line protocol |
| Importing `WritePrecision` from wrong package | Compile error or wrong client | Import enum matching client 2.x/3.x |
| Parsing v3 query timestamp as milliseconds | Incorrect date/time | Convert epoch nanoseconds via `fromEpochNanos()` |

## 12. Hands-On Exercise: Writing a Measurement with Instant and Query Window

### 12.1. Scenario

A gateway sends temperature for sensor `s07`. The gateway provides the measurement timestamp `2025-01-01T00:00:00.123456789Z`. The application needs to:

1. Preserve the observation timestamp.
2. Write with Java client 2.x using nanosecond precision.
3. Write with Java client 3.x using `Instant`.
4. Query the data back over a 5-minute window.
5. Compare the returned timestamp against the original instant.

### 12.2. Normalize the Source Instant

~~~java
Instant observedAt =
    Instant.parse("2025-01-01T00:00:00.123456789Z");

long epochNanos = toEpochNanos(observedAt);

if (!fromEpochNanos(epochNanos).equals(observedAt)) {
    throw new IllegalStateException("Timestamp conversion lost precision");
}
~~~

This round-trip check detects conversion errors before sending data.

### 12.3. Write with Java Client 2.x

~~~java
Point point = Point.measurement("temperature")
    .addTag("device", "s07")
    .addField("temp_c", 28.4)
    .time(epochNanos, WritePrecision.NS);

writeApi.writePoint(point);
~~~

### 12.4. Write with Java Client 3.x

~~~java
com.influxdb.v3.client.Point point3 =
    com.influxdb.v3.client.Point.measurement("temperature")
        .setTag("device", "s07")
        .setField("temp_c", 28.4)
        .setTimestamp(observedAt);

client3.writePoint(point3);
~~~

The 3.x `Point` serializes timestamps in nanoseconds. No need to call `toEpochMilli()` before setting the timestamp.

### 12.5. Create a 5-Minute Window

~~~java
Instant stop = observedAt.plus(Duration.ofMinutes(5));
Instant start = observedAt;

String startText = DateTimeFormatter.ISO_INSTANT.format(start);
String stopText = DateTimeFormatter.ISO_INSTANT.format(stop);
~~~

Use `startText` and `stopText` in a Flux range or SQL time predicate matching the running client/server. The half-open interval `[start, stop)` keeps consecutive windows from overlapping at boundaries.

### 12.6. Verification

- Query back the point's `time`.
- With InfluxDB 2.x, check that `FluxRecord.getTime()` equals the same `Instant`.
- With InfluxDB 3.x, read the epoch nanosecond number and convert with `fromEpochNanos()`.
- Compare with `Instant.equals()` instead of comparing truncated formatted strings.
- If instants do not match, check the write-call precision, pre-write conversion, and source data timezone.

## 13. Java Application Implementation Checklist

### When Receiving Time from a Source

- [ ] Know whether the timestamp is observation time or ingest time.
- [ ] Identify whether input data is UTC, offset, or local date-time.
- [ ] Convert `OffsetDateTime`/`ZonedDateTime` to `Instant`.
- [ ] Do not use `LocalDateTime` as an instant without attaching a `ZoneId`.
- [ ] Check that the timestamp falls within the range supported by InfluxDB.

### When Writing

- [ ] Choose `WritePrecision` matching the epoch unit.
- [ ] Do not use `toEpochMilli()` if micro/nanoseconds must be preserved.
- [ ] Use client 3.x `Point.setTimestamp(Instant)` when keeping nanoseconds.
- [ ] Remember that client 3.x `writePrecision` does not change `Point` precision.
- [ ] Choose the coarsest precision that causes no collisions.
- [ ] Ensure duplicate identity does not unintentionally merge two observations.
- [ ] Specify package/client version clearly to avoid wrong imports.

### When Querying and Computing Windows

- [ ] Use `Instant` for start/stop.
- [ ] Use `Duration` for window lengths.
- [ ] Consistently apply the `[start, stop)` convention.
- [ ] Convert returned timestamps with the right unit before constructing `Instant`.
- [ ] Set an appropriate `queryTimeout` when using Java client 3.x.

## 14. Exercises and Solutions

### Exercise 1 — Choosing Precision

An application has timestamp `2025-01-01T00:00:00.123456789Z`, but only needs milliseconds. Which method and precision should be used?

**Answer:** `instant.toEpochMilli()` with `WritePrecision.MS`. The remaining `.456789` micro/nanosecond fraction is discarded.

### Exercise 2 — Preserving Nanoseconds in Java Client 2.x

An integer nanosecond timestamp must be passed. What is the right formula?

**Answer:** `epochSecond * 1_000_000_000L + nano`, using `Math.multiplyExact` and `Math.addExact`; send with `WritePrecision.NS`.

### Exercise 3 — Java Client 3.x Point

You set `ClientConfig.Builder.writePrecision(WritePrecision.MS)` but write `Point.setTimestamp(instant)`. What precision is used to serialize the timestamp?

**Answer:** Nanoseconds. The `writePrecision` setting does not apply to `Point`; the client sends `Point` with `WritePrecision.NS`.

### Exercise 4 — Duration or Instant?

A task needs to query the last 15 minutes. Which types represent the window and query bounds?

**Answer:** `Duration.ofMinutes(15)` represents the length; `Instant.now()` is the stop bound and `stop.minus(duration)` is the start bound.

### Exercise 5 — LocalDateTime

A producer sends `2025-01-01T07:00` without a timezone. Can it be converted directly to an epoch?

**Answer:** No. You must know the business timezone, attach a `ZoneId`, and then convert to `Instant`.

### Exercise 6 — Duplicate Timestamps After Rounding

A device emits two events within the same millisecond. The application rounds timestamps down to second precision. What is the risk?

**Answer:** The two events may share the same table/measurement, tag set, and timestamp; InfluxDB treats them as duplicate points. Pick an appropriate precision or distinct identity to keep both.

### Exercise 7 — Parsing InfluxDB 3 Query Results

The Query API returns `1735689600123456789`. Should you use `Instant.ofEpochMilli()` or `fromEpochNanos()`?

**Answer:** `fromEpochNanos()`, because the Java client 3 Query API returns timestamps in nanoseconds since Unix epoch.

### Exercise 8 — Query Timeout

An application uses Java client 3.x and does not configure `queryTimeout`. What can happen?

**Answer:** The default `queryTimeout` is `null`; queries can wait or run indefinitely. Set a timeout according to the application's time budget.

### Exercise 9 — Calendar Day vs. 24 Hours

A report needs data from 00:00 to 00:00 the next day in a local timezone with DST. Should `Duration.ofDays(1)` always be used?

**Answer:** No. `Duration.ofDays(1)` is always 24 hours; compute the two calendar-day bounds using `ZonedDateTime`/`LocalDate`, then convert each bound to `Instant`.

### Exercise 10 — InfluxDB 3 Duplicate Writes

Two writes share the same table, tag set, timestamp, and field key, but have different values. Can you rely on the last write winning?

**Answer:** No. InfluxDB 3 Core does not guarantee deterministic retention of a specific value on duplicate field conflicts. Use append-only or distinct identities rather than relying on overwrites.

### Self-Check Questions

1. **What does `Instant` represent?** A point in time on the UTC timeline.
2. **What does `Duration` represent?** A time span in seconds and nanos.
3. **When does the epoch start?** `1970-01-01T00:00:00Z`.
4. **At what precision does InfluxDB store timestamps internally?** Nanoseconds.
5. **What does `WritePrecision.S` mean?** Input timestamp numbers are in seconds.
6. **What does `WritePrecision.US` mean?** Input timestamp numbers are in microseconds.
7. **What does `Instant.toEpochMilli()` lose?** Any sub-millisecond time fraction.
8. **Why use `Math.multiplyExact`?** To detect overflow when converting epoch seconds to nanoseconds.
9. **Does `LocalDateTime` contain enough information to create an `Instant`?** No; a `ZoneId` or offset is required.
10. **How long is `Duration.ofDays(1)`?** Exactly 24 hours, not always one calendar day across DST.
11. **Where does Java client 2.x pass precision?** In `WritePrecision` on `Point.time`, `writeRecord`, or `writeMeasurement`.
12. **Which annotation maps a timestamp on a client 2.x POJO?** `@Column(timestamp = true)`.
13. **Which method on Java client 3.x `Point` takes an `Instant`?** `Point.setTimestamp(Instant)`.
14. **With what precision is a client 3.x `Point` serialized?** Nanoseconds.
15. **Does client 3.x's `writePrecision` config change `Point` precision?** No; it applies to line protocol records.
16. **In what numeric unit do Java client 3.x queries return timestamps?** Nanosecond epoch.
17. **Are queue timeout and timestamp precision related?** No; timeout is a wait limit, precision is the timestamp unit.
18. **Why is overly coarse precision dangerous?** It can cause two events in the same series to have the same timestamp.
19. **What identifies a duplicate point?** Measurement/table, tag set, and timestamp.
20. **Does InfluxDB 3 Core guarantee the later write wins on duplicates?** No; field conflicts can be non-deterministic.

## 15. Official References

- [InfluxDB 2.x — Java client library repository and examples](https://github.com/influxdata/influxdb-client-java).
- [InfluxDB 2.x — Java client API guide](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/).
- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
- [InfluxDB 3 Core — Java client release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/).
- [InfluxDB 3 Java client — ClientConfig API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/config/ClientConfig.html).
- [InfluxDB 3 Java client — ClientConfig.Builder API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/config/ClientConfig.Builder.html).
- [InfluxDB 3 Java client — Point API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/Point.html).
- [InfluxDB 3 Core — Write API timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Line protocol timestamp and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB 2.x — Optimize writes and choose timestamp precision](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
- [Java SE — Instant API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html).

**Remember:** Use `Instant` to represent points in time, `Duration` to represent time spans, and `WritePrecision` to declare numeric timestamp units. Java client 2.x requires epoch numbers and precision to match; Java client 3.x `Point.setTimestamp(Instant)` sends nanoseconds, while `writePrecision` applies to line protocol. Pick the coarsest precision that still distinguishes events, keep UTC consistent, and check duplicate behavior for the exact InfluxDB generation.
