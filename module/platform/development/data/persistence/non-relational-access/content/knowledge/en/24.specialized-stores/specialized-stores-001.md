# Accessing Time-Series Stores by Measurement, Labels, and Time Range

A Java service receives temperature readings from 50,000 devices, each sending one data point every 10 seconds. The API needs to return a temperature chart for **device d42, tenant t1, over 24 hours**, divided into 5-minute intervals. A beginner might write "fetch all records with `metric=temperature` and then filter by time in Java". The query may still work with a few thousand sample records, but it will quickly become expensive when the system stores billions of points and many devices. An effective approach is to specify **which measurement**, **which labels**, **which time range**, and **which resolution** before asking the system to return data.

This lesson belongs to the **Specialized Stores** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module studies how Java applications access NoSQL models such as MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while evaluating drivers, read/write design, indexing, consistency, transactions, scaling, and error handling. A time-series store (time-series database, **TSDB**) does not automatically replace all of those stores; it adds a specialized access path for **time-varying values**.

The lesson focuses on **measurement/metric, labels/tags, timestamp, time range**, filtering and time-grouping queries, cardinality cost, retention/downsampling, along with examples using **TimescaleDB + JDBC**, **InfluxDB 2.x + Java client**, and **Prometheus + HTTP/PromQL**. These three systems have different syntax and semantics; the examples are marked by version and are not treated as directly interchangeable APIs.

> **Principle:** A time-series query must define at minimum **the measurement, allowed label set, finite time range, resolution, and result limit**. Specifying "the temperature of every device across all history" is not an appropriate default query for a dashboard endpoint.

## 1. What Is Time-Series Data?

A **time series** is a sequence of observations associated with points in time, typically used to describe an entity or group of entities over time. For example:

- Temperature of a sensor: `temperature_celsius`.
- API error rate: `http_requests_total` by `service` and `status`.
- CPU usage of a node: `cpu_usage_percent` by `cluster` and `node`.
- Number of lessons completed per minute: `lesson_completion_events` by `course`.
- Query latency of Cassandra/MongoDB/Neo4j recorded by an exporter by `operation`.

A typical data point consists of:

| Component | Meaning | Example |
| --- | --- | --- |
| **Measurement / metric** | Name of the quantity or measurement type | `device_temperature` |
| **Timestamp** | Time of observation | `2026-11-29T07:30:00Z` |
| **Labels / tags / dimensions** | Attribute set identifying/grouping a series | `tenant=t1`, `device=d42`, `site=hcm` |
| **Fields / value** | Measured numeric value or payload | `value=26.4` |
| **Unit** | Unit of measurement | `°C` |
| **Quality / metadata** | Measurement status, source, event version | `quality=OK`, `eventId=e900` |

Example of a series across observation points:

```text
measurement: device_temperature
labels: {tenant=t1, device=d42, site=hcm}
timestamp (UTC)           value (°C)
2026-11-29T07:30:00Z      26.4
2026-11-29T07:30:10Z      26.6
2026-11-29T07:30:20Z      26.3
2026-11-29T07:30:30Z      26.8
```

The difference from an ordinary transactional table is not just having a `created_at` column. TSDBs are typically optimized for these characteristics: **time-ordered append writes**, time-range filtering, grouping by labels, time-window calculations, compressing/partitioning data into chunks, and applying retention policies to old data.

### 1.1. Access Diagram from a Java Application

```mermaid
flowchart LR
    S["Devices / metrics exporter"] --> I["Ingest: validation, timestamps, tags"]
    I --> W["Time-series store"]
    API["Java query API"] --> Q["Measurement + labels + [start,end)"]
    Q --> W
    W --> A["Filter points and aggregate by bucket"]
    A --> D["DTO: timestamp, value, quality"]
    D --> C["Dashboard / alert / report"]
```

Data ingestion and the query API can be two separate flows. A system may use Kafka/a queue to receive events, Redis cache for hot charts, Cassandra/MongoDB as the authoritative event source, and a TSDB as a **time-specialized read model**. You must determine which store is the **source of truth** and how stale data in the TSDB is allowed to be.

## 2. Measurement, Labels, and Values: Not Everything Should Be a Label

The same quantity can be observed across multiple series. In metrics systems like Prometheus, a series is identified by **metric name + set of label values**. In InfluxDB, the concepts of measurement, tag set, and field key together with timestamp create a data organization path specific to the engine version; TimescaleDB uses **SQL tables, columns, and indexes**.

A system-independent way to think about it:

```text
series identity ≈ measurement + label set (+ field key depending on TSDB)
point           = series identity + timestamp + value(s)
query           = measurement + label predicates + time window
```

For example:

```text
device_temperature{tenant="t1",device="d42",site="hcm"}
device_temperature{tenant="t1",device="d43",site="hcm"}
device_temperature{tenant="t2",device="d42",site="hn"}
```

These are **three distinct series** because their label sets differ. If each event has its own `eventId` stored as a label, the system can create **one series per event**, instead of a sequence of points per device.

### 2.1. Choosing Labels and Fields Based on Access Patterns

| Attribute | Should It Be a Label/Tag? | Why |
| --- | --- | --- |
| `environment=prod/staging` | Usually yes | Few values, frequently filtered/grouped |
| `service=learning-api` | Usually yes | Key query dimension |
| `region=ap-southeast-1` | Usually yes | Few values, useful for dashboards |
| `deviceId` | Depends on TSDB type and scale | Useful for selecting a device, but can create very many series |
| `userId` | Very cautiously, especially for Prometheus metrics | Values grow large; cardinality and privacy risks |
| `eventId` / `requestId` | **No** for monitoring metric labels | Nearly unique value per event |
| `rawPayload` / stack trace | No | Large payload, does not serve grouping/indexing |
| `value=26.4` | No | Continuously varying measured value, belongs in field/sample |
| `sensorModel` | Depends on selectivity | If few values and frequently filtered, can be a tag |

**Do not treat** all TSDBs identically: TimescaleDB can store `device_id` as a column and index it as needed, whereas Prometheus metrics strongly warn against labels with millions of values. Being able to store the data does not mean operational costs will be reasonable.

### 2.2. Estimating Cardinality

Suppose a metric has independent labels:

```text
environment:       3 values
region:            6 values
service:          40 values
instance:         50 values / service-region
status:            5 values

Approximate upper-bound number of series
= 3 × 6 × 40 × 50 × 5
= 180,000 series
```

This is a **combinatorial upper-bound estimate**, not an exact count if some combinations do not exist. Adding `requestId` with millions of values can turn a manageable design into one that consumes excessive RAM/index/storage. Cardinality also changes with **series churn**: containers/pods/devices continuously appearing create new series even when total active instances at any moment do not increase.

### 2.3. Labels Are Also a Security Concern

If users are allowed to pass raw filter expressions verbatim, they may try to query other tenants or craft overly broad queries. The Java service must obtain the tenant from the auth context and construct an **allowed query path**, not letting clients arbitrarily pick namespace/project/measurement and unbounded labels. Do not record personal IDs in Prometheus labels when logging/tracing or event storage can be used instead.

## 3. Observation Time, Receipt Time, and Time Zones

A sensor system might generate data at `07:30:00Z` but reach the server at `07:31:15Z` due to network loss. Two different timestamps exist:

- **Event time / observed_at:** when the measurement actually occurred.
- **Ingest time / received_at:** when the backend received and stored it.
- **Processing time:** when the worker computed/aggregated it.

Calculations such as "average temperature 07:30–07:35" typically use **event time**. Pipeline operations also need ingest time to detect late-arriving data and measure ingest latency.

```mermaid
sequenceDiagram
    participant Sensor as Sensor d42
    participant Queue as Buffer/Queue
    participant Java as Java ingest service
    participant TS as TSDB
    Sensor->>Queue: Event observed_at=07:30:00Z
    Note over Queue: Network outage, data arrives late
    Queue->>Java: Receive at 07:31:15Z
    Java->>TS: Write event timestamp=07:30:00Z
    Note over TS: Bucket by event time if contract requires
```

### 3.1. Use UTC and Half-Open Intervals

For the SQL and Flux queries/designs in this lesson, choose the time contract:

\[
[start,\,end)
\]

That is, **inclusive of start, exclusive of end**. For example, one UTC day:

```text
start = 2026-11-29T00:00:00Z
end   = 2026-11-30T00:00:00Z

Include: 2026-11-29T00:00:00Z
Include: 2026-11-29T23:59:59.999Z
Exclude: 2026-11-30T00:00:00Z
```

