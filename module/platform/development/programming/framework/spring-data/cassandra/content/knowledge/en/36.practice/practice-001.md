# Practice: Designing a Device and Time-Bucket Event Table from Query Patterns

In **Spring Data Cassandra**, effective table design starts with **the questions the application must answer**, not with a list of entities followed by trying to figure out how to JOIN them. This practice builds a device event ingestion and read flow on **Apache Cassandra**, using a partition key by device and time bucket, a clustering key to sort newest events first, along with repositories, `CassandraTemplate`, and CQL queries when time-range or paging control is needed.

The goal is an explainable and verifiable design: why choose a daily bucket, which queries are valid, when an additional table is required, partition size limits, TTL, consistency, and performance when the system is distributed across multiple nodes.

## 1. Problem Statement and Completion Criteria

Suppose an IoT device management system receives telemetry events from multiple enterprise customers (tenants). Each event has:

| Field | Meaning | Example |
| --- | --- | --- |
| `tenant_id` | Identifier of the tenant owning the device | Organization UUID |
| `device_id` | Identifier of the device within the tenant | Device UUID |
| `event_id` | Unique identifier assigned by the producer, preserved on retries | Event UUID |
| `occurred_at` | Time the event **occurred**, normalized to UTC | `2026-11-25T10:15:30Z` |
| `received_at` | Time the system **received** it | `2026-11-25T10:15:34Z` |
| `event_type` | Event type | `TEMPERATURE`, `BATTERY_LOW`, `DISCONNECTED` |
| `severity` | Alert severity level | `INFO`, `WARN`, `ERROR` |
| `value_numeric` | Measured value, if any | `28.5` |

Initial requirements:

1. **Q1 – View latest:** retrieve up to 50 latest events of **one device belonging to one tenant** within a UTC day.
2. **Q2 – View by range:** retrieve events of a device within `[from, to)`, up to 7 days, newest first; return paginated results.
3. **Q3 – Detail lookup:** retrieve a single event when tenant, device, occurrence timestamp, and `event_id` are all known.
4. **Q4 – View alerts:** retrieve `BATTERY_LOW` or `ERROR` events over time, if this becomes a frequent access path.

Load and operational assumptions for practice:

- There are multiple tenants; each tenant has multiple devices. The application read path always knows the tenant and device.
- A typical device generates an average of **1 event every 30 seconds**, with occasional bursts. Special devices may send much faster.
- Event data must be retained for **30 days from `occurred_at`**; late-arriving events are accepted up to **48 hours** late, provided the device timestamp is valid.
- Producers may resend the same event due to timeouts. `event_id` and `occurred_at` must remain stable across retries.
- The list read API must support pagination and verify tenant/device against the authenticated identity.

**Deliverables:** query-to-key mapping table, table creation statements, read/write CQL, Java code demonstrating bucket calculation and Cassandra calls, paging plan, partition size calculations, test plan, and trade-off explanation.

> The goal is to practice data-driven decision making. The load and retention values above are exercise assumptions, not universal Cassandra threshold limits.

## 2. Starting from Query Patterns

Before defining the schema, write down the conditions of each read path:

| Query | Required Conditions | Ordering | Design Characteristic |
| --- | --- | --- | --- |
| Q1 | `tenant_id`, `device_id`, UTC day | `occurred_at` descending | One partition per device and day |
| Q2 | `tenant_id`, `device_id`, `from`, `to` | Newest first | Split range into multiple bounded buckets |
| Q3 | Full event key | Not needed | Full primary key lookup |
| Q4 | Device, event type, and day | Newest first | May need a dedicated read table if frequent |

From this table, **device** is the primary read unit, and **day** bounds the data scope of each partition. Because the requirement is newest-first ordering by time, `occurred_at` is suitable as the first clustering key.

Do not choose either of the following designs:

```sql
-- Anti-pattern 1: All events of a tenant in a single large partition.
PRIMARY KEY ((tenant_id), device_id, occurred_at, event_id)

-- Anti-pattern 2: All historical events of a device in a single partition.
PRIMARY KEY ((tenant_id, device_id), occurred_at, event_id)
```

Anti-pattern 1 causes a tenant with many devices to have an unboundedly growing partition and forces reading a single device to depend on clustering key shape. Anti-pattern 2 avoids mixing devices, yet **the partition still grows continuously over time**. Because Cassandra lacks arbitrary JOINs and is unsuitable for `ALLOW FILTERING` on large datasets, we must derive keys from permitted queries.

