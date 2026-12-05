# Partitioning by Time Bucket and Shard

## 1. The Time-Series Data Problem in Apache Cassandra

Telemetry systems, IoT, access logs, device state histories, and transaction data constantly ingest **many sequential records over time**. Users rarely ask “find any row across the entire database”; instead they ask:

- Fetch the **100 latest events** of a device.
- Read measurements for device X over the **last two hours**.
- Continue to the next page of history within **a single day**.
- Delete or expire data **after 30 days**.
- Handle a few devices emitting thousands of events per second while others emit only a few events per hour.

With **Spring Data Cassandra**, we can implement these read paths using entity mapping, repositories, `CassandraTemplate`, or CQL/`CqlSession`. However, **the access API does not replace primary key design**. Cassandra distributes data by **partition key** and orders data inside a partition by **clustering key**; if the key is wrong, adding paging or async calls will not turn a wide-scan query into a cheap one.

Two critical design tools are:

1. **Time bucket:** partitioning an entity's data by a time interval, such as hour or day. Each bucket bounds partition size and age.
2. **Shard:** splitting traffic for **the same entity within the same bucket** across multiple partitions to reduce write load/hot partitions.

```mermaid
flowchart TD
    A["Event: tenant, device, occurredAt, eventId"] --> B["Compute UTC bucket: hour/day"]
    B --> C["Compute deterministic shard from eventId"]
    C --> D["Partition key: tenant, device, bucket, shard"]
    D --> E["Clustering: occurredAt DESC, eventId ASC"]
    E --> F["One partition bounded by time interval and load share"]
    F --> G["Application reads required buckets/shards and merges"]
```

**Lesson goal:** know when time bucketing alone is sufficient, when sharding must be added, how to compute consistent keys on write/read, how to merge and paginate across multiple partitions, the impact of TTL/TWCS, and how to measure costs to avoid “optimizing writes while breaking reads”.

## 2. Designing from Queries Before Choosing a Partition Key

Suppose the system receives device events with these attributes:

| Attribute | Meaning |
| --- | --- |
| `tenant_id` | Customer/tenant identifier; mandatory for data isolation |
| `device_id` | Device emitting the event |
| `occurred_at` | Time the event occurred, as `Instant`/UTC |
| `event_id` | Stable identifier for an event; used for key-based deduplication |
| `event_type` | Event kind, e.g., `TEMPERATURE`, `ALERT` |
| `numeric_value` | Measurement value, when supported by the event type |
| `payload` | Additional content; may be fairly large |

State upfront the questions the API **actually needs to support**:

| API/Use Case | Desired Access Path | Design Consequence |
| --- | --- | --- |
| Get N latest events of a device | By tenant + device + most recent buckets | Requires descending time clustering |
| Read within `[from, to)` | Identify buckets overlapping the time range | Must know which buckets to query |
| Continue history page | Fixed keys, deterministic order, and cursor | Requires `event_id` tie-breaker |
| Read all alerts of a tenant | Not keyed only by device | May need a **different read table** by tenant/type/time |
| Exact lookup by `event_id` | May not know device/bucket | May need a lookup table `event_id -> routing key` |
| View daily event totals | Should not run `COUNT(*)` over large history | May need a dedicated aggregate/read model |

**No single table optimizes every query.** Cassandra commonly uses multiple denormalized tables aligned to read paths, with update and reconciliation responsibilities handled in the application service.

## 3. Why a Single Partition Holding All History Is an Anti-Pattern

A schema that looks convenient at first:

```sql
-- Anti-pattern when a device has long history or high write rate.
CREATE TABLE events_unbounded (
    tenant_id uuid,
    device_id uuid,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, device_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

With partition key `(tenant_id, device_id)`, all events across years for the same device belong to **a single partition**. Clustering `occurred_at DESC` helps read a few recent events, yet fails to address the following problems:

- **Ever-growing partition:** row count and bytes accumulate over the device's lifetime.
- **Hot partition:** all writes for a very busy device hit the replica set of a single key.
- **Wide history reads:** a massive partition must traverse many rows and tombstones during scans.
- **Retention:** deleting old events from a long-lived partition can generate heavy tombstones/compaction.
- **Skew:** one very “noisy” device dominates p99 even if most devices have light load.
- **Operations:** hard to predict partition sizes from tenant or device count alone.

```mermaid
flowchart LR
    A["Device A<br/>2024"] --> P["One partition for Device A"]
    B["Device A<br/>2025"] --> P
    C["Device A<br/>2026"] --> P
    D["Device A<br/>2027 ..."] --> P
```

Not every partition containing millions of rows fails immediately, nor is there a universal “good” byte threshold for every cluster. However, **unbounded partition growth** makes read/write costs and operations unpredictable. The first solution is **time bucketing**.

## 4. Time Bucketing: Splitting History into Hours, Days, or Suitable Intervals

Instead of a key with only `(tenant_id, device_id)`, add **`bucket_start`**:

```text
Event timestamp 2026-11-25T08:12:34Z
Hourly bucket:  2026-11-25T08:00:00Z

Event timestamp 2026-11-25T08:59:59Z
Hourly bucket:  2026-11-25T08:00:00Z

Event timestamp 2026-11-25T09:00:00Z
Hourly bucket:  2026-11-25T09:00:00Z
```

When using daily buckets:

```text
2026-11-25T08:12:34Z -> day_bucket = 2026-11-25
2026-11-25T23:59:59Z -> day_bucket = 2026-11-25
2026-11-26T00:00:00Z -> day_bucket = 2026-11-26
```

**Pick a single rule**: for example, a UTC hourly bucket derived from **`occurred_at`**, truncated down to the start of the hour. Every writer and reader must compute buckets identically. Never let server A use local time, server B use UTC, and server C call `LocalDate.now()` in the JVM timezone.

### 4.1. Event Time vs. Ingest Time

| Concept | Example | Consequence |
| --- | --- | --- |
| **Event time** (`occurred_at`) | Sensor records at 08:12 but transmits at 08:40 | Buckets follow the actual occurrence time of the event |
| **Ingest time** (`received_at`) | Cluster receives the event at 08:40 | Buckets follow receive time; easier to organize ingest pipelines |
| **Processing time** | Worker starts processing at 08:41 | Can lag further due to queues/retries |

If an API asks “events occurring between 08:00–09:00”, bucketing by **event time** identifies the exact partitions to read. However, an offline device re-sending **yesterday's** events will write into an old bucket. If bucketed by **ingest time**, queries over an `occurred_at` window may have to touch more ingest buckets than expected.

**Decide late-arrival policies before choosing keys:**

- How late can data arrive? A few minutes, a day, or months?
- Is appending old events into historical buckets acceptable?
- If an event has a faulty/future timestamp, should it be quarantined or corrected by a rule?
- Is retention measured from **occurrence time** or **write time**?

Do not use an arbitrary `now()` call to “fix” bad timestamps; doing so shifts data locations and corrupts event-time query results.

### 4.2. Computing UTC Buckets in Java

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public final class TimeBuckets {

    private TimeBuckets() {}

    public static Instant hourStart(Instant occurredAt) {
        return occurredAt.truncatedTo(ChronoUnit.HOURS);
    }

    public static Instant dayStart(Instant occurredAt) {
        return occurredAt.truncatedTo(ChronoUnit.DAYS);
    }
}
```