Advantage: two consecutive windows `[00:00, 01:00)` and `[01:00, 02:00)` **do not overlap at the boundary**. When the UI uses the `Asia/Ho_Chi_Minh` timezone, a local day must be converted to **the corresponding two UTC instants**; do not assume "00:00 UTC" is 00:00 local time.

**Note on API differences:** Prometheus HTTP `query_range` evaluates PromQL at step timestamps `start, start+step, ... ≤ end` (including `end` if it falls on the step grid); this is an *evaluation timestamp grid*, not completely identical to SQL raw-point filtering with `ts < end`. To return an exact `[start,end)` API contract, Java must explicitly determine/adjust the evaluation grid and handle boundaries clearly.

### 3.2. Do Not Pass Ambiguous String Timestamps

Avoid `2026-11-29 07:30` because it lacks a timezone. In Java, prefer:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate localDay = LocalDate.of(2026, 11, 29);

Instant start = localDay.atStartOfDay(userZone).toInstant();
Instant end = localDay.plusDays(1)
    .atStartOfDay(userZone).toInstant();

// For local day 2026-11-29 in Vietnam:
// start = 2026-11-28T17:00:00Z
// end   = 2026-11-29T17:00:00Z
```

Do not compute the next day with `start.plus(Duration.ofDays(1))` if the contract is a **local day in a DST region**; a calendar day can be 23 or 25 hours long. Vietnam currently does not observe DST, but platform code may serve multiple timezones.

## 4. Defining Queries from Access Patterns

Before choosing a TSDB, write down the questions the API needs to answer:

| Use Case | Measurement | Labels/Keys | Time Window | Result Shape |
| --- | --- | --- | --- | --- |
| Sensor chart | `device_temperature` | tenant + device | 24 hours | 288 5-minute average points |
| P95 API latency | `http_server_duration_seconds` / appropriate histogram | service + region | 1 hour | p95 per minute |
| HTTP error rate | `http_requests_total` | service + status | 15 minutes | requests/sec |
| Completion activity | `lesson_completed_events` | tenant + course | 7 days | event count per hour |
| Silent device detection | `heartbeat` | tenant + device | 10 minutes | latest timestamp |
| Investigation export | `device_temperature` | a defined group of devices | one month | checkpointed job, not 200 ms HTTP |

Each API needs to state **acceptable freshness**, maximum series count, maximum raw points, missing-data handling, and resolution. An endpoint that "fetches all data for Java to compute on its own" makes cost and results hard to control.

### 4.1. Avoid Unbounded Queries

```text
BAD:  SELECT all value WHERE metric=temperature;
GOOD: SELECT temperature for tenant=t1, device=d42,
      2026-11-29T00:00:00Z <= ts < 2026-11-30T00:00:00Z,
      5-minute bucket, maximum 288 result points.
```

Even with a time range, a query across **every** device/tenant can still read a huge amount of data. Both **series scope** and **time scope** must be bounded.

## 5. Architecture for Choosing a Specialized Store

No single engine shares one query language across all TSDBs. Three common directions:

| Store | Access Model | Strengths to Leverage | Things to Watch |
| --- | --- | --- | --- |
| **TimescaleDB** (PostgreSQL extension) | SQL/JDBC, time-based hypertables/chunks | SQL filtering/joins, indexes, bucket aggregation, PostgreSQL transactions within supported scope | Chunk/index design, retention, ingest throughput, SQL plan |
| **InfluxDB 2.x** | Measurement, tags, fields; line protocol + Flux | Time-series ingest, measurement/tag/time queries, window aggregation | High tag cardinality, Flux/2.x lifecycle, InfluxDB 3.x uses different APIs/languages |
| **Prometheus** | Metric name + label set; PromQL + HTTP API | Monitoring metrics, counter rates, alert/recording rules, query_range | Cardinality/churn; unsuitable as a business event store by user ID; retention/HA |
| **Cassandra** | Partition/bucket by key and time | High event volume with predefined access patterns | Self-managed bucketing, aggregation/retention, and partition size |
| **MongoDB time series collections** | Measurement documents, metadata and time field | Integration with document model alongside the app, aggregation pipeline | Metadata/index/schema/transaction rules depend on version |
| **Redis** | Cache for chart results or latest value | Fast access for precomputed windows | Not a long-term history store on its own without suitable types/modules |

In this module, MongoDB/Redis/Cassandra/Neo4j each keep their own roles; for instance, Neo4j stores prerequisite relationships between skills, not as the default engine for 5-minute temperature averages. The choice should be based on **real queries, cardinality, freshness, durability, data lifecycle, and operational cost**, not merely an ingest benchmark claiming high points/second.

### 5.1. Data Flow with an Authoritative Source

```mermaid
flowchart LR
    A["Client / device / event producer"] --> B["Ingest + validation"]
    B --> C["Queue/outbox, eventId + version"]
    C --> D["Timeseries projection"]
    D --> E["Java query API [start,end)"]
    C --> F["Archive/source of truth"]
    E --> G["Dashboard"]
    D -. "replay/reconcile" .-> F
```

If the TSDB is the authoritative source, appropriate backup/retention and recovery are needed. If the TSDB is a rebuildable projection, you must store watermarks, event IDs, and a way to replay within the retention period. **Do not** assume a successful write to the TSDB automatically commits transactions in MongoDB, Cassandra, Redis, or Neo4j.

## 6. TimescaleDB: Tables and Hypertables for Measurement Data

The example uses TimescaleDB 2.x with modern hypertable syntax; check the running extension edition/version. The table stores one point per timestamp and event ID:

```sql
CREATE TABLE telemetry_points (
    tenant_id     text NOT NULL,
    device_id     text NOT NULL,
    metric_name   text NOT NULL,
    ts            timestamptz NOT NULL,
    event_id      uuid NOT NULL,
    value_double  double precision NOT NULL,
    unit          text NOT NULL,
    attributes    jsonb NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (tenant_id, device_id, metric_name, ts, event_id)
);

-- Modern hypertable API; check extension version.
SELECT create_hypertable(
    'telemetry_points',
    by_range('ts'),
    if_not_exists => TRUE
);
```

**Two important points:**

- `ts` is the event timestamp in UTC from the application perspective, stored as `timestamptz`. PostgreSQL stores an instant and displays it according to the session timezone.
- A hypertable partitions data into time chunks. Queries with `ts >= start AND ts < end` can reduce the set of chunks examined (*chunk pruning*), whereas queries lacking a time predicate can touch many chunks.

The PK contains `ts` because unique indexes on a time-based hypertable must include the relevant partitioning columns per TimescaleDB rules. `event_id` distinguishes two events with the same timestamp for a metric/device and helps deduplicate during replay; it **does not** imply globally unique event IDs across the whole table if the PK includes other columns.

### 6.1. Indexing for the Access Pattern

```sql
CREATE INDEX telemetry_lookup_time
ON telemetry_points (
    tenant_id, device_id, metric_name, ts DESC, event_id DESC
);
```

This index serves queries filtering equality on tenant/device/metric and reading in time order, though it partially overlaps with the index backing the PK. Use `EXPLAIN (ANALYZE, BUFFERS)` in a test environment to decide whether the extra index is worth its write/storage cost; **do not create every suggested index just because it looks like the access pattern**.

If you want to find `metric_name` across all devices of a tenant, the index path above depends on selectivity and column order; another read model/index may be needed. In TimescaleDB, aside from time chunk pruning, index usage still follows PostgreSQL planner rules.

### 6.2. Querying One Series in a Half-Open Interval

```sql
SELECT ts, event_id, value_double, unit
FROM telemetry_points
WHERE tenant_id = $1
  AND device_id = $2
  AND metric_name = $3
  AND ts >= $4
  AND ts < $5
ORDER BY ts ASC, event_id ASC
LIMIT $6;
```

The `$1...$6` syntax represents PostgreSQL parameters in the SQL example; in Java JDBC `PreparedStatement`, use `?`. Limiting the number of raw points avoids returning hundreds of thousands of points just to draw a 1,000-pixel-wide chart.

## 7. From Raw Points to Buckets: Operations Must Match Metric Types

A 24-hour chart query usually does not need to return every 10-second sample. A common approach is **time bucketing/downsampling**: grouping points into 5-minute intervals.

```sql
SELECT
    time_bucket('5 minutes', ts) AS bucket_start,
    avg(value_double) AS avg_celsius,
    min(value_double) AS min_celsius,
    max(value_double) AS max_celsius,
    count(*) AS sample_count
FROM telemetry_points
WHERE tenant_id = $1
  AND device_id = $2
  AND metric_name = 'device_temperature'
  AND ts >= $3
  AND ts < $4
