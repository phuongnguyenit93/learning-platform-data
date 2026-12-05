# Time-Windowed Data Retention Design

In **Apache Cassandra**, events, logs, telemetry, and activity histories are usually valuable primarily within a **finite time window**: 7 days for technical logs, 30 days for device events, or 90 days for operational support data. Applications want to read recent events quickly, automatically expire old data, and keep tombstones and compaction from slowing down the entire cluster.

A sound design combines **three mechanisms with distinct responsibilities**:

1. **Time bucketing**: placing day/hour or a time window into the **partition key** to bound partition size and read scope.
2. **TTL (time to live)**: letting **written values** expire after a number of seconds or per a table default policy.
3. **TimeWindowCompactionStrategy (TWCS)**: organizing SSTables by **write-time windows** to benefit sequential, TTL-based workloads with few edits to old data.

These three mechanisms are **not interchangeable**: TTL does not create new partitions; bucketing does not delete data; TWCS does not enforce retention deadlines. This lesson belongs to the **TTL and tombstones** chapter of the **SPRING_DATA_CASSANDRA** module, covering key design, CQL, entity mapping, `CassandraTemplate`, repositories, multi-window queries, late-arriving data, and operational control in distributed systems.

## 1. First, Specify the Retention Policy

Business example: a system retains per-device events for **30 days**, displays the 100 latest events by day, and occasionally queries a three-day range for diagnostics.

Before choosing a schema, answer:

| Question | Example Decision | Impact |
| --- | --- | --- |
| How long to retain? | 30 days | TTL and live data volume |
| Starting from when? | Event occurrence time or ingest time? | Dynamic TTL or table default TTL |
| Query scope? | One tenant/device over 1–3 days | Partition key and number of buckets to read |
| Write rate? | Average 100 events/sec/device | Partition size, hot partitions |
| Updates to old events? | Rare, nearly append-only | Whether TWCS fits |
| How late can events arrive? | Usually under 2 hours, occasionally days | Remaining TTL, SSTables holding late writes |
| Early deletion before TTL? | Possible personal-data erasure requests | Tombstones and deletion assurance workflow |
| Snapshot restores needed? | 7-day backups | Physical data can outlive TTL expiration |

Always distinguish **logical retention** (no longer present in read results) from **physical reclamation** (disk space freed). TTL invalidates data for reads; SSTables, tombstones, compaction, repair, and backups determine how long bytes stay on disk.

## 2. Time Buckets as Part of the Partition Key

Suppose we use one partition for a device's entire history:

~~~sql
-- Pattern UNSUITABLE for multi-year device streams.
PRIMARY KEY ((tenant_id, device_id), event_time, event_id)
~~~

This partition grows unboundedly as the device keeps emitting data. Paging reads chunks without **shrinking the physical partition**. To bound growth, add the day to the partition key:

~~~text
Partition 1: (tenant=A, device=42, bucket_day=2026-11-24)
Partition 2: (tenant=A, device=42, bucket_day=2026-11-25)
Partition 3: (tenant=A, device=42, bucket_day=2026-11-26)

Inside each partition:
  event_time DESC, event_id DESC
~~~

`bucket_day` is a **key value**, not an arbitrary attribute. For the same device, different days sit in **different partitions** and can distribute across different replicas.

Choosing a daily bucket is illustrative, not universal for every load. If one device generates massive daily volume, **hourly** or **day + shard** buckets may fit better; if devices write very rarely, daily buckets can create many tiny partitions and high fan-out on long history reads.

## 3. CQL Schema for Daily Queries