`Instant` represents an absolute point in time, so truncating to hours/days does not depend on host timezone or daylight saving rules. If you want buckets by a tenant's “local day”, you must **explicitly define a `ZoneId` and separate query contract**; day lengths may not equal 24 hours in regions with DST.

In the schema below, `bucket_start` has CQL type `timestamp`, bound to `Instant` by Driver 4.x (CQL precision is milliseconds). Since buckets align to the top of the hour, millisecond truncation does not lose boundaries.

## 5. When Is Sharding Needed Beyond Time Buckets?

Time buckets bound data **by age**, which may not suffice to distribute load:

```text
Device A emits 10 events/second:
    Hourly partition -> relatively small, moderate write load

Device B emits 30,000 events/second:
    Hourly partition -> huge row count, hot replicas
```

If one device still writes too much into **a single bucket**, add `shard` to the partition key:

```text
Unsharded:
    (tenant=A, device=B, hour=08:00)

8 shards:
    (tenant=A, device=B, hour=08:00, shard=0)
    (tenant=A, device=B, hour=08:00, shard=1)
    ...
    (tenant=A, device=B, hour=08:00, shard=7)
```

Each partition maps to a different token key and can reside on different replicas. Goal: **reduce write load per partition**, not arbitrarily multiply partition counts just to create more files.

### 5.1. Sharding Must Be Deterministic by Event Identifier

One option in a Java application:

```java
import java.util.UUID;

static int shardFor(UUID eventId, int shardCount) {
    if (shardCount <= 0) {
        throw new IllegalArgumentException("shardCount must be > 0");
    }
    return Math.floorMod(eventId.hashCode(), shardCount);
}
```

Given the same `eventId` and `shardCount`, this returns **the same shard**. This routing example **only applies when systems agree on Java's `UUID.hashCode()`**; if writers use Python, Go, or multiple languages, specify a **shared hash function, byte ordering, encoding, and modulo**, verified with cross-language test vectors.

`UUID.hashCode()` is not a cryptographic hash function; it merely illustrates determinism. With real workloads/distributions, measure shard skew and consider a better-standardized hash function.

**Never compute a random shard on each retry** if the same event ID must map to the same key:

```text
First try: event E42 -> shard 2
Retry:     event E42 -> shard 7

Two INSERTs into two different primary keys,
no longer an upsert of the same row.
```

If `event_id` is truly unique and immutable, writing again with the same ID, event time, and routing rule targets **the same primary key**. This prevents creating two rows from one event, though **it does not guarantee exactly-once for other side effects** (counters, Kafka offsets, payments) or if timestamp/payload mutates on replay.

### 5.2. Shards Do Not Replace Buckets

| Bucket Only | Shard Only | Bucket **and** Shard |
| --- | --- | --- |
| Bounds age/size of history over time | Spreads write load across N keys | Bounds both age and write load/partition |
| One bucket can still become hot | Each shard can hold years of data | More partitions; reads must merge |
| Reads N buckets | Reads N shards across all history | Reads N buckets × S shards |

You do not need to enable sharding on day one if measurements show each bucket is small and not hot. **Sharding increases read fan-out costs**, so justify it with workload evidence.

## 6. CQL Schema Design: `(tenant, device, bucket, shard)`

Local example:

```sql
CREATE KEYSPACE IF NOT EXISTS telemetry_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry_lab.events_by_device_bucket_shard (
    tenant_id uuid,
    device_id uuid,
    bucket_start timestamp,
    shard int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    numeric_value double,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_start, shard),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

Breakdown:

| Component | Role |
| --- | --- |
| `(tenant_id, device_id, bucket_start, shard)` | **Composite partition key**: locates one physical partition |
| `occurred_at` | **Clustering key**: orders descending by time within the partition |
| `event_id` | Secondary clustering key for deterministic ordering when timestamps match and improving row key uniqueness |
| `event_type`, `numeric_value`, `payload` | Regular columns: selected based on each API's needs |

**Do not turn `event_id` into a standalone partition key** if the API mainly reads device history over time: each event would become its own partition, making per-device list queries impractical.

A direct write example:

```sql
INSERT INTO telemetry_lab.events_by_device_bucket_shard (
    tenant_id, device_id, bucket_start, shard,
    occurred_at, event_id, event_type, numeric_value, payload
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25T08:00:00Z',
    3,
    '2026-11-25T08:12:34Z',
    33333333-3333-4333-8333-333333333333,
    'TEMPERATURE',
    28.5,
    '{"unit":"celsius"}'
);
```

In this manual example, `shard=3` merely demonstrates the CQL statement; **do not treat that number as the result of `hash(eventId)`**. In real programs, always call the routing function and bind the computed shard.

### 6.1. Querying One Partition

```sql
SELECT occurred_at, event_id, event_type, numeric_value
FROM telemetry_lab.events_by_device_bucket_shard
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_start = ?
  AND shard = ?
LIMIT ?;
```

This query reads **one specific partition**. Default clustering order returns rows in `occurred_at DESC, event_id ASC` order when no other order is requested. Adding a controlled API `LIMIT` does not mean the system automatically computes top N across all shards.

To filter by time within the partition:

```sql
SELECT occurred_at, event_id, event_type, numeric_value
FROM telemetry_lab.events_by_device_bucket_shard
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_start = ?
  AND shard = ?
  AND occurred_at >= ?
  AND occurred_at < ?;
```

This is a **range on the first clustering key** after supplying the **full partition key**. Choosing `[from, to)` avoids double-counting boundary events between intervals. Do not assume you can write `bucket_start >= ?` and have Cassandra read multiple time buckets automatically: `bucket_start` here is a **partition key component**, not a clustering key.

### 6.2. Why Is There No Cluster-Wide `ORDER BY`?

Within each partition, clustering order is deterministic. However:

```text
Partition shard 0: 08:59, 08:54, 08:48 ...
Partition shard 1: 08:58, 08:57, 08:35 ...
Partition shard 2: 08:56, 08:40 ...
```

Cassandra **does not automatically merge those three results into one sequence 08:59, 08:58, 08:57...** merely because the table uses DESC clustering. The API must **merge** the sorted streams, or pick a different suitable read model if fan-out becomes too large.

## 7. Sizing Partitions and Choosing Buckets/Shards

There is no magic formula that picks 8, 16, or 32 shards for every app. Start from real measurements or estimates:

```text
E = events/day for one device
B = average stored bytes/row (estimated)
H = buckets/day
S = shards/bucket