GROUP BY bucket_start
ORDER BY bucket_start;
```

`time_bucket` belongs to the TimescaleDB extension. A half-open query range and UTC-aligned buckets clarify boundaries; for business bucketing by local day, timezone/origin must be handled explicitly rather than arbitrarily "adding 24 hours".

### 7.1. Gauges, Counters, and Events Do Not Share the Same Aggregation

| Metric Type | Example | Common Operations | Common Mistakes |
| --- | --- | --- | --- |
| **Gauge** | Temperature, CPU %, current capacity | `avg`, `min`, `max`, last sample | Summing all samples into a total temperature |
| **Monotonic Counter** | Total requests since process start | Reset-aware `rate`/`increase` | Averaging cumulative values to infer request count |
| **Event** | A lesson completion | `count` per bucket, event ID dedupe | Counting retry duplicates as new events |
| **Histogram** | Request latency distribution | Appropriate buckets/quantiles | Averaging percentiles across multiple groups |
| **State change** | Device switches to OFFLINE | Last-known state, state intervals | `avg` on status codes as continuous numbers |

**Do not** use the same `avg` operation for every quantity. When querying total HTTP requests per minute, a counter can reset after a restart; a negative difference between two samples does not mean the server "served -100 requests". Prometheus provides `rate`/`increase` to handle many counter-reset scenarios under its model.

### 7.2. Missing Samples Are Not Zero

If a sensor loses network connectivity for 10 minutes, that interval may have no samples. Returning `0°C` is a wrong conclusion when nothing was measured. Policies may include:

- Keeping gaps/nulls so the UI represents missing data.
- Carrying forward the latest value **only when** business rules allow it and with a freshness limit.
- Linear interpolation for certain engineering analyses, **never** applied arbitrarily to counters/events.
- Returning `sample_count`/`quality` so readers distinguish an average over 1 sample from 30 samples.

A bucket average that is syntactically valid SQL may still **lack sufficient measurement quality**. The API must document the semantics of missing/outlier handling.

## 8. Java JDBC Querying TimescaleDB with Bounds

Because TimescaleDB is PostgreSQL-compatible in many respects, Java can use JDBC, HikariCP, and `PreparedStatement` following familiar principles. The example below illustrates **one time range**, without creating a new pool per request:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

record Sample(Instant time, double value, String unit) {}

final class TimeSeriesRepository {
    private final DataSource dataSource;

    TimeSeriesRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<Sample> findRaw(
            String tenantId,
            String deviceId,
            String metricName,
            Instant startInclusive,
            Instant endExclusive,
            int requestedLimit) throws SQLException {

        if (startInclusive == null || endExclusive == null ||
            !startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException("Invalid range");
        }

        int limit = Math.min(Math.max(1, requestedLimit), 1000);

        String sql = """
            SELECT ts, value_double, unit
            FROM telemetry_points
            WHERE tenant_id = ?
              AND device_id = ?
              AND metric_name = ?
              AND ts >= ?
              AND ts < ?
            ORDER BY ts ASC, event_id ASC
            LIMIT ?
            """;

        List<Sample> result = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, deviceId);
            statement.setString(3, metricName);
            statement.setObject(4,
                OffsetDateTime.ofInstant(
                    startInclusive, ZoneOffset.UTC));
            statement.setObject(5,
                OffsetDateTime.ofInstant(
                    endExclusive, ZoneOffset.UTC));
            statement.setInt(6, limit);
            statement.setQueryTimeout(2);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    result.add(new Sample(
                        rs.getObject(
                            "ts", OffsetDateTime.class).toInstant(),
                        rs.getDouble("value_double"),
                        rs.getString("unit")
                    ));
                }
            }
        }
        return List.copyOf(result);
    }
}
```

**What is protected and what is not yet protected:**

1. The query specifies tenant, device, metric, and `[start,end)`, avoiding arbitrary history scans.
2. `PreparedStatement` binds parameters instead of concatenating user input into SQL.
3. `LIMIT 1000` caps returned rows, but **does not guarantee** the query always reads only 1,000 rows or completes under 2 seconds when the index plan is poor.
4. `setQueryTimeout(2)` is a driver/JDBC best-effort limit; an overall HTTP deadline, pool acquire timeout, cancellation, and retry budget are still needed.
5. `tenantId` must come from the auth context, and appropriate row-level security/roles may be needed; this example does **not** include complete auth mechanisms.
6. This read method only fetches **the first 1,000 samples in ascending order**, not full pagination for exports. For many points, cursor/keyset pagination is required rather than raising LIMIT to millions.
7. If `value_double` could be null or a special value, nullable mapping and a quality policy are needed; the example schema defines `NOT NULL`.

### 8.1. Keyset Pagination by Time + Event ID

Large `OFFSET` values often force the engine to walk past many rows only to discard them. With `ORDER BY ts ASC, event_id ASC`, you can store a cursor containing `lastTs` and `lastEventId`:

```sql
SELECT ts, event_id, value_double
FROM telemetry_points
WHERE tenant_id = $1
  AND device_id = $2
  AND metric_name = $3
  AND ts >= $4 AND ts < $5
  AND (ts, event_id) > ($6, $7)
ORDER BY ts ASC, event_id ASC
LIMIT $8;
```

This cursor is used once a previous page has been received; the first page **omits the cursor predicate**. You may need to encode/sign/encrypt the HTTP cursor bound to tenant/device/metric/range, and handle late-arriving records between pages. Keyset pagination does not automatically create an immutable snapshot, but it avoids expensive offset skipping in many problems.

## 9. InfluxDB 2.x: Measurement, Tags, Fields, and Timestamp

InfluxDB uses line protocol: a data point consists of measurement, tag set, field set, and timestamp. Example:

```text
device_temperature,tenant=t1,device=d42,site=hcm value=26.4 1795937400000000000
```

This line illustrates the **structure** `measurement,tags fields timestamp`; the numeric timestamp can be in **nanoseconds** if the protocol is configured for ns precision (the numeric value here is illustrative only and should not be assumed to correspond exactly to a timestamp from the text). In Java, use `Instant` and specify `WritePrecision` explicitly instead of multiplying timestamps manually without validation.

**Difference between tag and field in the InfluxDB 2.x model:**

| Component | Example | Role |
| --- | --- | --- |
| Measurement | `device_temperature` | Measurement type |
| Tag | `tenant=t1`, `device=d42` | Series-identifying attributes and efficient filtering/grouping |
| Field | `value=26.4` | Measured value to compute over |
| Timestamp | `2026-11-29T07:30:00Z` | Position in the time series |
| Bucket | `telemetry-retained-30d` | Storage and retention scope managed by InfluxDB |
| Organization | `learning-platform` | Administration/query/authorization scope in InfluxDB 2.x |

In InfluxDB 2.x, tags are heavily used for filtering/grouping predicates; turning every event ID into a tag can cause **series cardinality** to surge dramatically. Fields are not indexed like tags across all versions/engines; do not treat them as interchangeable. Differences in **InfluxDB 3.x** (SQL/InfluxQL engine/language and corresponding APIs) must be evaluated separately; do not copy a 2.x Flux query and assume it runs across all versions.

### 9.1. Flux Query by Measurement, Tag, and Range

```flux
from(bucket: "telemetry-retained-30d")
  |> range(
       start: 2026-11-29T00:00:00Z,
       stop:  2026-11-30T00:00:00Z
     )
  |> filter(fn: (r) =>
       r._measurement == "device_temperature" and
       r._field == "value" and
       r.tenant == "t1" and
       r.device == "d42"
     )
  |> aggregateWindow(
       every: 5m,
       fn: mean,
       createEmpty: false
     )
  |> yield(name: "mean_5m")
```

In Flux, `range(start, stop)` is **start inclusive, stop exclusive**; `_measurement` and `_field` filter the measurement type and field, while `tenant`/`device` are tags written with the point. `aggregateWindow` groups by each time window and preserves relevant group keys; if multiple distinct series exist due to other tags, you may receive **multiple tables/series** rather than a single merged series.

Do not let clients pass **raw Flux expressions** to an endpoint. Flux is a query language, not a bound parameter like JDBC `?`. The server should choose a query template and validate/escape passed values, or use an appropriate query API/AST/pattern with least-privilege bucket permissions.

### 9.2. Querying Multiple Tags Can Produce Multiple Groups

If you do not filter `device`, Flux may keep each device in a separate group. `aggregateWindow(mean)` typically produces **the average per device**, not by default a combined tenant-wide average. If the business requires a single aggregated value across all devices, you must actively **change the group keys/aggregation semantics** and consider point weighting.