Concrete table:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS telemetry_ks.events_by_device_day (
    tenant_id    uuid,
    device_id    text,
    bucket_day   date,
    event_time   timestamp,
    event_id     uuid,
    event_type   text,
    payload      text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

Here:

- **Composite partition key** consists of `tenant_id`, `device_id`, `bucket_day`; all three are needed to query a single partition cleanly.
- **Clustering columns** are `event_time`, `event_id`; time orders descending inside the partition, and `event_id` breaks ties.
- `payload` is shown as `text`; for huge payloads, consider projections or offloading heavy blobs to another access path.
- `dc1` and replication factor 3 are illustrative; match your real topology and node count.

Proper query:

~~~sql
SELECT event_time, event_id, event_type
FROM telemetry_ks.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
LIMIT 100;
~~~

Range query within the same bucket:

~~~sql
SELECT event_time, event_id, event_type
FROM telemetry_ks.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND event_time >= ?
  AND event_time < ?
LIMIT 100;
~~~

`>= from AND < to` is a **half-open interval**: it reduces double-counting risks at boundaries between requests/windows. Never use `ALLOW FILTERING` to skip supplying `bucket_day` in `WHERE`.

## 4. Writers and Readers Must Share the Exact Same Day-Window Rule

For UTC-timestamped events, derive the bucket from `Instant`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

Instant eventTime =
    Instant.parse("2026-11-25T00:15:00Z");

LocalDate bucketDay = eventTime
    .atZone(ZoneOffset.UTC)
    .toLocalDate();
// 2026-11-25
~~~

**Never** let writers use UTC while readers use the JVM's default timezone. An event near midnight would be queried in a **different partition** long before its TTL expired.

If the business defines "day" in a user timezone, explicitly specify the timezone and apply the exact same rule across writes, reads, and retention calculations. Days with DST transitions are not necessarily 86,400 seconds long; never equate a **calendar day** with `Duration.ofDays(1)` across arbitrary timezones.

### Sizing Buckets with Numbers

An initial estimate:

\[
\text{Rows per partition}
\approx
\text{Device events/sec}
\times
\text{Seconds per bucket}
\]

For example, a device averaging **10 events/sec** over a UTC day:

\[
10 \times 86{,}400 = 864{,}000\ \text{rows/day}
\]

This can be a large partition depending on row size and access rate; do not pick daily buckets solely for simple math. Measure **bytes**, row/cell counts, peak write rate, read latency, and tombstones; if hourly buckets or extra shards are needed, read fan-out increases and must be bounded.

**There is no single partition size threshold valid for every cluster**. Avoid arbitrary rules of thumb replacing real workload profiling.

## 5. Reading a Time Range Spanning Multiple Buckets

Suppose an API requests `[2026-11-23T20:00Z, 2026-11-25T03:00Z)`. Querying one daily partition **cannot** return three days' worth of data:

~~~text
Nov 23: read 20:00 -> end of day
Nov 24: read full day
Nov 25: read start of day -> 03:00
~~~

The service can:

1. Validate `from < to`, tenant, device, and cap total allowed days.
2. Determine the UTC days intersecting the interval.
3. Query each partition with full `tenant_id, device_id, bucket_day` and the `event_time` range.
4. Bound concurrency, total rows, and processing time.
5. Merge results by `event_time DESC, event_id DESC` if the API needs global ordering.
6. Track paging state **per partition**, or an application cursor resuming from the active day.

Java example enumerating buckets (cap the number of days before looping):

~~~java
LocalDate day = from
    .atZone(ZoneOffset.UTC).toLocalDate();
List<LocalDate> buckets = new ArrayList<>();

while (day.atStartOfDay(ZoneOffset.UTC).toInstant()
          .isBefore(toExclusive)) {
    buckets.add(day);
    day = day.plusDays(1);
}
~~~

With valid `from` and `toExclusive` `Instant`s, the loop yields the intersecting buckets. **Never let clients request multi-decade ranges causing unbounded fan-out.** Pagination does not replace bounding the data range.

## 6. Cassandra TTL Operates at Value/Cell Level

TTL is measured in **seconds**. Writing an event with a 30-day TTL:

~~~sql
INSERT INTO telemetry_ks.events_by_device_day (
    tenant_id, device_id, bucket_day,
    event_time, event_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL 2592000;
~~~

`2592000` is `30 × 24 × 60 × 60` seconds. Here, written data gets a TTL of ~30 days from when the write applies. It **does not** automatically read the `event_time` column.

TTL belongs to **written values**, not a scheduled "DROP PARTITION on the exact date":

- Different cells in the same row can be written with different TTLs.
- An `UPDATE` writing only `payload` does not alter `event_type`'s TTL.
- Rewriting a cell can alter its value's TTL/expiration per mutation semantics and write timestamps.
- TTL expiration does not immediately free physical SSTable space.
- The partition key is not a standalone "Java object with a TTL"; Cassandra tracks row/cell existence via stored data and metadata.

To inspect remaining lifespan of a scalar column:

~~~sql
SELECT event_time, event_id,
       TTL(payload), WRITETIME(payload)
FROM telemetry_ks.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND event_time = ?
  AND event_id = ?;
~~~

`TTL(payload)` returns remaining seconds if the column has a TTL; `WRITETIME(payload)` returns the write timestamp in **microseconds**, distinct from the CQL `timestamp` type of `event_time`.

## 7. Table Default TTL or Per-Statement TTL?

Cassandra offers the `default_time_to_live` table option. Example setting a 30-day default retention:

~~~sql
ALTER TABLE telemetry_ks.events_by_device_day
WITH default_time_to_live = 2592000;
~~~

Two main application patterns:

| Policy | How to Express | Fits When |
| --- | --- | --- |
| **30 days from write time** | `default_time_to_live = 2592000` | Steady ingest stream; every value should expire relative to write time |
| **30 days from event time** | Compute remaining TTL and use `USING TTL ?` | Late-arriving events; retention anchored to event time |
| Specific exception records | Statement-specific TTL under controlled rules | Some record types need different lifespans |
| Permanent data | Table or policy without TTL | Avoid mixing indiscriminately with short-lived TWCS data |

Table default TTL cuts the risk of forgetting TTL on a write path, yet **does not retroactively update previously written values** when altered. Check overrides and `TTL 0` behavior on your **Cassandra version** if writing non-expiring data into a table with a default TTL.

**Never set table default TTL = 0 assuming data will auto-expire.** A default of 0 means no default TTL. Likewise, never alter table TTL in production without reviewing writers relying on the prior default, existing data, and backup lifecycles.

## 8. Choosing the Retention Anchor: Ingest Time or Event Time?

This business decision matters far more than repository method names.

**Ingest-time retention**: data lives 30 days from **when written into Cassandra**.

~~~text
Event occurred:    2026-11-20 10:00 UTC
Ingested at:       2026-11-25 10:00 UTC
TTL on write:      30 days
Logical expiry:    ~2026-12-25 10:00 UTC
~~~

**Event-time retention**: data lives until **30 days after the event occurred**, so TTL depends on ingest lag.

~~~text
Event occurred:    2026-11-20 10:00 UTC
Ingested at:       2026-11-25 10:00 UTC
Deadline:          2026-12-20 10:00 UTC
TTL to grant:      ~25 days remaining
~~~

Both policies yield **different outcomes** during backfills, replays, or buffered uploads from offline devices. If an event arrives past its deadline, the pipeline must enforce a rule **not to write already-expired data**, or route it to a different store per business policy.

**"30 days"** must also be specified precisely: 30 × 24 hours from an `Instant`, or end of the 30th calendar day in a business timezone? Both diverge across day boundaries and DST.

## 9. Computing Remaining TTL from a Deadline in Java

Java 17 example enforcing **30 × 24 hours from event time**, rounding up to whole seconds so less than one second left does not produce TTL 0:

~~~java
import java.time.Duration;
import java.time.Instant;

public final class EventRetention {
    private static final Duration RETENTION = Duration.ofDays(30);
    private static final int MAX_ALLOWED_TTL_SECONDS =
            30 * 24 * 60 * 60;

    private EventRetention() {}

    public static int remainingTtl(
            Instant eventTime, Instant now) {

        Instant deadline = eventTime.plus(RETENTION);
        Duration remaining = Duration.between(now, deadline);
        if (remaining.isZero() || remaining.isNegative()) {
            throw new IllegalArgumentException(
                "Event already past retention deadline");
        }

        long seconds = remaining.getSeconds();
        if (remaining.getNano() > 0) {
            seconds = Math.addExact(seconds, 1L);
        }
        if (seconds < 1 || seconds > MAX_ALLOWED_TTL_SECONDS) {
            throw new IllegalArgumentException(
                "TTL outside allowed policy");
        }
        return Math.toIntExact(seconds);
    }
}
~~~

Points to remember:

- Use consistent clocks/UTC when computing `now` and `eventTime`.
- Validate `eventTime` is not far in the future, payloads are valid, and ingest lag obeys policy.
- TTL is an **integer number of seconds**; rounding can shift the deadline by under one second.
- Maximum bounds also depend on Cassandra version and config; the Java example caps only by the **application's 30-day policy**.
- Never grant a fresh full 30 days to an old event merely because replay ran late.

This computes event-time retention. If retention starts at ingest time, a fixed TTL via table default is usually simpler.

## 10. Writing Dynamic TTL with a Prepared Statement

Java Driver 4.x is the cleanest route when binding per-statement TTL values. Using a Spring Boot-managed `CqlSession`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public final class EventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    public EventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO telemetry_ks.events_by_device_day (
              tenant_id, device_id, bucket_day, event_time,
              event_id, event_type, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            USING TTL ?
            """);
    }

    public void write(
            UUID tenantId, String deviceId,
            Instant eventTime, UUID eventId,
            String eventType, String payload,
            Instant now) {

        LocalDate day = eventTime
            .atZone(ZoneOffset.UTC).toLocalDate();
        int ttlSeconds = EventRetention.remainingTtl(eventTime, now);

        BoundStatement statement = insert.bind(
            tenantId, deviceId, day, eventTime,
            eventId, eventType, payload, ttlSeconds
        );
        session.execute(statement);
    }
}
~~~

In the example above:

1. Retries for the same event preserve the **same tenant, device, `eventTime`, and `eventId`**.
2. The bucket is derived from **event time**, not `Instant.now()`.
3. TTL is computed from the policy deadline and **ingest time**.
4. Parameters are bound, never concatenating TTL or user values into CQL strings.
5. Retry policies, metrics, and authorization checks are omitted and must be added in production apps.

If using **Spring Data Cassandra entity mapping**, `CassandraRepository` or `CassandraTemplate` works for regular operations. When TTL varies per event, verify the write path actually propagates TTL/`WriteOptions` in your framework version—never assume `repository.save(entity)` reads your Java retention policy automatically.

## 11. Entity Mapping for a Bucketed Table

Example key structure in Spring Data Cassandra:

~~~java
@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(
        name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(
        name = "event_time", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructor/accessors/equals/hashCode matching actual mapping.
}

@Table("events_by_device_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;
}
~~~

Imports and constructors are omitted, and each public class belongs in its own Java file in a real project. Column names and primary key ordering must match CQL; `event_time` is a clustering column, **not a `USING TIMESTAMP` write timestamp**. Having a complete entity key does not let an API read 30 days from one partition—readers still iterate over buckets.

A repository:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("""
        SELECT * FROM events_by_device_day
        WHERE tenant_id = ?0
          AND device_id = ?1
          AND bucket_day = ?2
        LIMIT 100
        """)
    List<EventRow> recentForDay(
        UUID tenantId, String deviceId, LocalDate day);
}
~~~

Though concise, `SELECT *` increases transfer cost if `payload` is large; use projections or select only columns needed for list views. On huge partitions, `List` and `LIMIT` bound only display size, not physical partition size.

## 12. What Problem Does TWCS Solve?

Cassandra writes immutable data to **SSTables**, and compaction merges SSTables according to the table's strategy. **TimeWindowCompactionStrategy (TWCS)** is designed for roughly chronological write streams with minimal edits to old data and regular TTL usage.

Example enabling TWCS with a daily compaction window:

~~~sql
ALTER TABLE telemetry_ks.events_by_device_day
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
~~~

On a table using **ingest-time** retention, you might combine:

~~~sql
ALTER TABLE telemetry_ks.events_by_device_day
WITH default_time_to_live = 2592000
 AND compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
~~~

This is **illustrative configuration**, not advice to modify production tables immediately. Evaluate Cassandra version, retention, flush rate, SSTable counts, and workload profiles before choosing a window size.

### Time Buckets Are Not TWCS Windows

| Concept | Based On | Meaning |
| --- | --- | --- |
| `bucket_day` in partition key | Agreed **event time** | Groups rows for daily routing and reads |
| 30-day TTL | Write time and applied TTL | When values logically expire |
| 1-day TWCS window | Timestamp of **written data/SSTable write timestamps** | Groups SSTables for compaction and eventual whole-file dropping |

These "windows" **do not automatically align**. An event occurring on day 10 that reaches Cassandra on day 20 still belongs to day 10's partition, while its SSTable may sit in day 20's write window. TWCS does not inspect `bucket_day` to pick windows.

## 13. Why Can TWCS Help Reclaim Expired Data?

With mostly append-only writes, uniform TTLs, and chronological write timestamps, SSTables inside a TWCS window tend to hold values of similar ages.

~~~text
TWCS, sequential writes example:

SSTable day 01 window ----\
SSTable day 02 window  ----+--> once all contents expire
SSTable day 03 window ----/     and safety checks pass,
                                compaction can drop old SSTables
SSTable day 04 window --------> still holds live data
~~~

The advantage is **dropping entire SSTables** once all data inside them qualifies as expired, instead of repeatedly merging and re-reading individual cells with newer SSTables across compaction rounds.

However:

- TWCS **does not run `DELETE`** on old bucket dates.
- An SSTable holding even a tiny bit of **unexpired data** may not be dropped whole.
- Heterogeneous TTLs, updates to old columns, late arrivals, or unusual custom write timestamps mix multiple lifecycles in one SSTable.
- Tombstones and anti-zombie safeguards still apply; SSTable drop eligibility depends on compaction/version rules, not just calendar dates.
- Dropping an active SSTable does not delete snapshots or backups still pinning those files.

Never enable unsafe "aggressive expiration" options merely to shrink disk faster without understanding data-resurrection guards and replica topology.

## 14. Late-Arriving Data Changes the Retention Problem

IoT events can buffer on a device and arrive days later:

~~~text
Event occurrence date:      2026-11-01
Cassandra ingest date:      2026-11-20
Retention policy:           30 days from event time
Deadline:                   2026-12-01
Remaining TTL on ingest:    ~11 days
~~~

If a 30-day write-time table default TTL applied instead, that record would stay live until **Dec 20**, missing the **Dec 1** deadline. Define the policy explicitly, then apply dynamic TTL or reject/route expired data in the ingestion pipeline.

With TWCS:

- The partition comes from `bucket_day=2026-11-01`.
- The new SSTable is written in the ~Nov 20 window if current write timestamps are used.
- Its remaining TTL is shorter than a brand-new Nov 20 event, so that SSTable holds data with **different expiration times**.

Therefore, **historical backfills and TWCS need separate planning**. Use dedicated staging/pipelines, bounded batches, or another compaction strategy if your workload frequently modifies historical data. Never assume TWCS is optimal for randomly updated time-series data.

### Be Careful with `USING TIMESTAMP`

Write timestamps drive cell-level conflict resolution and affect how TWCS assigns data to windows. **Never set `USING TIMESTAMP` to an old event time** just to steer an SSTable into a historical window: that can make mutations lose to newer writes and cause unexpected behavior.

Event time, ingest time, write timestamp, and retention deadline are **four distinct values**; they should align only when business logic explicitly demands it and it has been tested.

## 15. How Tombstones Form When TTL Expires

When TTL expires, Cassandra treats the written value as **logically deleted at the storage layer**, tied to tombstones. Cassandra retains deletion information long enough to keep slow or previously offline replicas from reintroducing old data.

~~~text
T0: INSERT payload with 30-day TTL
T1: Live data -> SELECT returns payload
T2: TTL expires -> normal SELECT no longer sees live value
T3: Tombstone/expired data remains in SSTable
T4: Once safety checks and suitable compaction complete,
    expired SSTable/values can be physically removed
~~~

**Do not confuse these:**

- TTL expiration does **not** mean a CQL `DELETE` was sent at that exact hour.
- Logically expired does **not** equal deleted from SSTables, backups, snapshots, or every replica.
- Tombstones encountered on read paths consume CPU/I/O and impact latency.
- A row with multiple columns and multiple update timestamps can hold **different expiration states**.

Queries scanning an overly wide partition full of expired data remain expensive even when returning few rows. Thus **TTL cannot rescue a data model with wrong partition keys or oversized partitions**.

## 16. `gc_grace_seconds`, Repair, and Zombie Risk

Table option `gc_grace_seconds` governs how long deletion metadata is retained under certain conditions before safe removal via compaction. Example inspecting configuration:

~~~sql
SELECT table_name, default_time_to_live,
       gc_grace_seconds, compaction
FROM system_schema.tables
WHERE keyspace_name = 'telemetry_ks'
  AND table_name = 'events_by_device_day';
~~~

**Never treat `gc_grace_seconds` as a second TTL**, and never lower it to 0 to "delete faster" without understanding replica synchronization requirements.

A dangerous scenario:

~~~text
Replica A: receives DELETE/tombstone
Replica B: offline, keeps old value
Replica A: tombstone purged too early
Replica B: rejoins with old data
=> risk of deleted data reappearing ("zombie")
~~~

Sound operations consider **how long replicas may stay offline**, repair/anti-entropy schedules, consistency, TTL data, and Cassandra version. Certain versions/options add tombstone optimizations, yet none remove the duty to evaluate replication and repair.

**There is no universal rule like "set `gc_grace = retention / 2`".** Only use low values when operations fully understand safety bounds and guarantee repairs run frequently enough.

## 17. Sizing Compaction Windows Around Workload

With a ~30-day TTL and steady writes, you can **start evaluating** a 1-day TWCS window because it produces a manageable window count. Optimal size still depends on SSTable count, flush cadence, write throughput, memory, backfills, and expiration patterns.

| Attribute | Very Short Window | Very Long Window |
| --- | --- | --- |
| Windows per retention period | Many | Few |
| SSTable groups to manage | Potentially high | Potentially low |
| Mixing of data ages | Potentially lower | Potentially higher |
| Granularity of whole-SSTable drops | Finer-grained | Must wait for youngest data in SSTable |
| Suitability | Must measure | Must measure |

Checklist to evaluate:

1. Is traffic truly **append-mostly**, or are old events frequently updated/deleted?
2. Do cells share similar TTLs or mix multiple retention policies?
3. What percentage of traffic is late-arriving data and replays?
4. What do SSTable counts, read amplification, and pending compactions look like?
5. How long is data retained, and are snapshots/backups pinning disk reclamation?

**TWCS optimizes by write timestamp/SSTables, not by daily partition-bucket keys.** If your workload writes lots of old data, uses non-sequential timestamps, or updates across many windows, evaluate another strategy instead of clinging to TWCS for its "time window" name.

## 18. Quantifying Partition Size and Total Storage

A simple estimation model:

\[
\text{Live data (logical)}
\approx
\text{Write rate (bytes/sec)} \times \text{TTL (seconds)}
\]

At 1 MiB/sec ingest and a 30-day TTL, live data reaches **multiple terabytes before replication and overhead**. Physical disk also includes RF, indexes/metadata, memtables/SSTables, compaction headroom, tombstones, repairs, and backups/snapshots.

To size one partition:

\[
\text{Bytes/partition}
\approx
\text{Device events/sec}
\times
\text{Seconds/bucket}
\times
\text{Average bytes/event}
\]

For a device emitting 20 events/sec at ~500 encoded bytes each with daily buckets:

~~~text
20 × 86,400 × 500 ≈ 864,000,000 bytes/partition
~~~

That is a very large partition for many workloads; consider hourly buckets or sharding instead of relying solely on TTL. Measure **peak traffic** and skew, not just averages: a few hot devices can strain many replicas even if most devices are quiet.

Note that `RF=3` does not triple **one partition inside a single node**; it is the number of replicas across target nodes. When sizing cluster storage, budget for overhead, skew, and capacity headroom accordingly.

## 19. When to Delete by Day vs. Rely on TTL?

Two common retention patterns:

**A. Per-cell / table-default TTL:** simple logical auto-expiration suited to append-mostly streams. Physical reclamation has no exact deadline, creates tombstones, and requires aligned compaction/repair.

**B. Partitioning storage into droppable administrative units:** e.g., rotating tables or keyspaces across time periods when planned bulk physical erasure is required. This adds schema, routing, deployment, backup, and multi-period query complexity; never create a new table every day by habit.

In Cassandra, **a daily bucket in the partition key does not let you run `DROP PARTITION` like dropping a table**. A partition-key `DELETE` creates a **partition tombstone** requiring compaction; it is not an instant erase of matching SSTables.

Never replace TTL with high-rate jobs running per-row `DELETE`s without measuring tombstones and coordinator/replica load. For mostly append-only workloads, TTL plus a suitable compaction strategy is usually far easier to manage.

## 20. Does Expired Data Still Exist in Snapshots and Backups?

Possibly. Cassandra's TTL/tombstone lifecycle manages data across live storage and compaction, yet **backups, snapshots, and off-cluster copies** follow separate retention rules.

When sensitive data must be deleted after a deadline:

- Specify separately when data is **no longer readable via APIs**, when it is **physically purged**, and **backup/snapshot retention**.
- Review snapshot policies before/after compaction, backup retention windows, and restore workflows.
- Prevent restoring old snapshots from unexpectedly resurrecting expired data; enforce retention filtering during restores/backfills.
- For legal/privacy deletion mandates, TTL alone may **not satisfy** all requirements; combine encryption/key destruction, backup lifecycles, and deletion verification workflows.

Never promise "data is permanently erased at the exact second TTL=0" without proof across the entire storage chain.

## 21. Operations: Metrics to Monitor

| Metric Group | Monitoring Objective |
| --- | --- |
| Partition size (bytes/rows) | Catch oversized daily/hourly buckets and hot devices |
| Read latency p95/p99 | Detect when tombstones or large partitions slow queries |
| Tombstones scanned / warnings | Spot queries scanning excessive expired values |
| SSTable count and pending compactions | Evaluate TWCS health and cleanup pressure |
| Disk usage and compaction headroom | Avoid filling disks before expired SSTables drop |
| Late-arrival event ratio | Track cross-window mixing and dynamic TTL effectiveness |
| Remaining TTL / retention audit | Verify logical expiration policy |
| Replica health, repair status | Reduce risk of deleted data resurrecting |
| Backup/snapshot retention | Control data persisting outside normal read paths |

Never configure tombstone alerts solely from a fixed counter without context on query shape, cluster version, error rate, and latency. Correlate driver metrics, sample queries, and Cassandra operational tools.

### Production Readiness Checklist

- [ ] Retention anchored to **ingest time or event time**, with "day" and timezone defined.
- [ ] Bucket size calculated from peak ingest and row size; partitions do not grow unboundedly.
- [ ] Queries supply full partition keys with bounded paging/time intervals.
- [ ] Table default TTL or statement TTL is consistent across all writers.
- [ ] Late arrivals and replays follow deadline rules without unintentionally extending retention.
- [ ] TWCS used only if write patterns/TTL align; write timestamps verified.
- [ ] Tombstones, `gc_grace_seconds`, repairs, and compaction conditions evaluated.
- [ ] Capacity headroom provisioned for replication, compaction, and backups.
- [ ] Tests cover retention logic and snapshot/backup deletion policies for sensitive data.
- [ ] TTL is never relied upon to fix keyless queries or shrink oversized partitions.

## 22. End-to-End Testing on Cassandra

Run in a test environment matching target schema, driver, and configuration:

1. **Schema:** create table, verify partition key and `CLUSTERING ORDER BY`, confirm keyspace RF.
2. **UTC buckets:** write events at 23:59:59Z and 00:00:01Z the next day; verify they land in two separate partitions.
3. **TTL:** use a small test TTL, e.g., 120 seconds; verify `TTL(payload)` counts down.
4. **Expiration:** past the deadline, normal queries stop returning live values; do not use disk usage as the sole check.
5. **Per-cell:** update only `payload`; confirm `TTL(payload)` and `TTL(event_type)` can diverge.
6. **Late arrival:** send an event from several days prior; confirm remaining TTL follows event time rather than granting a fresh 30 days.
7. **Expired event:** send an already-expired event; ingestion pipeline rejects or handles per policy, never writing negative/0 TTL arbitrarily.
8. **Three-day range:** test API bucket splitting, fan-out caps, merge ordering, and paging.
9. **TWCS:** observe SSTable counts, pending compactions, and data ages; do not expect disk files to vanish at the exact deadline.
10. **Repair/replicas:** on a test cluster, test slow or recovering replicas without recklessly setting `gc_grace_seconds = 0`.
11. **Restore:** verify restore workflows enforce retention deadlines so expired data never resurfaces out of contract.

Example reading data and TTL from one partition:

~~~sql
SELECT event_time, event_id, event_type,
       TTL(payload), WRITETIME(payload)
FROM telemetry_ks.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
LIMIT 50;
~~~

In tests, assert **actual CQL values** rather than comparing only converter-mapped Java entities. Never test 120-second TTLs on production data meant to live 30 days.

## 23. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| "TTL automatically keeps partitions small." | Partition key doesn't change; SSTables/tombstones have their own lifecycle. | Design time buckets and bound sizes. |
| "Daily buckets mean daily TWCS." | Buckets follow event time; TWCS groups by write timestamps/SSTables. | Design and measure both mechanisms independently. |
| "30-day TTL always means 30 days from event time." | TTL counts from write; events can arrive late. | Compute policy deadline and grant remaining TTL. |
| "Once TTL expires, data is gone from disk and backups." | Compaction, tombstones, snapshots, and backups remain involved. | Manage storage and backup lifecycles. |
| "TWCS fits frequent updates to old data." | Windows mix data ages, hurting expiration efficiency. | Profile workload and consider other strategies. |
| "Setting `gc_grace_seconds` to 0 is always safe." | Stale replicas can resurrect deleted data. | Evaluate repair, versions, and operations procedures. |
| "Partitioning by day is always small enough." | Hot devices can produce millions of rows/day. | Estimate bytes/load and adjust buckets or shards. |
| "A 30-day query needs only one paging state." | There are 30 partitions; state binds to query/parameters. | Manage cursors per bucket and cap fan-out. |
| "Retrying with the same TTL preserves the deadline." | Write time/write timestamp shifts on retry. | Use explicit retry policies and retention deadlines. |
| "Raising CL cleans tombstones faster." | CL governs replica acknowledgments, not compaction. | Monitor compaction, repair, and data modeling. |

## 24. Self-Check

**Question 1.** Why doesn't a 30-day TTL replace including `bucket_day` in the partition key?

**Answer:** TTL governs value lifespan, not data routing or bounding how many rows accumulate in a partition during the retention window. You still need query-aligned partition keys and sizing.

**Question 2.** A device emits an event on Nov 1, but the server receives it on Nov 20; retention is 30 days from event time. Should you grant a full 30-day TTL on Nov 20?

**Answer:** No. Compute remaining time until the Dec 1 deadline per policy, or reject/skip the write if already past deadline.

**Question 3.** Does a 1-day TWCS window mean one SSTable holds exactly one day's partition?

**Answer:** No. TWCS groups SSTables by write times/write timestamps, not by the `bucket_day` column value.

**Question 4.** Once `TTL(payload)` expires, can you conclude SSTables and all snapshots are deleted?

**Answer:** No. Logical expiration differs from physical reclamation and backup/snapshot policies.

**Question 5.** Why can updating very old events hurt TWCS efficiency?

**Answer:** Fresh writes for historical rows land in current SSTable windows or mix data of varying TTLs/ages, preventing clean whole-SSTable drops upon expiration.

**Question 6.** Should you set `gc_grace_seconds = 0` solely to reclaim disk fast?

**Answer:** Not by default. Consider repair cadence, offline replica windows, topology, and zombie-data safeguards.

**Question 7.** How many partitions must an API read to fetch 7 days from a tenant/device/day-partitioned table?

**Answer:** Generally the daily partitions intersecting the interval—up to ~7–8 days depending on half-open interval boundaries; compute exact buckets from `from/to` and track queries/paging state per partition.

**Question 8.** Why does event-time retention require defining timezone and calendar-day rules?

**Answer:** If the app uses calendar days in a non-UTC timezone, day boundaries and DST shifts can differ from 24 hours. Writers, readers, and deadlines must share the exact same rule.

---

**Key takeaway:** Time-windowed retention design must coordinate **time buckets in the partition key**, **TTL for value expiration**, and **TWCS when writes are mostly sequential with minimal old-data edits**. Decide up front between **event-time vs. ingest-time** retention, handle late arrivals, cap partition sizes and read fan-out, account for tombstones/`gc_grace_seconds`/repair/compaction, and govern snapshot/backup lifecycles. Spring Data Cassandra assists with mapping, repositories, and CQL execution, yet **cannot replace a retention policy specified and verified across the entire distributed system**.