rows_per_partition  ≈ E / (H × S)
bytes_per_partition ≈ E × B / (H × S)
```

If a device generates **2,400,000 events/day** at roughly **400 bytes/row** (assumed), raw payload totals roughly **960 MB/day**:

| Design | H × S partitions/day | Avg rows/partition | Avg bytes/partition |
| --- | ---: | ---: | ---: |
| One daily bucket, 1 shard | 1 | 2,400,000 | ~960 MB |
| One daily bucket, 8 shards | 8 | 300,000 | ~120 MB |
| 24 hourly buckets, 1 shard | 24 | 100,000 | ~40 MB |
| 24 hourly buckets, 8 shards | 192 | 12,500 | ~5 MB |

These are **average estimates**, not actual SSTable sizes or performance. Factor in storage overhead, compression, indexes, tombstones, replication factor, and **distribution skew**. An hour with a 20× burst over average can still create a hot partition; uneven hashing also causes shard sizes to vary.

### 7.1. Read Cost Scales with Partition Count

If you need to read **48 hours** of one device:

| Design | Max Partitions to Inspect for 48 Hours |
| --- | ---: |
| Daily, 1 shard | ~2–3 partitions, depending on start/end alignment |
| Daily, 8 shards | ~16–24 partitions |
| Hourly, 1 shard | ~48–49 partitions |
| Hourly, 8 shards | ~384–392 partitions |

With `[from, to)` close to hour boundaries, bucket counts can shift by one; these numbers show the clear trend that **smaller buckets and more shards increase historical read fan-out**.

Therefore, tune parameters across **two dimensions**:

1. **Write path:** rows/bytes and write RPS/partition, hot replicas, p95/p99.
2. **Read path:** partitions/API call, shards to merge, latency, total bytes returned, in-flight requests.

The goal is **partitions of manageable size and write load**, while common read APIs do not open excessive partitions. Never treat “100 MB is always safe” or “every partition must be 1 MB” as immutable laws.

### 7.2. Time-Based vs. Count-Based Buckets

Fixed **hourly/daily** buckets are trivial to derive from query time ranges and convenient for retention. **Event-count** buckets control rows/partition more precisely, but readers must look up which bucket number holds an event via a separate index/metadata table.

If traffic varies wildly across devices, you can pick **bucket/shard policies per device tier** (e.g., high-rate devices hourly + 8 shards; low-rate devices daily + 1 shard). However, readers must know **the active policy and version per time window**; never infer policy from the latest data and apply it retroactively across all history.

## 8. Java Driver: Routing and Writing with Stable Keys

An immutable record for an event:

```java
import java.time.Instant;
import java.util.UUID;

public record TelemetryEvent(
    UUID tenantId,
    UUID deviceId,
    UUID eventId,
    Instant occurredAt,
    String eventType,
    double numericValue,
    String payload
) {}
```

Bucket and shard calculation:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.UUID;

public record EventRoute(Instant bucketStart, int shard) {}

public final class EventRouting {
    private EventRouting() {}

    public static EventRoute route(TelemetryEvent event, int shardCount) {
        if (shardCount <= 0) {
            throw new IllegalArgumentException("shardCount must be > 0");
        }
        Instant bucket = event.occurredAt()
            .truncatedTo(ChronoUnit.HOURS);
        int shard = Math.floorMod(event.eventId().hashCode(), shardCount);
        return new EventRoute(bucket, shard);
    }
}
```

**Key idempotency condition:** an event must keep `(tenantId, deviceId, eventId, occurredAt)` unchanged across retries. Altering `occurredAt` between attempts can shift both the bucket and clustering key, creating **two distinct rows**. Changing `shardCount` without versioning can likewise route the same event to a different shard.