Do not take a simple average of per-device averages when each device has different sample counts, unless the business explicitly wants equal weight per device.

## 10. Java InfluxDB 2.x: Writing and Reading with Scoped APIs

The Java client for InfluxDB 2.x commonly uses the `com.influxdb.client` package. The example assumes token, organization, and bucket come from secrets/config; do not hardcode tokens in source code:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import java.time.Instant;

String url = config.influxUrl();       // e.g. https://influx.example
char[] token = config.influxToken();   // secret, do not log
String org = config.influxOrg();
String bucket = config.influxBucket();

try (InfluxDBClient client =
         InfluxDBClientFactory.create(url, token, org, bucket)) {

    Point point = Point.measurement("device_temperature")
        .addTag("tenant", "t1")
        .addTag("device", "d42")
        .addTag("site", "hcm")
        .addField("value", 26.4)
        .time(Instant.now().toEpochMilli(), WritePrecision.MS);

    WriteApiBlocking write = client.getWriteApiBlocking();
    write.writePoint(bucket, org, point);
}
```

**Explanation:**

- `Point` produces properly formatted line protocol and escapes components instead of uncontrolled string concatenation.
- The timestamp here uses **current ingest/observed time for demo purposes only**; production should take event time from validated data and handle clock skew and late arrivals.
- `addTag("device",...)` creates a series-selecting label. With millions of devices, plan cardinality and throughput beforehand.
- `WriteApiBlocking` suits demos/synchronous paths; high-volume ingestion may require batching and backpressure with async APIs per client/version. Do not use blocking single-point writes inside hot HTTP callbacks without a budget.
- Create the InfluxDB client at the composition root and close it on shutdown in production; `try-with-resources` here illustrates the lifecycle of a standalone demo.
- Ensure the token is granted permissions only for the required bucket. A successful write does not guarantee projectors/alerts have read it or other stores have updated.

### 10.1. Querying from Java: Keep Window and Grouping Explicit

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

import java.util.List;

String flux = """
    from(bucket: "telemetry-retained-30d")
      |> range(start: 2026-11-29T00:00:00Z,
                stop: 2026-11-30T00:00:00Z)
      |> filter(fn: (r) =>
           r._measurement == "device_temperature" and
           r._field == "value" and
           r.tenant == "t1" and
           r.device == "d42")
      |> aggregateWindow(every: 5m,
           fn: mean, createEmpty: false)
    """;

List<FluxTable> tables = client.getQueryApi().query(flux, org);

for (FluxTable table : tables) {
    for (FluxRecord record : table.getRecords()) {
        // record.getTime() gives the timestamp;
        // record.getValue() gives the value (check type/null).
    }
}
```

`client` and `org` are dependencies configured from the previous example; the snippet focuses on querying. `getQueryApi().query` may materialize results in Java depending on the implementation. **Do not** run an unbounded full-bucket query and collect every table/record onto the heap; enforce a finite time window, series count, and returned row count, timeouts, and streaming options at large scale.

**Security:** in the snippet, tag values are hardcoded for readability. When accepting dynamic values, do not concatenate raw input into Flux; apply an allowlist/safe expression builder and bucket/tenant permissions. The API surface of InfluxDB 2.x and 3.x differs; this example is not guaranteed to work unchanged on 3.x.

## 11. Prometheus: Metric + Label Set and Windowed PromQL

**Prometheus** is a time-series store and query system especially popular for **monitoring/alerting**, not a natural place to store individual business events tied to unbounded `userId`/`eventId`. Each series is typically **metric name + label set**; samples consist of a numeric value and timestamp.

Example of a counter metric:

```text
http_requests_total{
  service="learning-api",
  environment="prod",
  status="200",
  region="ap-southeast-1"
}
```

Each combination of label values creates a distinct series. If `user_id` is placed in a label, series count grows with users and churn, making storage and queries difficult. Choose bounded labels such as service, normalized route, status code group, and environment; **never place request IDs or raw URLs containing variable IDs into labels**.

### 11.1. Querying a Gauge Over the 5 Minutes Before Each Evaluation Timestamp

```promql
avg_over_time(
  device_temperature_celsius{
    tenant="t1",
    device="d42"
  }[5m]
)
```

The expression computes the average of samples in the **5 minutes looking back from each evaluation timestamp**. If called via `query_range` with a 1-minute step, you receive **overlapping 5-minute sliding windows**, not disjoint 5-minute buckets like a default `GROUP BY time_bucket('5 minutes', ...)`.

An important mathematical point: a sample-based mean for an irregularly reporting device **does not automatically equal a time-weighted mean**. If a sensor drops samples or changes reporting frequency, you must define the calculation that fits the business requirement.

### 11.2. Counter: Compute Rate Instead of Averaging Cumulative Values

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="learning-api",
      environment="prod"
    }[5m]
  )
)
```

`rate` estimates the per-second rate of increase of a counter from samples in the 5-minute window and handles counter resets according to PromQL semantics. `sum by (service)` sums the rates of different series (instance/status/region) to get the total per service.

**Do not take `avg_over_time(http_requests_total[5m])` and treat it as requests/second.** A counter value is a cumulative total, not a rate. When you need the number of requests increased in a window, use `increase` (and understand PromQL extrapolation) or design appropriate event aggregation.

Order of operations matters: in most situations, apply `rate` **before** `sum` so the engine detects resets on each individual counter series. `rate(sum(http_requests_total)[5m])` is not simply equivalent and in many forms is invalid as a range-vector expression if written that way.

### 11.3. Latency Histograms and p95

With a **classic histogram** instrumented to produce `_bucket` series with an `le` label:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        service="learning-api"
      }[5m]
    )
  )
)
```

`histogram_quantile` approximates a quantile from classic histogram buckets. If the application uses **native histograms** or different metric names/instrumentation, the expression must be adapted for the histogram type and Prometheus version. **Do not** sum/average per-instance p95 values and treat that as an exact aggregate p95; quantiles do not combine that way.

### 11.4. Common Grouping Operations in PromQL

| Goal | Illustrative PromQL | Caveat |
| --- | --- | --- |
| CPU per instance | `process_cpu_seconds_total{service="learning-api"}` | This is a CPU time counter; for CPU utilization rate, compute `rate` |
| Request rate by service | `sum by(service)(rate(http_requests_total[5m]))` | High-cardinality labels make sum expensive |
| Serving instance count | `count by(service)(up{job="learning-api"})` | `up=0` is still a series; for healthy count, use `sum by(service)(up{...})` when appropriate |
| Average temperature per device | `avg_over_time(device_temperature_celsius[5m])` | Window slides across evaluation steps |
| Sample count in 5 minutes | `count_over_time(device_temperature_celsius[5m])` | Counts samples, not deduplicated events |

Metric names and labels in examples are **hypothetical** application names. They must match actual exporters/instrumentation. Prometheus also has semantics for stale/missing series and scrape intervals; do not infer "no sample" means a value of 0.

## 12. HTTP `query_range`: Evaluation Timestamps and Resolution

The Prometheus HTTP API provides the endpoint:

```text
GET /api/v1/query_range
  ?query=<encoded PromQL>
  &start=<RFC3339 or Unix timestamp>
  &end=<RFC3339 or Unix timestamp>
  &step=<duration or seconds>
```

Where:

- `query` is a **URL-encoded** PromQL expression, not a raw user-supplied string.
- `start` is the first evaluation timestamp.
- `end` is the last requested evaluation timestamp; a point at `end` can appear if it aligns with the step grid.
- `step` is the interval between evaluations. A very long range + very small step produces huge numbers of returned points.

For example: a 24-hour window with a 60-second step produces roughly **1,441 evaluation timestamps** if both endpoints are included and all steps align. If an application API wants at most 1,440 samples and a `[start,end)` contract, it must explicitly choose `endExclusive - step` or filter evaluation timestamps `< endExclusive`, while accounting for grid alignment. Do not apply a formula mechanically when `step` does not evenly divide `duration`.

### 12.1. API Response Contract