## 3. Choosing Time Buckets and Calculating Partition Bounds

### 3.1. UTC Day Bucket

With the assumed typical volume, choose UTC day as the bucket:

```text
bucket_day = UTC_DATE(occurred_at)

Event 2026-11-25T23:59:59Z -> bucket_day = 2026-11-25
Event 2026-11-26T00:00:00Z -> bucket_day = 2026-11-26
```

Why standardize on UTC? If devices across multiple time zones use their own local dates, the same query range cannot unambiguously determine which buckets to read. Store `occurred_at` as an absolute instant, then compute `bucket_day` in UTC at a trusted producer or ingestion service.

**Device clock note:** timestamps taken from devices may be inaccurate. If the business logic relies on event occurrence time, check for clock skew, past/future bounds, and define how anomalous timestamps are handled. If device clocks cannot be trusted, consider partitioning by `received_at` and adjusting query requirements accordingly. Do not silently use two different time types to compute buckets.

### 3.2. Estimating Row Count and Storage Size

Rough partition size estimation:

\[
\text{rows/bucket} \approx \text{events/second/device} \times \text{seconds/bucket}
\]

\[
\text{payload bytes/bucket} \approx \text{rows/bucket} \times \text{bytes/event}
\]

At **1 event / 30 seconds**, a device has approximately `24 × 60 × 2 = 2,880` events/day. Assuming each row has 500 bytes of useful data, the payload size is roughly **1.44 MB/day** per device, excluding overhead, indexes, and other storage structures.

If a device continuously sends **50 events/second**:

| Bucket | Estimated Events | Payload @ 500 bytes/event |
| --- | ---: | ---: |
| 1 day | 4,320,000 | ~2.16 GB |
| 1 hour | 180,000 | ~90 MB |
| 5 minutes | 15,000 | ~7.5 MB |

These are reference calculations, not exact `SSTable` sizes or fixed optimal thresholds. Real data requires measuring **per-device distribution**, row counts, row sizes, read latency, tombstones, and replica load. Do not use a system-wide average load to hide a few extremely hot devices.

**Exercise decision:** use daily buckets for the normal device tier. If devices continuously send at 50/s, an hourly or smaller bucket—or another suitable ingestion model—must be designed. Changing bucket width must be explicitly versioned in the API/schema or follow a stable device classification rule; do not change bucket sizes arbitrarily without knowing how to locate data when reading.

### 3.3. Implications for Read Operations

A daily bucket means a 7-day query may have to read **up to 8 buckets** if the two timestamps fall on partial days and the actual span is 7×24 hours. The application must enumerate the UTC days intersecting `[from, to)`; you cannot execute a single `SELECT` with a timestamp range across all partitions and expect Cassandra to scan globally by time.

Once the bucket is chosen, the exact **partition key** is `(tenant_id, device_id, bucket_day)`. Every query presented in this exercise provides all three values.

## 4. Designing the Cassandra Table for Q1–Q3

### 4.1. Proposed Schema

```sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS telemetry.device_events_by_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    received_at timestamp,
    event_type text,
    severity text,
    value_numeric double,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

The datacenter name `dc1` and RF=3 are only an example for a cluster with **at least three eligible replicas in dc1**. When practicing on a single-node Cassandra instance, create a separate keyspace with RF=1. Always use the actual datacenter name of your environment; do not set RF=3, request `LOCAL_QUORUM` on a single node, and conclude the schema is broken.

Purpose of each key component:

- **Partition key:** `tenant_id` + `device_id` + `bucket_day` groups events of one device on one day into the same query group.
- **Clustering key 1:** `occurred_at DESC` retrieves the newest events first within **one partition**.
- **Clustering key 2:** `event_id DESC` distinguishes two events with the same timestamp and provides a deterministic order when timestamps tie.
- **`received_at`:** regular column for observing ingestion latency; does not participate in bucket selection.

CQL `timestamp` has **millisecond** precision. Two closely spaced events may share the same `occurred_at` once stored. `event_id` in the clustering key allows two records with the same timestamp to be stored separately and gives a stable order. UUID ordering is a tie-breaker on equal timestamps, not an indicator of "which event arrived first".

### 4.2. Which Queries Does the Table Satisfy?

| Read Path | Suitable for This Table? | Explanation |
| --- | --- | --- |
| One device within one day | Yes | Single partition, clustering already sorted newest first |
| One device within 7 days | Yes, via service | Iterate over day buckets and merge results |
| One event with full key known | Yes | Lookup by primary key |
| All devices of a tenant within one hour | Not directly | Requires an aggregation table/stream by tenant and suitable bucket |
| `ERROR` events across all devices | Not directly | Requires a dedicated read table or search engine |
| Filtering `event_type` in the above table | Inefficient without additional modeling | `event_type` is a regular column, not part of the search key |

Do not fix the "Not directly" rows by adding `ALLOW FILTERING` for large workloads. Verify that a new query pattern is frequent and important enough before creating a dedicated table to serve it.

## 5. Writing Events and Maintaining Stable Keys

### 5.1. CQL to Write an Event

```sql
INSERT INTO telemetry.device_events_by_day (
    tenant_id, device_id, bucket_day,
    occurred_at, event_id, received_at,
    event_type, severity, value_numeric
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
```

All primary key components must have values. Do not use the current time on each retry to generate a new `occurred_at`; the same `event_id` with a different `occurred_at` forms **a different primary key** and creates duplicate rows.

An ingestion workflow:

```text
1. Receive event + authenticated tenant and device identities.
2. Validate event_id, occurred_at, event_type, and schema.
3. Normalize occurred_at to UTC; reject timestamps outside policy.
4. Compute bucket_day = UTC_DATE(occurred_at).
5. Build mutation with an immutable primary key across retries.
6. Write to Cassandra using a prepared statement; record outcome/timeout.
7. Publish or respond with status only based on the defined idempotency contract.
```

### 5.2. Idempotency Differs from Pre-Write Existence Checks

An `INSERT` without `IF NOT EXISTS` is a key-based upsert in Cassandra. Resending **the same primary key and stable payload** helps prevent duplicate rows, but does not automatically guarantee "exactly-once processing" semantics across the entire workflow. Re-writing with a different TTL, different timestamp, or re-emitting an event to a broker can have different side effects.

`INSERT ... IF NOT EXISTS` is an LWT and can prevent overwrites per primary key, but is more expensive than a regular write. Do not use LWT for every telemetry event at high throughput unless there is a sufficiently strong anti-overwrite requirement. Instead, consider stable event IDs, deduplication at ingestion or a ledger scoped as needed, and bounded side effects.

## 6. Writing CQL Queries Corresponding to Read Patterns

### 6.1. Q1: Latest Events in One Day

```sql
SELECT occurred_at, event_id, event_type, severity, value_numeric
FROM telemetry.device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
LIMIT 50;
```

No `ORDER BY` is needed when the schema already declares descending clustering order. If you add `ORDER BY occurred_at DESC`, Cassandra only supports ordering by clustering key within **a single partition**, not sorting all tenant data across multiple partitions.

### 6.2. Q2: Retrieving a Time Slice Within One Day

```sql
SELECT occurred_at, event_id, event_type, severity, value_numeric
FROM telemetry.device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 50;
```

The time interval has the half-open form **`[from, to)`**, including `from` and excluding `to`. This gives two adjacent pages/days or time windows a deterministic boundary. It is a range scan on the clustering key `occurred_at` inside **one partition**, not filtering rows across the entire cluster.

For example, the range `[2026-11-25T23:50:00Z, 2026-11-26T00:10:00Z)` requires running two queries:

| Bucket | `from` in bucket | `to` in bucket |
| --- | --- | --- |
| `2026-11-26` | `2026-11-26T00:00:00Z` | `2026-11-26T00:10:00Z` |
| `2026-11-25` | `2026-11-25T23:50:00Z` | `2026-11-26T00:00:00Z` |

Even though the exclusive upper bound of the earlier day's query may be the start of the next day, Cassandra still scans **the partition with the supplied `bucket_day`**. The application computes the intersection between the user-requested range and each bucket so queries do not miss data.

### 6.3. Q3: Looking Up One Event by Full Key

```sql
SELECT tenant_id, device_id, bucket_day, occurred_at, event_id,
       received_at, event_type, severity, value_numeric
FROM telemetry.device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

Because `event_id` **is not the sole partition key** and follows `occurred_at` in the clustering key, an API that "only knows `event_id`" **cannot** look it up directly on this table. If that lookup path is required, design another `device_events_by_id`/ledger table with an appropriate key and keep it updated consistently according to the business workflow.

### 6.4. Queries You Should Not Write

```sql
-- Missing bucket_day, Cassandra cannot determine the partition:
SELECT * FROM telemetry.device_events_by_day
WHERE tenant_id = ? AND device_id = ?;

-- event_type is not part of the query key:
SELECT * FROM telemetry.device_events_by_day
WHERE tenant_id = ? AND device_id = ? AND event_type = 'ERROR'
ALLOW FILTERING;

-- Cannot ORDER BY across arbitrary multiple partitions:
SELECT * FROM telemetry.device_events_by_day
WHERE tenant_id = ? ORDER BY occurred_at DESC;
```

The second query might be allowed to run by some configurations with `ALLOW FILTERING`, yet it does not meet predictable performance goals; it is an **anti-pattern**, not a recommendation.

## 7. Reading Across Multiple Buckets and Pagination

### 7.1. Iterating Buckets from Newest to Oldest

Given valid `from` and `to`, the first step is identifying all UTC days intersecting `[from, to)`, listed in **descending** order. For a single device where every event is placed into the day of its `occurred_at`, every event in a newer day has a timestamp greater than every event in an older day. Therefore, you can **concatenate results in descending bucket order** without sorting the entire 7-day dataset.

```text
validate tenant, device, 0 < (to - from) <= 7 days
days = intersectingUtcDays(from, to), newest first
remaining = 50

for day in days:
    bounds = intersect([from, to), [startOf(day), startOf(nextDay)))
    query ONE partition by (tenant, device, day)
          with clustering bounds and descending order
    append rows until remaining == 0
    if full page: return rows + opaque continuation cursor

return rows + no cursor
```

**Scale warning:** 7 days can correspond to 8 partitions because an hour-based interval crosses two boundary days. Enforce limits on **time window** and **bucket count** at the API layer so one user cannot trigger thousands of queries.

### 7.2. Cassandra Paging Differs from API Pagination

The Java Driver has **fetch size/page size** and a paging state per individual query. The API in this exercise needs up to 50 records **in total** across multiple buckets, so a single Cassandra `PagingState` cannot be treated as a single cursor across multiple partitions.

An application-managed continuation cursor could contain:

```json
{
  "cursorVersion": 1,
  "bucketDay": "2026-11-25",
  "driverPagingState": "opaque-or-null",
  "lastOccurredAt": "2026-11-25T10:15:30Z",
  "lastEventId": "79c39a11-2dfe-4e46-bf85-7a0cf63ead79"
}
```

This is a **conceptual model**, not a token encoding to be used verbatim in production. You must choose one consistent strategy: use the current query's paging state **or** use the last key pair as keyset continuation, handling bucket transitions properly; do not mix both arbitrarily without rules to avoid duplicates and gaps.

If using driver paging state, the application token needs to carry or look up **the current bucket, immutable query parameters, query state within the bucket, and bucket transition position**. Tokens must expire, be signed or stored server-side, and be bound to tenant/user and filters; never treat them as authorization bypasses. If using a keyset cursor, comparison predicates on `occurred_at` and `event_id` must align with clustering order and be verified with CQL against the running Cassandra version.

**Consistency limit:** paging state does not create a fixed snapshot across multiple requests. New mutations while a user flips pages can alter results. If the product requires an immutable snapshot, design a snapshot contract or dedicated data flow rather than promising it via Cassandra paging alone.

### 7.3. Java Sample to Compute Intersecting Days

```java
public static List<LocalDate> utcDaysDescending(
        Instant fromInclusive, Instant toExclusive) {
    Objects.requireNonNull(fromInclusive);
    Objects.requireNonNull(toExclusive);

    if (!fromInclusive.isBefore(toExclusive)) {
        throw new IllegalArgumentException("Time range must be positive");
    }
    if (Duration.between(fromInclusive, toExclusive)
            .compareTo(Duration.ofDays(7)) > 0) {
        throw new IllegalArgumentException("Maximum 7 days");
    }

    LocalDate first = fromInclusive.atZone(ZoneOffset.UTC).toLocalDate();
    LocalDate last = toExclusive.minusNanos(1)
        .atZone(ZoneOffset.UTC).toLocalDate();

    List<LocalDate> result = new ArrayList<>();
    for (LocalDate d = last; !d.isBefore(first); d = d.minusDays(1)) {
        result.add(d);
    }
    return result;
}
```

The code above only calculates buckets and **is not a complete pagination implementation**. Since Cassandra `timestamp` has millisecond precision, normalize/validate `from` and `to` to the precision supported by the API before querying to avoid mismatched expectations at nanosecond boundaries.

## 8. Spring Data Cassandra Practice: Entity, Repository, and CQL

### 8.1. Mapping Composite Partition Key and Clustering Key

Condensed example using Spring Data Cassandra:

```java
@PrimaryKeyClass
public class DeviceEventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructor, getters/setters, equals(), and hashCode()
}

@Table("device_events_by_day")
public class DeviceEvent {
    @PrimaryKey
    private DeviceEventKey key;

    @Column("received_at")
    private Instant receivedAt;

    @Column("event_type")
    private String eventType;

    private String severity;

    @Column("value_numeric")
    private Double valueNumeric;

    // Constructor and getters/setters
}

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
```

Key types come from `java.util` and `java.time`, along with `org.springframework.data.cassandra.core.mapping`, `org.springframework.data.cassandra.core.cql.Ordering`, and `org.springframework.data.cassandra.repository.CassandraRepository`. Boilerplate is omitted here; when running, add constructors usable by the framework, getters/setters, `equals/hashCode` for the key, keyspace configuration, and dependencies matching your project version.

Repository `save` and `findById` are useful for primary-key operations. `CassandraTemplate` provides another way to operate on mapped entities, such as `cassandraTemplate.insert(event)` and `cassandraTemplate.selectOneById(key, DeviceEvent.class)` when supported by your version's API. Do not assume entity mapping automatically generates time-range filters, authorization, or populates `bucket_day` if the application does not supply it.

### 8.2. Computing the Bucket Before Creating the Entity

```java
public DeviceEvent toEntity(
        UUID tenantId, UUID deviceId, IncomingEvent incoming,
        Clock clock) {
    Instant occurredAt = incoming.occurredAt();
    LocalDate bucketDay = occurredAt
        .atZone(ZoneOffset.UTC)
        .toLocalDate();

    DeviceEventKey key = new DeviceEventKey(
        tenantId, deviceId, bucketDay,
        occurredAt, incoming.eventId()
    );
    return new DeviceEvent(
        key, clock.instant(), incoming.eventType(),
        incoming.severity(), incoming.valueNumeric()
    );
}
```

This illustrative example assumes constructors matching the fields in `DeviceEvent`/`DeviceEventKey`. `IncomingEvent` is an input DTO you must define yourself. `Clock` can be injected to test latency and timestamp bounds. Validate that `incoming.eventId()` is non-null and timestamps are valid before writing.

### 8.3. Reading with Prepared CQL When Time Ranges Are Needed

When range predicates and page control are needed, use `CqlSession` with a prepared statement:

```java
PreparedStatement selectByDay = cqlSession.prepare(
    "SELECT occurred_at, event_id, event_type, severity, value_numeric " +
    "FROM telemetry.device_events_by_day " +
    "WHERE tenant_id = ? AND device_id = ? AND bucket_day = ? " +
    "AND occurred_at >= ? AND occurred_at < ?");

BoundStatement query = selectByDay.bind(
        tenantId, deviceId, bucketDay, fromInclusive, toExclusive)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(50);

ResultSet rows = cqlSession.execute(query);
for (Row row : rows) {
    Instant when = row.getInstant("occurred_at");
    UUID eventId = row.getUuid("event_id");
    // Map each row to an authorized response DTO.
}
```

**Note:** iterating `for (Row row : rows)` over a synchronous result set can **automatically fetch additional pages in the driver**. Therefore, this is an example of querying and mapping, not a handler that caps strictly at 50 rows and creates a continuation token. In a real endpoint, use explicit page-fetching APIs (such as Driver 4's `executeAsync` and `AsyncResultSet.currentPage()`), manage paging state, and stop once the API page size is met.

Do not expose raw entities or `Row` objects in REST responses; return DTOs containing only the fields the caller is authorized to view. Tenant must come from the authenticated identity, and the device must belong to that caller's authorized scope.

## 9. When Query Patterns Change: Creating an Additional Read Table

Suppose the product frequently requires: "View the 100 latest `BATTERY_LOW` events of a device in one day." If filtering the entire `device_events_by_day` in Java, a device with many `TEMPERATURE` events might need to read thousands of rows just to find a few alerts.

Propose an additional table to serve **Q4**:

```sql
CREATE TABLE telemetry.device_events_by_type_day (
    tenant_id uuid,
    device_id uuid,
    event_type text,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    severity text,
    value_numeric double,
    PRIMARY KEY (
        (tenant_id, device_id, event_type, bucket_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Query:

```sql
SELECT occurred_at, event_id, severity, value_numeric
FROM telemetry.device_events_by_type_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_type = ?
  AND bucket_day = ?
LIMIT 100;
```

This design **increases write and storage costs** because each event may appear in two tables. If only rare `ERROR` events need to be viewed, an alerts-only table may be more economical than duplicating every event type. If reporting across all devices of a tenant by type is needed, another query path and partitioning scheme must be evaluated.

There is no general atomic transaction across two partitions of two different tables. When writing to the primary table succeeds but writing to the by-type table fails, the Q4 list may temporarily lag or miss entries. You need idempotent retry workflows, reconciliation, and an assessment of acceptable lag. Before adding a table, measure actual Q4 query frequency and whether a query over cached/aggregated data is acceptable.

## 10. TTL and Retention for Time-Series Data

### 10.1. TTL Counts from Write Time, Not Automatically from `occurred_at`

The requirement to keep data **30 days from when the event occurred** differs from "setting a 30-day TTL when Cassandra receives the record." An event that occurred 48 hours ago but arrives now would be retained for roughly **32 days from occurrence** if given a 30-day TTL at write time.

If the business requires an absolute cutoff, the application needs to calculate:

```java
Instant expiresAt = occurredAt.plus(Duration.ofDays(30));
long remainingSeconds =
    Duration.between(clock.instant(), expiresAt).getSeconds();

if (remainingSeconds <= 0) {
    // Reject or ignore events past the retention deadline.
} else {
    int ttlSeconds = Math.toIntExact(remainingSeconds);
    // Use this TTL for all values that must share the same lifecycle.
}
```

Second-level rounding and clock skew can affect expiration right at the boundary; if exact-to-the-second enforcement is needed, store the expiration timestamp as well and enforce it on read. If exact retention from `occurred_at` is not required, you can opt for a simpler "30 days from receipt" policy, provided the difference is documented in the retention contract.

CQL:

```sql
INSERT INTO telemetry.device_events_by_day (
    tenant_id, device_id, bucket_day, occurred_at, event_id,
    received_at, event_type, severity, value_numeric
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
```

TTL is attached to each written cell (not to the entire Java object under a separate clock). Subsequent updates can alter the TTL of written cells, so rewrite policies must be consistent. When replicating to `device_events_by_type_day`, calculate TTL against **the same absolute deadline** so one table does not outlive the other unexpectedly.

### 10.2. Tombstones, Compaction, and Late Arrivals

Expired TTLs do not mean cells immediately disappear from disk; tombstones and compaction determine when data is safely reclaimed. Queries scanning many expired cells in a partition can suffer high latency. Monitor tombstones-scanned, read latency, partition size, and compaction backlog.

`TimeWindowCompactionStrategy` (TWCS) can fit append-only time series with relatively uniform TTLs, but **do not choose it solely because the table has a timestamp column**. Late-arriving events or updates to older cells can create SSTables containing data across multiple time windows; verify the compaction strategy against actual write patterns, bucket sizes, retention, and data correction practices.

Do not arbitrarily lower `gc_grace_seconds` without understanding replica downtime, repairs, and the risk of deleted data reappearing (zombie data).

## 11. Consistency and Error Handling in the Ingestion Path

In a multi-replica system, the consistency level determines acknowledgment conditions and the latency/availability trade-off. Example in a single DC with RF=3:

| Write/Read | Practical Meaning | Notes |
| --- | --- | --- |
| `ONE` | One replica acknowledging is sufficient for the operation | May encounter non-converged data when reading from another replica |
| `LOCAL_QUORUM` | Requires two out of three replicas in the local DC | Stronger acknowledgment guarantee, different cost/availability profile |
| `ALL` | Requires all three replicas | Losing one replica can prevent requests from completing |

CL selection must be based on SLOs, correctness requirements, and topology. You cannot infer that every `LOCAL_QUORUM` query is strictly linearizable under concurrent writes and timestamps. If events are purely append-only and each event has a distinct key, LWT is usually unnecessary for every write; if a business state requires compare-and-set, design a dedicated LWT or `@Version` for that invariant.

Failure cases that must be distinguished:

- **Write succeeded:** the mutation was acknowledged by Cassandra at the requested CL.
- **Write timeout:** the client may **not know** which replicas received the mutation. Retries must keep keys, idempotency, and TTL policy stable.
- **Unavailable:** insufficient replicas/reachability to satisfy CL; report an infrastructure error rather than pretending "the event was saved."
- **Duplicate event ID:** with the same `event_id` but different `occurred_at`, the current table will not automatically detect them as the same event; enforce input identity rules or use a ledger when global deduplication is truly needed.
- **Dual read-table updates:** one write succeeding does not guarantee the other completed; reconciliation is required.

To avoid overload during incidents, retries need an overall deadline, bounded attempt counts, and jittered backoff. Avoid stacking independent retries across the API, queue consumer, and Java Driver without accounting for the total attempt multiplier.

## 12. Security: Do Not Use Partition Keys in Place of Authorization

Having `tenant_id` in the table key helps locate data, but does not automatically ensure the caller is allowed to view those events. Endpoints must derive the tenant from the authenticated identity, verify that the device belongs to an authorized user/group, and expose only necessary fields.

Do not dump full telemetry payloads, device tokens, or sensitive notes into CQL error logs. Useful logs should include `operation`, event type, outcome, duration, error category, and correlation ID; consider hashing/pseudonymization under clear policies if device tracing is required. Do not use `device_id` or `event_id` as Prometheus metric labels due to extreme cardinality.

API continuation tokens must be bound to the tenant, device, query, and expiration time. Prevent users from tampering with `bucket_day` or another user's paging state to bypass access scope.

## 13. Sample Data and Query Verification Cases

Generate two concrete UUIDs in your practice environment: `tenantA` and `deviceA`. Assume the following events are ingested (each row has a distinct `event_id`):

| `occurred_at` (UTC) | `event_type` | `severity` | `bucket_day` |
| --- | --- | --- | --- |
| `2026-11-25T23:59:59Z` | `BATTERY_LOW` | `WARN` | `2026-11-25` |
| `2026-11-25T23:58:00Z` | `TEMPERATURE` | `INFO` | `2026-11-25` |
| `2026-11-25T10:15:30Z` | `DISCONNECTED` | `ERROR` | `2026-11-25` |
| `2026-11-25T10:15:30Z` | `TEMPERATURE` | `INFO` | `2026-11-25` |
| `2026-11-24T23:59:59Z` | `TEMPERATURE` | `INFO` | `2026-11-24` |
| `2026-11-24T02:00:00Z` | `BATTERY_LOW` | `WARN` | `2026-11-24` |

### Test Case A: Q1 Single Day

With `bucket_day = 2026-11-25`, expect 4 events, newest first. The two events at `10:15:30Z` are distinguished and stably ordered by `event_id`. Do not claim which of that pair "occurred first" based solely on UUID.

### Test Case B: Q2 Across Midnight

Query `[2026-11-24T23:59:59Z, 2026-11-25T10:15:31Z)`. Results must include the event at the end of the 24th and both events at 10:15:30 on the 25th; exclude the event on the 25th at 23:58 and the event on the 24th at 02:00.

### Test Case C: Tenant Isolation

Create `tenantB` with a `device_id` matching the UUID of `deviceA` in tenant A. Queries for `tenantA` and `tenantB` must remain independent, and an endpoint for a tenant A user must never return tenant B data.

### Test Case D: Retries and Late-Arriving Data

Send an event with the same key twice; verify no extra row is created. Send an event that occurred 36 hours ago and verify it lands in the bucket of **`occurred_at`**, with remaining TTL computed from occurrence time. Test a duplicate event ID with a different timestamp to verify your rejection policy or ledger if global deduplication is required.

### Test Case E: Paging

Insert at least 125 events into one partition and query with page size 50; verify batches of 50, 50, and 25 events **on an immutable dataset**. Next, insert 125 events spanning two buckets and verify the API cursor transitions buckets properly when a page ends mid-day. Separately test inserting data while paginating to observe the boundaries of your contract.

## 14. Single-Node vs. Multi-Node Tests Prove Different Things

| Test Group | Environment | What Is Verified |
| --- | --- | --- |
| Unit tests | Fakes/mocked repositories | UTC `bucket_day` calculation, validation, retention, bucket list, and business response |
| Single-node integration | Real Cassandra/Testcontainers, RF=1 | CQL, mapping, clustering order, ranges, basic paging, TTL, repository/`CassandraTemplate` |
| Multi-node integration | Real RF=3 cluster, explicit CL | Behavior when a replica goes down, latency/errors under `ONE` vs. `LOCAL_QUORUM`, post-retry outcome |
| Fault tests | Network delay/partition, write timeouts | Reconciling unknown outcomes, duplicate handling, secondary table synchronization |
| Load tests | Normal + hot device distributions | Partition size, p95/p99 query latency, tombstones, and ingestion throughput |

Do not call a single Cassandra container a "multi-replica quorum" test. If you test CL with RF=1, quorum only reflects a single replica. To verify node fault tolerance, you must run multiple nodes **in the same cluster** with an appropriate RF, inspect `nodetool status`, and observe real coordinators/replicas.

In load tests, include at least two profiles: steady low-rate devices and bursty devices. Verify that while `LIMIT 50` is typically fast, 7-day range queries over very large partitions can require many fetches; record partitions read, pages loaded, latency, tombstones scanned, and partition sizes.

## 15. Step-by-Step Practice Workflow

1. **Finalize the query contract:** document Q1–Q4, `[from, to)` bounds, max days, access permissions, and required ordering.
2. **Measure or assume load:** estimate events/device/second, row size, peak load, retention days, and buckets accessed.
3. **Choose partition/clustering:** explain why `((tenant_id, device_id, bucket_day), occurred_at, event_id)` satisfies Q1–Q3.
4. **Create schema:** execute CQL on a keyspace with environment-appropriate RF; confirm schema and DC name.
5. **Test writes:** generate stable IDs, compute UTC buckets, insert events with identical timestamps and events crossing midnight.
6. **Test reads:** run Q1, Q2, Q3; verify results and ordering match sample data.
7. **Integrate Spring:** build entity/key and repository; use prepared CQL for ranges/paging; restrict DTOs by permissions.
8. **Design the cursor:** define bucket, state, integrity, and bucket transition; verify no duplicate or missing rows on static data.
9. **Apply retention:** test absolute TTL from `occurred_at` and late-arriving data; assess tombstones/compaction.
10. **Evaluate Q4:** if event-type queries are common, add the by-type table and sync plan; otherwise note it is not yet needed.
11. **Test load and faults:** measure partitions, latency, timeout/duplicate handling; claim multi-replica consistency only after testing on a real multi-node cluster.
12. **Write decision report:** record assumptions, key diagrams, queries, metrics, and unverified cases.

## 16. Grading Rubric and Self-Assessment Questions

| Criterion | Expected Evidence |
| --- | --- |
| Query-first fit | Each Q1–Q4 mapped clearly to table, keys, and CQL predicates |
| Bounded partitions | Calculations of row/byte counts from device rate and bucket width |
| Correct ordering | Clustering `occurred_at DESC, event_id DESC`; understanding per-partition ordering scope |
| Stable keys on retry | `event_id`, `occurred_at`, bucket, and tenant remain unchanged; duplicate policy defined |
| Time-range API | Correct `[from, to)`, UTC, multi-bucket querying, and day-count limit |
| Paging | Cursor continues within and across buckets, preserving tenant authorization |
| Lifecycle | TTL from defined timestamp, handling late events and tombstones |
| Spring Data Cassandra | Proper composite key mapping, repository/template, and CQL used appropriately |
| Distributed operations | Understanding RF/CL, unknown timeout outcomes, and single-node evidence limits |
| Security and performance | Tenant authorization, projection/DTOs, observing hot partitions and load errors |

**Thinking Check Questions:**

1. If load increases continuously to 500 events/second/device, why might daily buckets and even hourly buckets no longer be suitable?
2. If a device sends an event older than 30 days, does using `USING TTL 2592000` match the 30-day retention policy from `occurred_at`?
3. Why can the query "latest events across all devices in a tenant" not be served automatically from `device_events_by_day` using an `ORDER BY`?
4. Why do two events with the same `occurred_at` still require `event_id` in the clustering key?
5. Why does `LOCAL_QUORUM` on an RF=1 cluster not prove the system tolerates one replica failure?
6. Why might an API return duplicate rows while paginating if new data is written between requests or the cursor transitions buckets incorrectly?
7. If writing to the source table succeeds while writing to the by-type table fails, what mechanism does the application need so Q4 is not permanently stale/inaccurate?

**Conclusion:** A solid event table in Spring Data Cassandra is designed from real read paths: **partitioned by tenant, device, and time bucket; clustered by descending timestamp and event ID for tie-breaking**. When load figures change, re-evaluate buckets, partitions accessed, TTL, and additional table costs. Complete practice also requires proper mapping, valid CQL, cross-bucket paging, tenant authorization, and distributed testing aligned with your API's guarantees.