Write adapter using a **prepared statement**:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class TelemetryEventWriter {

    private final CqlSession session;
    private final PreparedStatement insert;
    private final int shardCount = 8; // Illustration; production needs a routing policy.

    public TelemetryEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO telemetry_lab.events_by_device_bucket_shard (
                tenant_id, device_id, bucket_start, shard,
                occurred_at, event_id, event_type, numeric_value, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """);
    }

    public void save(TelemetryEvent event) {
        EventRoute route = EventRouting.route(event, shardCount);

        var statement = insert.bind(
            event.tenantId(),
            event.deviceId(),
            route.bucketStart(),
            route.shard(),
            event.occurredAt(),
            event.eventId(),
            event.eventType(),
            event.numericValue(),
            event.payload()
        );

        session.execute(statement);
    }
}
```

Notes:

- `CqlSession` is a **shared session** managed by Spring Boot/Spring Data. Never create a session per event.
- The table is prefixed with the keyspace; if using entities/repositories without prefixes, ensure the default keyspace is configured properly.
- `PreparedStatement` is prepared once; `BoundStatement` is created per event.
- CQL `INSERT` here is an **upsert**, not `INSERT IF NOT EXISTS`; stable keys prevent duplicate rows on replay, though rewriting cells can update write timestamps/TTLs.
- Do not turn every event into an LWT: `IF NOT EXISTS` on every event incurs consensus overhead and must be weighed against strict deduplication needs and throughput.
- Choosing consistency, retries, and timeouts still depends on replication strategy/SLOs; **never** treat one ACK as proof that secondary read models are synchronized.

### 8.1. Mapping Entities with Spring Data Cassandra

When a repository/`CassandraTemplate` is needed, represent the composite key using `@PrimaryKeyClass` and `@PrimaryKeyColumn`.

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "bucket_start", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private Instant bucketStart;

    @PrimaryKeyColumn(name = "shard", ordinal = 3,
        type = PrimaryKeyType.PARTITIONED)
    private int shard;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 5,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID eventId;

    protected EventKey() {}

    // Add constructors/getters and equals/hashCode consistent with all key fields.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_bucket_shard")
public class DeviceEvent {

    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("numeric_value")
    private Double numericValue;

    @Column("payload")
    private String payload;

    protected DeviceEvent() {}

    // Add constructors/getters/setters depending on materialization strategy.
}
```

This is a mapping skeleton explaining **key ordering and types**; in a real project, implement full value semantics on `EventKey`, test Spring Data Cassandra mapping against your exact framework version, and do not change `PrimaryKeyType` once data is persisted.

A repository extending `CassandraRepository<DeviceEvent, EventKey>` is handy for fetching a row by its **full key**. However, `findById(EventKey)` **does not discover all shards** for a time range. For multi-partition queries, the service must enumerate the buckets/shards and execute the corresponding CQL queries.

## 9. Reading a Time Range: Enumerate Buckets Then Shards

Suppose the API is:

```http
GET /tenants/{tenantId}/devices/{deviceId}/events
    ?from=2026-11-25T08:15:00Z
    &to=2026-11-25T10:10:00Z
    &limit=100
```

With **hourly** buckets, `[08:15, 10:10)` touches:

```text
2026-11-25T08:00:00Z
2026-11-25T09:00:00Z
2026-11-25T10:00:00Z
```

With **8 shards**, there are at most `3 × 8 = 24` partition queries. Each query supplies the **full partition key** and filters clustering time within the requested bounds.

```mermaid
flowchart TD
    A["[08:15, 10:10)"] --> B["Buckets: 08:00, 09:00, 10:00"]
    B --> C["Shard 0..7 / bucket 08"]
    B --> D["Shard 0..7 / bucket 09"]
    B --> E["Shard 0..7 / bucket 10"]
    C --> F["Time-sorted streams"]
    D --> F
    E --> F
    F --> G["K-way merge, limit, cursor"]
```

**Do not write CQL like:**

```sql
-- Not a narrow access path for this schema.
SELECT *
FROM telemetry_lab.events_by_device_bucket_shard
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_start >= ?;
```

`bucket_start` is **part of the composite partition key**; omitting `shard` and placing an inequality on the bucket does not give Cassandra a key-routed partition set like a single-bucket read. Never add `ALLOW FILTERING` to force a scan. **The application must enumerate the routing keys** or choose a different read table.

### 9.1. Blocking Overly Broad Read Requests

Before issuing queries, the service should validate:

1. Does the tenant have permission to read the device?
2. Is `from < to` and are both valid timestamps?
3. What is the maximum allowed time span for an interactive endpoint, e.g., 24 hours?
4. How many buckets and shards actually need to be queried?
5. Are `limit` and the overall request deadline bounded?
6. If a workload needs to scan 90 days across thousands of devices, should it route to an export/analytics pipeline?

An API to “fetch all events over 10 years” does not become cheap just because of sharding. Even when each partition is small, **the number of partitions opened** can still be huge.

### 9.2. Bucket Read Order

For newest-first history, start from the **most recent bucket** and walk backward to older buckets. If buckets come from `occurred_at`, hourly buckets have non-overlapping time windows: an event in the 09:00 bucket cannot be newer than an event in the 10:00 bucket with respect to `occurred_at`.

However, **within the same bucket, shards must be merged** to determine global order. If the latest bucket yields enough N events, the API can skip older buckets for the first page; account for late arrivals and paging/cursors so late events in older buckets are not dropped.

## 10. K-Way Merge: Creating Total Order Across Multiple Shards

Suppose one bucket has three shards:

```text
Shard 0: 08:59 E9, 08:54 E6, 08:42 E3
Shard 1: 08:58 E8, 08:56 E7, 08:33 E1
Shard 2: 08:57 E5, 08:48 E4
```

An API requesting the top 5 by `occurred_at DESC` expects:

```text
08:59 E9
08:58 E8
08:57 E5
08:56 E7
08:54 E6
```

You cannot append shard 0 followed by shard 1. Use a **k-way merge** across streams that are already in clustering order. Each stream maintains a cursor/iterator, picking the head element according to the comparator and advancing that stream's cursor.

### 10.1. Deterministic Ordering

Define the business order:

```text
occurred_at DESC
event_id ASC
```

If `event_id` is genuinely unique across the merged streams, this pair suffices as a tie-breaker. If IDs might repeat or data could overlap across tables/shards/routing versions, use a fuller comparison key:

```text
occurred_at DESC, event_id ASC,
bucket_start, shard, tenant_id, device_id
```

Within a single `(tenant,device)`, the extra fields disambiguate the source clearly. **The merge comparator must agree with each stream's clustering order**; if adding extra tie-breakers, ensure they never invert rows within a single partition.

Java example:

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.UUID;

public record EventRow(
    UUID eventId,
    Instant occurredAt,
    int shard,
    String eventType,
    double numericValue
) {}

public final class EventOrdering {
    public static final Comparator<EventRow> NEWEST_FIRST =
        Comparator.comparing(EventRow::occurredAt)
            .reversed()
            .thenComparing(EventRow::eventId)
            .thenComparingInt(EventRow::shard);

    private EventOrdering() {}
}
```

**A `Comparator` alone does not guarantee correct pagination.** For large datasets, use a **priority queue (heap)** to merge K streams without loading full history into the JVM; if merging only a small bounded page, collecting and sorting can work, provided each shard supplied enough candidates.

### 10.2. To Get Top N, How Many Rows Should You Fetch per Shard?

With N independent shards and a target of top **K** for one bucket, fetching **up to K latest rows from each shard** and merging suffices to find the global top K, assuming all queries share the same time/sort predicates and no concurrent mutations alter the logic. Reason: a row outside the top K **in its own shard** cannot land in the merged top K.

The worst-case cost is `K × shard_count` candidate rows and multiple requests; that is an **upper bound**, not a rule that you must always pull K rows upfront from every shard. A heap/streaming merge fetching pages on demand reduces payload at the cost of more complex cursor and page-fetch state.

When deduplicating, applying post-read filters, or merging multiple buckets with late arrivals, consider **fetching extra candidates** to ensure K valid rows are returned.

## 11. Multi-Partition Pagination: A Cursor Is No Longer One Paging State

The Java Driver has `pageSize`, `AsyncResultSet.currentPage()`, and paging state to resume **one specific CQL statement** with its bound values. With 8 shards × 3 buckets, the API runs many independent queries:

```text
(bucket=08, shard=0) -> paging state A
(bucket=08, shard=1) -> paging state B
...
(bucket=10, shard=7) -> paging state X
```

A single **paging state from shard 0** does not represent “page two of the entire device history”. The API needs a **composite cursor** managed by the application service.

Conceptual cursor layout:

```json
{
  "cursorVersion": 2,
  "tenantScope": "<server-bound-tenant>",
  "deviceScope": "<server-bound-device>",
  "from": "2026-11-25T08:15:00Z",
  "to": "2026-11-25T10:10:00Z",
  "routingPolicy": "hour-v1-shards-8",
  "streams": [
    {
      "bucket": "2026-11-25T10:00:00Z",
      "shard": 0,
      "pagingState": "<opaque>",
      "unconsumedBufferRef": "<server-managed>"
    }
  ]
}
```

**This is a conceptual structure for learning, not a real token to send as raw JSON to clients.** In production, tokens must be opaque, signed/authenticated or backed by server-side state, with TTL/capacity limits, bound to tenant/access rights, filters, query version, schema/routing policy, and everything needed to resume accurately.

### 11.1. Why Must Unconsumed Rows of Each Page Be Preserved?

Suppose the driver fetches a 20-row page from shard 0, yet the merged page only consumes **3 rows** from it. If the API saves the **paging state for the next page** and discards the remaining 17 rows, the next page **loses data**. You need one of two approaches:

1. Preserve **unconsumed rows + offset within the page**, alongside each stream's paging state.
2. Use **keyset continuation** on clustering keys, starting strictly after the last actually consumed row per stream; CQL predicates and ordering must be designed and tested carefully.

Do not attempt SQL-style `OFFSET 1000` across multiple partitions. A correct cursor may need to track **state across many streams**; the more streams, the heavier the token or server-side state.

### 11.2. New Data Arriving While Users Paginate

Cassandra does not provide a global transactional snapshot across 24 partitions just because they were queried in one request. Late events can be written to historical buckets after the first page was fetched. While paging forward, the application may observe new, duplicate, or shifted rows depending on cursors/ordering and policy.

Explicit options:

- **Live timeline:** accept shifting results, with deduplication by `eventId`.
- **Stable export:** fix a **watermark/cutoff** and export only events ingested before the cutoff per ingestion policy. Filtering `occurred_at <= cutoff` alone **is insufficient** if backfills can insert old events late; track an ingest watermark or build a snapshot/materialized batch.
- **Latest-only API:** serve only top N without supporting deep historical cursors.

Version cursors whenever projected columns, sort order, routing/shard count, or query scope changes.

## 12. Java Driver Reading One Partition and Managing Paging

Prepared query:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement readPartition = session.prepare("""
    SELECT occurred_at, event_id, event_type, numeric_value
    FROM telemetry_lab.events_by_device_bucket_shard
    WHERE tenant_id = ?
      AND device_id = ?
      AND bucket_start = ?
      AND shard = ?
    LIMIT ?
    """);
```

Executing for one partition:

```java
var bound = readPartition.bind(
    tenantId, deviceId, bucketStart, shard, maxRows
).setPageSize(Math.min(maxRows, 50))
 .setIdempotent(true);

var result = session.execute(bound);
for (var row : result) {
    // Map row -> DTO. Iterating the entire ResultSet can fetch more pages!
}
```

**Distinguish clearly:**

- **`LIMIT 100`** caps the **total rows** returned by one CQL statement.
- **Page size 50** is only the target page size; iterating the `ResultSet` is not limited to 50 rows.
- **Paging state** continues one statement/bind values, not a cursor merged across partitions.
- **`SELECT *`** inflates bytes when `payload` is large; project only the columns needed for the list view.

Across multiple shards, use `executeAsync` and `CompletionStage` for independent reads **with bounded concurrency**. `CompletableFuture.allOf` does not limit concurrency on its own; use a bulkhead/semaphore or bounded-queue executor. Never fire thousands of concurrent queries just because each call is async.

### 12.1. Controlling Fan-Out

Suppose an endpoint tries to read 90 days × 24 hours × 8 shards:

```text
90 × 24 × 8 = 17,280 partition queries / one device
```

That number signals the need to **change the read strategy**: cap the API range, increase bucket duration for archival history, add an aggregated read model, or run an offline export/analytics job. Increasing `pageSize` or spawning `CompletableFuture`s does not eliminate 17,280 partition keys.

When reading multiple partitions:

1. Allow only a bounded number of in-flight queries.
2. Prioritize the newest buckets when the API wants newest-first.
3. Stop early once enough results are collected under valid merge logic.
4. Bound payload size, max pages, total rows/bytes, and deadlines.
5. Monitor partial failures, timeouts, and retry policies.

## 13. Spring Data Repository, `CassandraTemplate`, and Composite Keys

Entity mapping enables keyed CRUD, while multi-bucket/multi-shard queries must be designed **explicitly in the adapter**.

Example repository with CQL selecting the columns needed to materialize the key:

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, EventKey> {

    @Query("""
        SELECT tenant_id, device_id, bucket_start, shard,
               occurred_at, event_id, event_type, numeric_value, payload
        FROM events_by_device_bucket_shard
        WHERE tenant_id = ?0
          AND device_id = ?1
          AND bucket_start = ?2
          AND shard = ?3
        LIMIT ?4
        """)
    List<DeviceEvent> latestInPartition(
        UUID tenantId,
        UUID deviceId,
        Instant bucketStart,
        int shard,
        int limit
    );
}
```

This is **one method for one partition**. The service layer enumerates buckets/shards, invokes the method per key within budget, and merges. Do not assume `latestInPartition(...)` returns **the global top N for the device**.

`CassandraTemplate` can also use `Query` and `Criteria` over the full partition key, e.g.:

```java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query q = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("device_id").is(deviceId)
        .and("bucket_start").is(bucketStart)
        .and("shard").is(shard)
).limit(100);

// List<DeviceEvent> rows = cassandraTemplate.select(q, DeviceEvent.class);
```

This illustrates **query structure**; verify exact APIs and naming/mapping against your Spring Data Cassandra version. Spring Data Cassandra's `Query` **does not automatically know** how many shards hold data; the application service still supplies the routing keys.

**Tool selection:**

- `CassandraRepository`: good for entity CRUD by key and fixed query methods.
- `CassandraTemplate`: entity mapping and programmatic queries/updates via criteria.
- `CqlTemplate`: explicit CQL with row mapping when full entities are unnecessary.
- `CqlSession`: fine-grained control over prepared/bound statements, paging states, and async fan-out.

Whichever tool you pick, Cassandra's **partition, consistency, read model, and paging** constraints remain unchanged.

## 14. TTL, Tombstones, and TimeWindowCompactionStrategy (TWCS)

Time-series data often has a **fixed retention**, such as 7 days. Cassandra provides **TTL** so data expires after a duration from write time. Example dedicated table:

```sql
CREATE TABLE IF NOT EXISTS telemetry_lab.events_ttl_by_device_bucket_shard (
    tenant_id uuid,
    device_id uuid,
    bucket_start timestamp,
    shard int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_start, shard),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
  AND default_time_to_live = 604800
  AND compaction = {
      'class': 'TimeWindowCompactionStrategy',
      'compaction_window_unit': 'DAYS',
      'compaction_window_size': '1'
  };
```

`604800` seconds is **7 days**. TWCS organizes compaction into time windows suited to workloads that **write in time order, rarely update old data, and use uniform TTLs**.

**Common misconceptions:**

1. TTL normally counts from **mutation write time**, not automatically from `occurred_at`. Backfilling an event from last week today can keep it alive for 7 days from write time unless a remaining TTL is computed.
2. Event-time `bucket_start` is not the internal SSTable “TWCS window”. The two serve **different purposes**.
3. Late events, overwrites of old data, or updates with out-of-sync timestamps complicate SSTable lifecycles and diminish TWCS benefits.
4. TTL expiration produces **tombstones/expired cells** under Cassandra semantics; TTL expiration does not mean bytes vanish immediately from disk.
5. `gc_grace_seconds`, repairs, offline replicas, and compaction policies must be evaluated to avoid deleted-data resurrection (*zombies*). Never drop `gc_grace_seconds` arbitrarily just to “delete faster”.
6. If business rules require deleting strictly by **event age** (not ingest age), define explicit TTL/backfill and rejection policies rather than relying solely on `default_time_to_live`.

### 14.1. Per-Write TTL

If retention is calculated in the application:

```sql
INSERT INTO telemetry_lab.events_by_device_bucket_shard (
    tenant_id, device_id, bucket_start, shard,
    occurred_at, event_id, event_type, numeric_value, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
```

Validate `ttlSeconds > 0`, server limits, and compute relative to write time cleanly. If an event has already expired under retention rules, **reject it** or route it to an archive store rather than writing it with a TTL. Optional TTLs do not replace late-event reconciliation.

### 14.2. Should You Delete Whole Partitions When a Bucket Expires?

Deleting old partitions via:

```sql
DELETE FROM telemetry_lab.events_by_device_bucket_shard
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_start = ?
  AND shard = ?;
```

is semantically a **partition delete** that writes tombstones, not an instant physical purge. With millions of partitions, bulk deleting can create heavy tombstone/compaction pressure. For fixed retention windows, TTL/TWCS may fit better, provided it is tested and operated according to your Cassandra version.

## 15. Late Events, Duplicates, and Changing Routing Policies

An event generated at 08:10 that arrives at 12:00 belongs to the **08:00** bucket if routed by event time. Consequently:

- Readers of the 08:00 window may see **a newly appended late event**.
- APIs that already finished reading the 08:00 bucket before 12:00 will not automatically refresh stale cursors.
- Write-based TTLs may retain the late event longer than peers in the same bucket.
- If TWCS is tuned for write-once time-series, frequent late writes degrade compaction efficiency.

**Three policies to define:**

| Case | Suggested Rule to Consider | Impact |
| --- | --- | --- |
| Late by a few minutes | Allow write to old bucket | Timeline can receive additions |
| Late past retention | Reject or route to archive/quarantine | Avoids storing already-expired data with fresh TTL |
| Timestamp far in the future | Validate/clamp only per business contract or quarantine | Prevents polluting “future” buckets |
| Same `eventId`, event time, and routing policy | Rewrite same full primary key | Upsert avoids duplicate rows |
| Same `eventId` with altered event time or policy | Risk of two physical rows | Requires stable identity/routing and reconciliation |

Do not put `INSERT IF NOT EXISTS` on **every** telemetry event just to deduplicate: LWT carries Paxos/consensus cost and must be benchmarked for throughput. If business-level exactly-once is required, an event ledger or idempotent workflow may be needed; same-key upserts alone do not make side effects atomic.

### 15.1. What Are the Risks of Changing 8 Shards to 16 Shards?

If previously:

```text
shard = hash(eventId) % 8
```

and now you change to:

```text
shard = hash(eventId) % 16
```

the same event can move to a different shard, while historical data remains in buckets/shards under the old policy. Consequences:

- Replaying an old event can create a new row in a new shard.
- A reader scanning `0..15` under the new policy might **find old rows** if old shard numbers are a subset of the new set, yet fail to deduplicate or route updates to the right shard—and more complex policies may not overlap cleanly at all.
- Changing the hash algorithm, bucket duration, or tenant distribution places historical data under **completely different routing keys**.
- Cursors encoding the old policy become invalid if read behavior changes.

**Safe approach:** manage routing policies using **time-effective versions** or persisted metadata/configuration; writers know the policy for the event and readers know **which policies apply to the queried time range**. When a change is truly necessary:

1. Freeze/record the old rule and test vectors.
2. Pick a policy cutover time or run controlled dual-read/dual-write.
3. Define backfill/migration and deduplication by `eventId`.
4. Version API cursors and measure fan-out during the transition.
5. Retire the old policy only after data under it expires or is fully migrated/reconciled.

Never change the shard count in a Java constant and treat the migration as complete.

## 16. Consistency and Limits of Multi-Partition Reads

In a keyspace with **replication factor 3** in one datacenter, `LOCAL_ONE` and `LOCAL_QUORUM` have different replica acknowledgment requirements; they affect visibility of recent mutations when replicas have not yet converged. However:

1. `LOCAL_QUORUM` on shard 0 **does not create an atomic snapshot** with shards 1, 2, ...
2. A successful `INSERT` into the telemetry table does not automatically update `alerts_by_tenant_day` if the service has not finished writing it.
3. Late events can land after a reader has already moved past a bucket.
4. Spring's `@Transactional` cannot turn hundreds of partitions into a cluster-wide ACID transaction.
5. If one shard times out, the service must choose between **failing the whole request** or **returning partial results with a degraded flag** per an explicit contract; never silently return an incomplete page claiming it is complete.

For billing or audit reports, never sum statistics from mutable pages and claim **a consistent snapshot**. An ingestion cutoff, ledger source, batch snapshot, and dedicated reconciliation are needed.

### 16.1. Indexes Do Not Replace Time Buckets

Secondary indexes or SAI (where supported by the cluster) can assist certain column filters, but they do not provide cluster-wide time ordering or eliminate fan-out for a “90 days of all tenant events” query. For stable APIs, **query-driven tables** remain the foundation; evaluate indexes carefully on selectivity, result counts, version support, and operational cost.

If you need `ALERT` events of a tenant by day, consider a dedicated read model:

```sql
CREATE TABLE IF NOT EXISTS telemetry_lab.alerts_by_tenant_day (
    tenant_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    device_id uuid,
    message text,
    PRIMARY KEY ((tenant_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

This table also risks becoming a hot partition if a tenant emits excessive alerts per day; add sharding if workload evidence demands it. Keeping both tables in sync is the responsibility of the application service/workflow, not an automatic feature of `CassandraTemplate`.

## 17. Observability, Benchmarking, and Choosing Practical Settings

Pick buckets and shards using **representative workloads**, not constants copied from another article.

### 17.1. Minimum Metric Set

| Metric Group | Why It Matters |
| --- | --- |
| Rows/partition and bytes/partition (p95/p99) | Detects oversized buckets or skewed shards |
| Events/second by tenant/device/bucket/shard | Detects hot keys instead of masking them in aggregate traffic |
| Write p50/p95/p99, timeouts, retries | Monitors write pressure and replica distribution |
| Read p50/p95/p99 per query family | Measures small-partition vs. fan-out trade-offs |
| Partitions/query and in-flight CQL | Detects requests opening too many buckets × shards |
| Bytes returned / page fetches | Controls payload sizes and pagination |
| Tombstones scanned, compaction, SSTable aging | Evaluates TTL/TWCS and late updates |
| Replica CPU, disk, network, pending tasks | Pinpoints real bottlenecks |
| Late-arrival rate, duplicate event IDs | Tracks event-time routing policies |
| Partial-result rate, cursor errors | Monitors reliability of multi-stream merges |

Not every metric has the same name across all Cassandra distributions/Java Drivers. Use the metrics your cluster provides and tag by **query family**, avoiding labels with unbounded raw device IDs or personal data.

### 17.2. Benchmark Matrix

Test at least:

| Scenario | Bucket | Shards | Goal |
| --- | --- | ---: | --- |
| A | Day | 1 | Baseline with low fan-out, potential large partitions |
| B | Day | 8 | Smaller partition size/load; reads 8 shards |
| C | Hour | 1 | More time partitions, no sharding |
| D | Hour | 8 | Mitigates hot keys, fans out across hour × 8 |
| E | Hour | 16 | Checks if extra sharding pays off against read overhead |

Measure every scenario across realistic data distributions:

1. **Normal devices** (low traffic).
2. **Hot devices** (heavy write bursts).
3. **Late events** arriving at varied delays.
4. **Multiple events sharing `occurred_at`** to exercise clustering tie-breakers.
5. **Latest-100 reads**, 2-hour reads, 48-hour reads, and wide history exports.
6. **Retention/TTL** with heavy expirations and compaction.

Keep topology, RF, consistency, tenant counts, payloads, and concurrency comparable for fair evaluation. Never compare a single-node RF=1 laptop cluster against an RF=3 production cluster to claim one design is faster.

### 17.3. Rough Balancing Rule

```text
bytes_per_partition decreases as (bucket_count × shard_count) increases

read_fanout         increases as (bucket_count × shard_count) increases

write_hotspot       can decrease as shard_count increases,
                    though still subject to hash distribution and replica sets
```

Do not optimize in only one direction. For a device emitting 200 events/day, `hour×16` creates wildly sparse partitions where `day×1` suffices. A device emitting millions of events/day may require `hour×8`, or another measured policy.

## 18. Testing Correctness of Routing and Pagination

### 18.1. Bucket Unit Test

```java
import java.time.Instant;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void routesAcrossHourBoundary() {
    assertEquals(
        Instant.parse("2026-11-25T08:00:00Z"),
        TimeBuckets.hourStart(
            Instant.parse("2026-11-25T08:59:59.999Z")
        )
    );

    assertEquals(
        Instant.parse("2026-11-25T09:00:00Z"),
        TimeBuckets.hourStart(
            Instant.parse("2026-11-25T09:00:00Z")
        )
    );
}
```

In a real test file, import `org.junit.jupiter.api.Test`. Also test pre-epoch event times, varying JVM timezones, and DST transitions in multi-region systems; `Instant`/UTC bucketing must remain invariant to JVM timezones.

### 18.2. Shard Unit Test

```java
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

@Test
void sameEventGoesToSameShard() {
    UUID id = UUID.fromString(
        "33333333-3333-4333-8333-333333333333"
    );

    int first = Math.floorMod(id.hashCode(), 8);
    int retry = Math.floorMod(id.hashCode(), 8);

    assertEquals(first, retry);
    assertTrue(first >= 0 && first < 8);
}
```

This test verifies determinism **in Java**; multi-language systems need cross-language test vectors, not just Java unit tests. Also test migrating `shardCount` from 8 to 16 and verify routing policies are versioned.

### 18.3. CQL Integration Tests on Real Cassandra

1. Create `events_by_device_bucket_shard` in a test keyspace.
2. Seed events before/after hour boundaries, across shards, and with identical timestamps but distinct event IDs.
3. Query with the **full partition key** and clustering range; verify exact data/order.
4. Query all shards across 2–3 buckets, merge, and compare against expected in-memory order.
5. Test `LIMIT` and driver `pageSize` across multiple pages; verify **the remaining 17 rows are not lost** when only 3 rows from a page are consumed.
6. Replay the same event with the same routing key and confirm no duplicate row is created.
7. Test late events into older buckets and document pagination/cutoff behavior.
8. Test short TTLs in a test environment and confirm expiry **does not mean instant compaction**.
9. Test requests exceeding max bucket/shard budgets and behavior when one shard times out.
10. When using repositories/`CassandraTemplate`, verify `@PrimaryKeyClass` mapping matches schema and key order.

Mocking repositories does not prove CQL partition routing or paging states work properly. Test against a real Cassandra instance running your target framework/driver versions.

### 18.4. Tests Requiring a Multi-Replica Cluster

- `LOCAL_ONE` vs. `LOCAL_QUORUM` while replicas are out of sync.
- Replica/node failure during writes to a hot bucket.
- Tombstones/repairs/compaction after downtime.
- Tail latency when multiple hot devices land in the same token range.
- Multi-shard read behavior under concurrent writes and partial failures.

A single local RF=1 Cassandra node does not represent production topology. Never inject network faults, drop nodes, or alter replication in production just to run lab exercises.

## 19. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Entire device history in one partition | Unbounded partition growth, hot keys | Add time bucketing |
| Picking “daily” buckets out of habit | Heavy devices build huge partitions | Calculate rows/bytes and write rates |
| Random shard on each retry | One event creates multiple physical rows | Deterministic hash from `eventId` |
| Changing `shardCount` without versioning | Routing diverges, duplicates on replay, broken cursors | Time-bounded routing policies + migration |
| Writer uses local timezone, reader uses UTC | Queries hit the wrong bucket | Standardize on `Instant` and UTC buckets |
| Using receive time instead of event time for event-time APIs | Scans extra buckets, misses late events | Clarify event-time vs. ingest-time contract |
| `WHERE bucket_start >= ?` on composite partition key | Does not execute as a narrow scan | Enumerate buckets + shards |
| Expecting `ORDER BY` to sort across shards | Timeline out of order | K-way merge with comparator |
| Merging pages while dropping unconsumed rows | Events lost between pages | Per-stream cursors + buffers/keyset |
| Reusing one paging state across 24 queries | Invalid/corrupted next page | Composite/opaque API cursor |
| Assuming `LIMIT 100` makes cluster read only 100 rows | Multiple shards, tombstones, fan-out | Measure total partitions/bytes/requests |
| Overly small buckets and too many shards | Read RPS and partition count spike | Balance both reads and writes |
| Assuming TTL counts from `occurred_at` | Backfills live too long | Separate retention/late-event policy |
| Assuming TWCS means “one bucket = one SSTable” | Misaligned operations/compaction | Distinguish logical buckets from compaction windows |
| Treating multi-shard reads as a snapshot | Mixed point-in-time across partitions | Business watermarks/snapshots if needed |
| Returning response as complete when one shard times out | Silent data loss | Fail or set degraded flag per contract |
| Always using `SELECT *` for list views | Loads huge payloads, adds latency | Project only needed columns |
| Using `ALLOW FILTERING` to skip table design | Uncontrolled wide scans | Query-driven tables / properly evaluated indexes |

## 20. Practice Exercises

**Exercise 1 — Spot the Anti-Pattern.** A table has primary key `((tenant_id, device_id), occurred_at, event_id)`, and one device produces 1 million events/day for 5 years. Analyze partition growth over time, hot keys, and retention cost.

**Exercise 2 — UTC Time Buckets.** Write functions mapping `Instant` to hourly and daily buckets. Test events at `08:59:59.999Z`, `09:00:00Z`, and a pre-1970 timestamp. Explain why `LocalDateTime.now()` in the JVM timezone must not be used.

**Exercise 3 — Deterministic Sharding.** Given a UUID `eventId` and `shardCount=8`, write the routing function. Verify retries hit the same shard. Why does keeping the same hash function while changing `shardCount=16` shift keys?

**Exercise 4 — Schema.** Design CQL `PRIMARY KEY ((tenant_id, device_id, bucket_start, shard), occurred_at, event_id)` with descending clustering order. Write a SELECT for one partition and time range `[from, to)`.

**Exercise 5 — Capacity Estimation.** A device generates 2.4 million events/day at 400 bytes/row. Compare 1 daily bucket, 8 daily shards, 24 hourly buckets, and hourly × 8 shards. If bursts hit 20× average, what else should be measured?

**Exercise 6 — Top N.** Three shards contain interleaved timestamps. Write a merge function returning the 5 latest events with `eventId` tie-breaking. Explain why concatenating shard 0, then shard 1, then shard 2 is wrong.

**Exercise 7 — Cursors.** The driver fetches 20 rows from one shard, yet the API uses only 3 rows on the merged page. If you save the next-page paging state, what happens to the remaining 17 rows? Design a cursor preserving buffers/offsets or keyset continuation.

**Exercise 8 — Two-Day Read.** An API needs 48 hours of history with hourly buckets × 8 shards. Estimate partition count, propose a concurrency cap, deadline, and when to switch to an async export job.

**Exercise 9 — TTL and Late Events.** Retention is 7 days by event time; a 6-day-old event is ingested today. Does `default_time_to_live=604800` expire it at the desired time? Propose TTL calculation/ingestion handling.

**Exercise 10 — Changing Shards.** The system scales from 8 to 16 shards. Design versioned routing, dual-read/backfill, and a plan to keep legacy cursors from failing silently.

**Exercise 11 — Spring Data Mapping.** Create a `@PrimaryKeyClass` with four partition components and two clustering components, a matching `@Table`, and a repository query specifying the full partition key. Test the mapping against real Cassandra.

**Exercise 12 — Time-Series by Event Type.** An API needs every `ALERT` for a tenant per day across thousands of devices. Why is the device table insufficient? Design `alerts_by_tenant_day` and analyze when it needs sharding.

**Exercise 13 — Compaction.** A telemetry table has a 7-day TTL and TWCS; most events arrive on time, while 5% arrive 2 days late. Explain the effect on compaction/retention and which metrics to watch.

**Exercise 14 — Consistency.** Two shards are read at `LOCAL_QUORUM` yet still do not form a point-in-time snapshot. Explain why and propose an ingest watermark/snapshot for audit reporting.

### Self-Check Questions

1. What distinct roles do the partition key and clustering key play in Cassandra?
2. Why do time buckets bound partition size without necessarily eliminating hot writes?
3. What benefit and read cost does adding shards introduce?
4. Why must sharding be deterministic on `eventId` or an equivalent immutable identifier?
5. When should you use event time vs. ingest time?
6. What timezone pitfalls does `Instant.truncatedTo(HOURS)` avoid?
7. Why is `bucket_start >= ?` not a simple range scan when the bucket is in the partition key?
8. Why is `event_id` needed after `occurred_at` in the clustering key?
9. When reading across multiple shards, can `ORDER BY occurred_at DESC` sort across the cluster directly?
10. Can a single paging state represent a composite cursor across multiple partitions?
11. Why must unconsumed rows buffered from a page be preserved?
12. Are smaller buckets and more shards always better for history APIs?
13. From what moment does `default_time_to_live` count, and why can late events skew retention?
14. Is a TWCS window the same concept as an application time bucket?
15. Why does changing shard count require migration policies and cursor versioning?
16. Does `LOCAL_QUORUM` per partition create a snapshot across all shards?
17. Which tests require a real Cassandra instance, and which can stay pure Java?

## Conclusion

With **Spring Data Cassandra**, solid time-series data design begins with **the query paths**: which entity is read, over what time span, in what order, and how data expires. **Time buckets** bound a partition's history by hour or day, while **shards** distribute load when one entity still writes heavily within a bucket. A classic schema is `PRIMARY KEY ((tenant_id, device_id, bucket_start, shard), occurred_at, event_id)` with descending time clustering. Writers must compute UTC buckets and **deterministic** shards, readers must enumerate required buckets/shards and **merge in order**, and cursors must retain multi-stream state so rows are never dropped. Smaller buckets and more shards reduce per-partition size/write load at the expense of **fan-out, request volume, paging overhead, and complexity**. TTL/TWCS retention, late events, shard count changes, consistency, and denormalized read models all demand clear policies. Test CQL and entity mappings against real Cassandra, measure partition sizes alongside read/write p95/p99, and select bucket sizes and shard counts only once **correctness, performance, and operability** are balanced for your distributed data system.