A typical successful response (abbreviated):

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "service": "learning-api"
        },
        "values": [
          [1795900000, "12.4"],
          [1795900060, "13.1"]
        ]
      }
    ]
  }
}
```

Epoch numbers here illustrate the JSON structure; do not use them to infer specific timestamps from the text. Sample values are returned as **strings** in JSON to support representing special values. In Java, parse `NaN`/`+Inf`/`-Inf` and missing samples according to UI semantics. `resultType` can differ between instant queries and range queries; do not force arbitrary responses into matrix.

An HTTP 200 does not exempt checking JSON `status`/`errorType`/`error` per the API. Responses may also include warnings/infos depending on version; log them appropriately and do not return raw queries or sensitive server addresses to end users.

### 12.2. Java 17 `HttpClient` Calling Prometheus Safely via Templates

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;

final class PrometheusReader {
    private final HttpClient http;
    private final URI baseUri;

    PrometheusReader(HttpClient http, URI baseUri) {
        this.http = http;
        this.baseUri = baseUri; // trusted config, not user-supplied
    }

    String queryRequestRate(
            String service,
            Instant start,
            Instant end,
            Duration step)
            throws IOException, InterruptedException {

        if (!service.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException("Invalid service label");
        }
        if (!start.isBefore(end) ||
            Duration.between(start, end).compareTo(
                Duration.ofHours(24)) > 0 ||
            step.compareTo(Duration.ofSeconds(30)) < 0 ||
            step.compareTo(Duration.ofMinutes(15)) > 0) {
            throw new IllegalArgumentException("Invalid query range");
        }

        String promql = """
            sum by (service) (
              rate(http_requests_total{
                service="%s"
              }[5m])
            )
            """.formatted(service);

        // Because query_range includes end if an evaluation lands on it,
        // this call defines end as the final evaluation timestamp,
        // without claiming end-exclusivity on the raw response.
        String queryParams =
              "query=" + encode(promql)
            + "&start=" + encode(start.toString())
            + "&end=" + encode(end.toString())
            + "&step=" + encode(step.toSeconds() + "s");

        URI endpoint = baseUri.resolve(
            "/api/v1/query_range?" + queryParams);

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                "Prometheus HTTP status " + response.statusCode());
        }
        return response.body();
        // Production: parse JSON, verify status=success,
        // validate resultType, series count, values and warnings.
    }

    private static String encode(String value) {
        return URLEncoder.encode(
            value, StandardCharsets.UTF_8);
    }
}
```

**Limitations to know:**

1. `baseUri` must be a configured, allowlisted URL; never accept it from users to prevent SSRF.
2. The PromQL query is built from a **fixed template**, with `service` character-restricted; never allow clients to send arbitrary raw PromQL.
3. The code returns raw JSON to illustrate HTTP and is **not yet a complete adapter**: production requires parsing/sanitizing and enforcing max series, max datapoints, response bytes, overall deadline, and an error taxonomy.
4. `HttpRequest.timeout` does not replace an overall HTTP deadline, retries, queue/pool limits, and JSON-to-DTO conversion time.
5. Queries returning many labels/series can still be huge even with only 1,441 evaluation timestamps. Bound **series count** in addition to **time steps**.
6. This API does not turn scraped data into transactions; two queries can return different data when new samples arrive, staleness occurs, or recording rules change.

### 12.3. Prometheus Does Not Replace a Business Event Store

The metric `lesson_completions_total{course="c17"}` is useful for alerts/trends; however, if you need to list **who completed which lesson**, exactly once by `eventId`, with audit and rollback, you need an appropriate event/transaction source such as MongoDB/Cassandra/SQL or an event store, not `userId` and `eventId` in Prometheus labels.

## 13. Designing a Unified Java API: DTOs Instead of Leaking Engine Details

Although TimescaleDB, InfluxDB, and Prometheus differ in query languages, a product-facing API can return unified DTOs **when the metric semantics are compatible**:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

record MetricSelector(
    String metric,
    Map<String, String> labels
) {}

record TimeWindow(
    Instant startInclusive,
    Instant endExclusive
) {}

record TimePoint(
    Instant bucketStart,
    Double value,
    Long sampleCount,
    String quality
) {}

