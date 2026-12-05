# Estimating Time-Bucket Size Based on Write Rate

## Learning Objectives

After this lesson, you can:

- Explain **time buckets**, **partitions**, **partition keys**, **clustering keys**, sharding, and how they relate to time-series data in Apache Cassandra.
- Compute the row count in a partition from the write rate of **a single stream**, bucket duration in seconds, and shard count; distinguish average rates, peak hours, and bursts.
- Estimate logical/on-disk storage using measured row sizes, metadata, compression, and headroom factors; never mistake a target partition size for an official hard limit of Cassandra.
- Calculate a bucket duration that fits your size budget and load limits, while understanding when time bucketing **does not** solve hot partitions.
- Separate single-bucket capacity, total retained data capacity, replication factor, compaction/repair overhead, and disk provisioning needs.
- Design a query-driven time-series table with partition key `((tenant_id, device_id, bucket_start), event_time, event_id)` and clustering order.
- Factor TTL, TWCS, late-event handling, late writes, timestamps, paging, read amplification, and Spring Data Cassandra into sizing decisions.
- Build a forecasting worksheet, validate against real measurements, and safely adjust buckets/shards when write rates or row widths change.

This lesson is in the **Time-Series Data** chapter of **SPRING_DATA_CASSANDRA**. The module covers accessing Apache Cassandra via Spring Data Cassandra entity mapping, repositories, `CassandraTemplate`, and CQL, alongside query-driven table design, partition keys, consistency, paging, and performance control in distributed systems. In Cassandra, placing a bucket in the partition key is a **data distribution decision**, not just a timestamp format.

> **Principle:** Sizing must start with **the write rate of a single logical stream/partition**, never confusing cluster-wide write rate with per-partition write rate. Formulas are an initial screening step; operating safely requires measuring actual row/partition sizes, load skew, and p95/p99 latency.

## 1. The Time-Series Problem: When One Partition Grows Unbounded

Suppose an IoT system receives events like:

~~~json
{
  "tenantId": "tenant-a",
  "deviceId": "sensor-42",
  "eventId": "11111111-1111-4111-8111-111111111111",
  "eventTime": "2026-11-25T10:00:15.123Z",
  "temperature": 29.5,
  "humidity": 66.1,
  "status": "OK"
}
~~~

The primary read paths are: fetch the **50 latest samples** of a device; retrieve samples within 10:00–11:00; retain data for 7–30 days; and support certain sensors writing far faster than normal.

A naive table:

~~~sql
CREATE TABLE readings_by_device_unbounded (
    tenant_id text,
    device_id text,
    event_time timestamp,
    event_id uuid,
    temperature double,
    humidity double,
    PRIMARY KEY ((tenant_id, device_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
~~~

With key `(tenant_id, device_id)`, every event for a device lives in **one partition**. As data accumulates over time, overly wide partitions impact reads, compaction, repair, streaming, and tombstone management. Expiring partial data via TTL does not guarantee the partition on disk immediately shrinks.

### 1.1. Adding the Bucket to the Partition Key

Replace with:

~~~sql
CREATE TABLE readings_by_device_bucket (
    tenant_id text,
    device_id text,
    bucket_start timestamp,
    event_time timestamp,
    event_id uuid,
    temperature double,
    humidity double,
    status text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_start),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
~~~

Each `(tenant_id, device_id, bucket_start)` is **a distinct partition**. Within the partition, rows are ordered descending by `event_time` and `event_id`, suited to fetching recent samples once the bucket is known.

If `bucket_start` is only a **regular column** outside the partition key, it does not split partitions. To split a single bucket concurrently across multiple partitions, add `shard_id` to the **partition key** along with routing/merge logic.

### 1.2. Queries Drive the Model

| Read Path | Suitable Design |
| --- | --- |
| Latest samples of a device | Read current bucket; if short, step back to prior buckets |
| Device history over a time range | Identify overlapping buckets, query each partition |
| Fleet-wide dashboard of thousands of devices | Separate aggregate/read model table; never scan the entire event table |
| Event lookup when only ID is known | Lookup table by ID or dedicated access path |
| History spanning multiple shards/buckets | Merge, sort, and maintain per-source cursors in the application layer |

Too large a bucket risks wide partitions; too small a bucket forces a one-hour read to open excessive partitions. **Choose bucket size based on both writes and reads**.

## 2. Quantities and Sizing Formulas

| Symbol | Unit | Meaning |
| --- | --- | --- |
| `λ_stream` | events/second | Write rate of **one device/stream** |
| `λ_peak` | events/second | Peak rate of the stream over the window to protect |
| `T` | seconds | Duration of one time bucket |
| `K` | partitions/bucket | Number of shards receiving writes for the stream in a bucket |
| `S_row` | bytes/row | Logical or on-disk row size (must specify which) |
| `F` | factor | Overhead/planning factor calibrated by measurement |
| `N_p` | rows/partition | Expected rows per partition |
| `B_p` | bytes/partition | Expected size of one partition |
| `RF` | replicas | Replication factor in the target topology |
| `R` | days | Data retention duration |

### 2.1. Row Count Formulas

Assuming uniform routing across `K` shards:

\[
N_{\text{bucket}} \approx \lambda_{\text{stream}}\times T
\]

\[
N_{\text{partition}} \approx
\frac{\lambda_{\text{stream}}\times T}{K}
\]

At peak load:

\[
N_{\text{partition,peak}} \approx
\frac{\lambda_{\text{peak}}\times T}{K}
\]

In code terms:

~~~text
rowsPerBucket = eventsPerSecondPerStream * secondsPerBucket
rowsPerPartition = rowsPerBucket / shardCount
peakRowsPerPartition = peakEventsPerSecond * secondsPerBucket
                       / shardCount
~~~

**Condition:** Dividing by `K` is only reliable if sharding is balanced in practice. If one shard receives 70% of traffic, the hot partition can be several times larger than an even-split estimate. Always track the shard with the highest p95/p99 write count.

### 2.2. Storage Size Formulas

If `S_on_disk` is measured as the effective average on-disk size per row:

\[
B_p \approx N_p\times S_{\text{on-disk}}
\]

If `S_row` is only a logical payload estimate:

\[
B_{\text{planning,peak}}\approx
\frac{\lambda_{\text{peak}}\times T}{K}
\times S_{\text{logical row}}\times F
\]

`F` **is not a constant specified by Cassandra**. Per-cell metadata, column counts, key sizes, compression, UDT/collection widths, tombstones, and payload variance all affect it. Compression can make on-disk bytes smaller than logical bytes, while metadata overhead and tombstones can make them larger. Production sizing must measure real rows/partitions to calibrate `F`.

Specifically, distinguish between:

- **Logical payload bytes** in the application.
- **Measured bytes of a partition** at inspection time.
- **SSTable disk footprint**, which can contain older versions/tombstones/overhead.
- **Transient disk usage** during flushes/compaction/repair/streaming.
- **Replicated bytes** across the entire DC/cluster.

### 2.3. Bucket Conversions

| Bucket Interval | `T` (seconds) | Buckets/day |
| --- | ---: | ---: |
| 10 seconds | 10 | 8,640 |
| 30 seconds | 30 | 2,880 |
| 1 minute | 60 | 1,440 |
| 2 minutes | 120 | 720 |
| 5 minutes | 300 | 288 |
| 15 minutes | 900 | 96 |
| 1 hour | 3,600 | 24 |
| 1 UTC day | 86,400 | 1 |

A “one-month” bucket varies in length by calendar month. Buckets by **local day** can be affected by daylight saving time in some timezones; for fixed-second sizing, use UTC buckets or define an explicit contract.

## 3. Concrete Example: A Device Sending 120 Events/Second

Suppose a stream has:

~~~text
Average rate/device:     120 events/second
Peak rate/device:        360 events/second (3x)
Estimated logical row:   420 bytes
Planning factor F:       1.5 (illustrative assumption)
Shard count K:           1
Target planning size:    16,000,000 bytes/partition
~~~

**16 MB is only an illustrative project target**, not a universal maximum of Apache Cassandra. Define your target via benchmarks, read requirements, GC/I/O, repair/compaction, configuration, and real architecture.

### 3.1. 10-Minute Bucket

`T = 600` seconds:

~~~text
Average rows = 120 * 600 = 72,000
Peak rows    = 360 * 600 = 216,000

Average logical bytes = 72,000 * 420 = 30,240,000 B (~30.24 MB)
Peak logical bytes    = 216,000 * 420 = 90,720,000 B (~90.72 MB)
Peak planned bytes    = 90,720,000 * 1.5
                      = 136,080,000 B (~136.08 MB)
~~~

The 10-minute bucket exceeds the example target; it does not fit a 16 MB budget under the assumed peak.

### 3.2. 2-Minute Bucket

`T = 120` seconds:

~~~text
Average rows = 120 * 120 = 14,400
Peak rows    = 360 * 120 = 43,200

Average planned bytes = 14,400 * 420 * 1.5
                      = 9,072,000 B (~9.07 MB)
Peak planned bytes    = 43,200 * 420 * 1.5
                      = 27,216,000 B (~27.22 MB)
~~~

On average, the 2-minute bucket looks sufficient, yet at peak it breaches the target. **Sizing solely on average write rate is a common sizing mistake.**

### 3.3. 1-Minute Bucket

`T = 60` seconds:

~~~text
Average rows = 120 * 60 = 7,200
Peak rows    = 360 * 60 = 21,600

Average planned bytes = 7,200 * 420 * 1.5
                      = 4,536,000 B (~4.54 MB)
Peak planned bytes    = 21,600 * 420 * 1.5
                      = 13,608,000 B (~13.61 MB)
~~~

Under the **assumptions** above, the 1-minute bucket stays within the 16 MB target. However, this is only a test candidate: real bursts might exceed 3x, p99 row width might be larger, and 360 writes/s into **the same partition** might still create a hotspot.

### 3.4. Solving Backwards for Bucket Duration

Given target `B_max`:

\[
T_{\max}\approx\frac{B_{\max}K}
{\lambda_{\text{peak}}\times S_{\text{logical row}}\times F}
\]

In the `K=1` example:

~~~text
T_max = 16,000,000 / (360 * 420 * 1.5)
      ≈ 70.55 seconds
~~~

Choose 60 seconds to test, rather than rounding up to 120 seconds when the target acts as a planning ceiling. You can shrink the bucket or add shards, at the expense of querying more partitions.

### 3.5. Four Sources of Calculation Uncertainty

1. **Peak window:** A 1-minute peak rate differs from a 1-second burst peak; a bucket may absorb uneven burst distributions.
2. **Row width:** A 420-byte mean payload does not guard against 5 KB p99 values, large collections, or optional fields.
3. **Hot keys:** A 13 MB partition size does not prove 360 writes/s on one partition meets p99 latency.
4. **Read pattern:** 60 buckets/hour makes a one-hour read take many more round-trips than 6 buckets/hour.

## 4. Partition Size Is Not Partition Throughput

Two 10 MB partitions—one accumulating 10 MB over 24 hours and the other accumulating 10 MB in 20 seconds—impose drastically different write loads.

### 4.1. Time Buckets Do Not Split Concurrent Writes

With key `(tenant_id, device_id, bucket_start)`, every event for the device at 10:05 still hits **the active bucket**. When 10:06 arrives, writes shift to the next partition; the 10:05 partition is never split while it is active.

To distribute **concurrent** load, add shards:

~~~sql
PRIMARY KEY (
    (tenant_id, device_id, bucket_start, shard_id),
    event_time, event_id
)
~~~

with shard routing verified by metrics. If there are already hundreds of thousands of slow devices, adding shards may only multiply partition counts and read overhead without improving throughput.

### 4.2. Sharding Makes Reads Harder

A “50 latest events” request across 8 shards may require:

1. Querying top rows from **each shard**.
2. Merging by `(event_time, event_id)`.
3. Maintaining per-shard progress/cursors for pagination.
4. Bounding fan-out, concurrent queries, and decoded bytes.
5. Handling colliding timestamps, late arrivals, and page boundaries.

Cassandra only sorts by clustering columns **within a partition**; there is no global `ORDER BY` across shards/buckets. Sharding trades read complexity for write scalability.

## 5. Cluster-Wide Capacity Must Be Calculated Separately

### 5.1. Logical Retained Data

Let `λ_total` be the **system-wide ingest rate** and `R` be retention days:

\[
N_{\text{total}} \approx \lambda_{\text{total}}\times 86\,400\times R
\]

\[
B_{\text{logical}}\approx N_{\text{total}}\times S_{\text{logical row}}
\]

Suppose there are **50,000 devices**, each averaging **1 event every 5 seconds**:

~~~text
Device rate             = 0.2 events/s
Total rate              = 50,000 * 0.2 = 10,000 events/s
Row logical size        = 400 B
Retention               = 7 days

Events/day              = 10,000 * 86,400
                        = 864,000,000 events

Logical bytes/day       = 864,000,000 * 400
                        = 345,600,000,000 B (~345.6 GB)

Logical bytes/7 days    = 2,419,200,000,000 B (~2.42 TB)
~~~

Yet each **partition per device and hour** only receives:

~~~text
0.2 * 3,600 = 720 events/hour/device
720 * 400 = 288,000 B (~0.288 MB logical/partition)
~~~

Confusing 10,000 cluster-wide events/s with 10,000 events/s for **a single device** inflates partition estimates by tens of thousands of times.

### 5.2. RF Multiplies Physical Capacity, Not Logical Partition Size

In a DC with `RF=3`, temporarily **ignoring compression/overhead**:

~~~text
Logical retained payload ~2.42 TB
Replicated payload       ~2.42 * 3 = 7.26 TB
~~~

This is still not the disk capacity to provision. A better estimate uses a measured on-disk storage factor:

\[
B_{\text{replicated}}\approx
B_{\text{logical}}\times C_{\text{storage}}\times RF
\]

`C_storage` is the ratio of on-disk bytes per replica to logical payload, which can be above or below 1. Add headroom for flush/compaction/repair, snapshots, uncompacted expired TTL data, and node failures/streaming. There is no universal default multiplier valid for every cluster.

### 5.3. Partition Sizing vs. Capacity Sizing

~~~text
Partition sizing:
  λ per stream × bucket duration ÷ shard count × effective row bytes

Cluster capacity sizing:
  total ingest × retention × effective storage bytes × RF
  + compaction/repair/snapshot headroom

Query sizing:
  buckets touched × shards × page requests × row width
  + network/serialization and concurrency
~~~

A sound bucket decision must satisfy **all three** perspectives.


## 6. Designing the Time-Series Table with Partition Key and Bucket

For the “50 latest events of a device” access pattern, use:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS telemetry.readings_by_device_bucket (
    tenant_id text,
    device_id text,
    bucket_start timestamp,
    event_time timestamp,
    event_id uuid,
    temperature double,
    humidity double,
    status text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_start),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
~~~

`dc1` and `RF=3` are examples; substitute your real topology. Each `(tenant_id, device_id, bucket_start)` is one partition; `event_time, event_id` orders rows inside that partition.

### 6.1. Querying with the Full Partition Key

~~~sql
SELECT event_time, event_id, temperature, humidity
FROM telemetry.readings_by_device_bucket
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_start = ?
LIMIT 50;
~~~

For a range within the same bucket:

~~~sql
SELECT event_time, event_id, temperature
FROM telemetry.readings_by_device_bucket
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_start = ?
  AND event_time >= ?
  AND event_time < ?;
~~~

If a range crosses multiple buckets, the service must compute each bucket, query them individually, and merge by timestamp. Cassandra has no automatic global `ORDER BY` across partitions. If fetching the 50 latest events and the current bucket lacks enough rows, step back into older buckets instead of scanning the whole table.

### 6.2. `event_id` Is Needed Alongside `event_time`

CQL `timestamp` holds **millisecond** resolution. Multiple events can fall in the same millisecond; if `event_time` were the sole clustering key, primary keys would collide and overwrite the same row. `event_id` acts as a tie-breaker so distinct rows do not overwrite one another and cursors retain deterministic ordering. If retries generate a new UUID for the same logical event, duplicates can still be stored; keep the ID stable when supported by the source.

## 7. Computing `bucket_start` Deterministically in Java

~~~java
import java.time.Instant;

public final class BucketTime {
    private BucketTime() {}

    public static Instant start(
            Instant eventTime,
            long bucketSeconds) {

        if (bucketSeconds <= 0) {
            throw new IllegalArgumentException(
                "bucketSeconds must be positive");
        }

        long epochSeconds = Math.multiplyExact(
            Math.floorDiv(eventTime.getEpochSecond(), bucketSeconds),
            bucketSeconds
        );

        return Instant.ofEpochSecond(epochSeconds);
    }
}
~~~

~~~java
Instant t = Instant.parse("2026-11-25T10:05:47.123Z");

Instant minute = BucketTime.start(t, 60L);
// 2026-11-25T10:05:00Z

Instant fiveMinutes = BucketTime.start(t, 300L);
// 2026-11-25T10:05:00Z

Instant hour = BucketTime.start(t, 3600L);
// 2026-11-25T10:00:00Z
~~~

`Math.floorDiv` handles negative pre-Unix-epoch timestamps properly, and `Math.multiplyExact` catches overflow. Every writer and reader must share the exact same bucketing algorithm, timezone, and version; when bucket duration changes, data under old keys **does not relocate automatically**.

### 7.1. Event Time or Ingest Time?

~~~text
eventTime = 10:00:15 UTC
ingestTime = 10:04:10 UTC (arrived late)
~~~

Bucketing by `eventTime` makes occurrence-time history easy to query, though late events write into older partitions and can complicate TTL/TWCS. Bucketing by `ingestTime` writes mostly in receive order, yet event-time queries must account for lag or use a separate read model. Define a lateness SLA and backfill handling rules.

### 7.2. Avoid Confusing Milliseconds and Microseconds

CQL `timestamp` stores epoch milliseconds; mutation `USING TIMESTAMP` and `WRITETIME` use epoch microseconds. Passing microseconds into `Instant.ofEpochMilli` pushes the bucket far into the future.

~~~java
// WRONG if writeTimeMicros is in microseconds:
Instant wrong = Instant.ofEpochMilli(writeTimeMicros);

// Correctly convert microseconds to Instant:
Instant correct = Instant.ofEpochSecond(
    Math.floorDiv(writeTimeMicros, 1_000_000L),
    Math.floorMod(writeTimeMicros, 1_000_000L) * 1_000L
);
~~~

A wrong bucket corrupts the **partition address**, not merely a date string in the UI.

## 8. Overly Short Buckets Also Create Read Costs

| Time Bucket | Partitions/hour/device | Notes |
| --- | ---: | --- |
| 10 seconds | 360 | Tiny rows/partition, heavy read fan-out |
| 1 minute | 60 | Suits some fast streams; long-range reads cost many queries |
| 5 minutes | 12 | Less fan-out, larger partitions |
| 15 minutes | 4 | Friendly for reads, may exceed target size |
| 1 hour | 1 | Easy 1-hour queries, risk of wide/hot partitions |

Sizing targets should check **bytes/partition**, **rows/partition**, **writes/s on hot partitions**, and **p99 when reading realistic buckets/shards** together. Never treat an arbitrary byte threshold as a fixed Cassandra standard.

A stream emitting one event per minute with a 1-minute bucket creates about **43,200 partitions in 30 days**. With 50,000 such devices, that yields **2.16 billion logical partitions** before replication. Thus, slow devices suit hourly/daily buckets, while fast devices need minute buckets or shards. When using multiple tiers, the application must know the historical bucket policy/version for older data.

**Measure peak per window:** 1-second, 1-minute, and 1-hour peaks are not equivalent. Measure the actual max/p95/p99 events landing within **the real window `T`**, rather than multiplying a brief 1-second spike by an hour or smoothing away bursts with a full-day mean.

## 9. TTL and Retention

Example retaining data for seven days:

~~~sql
ALTER TABLE telemetry.readings_by_device_bucket
WITH default_time_to_live = 604800;
~~~

TTL is measured in **seconds**. It is not a command saying “at the end of day seven, delete the entire partition at once”. On expiration, rows/cells leave tombstones; compaction, repairs, and snapshots determine when physical bytes are reclaimed.

If an event occurred **six days ago** but is ingested today, a seven-day write-based TTL can keep it alive until **13 days after event time**. If the retention contract is based on event time, compute the remaining TTL or drop/archive expired events. TTLs do not automatically align with bucket boundaries.

Blindly lowering `gc_grace_seconds` to reclaim disk faster creates tombstone/repair resurrection risks. Capacity plans must account for expired uncompacted data, backups, and transient disk footprint.

## 10. TWCS Is Not a Primary Key Time Bucket

TimeWindowCompactionStrategy (TWCS) groups SSTables into compaction windows; it does not create partitions or compute `bucket_start`.

~~~sql
ALTER TABLE telemetry.readings_by_device_bucket
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
~~~

A table using **1-minute** buckets can use a **1-day** TWCS window. The two “windows” should be tuned independently based on retention, SSTable counts, flushes, TTLs, late arrivals, and I/O.

TWCS works well for roughly append-only workloads with uniform TTLs where SSTables expire together. However, late/backfill writes mixing old and new timestamps, mixed TTLs, custom timestamps, and repair/compaction can reduce space reclamation. Never assume “TTL expired means disk immediately drops” and never switch compaction strategies in production without benchmarking.


## 11. Sizing Worksheet per Device Tier

Do not assign one bucket duration to every device from fleet-wide averages. Maintain one row per write-source tier:

| Variable | Fast-Sensor Example | Measurement Source |
| --- | --- | --- |
| Device count | 4,000 | Inventory |
| Average events/s/device | 120 | Per-key ingest metrics |
| Sustained peak events/s/device | 360 | Sliding-window rates |
| Logical bytes/row | 420 B | Event fixtures |
| Row size p95/p99 | 700 B / 1,200 B | Payload/storage sampling |
| Bucket seconds | 60 | Sizing plan |
| Shards | 1 | Routing policy |
| Planning factor | 1.5 | Assumption to calibrate |
| Target bytes/partition | 16 MB | SLO and benchmarks |
| Peak rows/partition | 21,600 | `360 × 60 / 1` |
| Peak planned size | 13.608 MB | `21,600 × 420 × 1.5` |
| Retention | 7 days | Business SLA |
| RF/DC | 3 in dc1 | Keyspace metadata |
| Read pattern | Latest 50, 1-hour range | API |
| Late arrivals | Usually under 10 minutes | Pipeline metrics |

Always distinguish **measured data** from **assumptions**. If p99 row size is 3× the mean, designing purely around 420 bytes is unsafe. Forecast normal, busy, peak, and future growth scenarios.

### 11.1. Java Estimator with Input Validation

~~~java
public final class BucketEstimator {
    private BucketEstimator() {}

    public record Estimate(
        double rowsPerPartition,
        double plannedBytes,
        double plannedMegabytes
    ) {}

    public static Estimate estimate(
            double peakEventsPerSecond,
            long bucketSeconds,
            long bytesPerLogicalRow,
            double factor,
            int shards) {

        if (!Double.isFinite(peakEventsPerSecond)
                || peakEventsPerSecond < 0
                || bucketSeconds <= 0
                || bytesPerLogicalRow <= 0
                || !Double.isFinite(factor)
                || factor <= 0
                || shards <= 0) {
            throw new IllegalArgumentException("Invalid sizing input");
        }

        double rows = Math.ceil(
            peakEventsPerSecond * bucketSeconds / shards
        );
        double bytes = rows * bytesPerLogicalRow * factor;

        return new Estimate(rows, bytes, bytes / 1_000_000.0);
    }

    public static void main(String[] args) {
        Estimate e = estimate(360, 60, 420, 1.5, 1);

        System.out.println(e.rowsPerPartition()); // 21600
        System.out.println(e.plannedMegabytes());   // 13.608
    }
}
~~~

This is an **approximate** capacity-planning estimator using `double`, not exact byte accounting. For huge numbers or overflow-checked arithmetic, use `BigDecimal`/checked longs and direct measurement in a Cassandra environment.

### 11.2. Four Scenarios to Bound Error

1. **Normal:** average event rate and mean payload.
2. **Busy:** p95 bucket-window rate + p95 payload.
3. **Incident/peak:** sustained burst, p99 payload, slow replicas.
4. **Growth:** more devices, longer retention, schema/field expansion.

When device count grows 20× at constant per-device rate, **cluster logical volume** rises ~20× while per-device/bucket partition size stays flat. When **one device** grows 100×, hotspots and partition sizing change immediately even if global QPS barely moves.

## 12. Spring Data Cassandra: Mapping and Computing Buckets Before Writing

Spring Data maps entities to tables, but does not pick suitable bucket sizes. The service must compute consistent keys from verified `eventTime` or `ingestTime`.

### 12.1. Entity with Composite Primary Key

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("readings_by_device_bucket")
public class ReadingByDeviceBucket {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private String tenantId;

    @PrimaryKeyColumn(
        name = "device_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private String deviceId;

    @PrimaryKeyColumn(
        name = "bucket_start", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED
    )
    private Instant bucketStart;

    @PrimaryKeyColumn(
        name = "event_time", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID eventId;

    @Column("temperature")
    private Double temperature;

    @Column("humidity")
    private Double humidity;

    @Column("status")
    private String status;

    public ReadingByDeviceBucket() {}
    // Constructors, getters, setters...
}
~~~

When wrapping keys in a `@PrimaryKeyClass` instead of placing multiple `@PrimaryKeyColumn` fields directly, the repository ID type and converters must match the mapping. Never use a lone `UUID` as the repository ID when the table has a composite key of tenant/device/bucket/time/event.

### 12.2. Service Writing the Right Bucket

~~~java
Instant eventTime = reading.getEventTime();
Instant bucketStart = BucketTime.start(eventTime, 60L);

reading.setBucketStart(bucketStart);
cassandraTemplate.insert(reading);
~~~

This assumes corresponding getters/setters on the entity. `CassandraTemplate.insert` or repository `save` will not deduplicate events if retries change the event ID or bucket. Establish a stable event ID convention and define TTL/replay behavior.

### 12.3. Driver 4.x for Explicit Consistency and Timeouts

~~~java
PreparedStatement insert = session.prepare(
    "INSERT INTO telemetry.readings_by_device_bucket " +
    "(tenant_id, device_id, bucket_start, event_time, " +
    "event_id, temperature, humidity, status) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
);

BoundStatement stmt = insert.bind(
    tenantId, deviceId, bucketStart,
    eventTime, eventId, temperature, humidity, status
)
.setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
)
.setTimeout(Duration.ofSeconds(2))
.setIdempotent(false);

session.execute(stmt);
~~~

This uses Java Driver 4.x with appropriate imports for `DefaultConsistencyLevel`, `BoundStatement`, `PreparedStatement`, and `Duration`. `LOCAL_QUORUM`/2s are illustrative parameters; choose according to RF/DC/SLA. Set idempotency accurately for the **actual mutation**: writing the same primary key is not always idempotent when TTLs, multiple writers, or differing payloads are involved. A timeout leaves mutation outcome uncertain; never retry blindly with a newly generated event ID.

### 12.4. Template Reading One Bucket

~~~java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(tenantId)
        .and("device_id").is(deviceId)
        .and("bucket_start").is(bucketStart)
).limit(50);

List<ReadingByDeviceBucket> rows = cassandraTemplate.select(
    query, ReadingByDeviceBucket.class
);
~~~

Reading across multiple buckets requires iterating partitions, merging sorts, and managing cursors. Driver `setPageSize` controls per-fetch chunks, not CQL `LIMIT` or random `OFFSET`. Never call `PageRequest.of(100,50)` expecting Cassandra to jump straight to page 101.

## 13. Measuring in Practice Instead of Relying Only on Formulas

A staging plan should load data with **realistic distributions**, not a flat 1 event/s:

1. Use the exact schema, compaction/compression options, TTLs, and row widths.
2. Simulate diverse device groups: slow, normal, hot, bursty, and late-arriving.
3. Log generated rows/bucket and payload bytes from the load generator.
4. Observe partition size histograms, SSTables, and tombstones across multiple flush/compaction cycles.
5. Benchmark latest-50 and 1-hour range reads across buckets/shards.
6. Compare `B_observed` against `B_planned`; adjust factor, bucket duration, or shard policy.
7. Check node/DC health, RF, consistency, and p95/p99 rather than average latency alone.

### 13.1. Reference Observation Commands

~~~text
nodetool tablestats telemetry.readings_by_device_bucket
nodetool tablehistograms telemetry readings_by_device_bucket
nodetool status
~~~

Syntax and metrics vary by Cassandra version. `tablestats` and `tablehistograms` provide table-level stats/histograms, **not exact byte sizes of an arbitrary primary key**. Never run `SELECT COUNT(*)` across a massive table to “measure bytes”: that is an expensive row scan, not a size measurement.

Combine these metrics:

| Metric | Purpose |
| --- | --- |
| Partition size p50/p95/p99, max | Catch wide partitions and skewed distributions |
| Cells/rows per partition | Catch many tiny rows and metadata overhead |
| Write QPS per device/shard | Catch hot keys and shard skew |
| Read/write latency p95/p99 | Verify real SLAs |
| SSTable count / compaction pending | Watch lifecycle and cleanup lag |
| Tombstone warnings / TTL expirations | Evaluate TTLs and history reads |
| Disk free, GC/CPU, I/O | Monitor capacity and backpressure |
| Driver retries, timeouts, unavailable | Identify failure pressure |
| Read bucket/shard fan-out | Measure overhead of small buckets |

Never extrapolate cluster-wide size from a single node/replica while compaction and repair are in different states. Meaningful measurement requires observing multiple nodes/zones over representative intervals.

## 14. Signs of a Broken Bucket Design

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| History read p99 spikes | Wide partitions, tombstones, or too many partitions | Size histograms, fan-out, and SSTables |
| Partition p99 exceeds target | Peak rate/payload higher than forecast | p99 rate, row width, bucket duration |
| Write latency spikes for one device | Hot active bucket | Per-device QPS, sharding benchmark |
| One-hour range read is slow despite small buckets | Reading 60–360 partitions/hour | Query counts, bytes, concurrency |
| UI data appears missing | Reader only queries current bucket | Walk back older buckets, retain cursor |
| Same-timestamp rows overwritten | Missing event ID tie-breaker | Primary key and event identity |
| Late events missing | Mismatched event/ingest-time policy | Bucket calculation / lateness handling |
| Disk fails to shrink after TTL | Tombstones/compaction/snapshots | Disk and TWCS metrics |
| Wrong bucket date/month | Millisecond/microsecond mix-up or timezone | Trace input `Instant` and key |
| Bucket duration change loses history | Reader only knows new policy | Versioning / dual-read |

## 15. Changing Bucket Size When Write Rates Change

Suppose a device starts at 0.2 events/s using hourly buckets, then a tier jumps to 200 events/s and hourly buckets breach the budget. **Do not** merely change the constant `bucketSeconds=3600` to `60` and expect old data to remain readable.

Controlled procedure:

1. Classify affected devices/tenants and choose the new tier from metrics.
2. Version the bucket policy by effective time window, or create a v2 table if primary key layout changes.
3. Have writers apply the new policy from a controlled cutover time.
4. Have readers support both old and new buckets within the retention window.
5. If needed, backfill/dual-write with stable event IDs, deduplication, and reconciliation.
6. Throttle backfill load and monitor disk/compaction/streaming.
7. Test cutover boundaries, late events, UTC buckets, and cursors/paging.
8. Remove the legacy read path only after old data expires or is fully migrated.

When dual-reading two tables, an event may appear twice and require deduplication by event ID. When dual-writing, partial failures require replay/compensation; a Cassandra batch is not an end-to-end transaction across all read models.

## 16. Sizing and Testing Exercises

### 16.1. Exercise A: 5-Minute Bucket

A device writes **50 events/s** average, **200 events/s peak**, payload **600 B/row**, factor **1.4**, unsharded. 5-minute bucket:

~~~text
T = 300 s
Peak rows = 200 * 300 = 60,000
Planned bytes = 60,000 * 600 * 1.4
              = 50,400,000 B (~50.4 MB)
~~~

If the target is **20 MB**/partition (illustrative target):

~~~text
T_max = 20,000,000 / (200 * 600 * 1.4)
      ≈ 119.05 s
~~~

A 60-second bucket is a safer candidate against the target; 120 seconds sits right on/above the forecast. Still measure hot partition throughput and read fan-out before finalizing.

### 16.2. Exercise B: Sharding

To keep a 5-minute bucket within a 20 MB budget:

~~~text
Required shards >= ceil(50.4 / 20) = 3
~~~

Three balanced shards reduce expected size per partition, yet a one-hour read API may need to query **12 buckets × 3 shards = 36 partitions** before merging. Sharding alone does not reduce total bytes or deduplicate events.

### 16.3. Bucket Boundary Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class BucketTimeTest {
    @Test
    void minuteBucketsHaveHalfOpenBoundaries() {
        assertEquals(
            Instant.parse("2026-11-25T10:05:00Z"),
            BucketTime.start(
                Instant.parse("2026-11-25T10:05:59.999Z"), 60L)
        );

        assertEquals(
            Instant.parse("2026-11-25T10:06:00Z"),
            BucketTime.start(
                Instant.parse("2026-11-25T10:06:00Z"), 60L)
        );
    }

    @Test
    void handlesPreEpochTime() {
        assertEquals(
            Instant.parse("1969-12-31T23:59:00Z"),
            BucketTime.start(
                Instant.parse("1969-12-31T23:59:59Z"), 60L)
        );
    }
}
~~~

The snippet above illustrates how to test the pure function. Cassandra integration tests are still required to verify CQL mapping, payloads, latency, TTL, TWCS, and driver paging.

### 16.4. Production-Like Test Matrix

| Case | Expectation |
| --- | --- |
| Events at 10:05:59.999 and 10:06:00 | Bucket switches cleanly |
| Two same-millisecond events | Event ID keeps rows distinct |
| Device peaking at 3× average | Size/latency remain within target |
| Huge 1-second burst | Active partition does not overload |
| Wide p99 payload | Factor/estimate calibrated |
| Slow device using minute buckets | Partition count overhead evaluated |
| 4 shards/bucket | Balanced routing, accurate merge/cursor |
| Event arriving 20 minutes late | Follows event-time/ingest-time contract |
| UTC vs. local time | Same `Instant` produces consistent key |
| RF3, one slow replica | Latency/availability aligns with CL |
| TTL expiration | No expectation of instant disk purge |
| TWCS + backfill | Measured SSTables/compaction impact |
| Bucket policy change | Data readable both before and after cutover |

## 17. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Global 10,000 events/s is the rate of one partition.” | Measure **rate per stream/key**. |
| “Average is enough to pick a bucket.” | Peaks, bursts, and heavy-tailed payloads matter. |
| “Smaller buckets are always better.” | Partition count and read fan-out can explode. |
| “Minute buckets solve hot writes automatically.” | Active bucket is still one key unless sharded. |
| “Adding shards shrinks total data.” | Shards distribute data and usually add metadata/read complexity. |
| “420 B JSON equals 420 B in SSTables.” | Compression, metadata, and tombstones affect size. |
| “RF3 triples the logical rows in a partition.” | RF creates physical replicas. |
| “Disk shrinks immediately when TTL expires.” | Compaction/tombstone/snapshot lifecycles apply separately. |
| “TWCS window must match the time bucket.” | Two independent mechanisms. |
| “Small partitions always have good p99.” | Hot writes, slow replicas, and read fan-out still matter. |
| “Changing `bucketSeconds` leaves old data unaffected.” | Old primary keys keep their old addresses. |
| “`COUNT(*)` measures partition size.” | Row count is not bytes and can trigger expensive scans. |

## 18. Self-Check Questions

**Question 1.** Why does `λ_stream` matter more than `λ_total` when sizing one partition?

*Hint:* Each partition receives traffic for a single logical key, not the entire cluster.

**Question 2.** What is the row count formula with `K` balanced shards?

*Answer:* `λ × T / K`.

**Question 3.** How many rows do 360 events/s with a 60-second bucket produce?

*Answer:* 21,600 rows if the peak sustains for the full minute.

**Question 4.** What is 21,600 rows × 420 B × 1.5?

*Answer:* 13,608,000 B, approximately 13.61 MB.

**Question 5.** Why does a 1-minute bucket not automatically spread 360 writes/s across multiple partitions?

*Hint:* The same device and time interval share the same bucket key.

**Question 6.** What trade-off does adding 3 shards introduce?

*Hint:* Reads must fan out and merge across multiple partitions.

**Question 7.** Does `RF=3` affect logical row count or replicated disk footprint?

*Answer:* Replicated disk footprint; it does not triple logical rows.

**Question 8.** Must a TWCS window equal the time bucket duration?

*Answer:* No.

**Question 9.** An event occurred six days ago and is written today; will a 7-day default TTL keep it past event time + 7 days?

*Hint:* Likely yes, because TTL is tied to write/expiration semantics; a late-event policy is needed.

**Question 10.** What must be handled when switching from a 1-hour bucket to a 1-minute bucket?

*Hint:* Version the policy and read/migrate legacy keys.

## 19. Production Checklist

- **Queries:** Know required last-N, time ranges, aggregations, and pagination.
- **Per-key rate:** Have p50/p95/p99 and per-device peaks/bursts, not just total QPS.
- **Row width:** Measure logical/on-disk bytes and size percentiles.
- **Buckets:** Compute bytes/rows via `λ × T / K` in matching units.
- **Hot keys:** Benchmark writes/s to active partitions; shard if needed.
- **Read fan-out:** Measure bucket/shard counts and p99 on long-range queries.
- **Global capacity:** Combine retention, RF, compression, and compaction/repair/snapshot headroom.
- **Time basis:** Standardize on UTC, event time vs. ingest time, and late-arrival rules.
- **Clustering:** Event time + stable ID to prevent primary key collisions.
- **TTL/TWCS:** Select policies by workload without conflating the two window types.
- **Consistency:** Choose regular CL/RF/DC per SLA; never try to fix a bad bucket by raising CL.
- **Spring Data:** Map partition/clustering keys accurately; service owns the bucketing algorithm.
- **Monitoring:** Watch `tablehistograms`/metrics, p99, free disk, compaction, tombstones, and shard skew.
- **Change management:** Version policies, plan dual-read/backfill/reconciliation, and define rollbacks.
- **Testing:** Test peaks, bursts, boundaries, duplicates, late arrivals, TTL, and failover.
- **QA:** This is STEP_4 knowledge authoring; an in-depth Content QA pass (STEP_6) has not yet been performed.

## References

- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/): partition keys, clustering, query-driven design.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): CQL schemas, SELECT, LIMIT, TTL, and compaction options.
- [Apache Cassandra — Operations](https://cassandra.apache.org/doc/latest/cassandra/managing/): `nodetool`, compaction, repair, and resources.
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): mapping, repositories, and `CassandraTemplate`.
- [Apache Cassandra Java Driver 4.x](https://apache.github.io/cassandra-java-driver/): prepared statements, consistency, and paging.

## Conclusion

**Time-bucket sizing in Cassandra must be estimated from the write rate of each individual stream, not the cluster-wide rate.** With rate `λ`, bucket duration `T`, and `K` shards, rows/partition is approximately `λ × T / K`; from there, derive storage using effective row bytes and measured assumptions. Relying solely on averages or byte counts misses peaks, hot partitions, and multi-bucket read costs.

In **SPRING_DATA_CASSANDRA**, combine bucketed partition keys, time clustering, event ID tie-breakers, consistent bucket computation, TTL/TWCS, replication factor, consistency, paging, and p99/histogram observability. Pick parameters after testing on representative workloads, and version bucket policies whenever rates or read patterns evolve. **Formulas screen candidates; real measurements and business contracts sustain the design.**