record TimeSeriesPage(
    MetricSelector selector,
    TimeWindow window,
    String unit,
    String aggregation,
    List<TimePoint> points,
    String nextCursor
) {}
```

**Recommended contract:**

- `metric` is selected from a **catalog/allowlist** (metric type, unit, valid aggregations).
- `labels` is not an arbitrary map from the request; the server accepts only defined key/values, with tenant taken from the auth context.
- `window` has explicit start/end and duration limits per metric type, retention, and permissions.
- `aggregation` must match the metric type: mean/min/max for gauges, rate/increase for counters, count for events.
- `points` is bounded in count and bytes, with UTC bucket timestamps and quality metadata.
- `nextCursor` is meaningful only when the API **actually supports pagination**; do not fake a cursor for a query returning only 288 aggregated points.
- `sampleCount` may be unavailable or have different semantics depending on the backend; do not invent a value if the backend does not return one.

### 13.1. Pre-Query Validation

Example request:

```json
{
  "metric": "device_temperature",
  "device": "d42",
  "start": "2026-11-28T07:30:00Z",
  "end": "2026-11-29T07:30:00Z",
  "resolutionSeconds": 300,
  "aggregation": "avg"
}
```

Verify:

1. The user is authorized to view device `d42` within the tenant from the auth context.
2. The metric exists in the catalog and the device is readable.
3. `end > start`, and the time range does not exceed retention/policy limits.
4. `resolutionSeconds` is within the allowed band; do not allow `resolution=1ms` over 1 year.
5. Expected point count ≈ `ceil(duration/resolution)` is below max datapoints.
6. Series count (if wildcard query) is below max series and memory limits.
7. Aggregation/unit match the metric type; avoid summing gauges or averaging raw counters.
8. Freshness/consistency and missing-data policy are documented.

### 13.2. Measurements Are an API, Not Just Field Names

A minimal metric catalog might record:

| Metric | Type | Unit | Allowed Label Keys | Aggregations |
| --- | --- | --- | --- | --- |
| `device_temperature` | gauge | °C | tenant, device, site | avg/min/max/last |
| `http_requests_total` | counter | requests | service, region, status | rate/increase |
| `lesson_completed_event` | event | events | tenant, course | count |
| `cpu_usage_percent` | gauge | % | cluster, node | avg/max |
| `request_latency` | histogram | seconds | service, route-template | p50/p95/p99 per histogram semantics |

Having a catalog prevents users from choosing arbitrary metrics to issue overly broad queries, mixing units, or accessing series with unauthorized labels.

## 14. Choosing Resolution: Chart Points Are Not Raw Samples

With a device sending every 10 seconds:

- One hour has about 360 samples.
- One day has about 8,640 samples.
- 30 days have about 259,200 samples.

If a chart displays at most 1,000 horizontal pixels, returning 259,200 points for one device is unnecessary. You can pick 5-minute or 15-minute buckets and return count/min/max/avg to preserve essential information. However, **downsampling loses information**: a 1-minute temperature spike can be masked by a 15-minute mean. For threshold alerts, keep `max` or an appropriate raw window.

### 14.1. Estimating Returned Point Count

Let:

- `W` = window length in seconds.
- `r` = bucket resolution in seconds.
- `S` = number of allowed series returned.

Estimated point count:

\[
P \approx S \cdot \left\lceil \frac{W}{r} \right\rceil
\]

Example: 20 devices × 24 hours × 5-minute resolution:

\[
P \approx 20 \times \frac{86\,400}{300} = 5\,760
\]

That is only the **number of output points**, not counting raw samples scanned, series metadata bytes, and aggregation time. If 50,000 devices were allowed simultaneously, the result could reach 14.4 million points at the same resolution—unsuitable for most HTTP dashboards.

### 14.2. Automatic Resolution Selection

The API can select a resolution from the set:

```text
1m, 5m, 15m, 1h, 1d
```

subject to `numberOfBuckets × maxSeries ≤ responsePointBudget`. However, users must be informed of the actual resolution chosen; never silently return 1-hour points when the UI labels them per minute. If comparing multiple series, buckets must share the same boundaries and timezone semantics.

### 14.3. Do Not Downsample Every Metric into a Scalar

Latency histograms may require buckets/native histogram data to recompute percentiles accurately; you cannot take `avg(p95)` across 10 instances and call it a global p95. Counters need reset-aware rate/increase rather than averaging cumulative values. Event counts require deduplication by event ID at the source under at-least-once delivery.

## 15. Ingest: Event-Time, Retry, Dedupe, and Late-Arriving Data

A device may replay events after network recovery. If the service receives the same payload twice, the stored result depends on the key/engine:

| Engine | What to Verify on Replay |
| --- | --- |
| **TimescaleDB** | Does a PK/unique constraint cover the event key needed for dedupe? Does `INSERT ... ON CONFLICT` have the right policy? |
| **InfluxDB 2.x** | Points with the same measurement/tag set/timestamp and field keys may merge/overwrite per engine semantics; do not assume exactly-once for every payload |
| **Prometheus** | Samples usually arrive via scrape/remote-write; duplicate/out-of-order timestamps follow receiver/version-specific ingest rules |
| **Cassandra** | Partition/time bucket, timestamp, and TTL/tombstone semantics must be evaluated on replay |
| **MongoDB time series** | Check unique/dedup capabilities on the schema/collection by version; do not assume arbitrary indexes are always supported |
| **Redis cache** | Retried cache writes can let an older version overwrite a newer one without versions/checkpoints |

### 15.1. Difference Between Event ID and Series Identity

`eventId=e900` distinguishes **two transmissions of the same event**. It does not necessarily have to be a **tag** on the time series. In PostgreSQL/TimescaleDB, you can store event ID as a column and enforce constraints within key scope; in InfluxDB 2.x, design reconciliation/idempotency outside the raw point write path if exactly-once semantics are required; in Prometheus, never turn event ID into a label.

### 15.2. Late-Arriving Data and Mutated Buckets

```text
T0: 10:00 bucket is computed from received points.
T1: 10:04 dashboard reads the mean of 10:00–10:05.
T2: 10:07 event with observed_at=10:02 arrives late.
T3: Mean of 10:00–10:05 needs recomputation or finality marking.
```

If a dashboard needs **near-real-time** numbers, treat recent buckets as provisional. If reports must be exact, use watermarks/late-arrival windows, engine-appropriate aggregate recomputation/refresh, and checkpoints; do not assume a closed bucket is immutable while late events can still arrive.

### 15.3. Device Clock Skew

Do not accept arbitrary timestamps from clients unconditionally:

- Timestamps too far in the future can place points outside the dashboard and break alerts.
- Timestamps too old can fall outside retention or alter a finalized report.
- Sensors losing GPS/NTP can emit data with the wrong date.
- Two distinct points can share the same timestamp; define tie-breakers/event ID/dedupe.
- Ingestion should record `observed_at`, `received_at`, and `quality` when auditability is required.

A policy may reject, quarantine, or accept with a quality flag depending on business rules; do not replace `observed_at` with ingest time without preserving the original if historical lookup is needed.

## 16. Retention, Compression, and Aggregation Are Not Interchangeable

A time-series store typically keeps:

1. **Raw samples** for a short period, e.g., 30 days.
2. **5-minute rollups/downsamples** for several months.
3. **Daily/weekly summaries** for annual reporting.
4. **Archive** or deletion per data/regulatory requirements.

An illustrative policy:

| Data Tier | Resolution | Retention | Use Case |
| --- | --- | --- | --- |
| Raw | 10 seconds | 30 days | Sensor investigation, error detail |
| Rollup | 5 minutes | 180 days | 6-month dashboard |
| Daily summary | 1 day | 3 years | Trends/reporting |
| Authoritative event log | Per event | Per business/legal policy | Replay, audit, or rebuilding projections |

**Retention** governs how long data is kept in a tier; **compression/columnar storage** reduces storage size/read cost; **downsampling** turns many samples into fewer points via mathematical aggregation. These three mechanisms are **not equivalent**.

### 16.1. TimescaleDB: Chunk Lifecycle

TimescaleDB provides hypertable chunks, retention policies, compression/columnstore, and continuous aggregates depending on version, though syntax and capabilities vary by version/edition. When designing:

- Choose a chunk interval suited to time span and ingest volume.
- Ensure dashboards use time predicates for chunk pruning.
- Run aggregate/refresh jobs aligned with actual event lateness.
- Keep raw data long enough for corrections/backfills.
- Drop chunks only after understanding backups, legal holds, and rollup dependencies.

Do not copy retention/compression commands from a mismatched version and run them in production. A retention/DDL job can delete real data; test/backup and a separate approval process are required.

### 16.2. InfluxDB Buckets and Retention

InfluxDB 2.x organizes data into buckets with retention policies; target writes/queries to the right bucket and organization. If late-arriving data falls outside retention, it may be dropped/absent per policy. Know the bucket's retention before promising an endpoint can return "the entire previous year".

**Do not configure a 30-day bucket and expect a 365-day query to return full raw samples.** If a year is required, you need a rollup bucket/source archive and a query policy that selects the appropriate tier.

### 16.3. Prometheus Retention and Recording Rules

Prometheus typically stores local TSDB data up to a time/size retention limit; recording rules precompute aggregated series to reduce repeated query cost and stabilize dashboards. However:

- Recording rules create new series and add cardinality/storage.
- Rule evaluation has latency and depends on input sample availability.
- Local retention may be short; querying 1 year requires configured remote storage/federation/long-term solutions rather than assuming the server holds the data.
- A recorded `rate` does not replace an authoritative business event source for exactly-once audit.

Before deleting raw data, verify whether rollups can still answer future questions; a single mean does not preserve min/max/quantiles/events for re-analysis.

## 17. Multi-Series Queries: Fan-Out and "Cardinality × Time" Are a Budget

Suppose a dashboard selects `device_temperature` for 5,000 devices over one year at 1-minute resolution:

```text
5,000 series
× 365 days
× 1,440 minutes/day
= 2,628,000,000 theoretical output points
```

Even if the engine could aggregate them, returning billions of points over HTTP is impractical. The solution is not merely raising timeouts to 5 minutes. Change **scope and output**:

1. Overview dashboard: aggregate by site/tenant/region and display a bounded number of points.
2. Drill-down: allow selecting one or a few devices when detail is needed.
3. Long windows: use rollups/coarser buckets rather than 10-second raw data for a whole year.
4. Large exports: checkpointed background jobs with rate limits saving to an access-controlled file/stream.
5. High-cardinality labels: analyze series count/churn; do not group by every user/event.
6. Request limits: `maxSeries`, `maxTimeRange`, `maxDatapoints`, `maxQueryCost`, and concurrency caps.

### 17.1. Warning on "Late Aggregation"

In SQL, a query like `WHERE tenant_id=? AND ts >=...` followed by `GROUP BY device` may still read points for **every device** in the tenant to build the aggregate. In PromQL, `sum by(region)` reduces output series count, but the engine still processes all input series matching the selector. In Flux, `group()` can merge data from many tag sets into a large aggregation set.

**Fewer output points do not mean less input data.** Measure read bytes, rows scanned, samples processed, query latency, and memory—not just `response.items.size()`.

## 18. Errors, Timeouts, and Partial Results: Do Not Turn "No Points" into "Broken System"

In time-series queries, `0`, `null`, **no samples**, **incomplete query**, and **backend error** are distinct states:

| Situation | Meaning | Desired API Behavior |
| --- | --- | --- |
| Query returns all 288 buckets | Data present per resolution contract | Return DTO with unit and quality |
| Bucket has no samples | Measurements missing in that interval | Return null/gap or documented interpolation policy |
| A series does not exist | No series matches labels in the window | Return empty set, do not assume device failure |
| Query hits max rows/series | Budget exhausted, more data may exist | Partial/truncated metadata or appropriate cursor |
| PostgreSQL/JDBC timeout | Did not finish within deadline | Classify timeout, narrow scope, retry if safe |
| InfluxDB query timeout/overload | Backend returned incomplete data | Do not present partial data as complete |
| Prometheus HTTP 422 | Invalid PromQL/input | Fix query/validation; do not retry verbatim |
| Prometheus HTTP 503 or timeout | Backend overloaded/transient failure | Bounded retry or degraded mode per SLO |
| Delayed projection data | Valid query but recent events absent | Return freshness/lag if product requires |
| Late arrival changes old bucket | Previously displayed aggregate changed | Indicate numbers may be restated |
| Write processed but ACK lost | Outcome may be unknown | Dedupe/version, reconcile before retry |
| Tenant/bucket permission error | Not authorized to read or write | Return permission error; never fall back to another tenant |

### 18.1. A Retry Can Increase Load on an Already Slow System

Pure read queries usually have **no side effects**, so retries can be considered on transient errors. However, scanning 10 million samples a second time still consumes CPU, memory, and I/O, potentially worsening an overload incident. A retry policy needs:

- Bounded total attempts, e.g., at most two within the remaining deadline.
- Exponential backoff + jitter instead of immediate tight retries.
- Bulkheads and max concurrent queries per operation class.
- Retries only for likely transient errors; never retry invalid query validation or permission errors.
- Never silently widen the time window when data is absent.
- Never serve stale cached data labeled as "real-time" when freshness is not met.

If a query is a large export, split it into checkpointed time chunks and replay per chunk. That differs from re-sending **an entire year of data** after a timeout on the last page.

### 18.2. Per-Call Timeout Differs from API Deadline

```text
HTTP request SLO/deadline:          1,200 ms
Validation/auth + query build:         80 ms
Pool/queue allowance:                  70 ms
Backend queries + retry budget:       800 ms
Transform/serialize DTO:              150 ms
Safety margin:                        100 ms
```

A backend query with a 2-second timeout already exceeds a 1.2-second total budget. If multiple chunks/series must be fetched or the backend is called twice, every attempt must stay within the **remaining deadline**. A client-side timeout stops waiting for a response but does not prove server-side computation stopped immediately.

### 18.3. Ingest and Query Backpressure Are Separate Flows

Ingesting 50,000 sensors sending one point every 10 seconds produces an average of 5,000 points/second; in one day:

\[
50\,000 / 10 \times 86\,400 = 432\,000\,000 \text{ points}
\]

The number rises further if one device sends multiple measurements/fields. Capacity planning is required for batching, partitions/chunks, labels, retention, compression, and concurrent queries. If queue backlog grows, measure ingest lag and apply appropriate retries/dead-letter/quarantine; do not boost writer throughput by stripping validation and event IDs.

A system can succeed at 99% of ingests while dashboards remain slow due to multi-series wildcard queries. Protect the **ingest path** and **query path** with separate concurrency budgets.

## 19. Observability: Measure Series, Samples, Buckets, and Freshness

You cannot optimize a TSDB by looking only at HTTP p95. A query can return 300 aggregated points while scanning hundreds of millions of raw samples.

| Normalized Metric / Log | Question Answered |
| --- | --- |
| `queryLatencyP50/P95/P99` by operation | Which endpoint is slow and at which resolution? |
| `queryWindowSeconds` | How long a window are users requesting? |
| `selectedSeriesCount` | How many series actually participated in the query? |
| `returnedDatapoints` | How many points after aggregation? |
| `rawSamplesScanned/processed` if engine exposes it | Actual cost before downsampling? |
| `dbReadBytes`, query execution time | Full scan or working chunk pruning? |
| `cardinalityByMetric` | Which metric generates many series? |
| `seriesChurn` | Which labels change values continuously? |
| `ingestRate`/`writeFailures` | How many points/sec is the system receiving? |
| `ingestLagSeconds` | How far apart are event time and ingest time? |
| `lateEventCount` | How many old buckets may need recomputation? |
| `bucketMissingRatio` | Does data have enough samples for reliable conclusions? |
| `retentionCoverage`/`rollupCoverage` | Do historical queries hit the intended data tier? |
| `queryTimeouts` and `retryAttempts` | Are retries amplifying load? |
| `projectionCheckpointLag` | How far behind the source of truth is the read model? |
| `responseBytes` and `memoryPressure` | Is the API returning too many series/points? |

**Do not use raw `deviceId`/`userId`/`eventId` as labels in your own monitoring system** if doing so causes cardinality explosion. Group metrics by route/template, query type, and window-length bucket; store anonymized/sanitized detail logs with proper access control.

### 19.1. Questions When `p99` Spikes

| Symptom | What to Check |
| --- | --- |
| Slow when selecting one device over a 1-year range | Chunk pruning, rollups, retention, raw point count |
| Slow when querying all devices for one day | Series fan-out, high-cardinality group-by, early/late aggregation |
| PromQL reports too many samples | Broad label selector, subquery/small step, recording rules |
| Flux produces very many tables | Many group keys/tag sets, query missing measurement/field/device filter |
| SQL `EXPLAIN` scans many chunks | Missing time predicate/index, planner/statistics |
| Chart shows unexpected `0`s | Missing samples coerced to zero? |
| Numbers mismatch after backfill | Event-time vs ingest-time, bucket refresh, duplicates |
| Timeouts rise during load spikes | Pool/queue saturation, backend capacity, retry amplification |
| Dashboard shows stale data despite new source events | Ingest queue, projector lag, caching, scrape delay |
| Storage grows despite short retention | Index/series cardinality, compression/retention jobs, and backups |

## 20. Functional, Integration, and Performance Testing

The test table below separates **data semantics** from **execution cost**:

| Test | Input Data | What to Verify |
| --- | --- | --- |
| Single series with 3 points | Same metric/labels, three timestamps | Query returns exact order and unit |
| Two tenants with same device ID | `tenant=t1,d42` and `tenant=t2,d42` | T1 cannot read or aggregate T2's data |
| Half-open boundary | Points at start, before end, and at end | Inclusive start, exclusive end in SQL/Flux |
| Timezone-aware day | Vietnam local day vs UTC | Converts to exact two UTC instants |
| Empty bucket with no samples | Sensor offline for 5 minutes | Null/gap, never auto-filled with 0 |
| Gauge with spike | One very high point in 5 minutes | Avg and max differ; UI does not hide alerts |
| Counter reset | Process restart between two samples | PromQL `rate` handles reset per semantics |
| Duplicate event | Same event ID sent twice | Not double-counted when invariant requires dedupe |
| Out-of-order event | Version 8 arrives before version 7 | Versioned projection/bucket does not regress |
| Late arrival | Event with older `observed_at` arrives later | Bucket updates or finality is marked |
| Timestamp far in the future | Sensor clock skew | Rejected/quarantined per policy |
| 1-year query, 1-second resolution | Huge number of datapoints | Validation rejects or explicitly selects rollup |
| Distinct `requestId` label per event | Sharp cardinality growth | Metric catalog warns/blocks label |
| Root query missing tenant | Wildcard query | Authorization/validation rejects |
| Prometheus `query_range` 24h, step 1m | Both start and end timestamps may appear | Inclusive grid not confused with `[start,end)` |
| Flux multiple group keys | Multiple devices under same measurement | Mapping does not mix series |
| SQL keyset pagination | Two rows with same timestamp, different UUID | No duplicates or skipped items at page boundaries |
| Aggregates with differing counts | Bucket 1 has 30 samples, bucket 2 has 1 | Do not treat both means as equally reliable |
| Backend timeout | Slow query/fault injection | Deadline and retry budget take effect |
| Backend permission denied | Token lacks bucket permission | No data/secret leak, no improper fallback |
| Projection lag | Source v9, TSDB still at v8 | API surfaces freshness or appropriate fallback |
| Retention exceeded | Query 365 days when raw is only 30 days | Selects rollup or explicitly notes insufficient coverage |

### 20.1. Unit Test for Range Validation

```java
import java.time.Duration;
import java.time.Instant;

static void validateWindow(
        Instant start, Instant end,
        Duration maxWindow) {
    if (start == null || end == null ||
        !start.isBefore(end) ||
        Duration.between(start, end).compareTo(
            maxWindow) > 0) {
        throw new IllegalArgumentException(
            "Invalid time window");
    }
}

// Test cases:
// 1. start == end  -> invalid
// 2. start > end   -> invalid
// 3. window > max  -> invalid
// 4. start < end <= max -> valid
```

Unit tests can prove validation and mapping. They **do not** prove TimescaleDB pruned chunks properly, an InfluxDB Flux query used the intended group keys, or Prometheus `query_range` returned a sample at `end`. Integration tests against the **exact engine/driver version** and benchmarks with production-like data are needed.

### 20.2. Representative Workload Benchmarks

- **Point/window lookup:** 1 device × 24 hours × 10-second raw.
- **Dashboard:** 20 devices × 7 days × 5-minute buckets.
- **High-cardinality:** 50,000 devices, tag churn over multiple months.
- **Long range:** 1 year over rollups, not raw by default.
- **Late events:** 5% points arriving 30 minutes late, testing aggregate refresh.
- **Concurrent queries:** many small tenants alongside one very large tenant.
- **Failure:** one backend node slowed or HTTP reset mid-query, measuring retry storms.
- **Retention:** raw expired while rollups remain; verify query tier selection.

Benchmark both **cold/warm cache**, read bytes/samples scanned, p95/p99, memory, and writer throughput. A query running under 50 ms on 1,000 points does not prove it holds up at 432 million points/day.

## 21. Design Exercise: 50,000 Devices and a 24-Hour Dashboard

A classroom management platform has **50,000 sensors**, each sending temperature once every 10 seconds. Each sensor belongs to a tenant, a site, and has a stable ID. There are **200 tenants**; a few large tenants account for nearly 30% of all devices. Required outputs:

1. View raw temperature of a single device over 15 minutes.
2. View a 24-hour chart at 5-minute resolution for a single device.
3. View average and maximum temperature of 20 devices at the same site over 7 days.
4. Alert on devices that have not sent a sample in 10 minutes.
5. Compute request rate and p95 latency of the Java API by service/region.
6. Export an entire tenant's data for one year for reconciliation outside HTTP requests.
7. Retain raw data for 30 days, 5-minute rollups for 180 days, and daily summaries for 3 years.

### 21.1. Practice Questions

1. Propose the measurement/metric for temperature, value type, unit, and necessary labels.
2. Why shouldn't `eventId` be a Prometheus label for every point?
3. Calculate theoretical points/second and points/day when all devices are active.
4. Calculate raw samples for one device in 24 hours and output 5-minute buckets.
5. Write the `[start,end)` contract for November 29, 2026 in UTC.
6. Convert November 29, 2026 in `Asia/Ho_Chi_Minh` to UTC instants.
7. Write TimescaleDB SQL `WHERE tenant_id=? AND device_id=? AND metric_name=? AND ts>=? AND ts<?`.
8. Write SQL `time_bucket('5 minutes', ts)` with `avg/min/max/count`.
9. Write InfluxDB 2.x Flux filtering `_measurement`, `_field`, `tenant`, `device`, and range.
10. Write PromQL `rate(http_requests_total[5m])` aggregated by service; why must `rate` handle counter resets?
11. Write a classic histogram p95 using `histogram_quantile`; why not average per-instance p95 values?
12. If Prometheus `query_range` has `start=00:00`, `end=01:00`, and `step=60s`, how many evaluation timestamps exist if both ends are included?
13. If the 10:00–10:05 bucket receives late data at 10:07, how should the rollup be handled?
14. Why must the temperature screen distinguish a missing bucket from `0°C`?
15. If a dashboard permits 1,000 devices × 1 year × 10-second resolution, by what criteria should it be bounded?
16. Design a Java endpoint with a metric allowlist, tenant auth, max window, max series, max datapoints, and typed DTOs.
17. With TimescaleDB JDBC, why use `PreparedStatement`, `timestamptz`, and keyset pagination?
18. With InfluxDB, when is adding a `deviceId` tag reasonable, and when is cardinality too high?
19. With Prometheus, why not use raw URL paths or request IDs as labels?
20. If the TSDB is only a projection from a MongoDB event outbox, how do you reconcile freshness and replay?
21. Propose at least 5 integration tests covering boundaries, multi-tenancy, counter resets, late data, and retention.
22. Identify when to use Redis cache for aggregates, Cassandra for event history, and Neo4j for relationships instead of forcing everything into one TSDB.

### 21.2. Solution Hints

- **Access keys:** measurement `device_temperature`; small, meaningful labels such as tenant/device/site; value is a °C gauge. With large device counts, analyze cardinality per engine; do not add event IDs to labels.
- **Throughput:** 50,000 / 10 = **5,000 points/s**, 5,000 × 86,400 = **432 million points/day** under steady reporting. Cost also depends on fields/labels, replication, and retention.
- **24 hours:** one device sends roughly **8,640 raw samples** (assuming no drops); 5-minute buckets yield **288 points**. The query returns a bounded slice with quality metadata.
- **Timezone:** `2026-11-29 00:00` in Vietnam corresponds to `2026-11-28T17:00:00Z`; the next day ends at `2026-11-29T17:00:00Z`.
- **Prometheus range:** from 00:00 to 01:00 every 60s yields **61 evaluation timestamps** if both endpoints are evaluated. This is not 60 half-open 1-minute intervals.
- **Metric types:** gauges use avg/min/max, counters use rate/increase, latency histograms use bucket/native histogram semantics, event counts require deduplication.
- **Safeguards:** cap wildcard labels, time range, max series, resolution, deadlines, and concurrency; do not rely solely on final `LIMIT`/JSON size.
- **Lateness:** retain raw data long enough and refresh rollups for windows subject to late arrivals; record quality and watermarks before finalizing reports.
- **Multi-store system:** the authoritative source and TSDB projection may differ in freshness; Redis cache does not make the TSDB itself fresher, Neo4j graphs serve relationships, and Cassandra/MongoDB store events according to chosen access patterns.

## 22. Java–Time-Series Implementation Checklist

1. **Metric catalog:** Are measurement names, gauge/counter/event/histogram types, units, and valid aggregations defined?
2. **Labels:** Do tag/label keys have an allowlist, cardinality limits, and personal-data protection?
3. **Tenant:** Does tenant ID come from the auth context, with all read/write queries strictly scoped?
4. **Time:** Are event time, ingest time, timezone, and `[start,end)` semantics explicit?
5. **API boundaries:** Is Prometheus inclusive evaluation `end` handled explicitly when the client promises `endExclusive`?
6. **Range:** Is there a max time window per metric/retention, rejecting `start ≥ end`?
7. **Resolution:** Are bucket sizes bounded so results never exceed `maxPoints × maxSeries`?
8. **Operation types:** No averaging raw counters, no averaging percentiles, no turning missing data into `0`?
9. **TimescaleDB:** Time predicates, chunk pruning, index/PK, `EXPLAIN ANALYZE`, and plans verified on realistic datasets?
10. **InfluxDB 2.x:** Tags vs fields distinguished, buckets, Flux group keys, and client/API matched to version?
11. **Prometheus:** PromQL selectors, range-vector vs instant evaluation, label churn, and scrape interval aligned?
12. **Java client:** JDBC prepared statements / HTTP query templates used, never concatenating raw SQL/Flux/PromQL from input?
13. **Connection lifecycle:** Drivers/clients/connection pools reused and closed properly?
14. **Paging/export:** No large offsets or materializing entire histories in HTTP paths?
15. **Ingest:** Event ID, timestamp validation, clock skew, dedupe, retries, and late-data policies defined?
16. **Retention:** Raw/rollup/archive coverage and restore/audit capabilities clear?
17. **Freshness:** Querying source of truth vs projection, with watermarks/checkpoints monitored?
18. **Timeouts:** Backend timeout, overall deadline, retry budget, and bulkheads aligned?
19. **Error taxonomy:** Missing samples, empty series, timeouts, permissions, unknown writes, and partial/truncated results clearly distinguished?
20. **Observability:** Series count, churn, samples scanned, read bytes, p99, ingest lag, retries, and response bytes tracked?
21. **Tests:** Multi-tenant isolation, range boundaries, counter resets, histogram aggregation, high cardinality, late arrivals, and retention covered?
22. **Multi-store:** Rationale documented for choosing a TSDB over Redis/Cassandra/MongoDB/Neo4j for this query?

## 23. Conclusion

**Time-series stores enable accessing data by measurement, labels, and time range**, but their effectiveness depends on **explicitly scoped access paths**. When querying from Java, you need to know which measurement, which tags/labels, which `[start,end)` window, the max series count, and the output resolution. A query returning only 288 points can still be very expensive if the backend must scan hundreds of millions of samples; conversely, an access pattern aligned with keys, time range, and rollups can serve dashboards at predictable cost.

TimescaleDB offers Java SQL/JDBC, chunk pruning, and `time_bucket`; InfluxDB 2.x uses measurements, tags/fields, buckets, and Flux; Prometheus uses metrics/labels, PromQL, and HTTP `query_range` with **distinct evaluation-step semantics**. The three tools cannot swap syntax or consistency guarantees. Each metric type also requires the right operation: gauges can use mean/min/max, counters need rate/increase, histograms need proper quantile methods, and business events require ID-based deduplication and auditability.

In a platform combining MongoDB, Redis, Cassandra, Neo4j, and a TSDB, define the **authoritative source**, how late data can arrive, how to replay after failures, and how to enforce tenant isolation. A good design lets users view charts quickly **without forcing the system to scan all history, explode cardinality, or present incomplete figures as complete**.

### Guiding References

- TimescaleDB Documentation — Hypertables and data model: https://docs.timescale.com/
- TimescaleDB Documentation — `time_bucket`, continuous aggregates, retention, and compression/columnstore (by version): https://docs.timescale.com/api/latest/
- PostgreSQL Documentation — `timestamptz`, query plans, JDBC parameters: https://www.postgresql.org/docs/current/
- InfluxDB 2.x Documentation — Line protocol and measurement/tag/field: https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/
- InfluxDB 2.x Documentation — Flux queries, range/filter/aggregateWindow: https://docs.influxdata.com/flux/v0/
- InfluxDB Java Client — Documentation/examples by version: https://github.com/influxdata/influxdb-client-java
- Prometheus Documentation — Data model and metric types: https://prometheus.io/docs/concepts/data_model/
- Prometheus Documentation — Querying basics/functions: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus Documentation — HTTP API query_range: https://prometheus.io/docs/prometheus/latest/querying/api/
- Prometheus Documentation — Metric naming and labels: https://prometheus.io/docs/practices/naming/
