# Time and Domain Bucketing to Bound Partitions

In **wide-column** database systems, especially when designing tables in the **Apache Cassandra** style, a crucial decision is: **which rows will each partition hold, how large can it grow, and how many requests will access it simultaneously?**

If you put the entire event history of a device, all orders of a customer, or all data of a tenant into **a single partition without time bounds**, that partition can grow forever. Every read, write, compaction, or repair will become increasingly difficult to manage. Conversely, splitting data into too many tiny partitions forces queries to send requests to many places and merge results.

**Time bucketing** and **domain bucketing** are two techniques that incorporate a grouping component into the partition key. As a result, each partition holds only a predictable scope of data. The two techniques are often combined, such as **one device + one day** or **one tenant + one project + one month**.

This lesson uses Cassandra Query Language (**CQL**) as an example to explain partition keys and clustering columns. Other wide-column systems such as Bigtable or HBase have their own APIs, row organization, and terminology; Cassandra's syntax or behavior should not be applied verbatim to every product.

## 1. Partitions in the Wide-Column Model

In Cassandra, the **primary key** defines:

- **Partition key:** one or more columns used to locate the logical partition and distribute data across the cluster.
- **Clustering columns:** columns used to identify and order rows **within the same partition**.

Example:

~~~sql
CREATE TABLE readings_by_device (
    device_id text,
    measured_at timestamp,
    reading_id timeuuid,
    temperature_c double,
    PRIMARY KEY ((device_id), measured_at, reading_id)
) WITH CLUSTERING ORDER BY (measured_at DESC, reading_id DESC);
~~~

In this table:

- `device_id` is the **partition key**.
- `measured_at` and `reading_id` are **clustering columns**.
- Every measurement point for `device_id = 'sensor-17'` resides in **the same logical partition**, organized by the clustering columns.
- `reading_id` distinguishes measurements sharing the same timestamp; the ID must be generated uniquely according to application rules.

~~~text
Partition: device_id = sensor-17
  ├── 2026-11-14 10:03:00Z / event-A → 28.4°C
  ├── 2026-11-14 10:02:00Z / event-B → 28.3°C
  ├── 2026-11-14 10:01:00Z / event-C → 28.1°C
  ├── ... (many months of data)
  └── ... (many years of data)
~~~

A query fetching the latest readings for `sensor-17` is straightforward because the partition key and clustering order are known. However, if the device operates continuously, the partition can grow very large even though most queries only need the last few hours or days.

### Logical Partitions Differ from Storage Files and Nodes

A logical partition is not necessarily stored as a single separate file. Cassandra may store a partition's data across multiple SSTables, using memory buffers, compaction, and data replication across nodes. The partition key is used in the data distribution mechanism; in other systems, distribution mechanics may differ.

Therefore, when we say "bound partitions," the goal is to **limit the row count/size and concentrated traffic of a single logical data unit**, while minimizing how many partitions important query patterns must read. There is no universal ideal partition size across every DBMS, hardware profile, or workload.

## 2. Why Are Unbounded Partitions a Problem?

Suppose a device writes 20 measurements per second continuously for months. If every point goes into the same `device_id` partition, the row count grows indefinitely:

~~~text
One day:
    20 points/second × 86,400 seconds = 1,728,000 points

One 30-day month:
    1,728,000 × 30 = 51,840,000 points

After one 365-day year:
    1,728,000 × 365 = 630,720,000 points
~~~

These figures count only data points, excluding row width, indexes, metadata, tombstones, compression, replication, or real load variance.

An overly large partition can lead to:

1. **Longer reads than necessary:** queries must inspect many rows or related storage segments; queries that do not filter accurately on clustering ranges can be especially costly.
2. **Higher maintenance costs:** compaction, streaming, repair, and operations on huge partitions can become harder depending on the DBMS and configuration.
3. **Accumulated deleted/expired data:** in systems using tombstones, broad queries and mismatched TTL policies can drive up read costs.
4. **Skewed load distribution:** a partition with very high read or write traffic can become a **hot partition**, even when the cluster has many nodes.
5. **Difficult lifecycle enforcement:** when data with differing retention periods is mixed inside one giant partition, operations and historical queries become more complex.

Importantly, a **large partition** and a **hot partition** are not identical. A partition holding years of data that is rarely read can be large without being hot; a partition with only a few thousand rows receiving tens of thousands of requests/second can still be hot.

## 3. The Core Idea of Bucketing

Instead of using:

~~~text
partition_key = device_id
~~~

we add a grouping component:

~~~text
partition_key = (device_id, bucket)
~~~

Here `bucket` is computed by a **deterministic, consistent** rule from the data and access pattern. For example:

- By time: `2026-11-14`, `2026-W46`, `2026-11`, or the 10:00–10:59 UTC window.
- By domain: `tenantId`, `projectId`, `siteId`, `regionId`, `deviceId`.
- Combined: `(tenantId, deviceId, day)`.
- For an ultra-hot group: add `shardId` derived from an appropriate value.

~~~text
Without bucketing:
  device=sensor-17
       └── [all data ever recorded]  → grows continuously

Split by day:
  device=sensor-17, day=2026-11-12
       └── [day 12 data]
  device=sensor-17, day=2026-11-13
       └── [day 13 data]
  device=sensor-17, day=2026-11-14
       └── [day 14 data]
~~~

With buckets, the system can bound row counts per partition. However, this only works when **each bucket actually has a reasonable bound**. If every customer across the entire system writes into the single partition `day=2026-11-14`, you can still end up with a gigantic or overloaded partition.

## 4. Time Bucketing: Day, Hour, Week, or Month?

**Time bucketing** adds a rounded/normalized time interval to the partition key. Given an event with timestamp `occurred_at`, you can determine:

~~~text
UTC day time bucket:
  2026-11-14T00:00:00Z to before 2026-11-15T00:00:00Z
    → bucket_day = 2026-11-14

UTC hour time bucket:
  2026-11-14T10:00:00Z to before 2026-11-14T11:00:00Z
    → bucket_hour = 2026-11-14T10
~~~

For low-frequency data, monthly buckets may suffice. For very high-frequency data, hourly or shorter buckets may be required. **Bucket width is a load- and query-driven decision**, not a rule that "wide-column always splits by day."

### Initial Estimation Formula

Let:

- `r`: average records per second for **one domain group** (e.g., one device).
- `T`: seconds in one bucket.
- `s`: estimated logical data bytes per record.

We estimate:

\[
N_{\text{bucket}}\approx rT
\]

\[
B_{\text{logical}}\approx rTs
\]

This is an estimate of **logical volume** and row count to start the design; it is not a forecast of on-disk SSTable size. Actual storage and load are also affected by clustering columns, storage overhead, compression, TTL, tombstones, replication, and how the DBMS organizes data.

**Example:** a device emits 20 records/second, with an average payload of roughly 1 KiB per record:

| Bucket Width | Estimated Records | Logical Payload Volume |
| --- | ---: | ---: |
| 1 hour | 72,000 | Roughly 70 MiB |
| 1 day | 1,728,000 | Roughly 1.65 GiB |
| 30 days | 51,840,000 | Roughly 49.4 GiB |

A monthly partition in this example is very large in terms of logical payload. Splitting by hour can be a starting point for load testing, though you still must evaluate actual distribution, product limits, and read patterns. Do not treat a fixed MB threshold as a universal "Cassandra standard" for all systems.

### Is a Smaller Bucket Always Better?

No. If a dashboard needs to read the last 7 days:

- Daily buckets: typically need **7–8 buckets** depending on time boundaries.
- Hourly buckets: may need **168–169 buckets**.
- Minute buckets: may need over **10,000 buckets**.

Overly small buckets reduce partition size but increase request count, metadata, pagination complexity, and the number of result streams to merge. The challenge is finding a **width small enough to bound size/hotness, yet large enough that common queries touch few buckets**.

## 5. Designing a Daily-Bucketed Cassandra Table

Suppose an IoT system needs to retrieve a device's measurements over a time range. A table can be designed as:

~~~sql
CREATE TABLE readings_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    measured_at timestamp,
    reading_id timeuuid,
    temperature_c double,
    humidity_percent double,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        measured_at,
        reading_id
    )
) WITH CLUSTERING ORDER BY (
    measured_at DESC,
    reading_id DESC
);
~~~

Component breakdown:

| Component | Role |
| --- | --- |
| `tenant_id` | Bounds data ownership domain by tenant in the application |
| `device_id` | Groups data by a device with a stable ID |
| `bucket_day` | Caps a partition's historical span to one day |
| `measured_at` | Clustering column for chronological reads within the partition |
| `reading_id` | Distinguishes measurements that may share a timestamp |
| `temperature_c`, `humidity_percent` | Payload |

The nested parentheses in `PRIMARY KEY ((tenant_id, device_id, bucket_day), measured_at, reading_id)` are meaningful: **the three columns inside the inner parentheses form a composite partition key**. Columns after the inner parentheses are clustering columns. Ignoring this distinction easily leads to misunderstandings about which columns must be known to locate a partition.

### Writing Data to the Corresponding Bucket

The application receives a measurement:

~~~json
{
  "tenantId": "T17",
  "deviceId": "sensor-17",
  "measuredAt": "2026-11-14T10:15:23Z",
  "readingId": "client-generated-timeuuid",
  "temperatureC": 28.4,
  "humidityPercent": 70.2
}
~~~

The application derives `bucket_day = 2026-11-14` from the **UTC date of `measuredAt`**, then writes:

~~~sql
INSERT INTO readings_by_device_day (
    tenant_id,
    device_id,
    bucket_day,
    measured_at,
    reading_id,
    temperature_c,
    humidity_percent
) VALUES (
    'T17',
    'sensor-17',
    '2026-11-14',
    '2026-11-14T10:15:23Z',
    123e4567-e89b-11d3-a456-426614174000,
    28.4,
    70.2
);
~~~

`reading_id` here is a time-based UUID illustrating a `timeuuid` column. In real applications, generate valid, unique IDs per ingestion rules; do not reuse a sample ID across multiple measurements. If a source resends the same measurement after a timeout, define a **deduplication/idempotency** policy and use a corresponding stable identifier.

### Querying a Single Day

When a screen needs measurements for a device between 10:00 and 11:00 UTC:

~~~sql
SELECT measured_at, reading_id, temperature_c, humidity_percent
FROM readings_by_device_day
WHERE tenant_id = 'T17'
  AND device_id = 'sensor-17'
  AND bucket_day = '2026-11-14'
  AND measured_at >= '2026-11-14T10:00:00Z'
  AND measured_at <  '2026-11-14T11:00:00Z'
LIMIT 100;
~~~

The query supplies the full **partition key** to pinpoint a partition, then applies a `measured_at` range on the clustering columns. Because the table is ordered by `measured_at DESC`, it suits reading the newest data within the partition.

The condition `measured_at < end` creates a **half-open interval** `[start, end)`, ensuring two adjacent time windows do not both capture a measurement right on the boundary. This convention must be kept consistent across the entire API.

**Key takeaway:** filtering only by `measured_at` while omitting `bucket_day` does not automatically enable Cassandra to find all partitions holding data in that timeframe. The application must know the relevant buckets or use a different access structure.

## 6. Reading Multiple Buckets: Correctness and Fan-Out Cost

Suppose a user requests the **last 90 minutes** at `2026-11-14T00:30:00Z`. The read interval is:

~~~text
start = 2026-11-13T23:00:00Z
end   = 2026-11-14T00:30:00Z

Daily buckets:
  2026-11-13  → read 23:00–24:00
  2026-11-14  → read 00:00–00:30
~~~

Two different partitions must be read, then results are **merged and sorted** by `measured_at`. Querying only `bucket_day = '2026-11-14'` would miss all pre-midnight data.

The application algorithm can be described as:

~~~text
readReadings(tenantId, deviceId, start, end):
  1. Normalize start/end to UTC, using [start, end).
  2. Determine the list of day buckets intersecting the range.
  3. For each bucket:
       - Query with full tenantId + deviceId + bucket_day.
       - Restrict measured_at to the intersection of the bucket and [start, end).
       - Read page by page to avoid loading all history into memory.
  4. Merge results across buckets.
  5. Sort by measured_at DESC, reading_id DESC.
  6. Return a page of results along with continuation state if more data exists.
~~~

In a system with many partitions, cap concurrent requests to avoid load spikes. For multi-bucket queries, **pagination is not just a single query's CQL paging state**: the API may need to track progress per bucket, last sort value, result limit, and merge behavior when new data arrives.

### Subtlety When Fetching the "20 Newest Events"

Suppose each bucket is already sorted descending. To get the **20 newest events across the entire range**, you should not simply take 20 from an older bucket and append to a newer bucket while skipping timestamp comparisons across sources. You must pick the top 20 across the already-sorted result streams, with a tie-breaker rule when timestamps match (such as `reading_id`).

If the newest bucket already yields 20 results, querying older buckets is sometimes unnecessary for top 20. However, that only holds when time boundaries and ordering between buckets guarantee no measurement in an older bucket is newer than those already fetched; with skewed/non-standard event times, that assumption must be re-verified.

### Buckets Are Not a Cross-Time Transaction Snapshot

When querying multiple partitions, a late-arriving event or data updated mid-scan can cause consecutive pages not to reflect the exact same point in time. Clarify the requirements:

- Does a real-time dashboard accept results changing between reads?
- Does a financial/audit report require a frozen snapshot at a cutoff?
- Does the API use a **watermark** and record "up to what timestamp complete data has been received"?

You cannot assume bucketing automatically provides a consistent snapshot across multiple partitions.

## 7. Domain Bucketing: Tenant, Project, Device, Customer

**Domain bucketing** partitions by a **natural business domain** or a group of domain attributes. For example:

~~~text
(tenant_id, device_id)
(tenant_id, project_id)
(customer_id, order_group)
(region_id, site_id)
~~~

Instead of putting every event of every tenant into one group, each tenant/project/device gets its own scope.

### Comparing Plausible Partition Keys

A system managing millions of devices across many customers might weigh:

| Partition Key | Advantage | Potential Issue |
| --- | --- | --- |
| `tenant_id` | Easy to locate data within a tenant | Large tenants hold too many devices and history; prone to giant partitions |
| `device_id` | Groups by device | Must guarantee globally unique IDs; device history still grows unbounded |
| `(tenant_id, device_id)` | Separates devices by tenant | Each device's history still grows forever |
| `(tenant_id, bucket_day)` | Splits tenants by day | Very large tenants can still create hot/large daily partitions |
| `(tenant_id, device_id, bucket_day)` | Bounds per device, per day | Tenant-wide/day queries must read many partitions |

No single key is best for every query. If screens always select **one device**, grouping by `tenant_id + device_id` is natural. If screens primarily need **aggregates across all devices of a tenant by day**, reading individual device partitions may be too expensive; consider a separate **tenant–day read/aggregation table**.

### Domain Keys Must Be Defined Stably Enough

For example, partitioning by `region_name` can cause trouble when a region is renamed or a store moves to another management region. If a partition key contains a mutable value, migrating an entity to a new domain typically requires **writing data under the new key and cleaning up data under the old key**, along with all referencing locations.

Domain identifiers like `tenant_id`, `project_id`, and `device_id` should follow stable rules. Mutable business attributes (order status, display name, dynamic category) may need separate read models rather than serving as the partition key of canonical data.

## 8. Combining Domain and Time Bucketing

In practice, designs often need both dimensions. For example:

~~~text
Partition key = (tenant_id, device_id, bucket_day)

Clustering = measured_at DESC, reading_id DESC
~~~

This serves the question **"On day D, what are the measurements of device X belonging to tenant Y?"** very well.

For example, in an order-processing system, you might choose:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_month text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Here `bucket_month` is a `YYYY-MM` string consistently generated by the application, such as `2026-11`. This is an illustrative data-organization example; real systems might use numeric types or more suitable time structures.

Reading November orders for a specific customer:

~~~sql
SELECT created_at, order_id, status, total_vnd
FROM orders_by_customer_month
WHERE tenant_id = 'T17'
  AND customer_id = 'C42'
  AND bucket_month = '2026-11'
LIMIT 50;
~~~

However, the question **"all `PAID` orders across the entire tenant today"** is a different access pattern. A customer/month table does not answer it well natively when `customer_id` is unknown. You may need:

- A dedicated **read model** by tenant and day/status, with bounded partition sizes.
- A daily aggregation table if only counts or revenue totals are needed rather than every order.
- A suitable search/analytics system if flexible multi-attribute filtering is required.

In a query-oriented wide-column model, maintaining **multiple representations for different access patterns** can be a sound choice, provided synchronization costs and protection of the authoritative data source are accounted for.

## 9. Choosing Bucket Size from Real Workloads

Choosing between a day or an hour should be grounded in measured data or explicitly documented assumptions.

### Step 1 — Identify the Domain Group First

For example, the event volume of **one device**—do not take the fleet-wide total and divide by device count if the distribution is heavily skewed. An industrial machine might send 100 records/second, while a battery sensor sends one record every 10 minutes.

Looking only at averages misses the groups that create hot partitions. Examine the **p95/p99 of records per group**, along with the largest or fastest-writing groups.

### Step 2 — Calculate Row Count and Volume per Interval

Take `record_rate × bucket_duration` to estimate row count, then multiply by average row size to estimate payload. Add headroom for **traffic peaks**, varying payload sizes, clustering metadata, tombstones, and overhead.

If load varies by hour, compute:

~~~text
Rows in bucket =
  actual or projected records entering that bucket

Not necessarily =
  annual average rate × seconds in bucket
~~~

### Step 3 — Identify Common Read Ranges

For example:

| Query | Frequency | Typical Read Scope | Impact Hint |
| --- | --- | --- | --- |
| Last 15 minutes of one device | Very high | One device, 15 minutes | Hourly buckets can help bound partitions |
| 24-hour chart of one device | High | One device, one day | Daily buckets reduce fan-out but can get large |
| 90-day history | Low | Many buckets | Needs pagination, downsampling, or summary tables |
| Alerts by site | Medium | Many devices in a site | Read fan-out may be large; consider site-keyed index/projection |
| Total measurements by tenant/day | Periodic | Many devices | A tenant–day summary table may fit better |

### Step 4 — Evaluate Bucket Count and Query Latency

Suppose each query must read `k` buckets, each returning multiple pages. Total cost is driven by:

- Request count and network round trips.
- Bounded concurrency.
- Data volume read per bucket.
- Number of nodes and partitions touched.
- Merge, sort, deduplication, and pagination overhead.

Optimizing solely for partition size can lead to too many tiny queries. Optimizing solely for query count can produce oversized partitions. Both sides must be **measured together**.

### Step 5 — Define Verification Targets

Instead of saying "partitions under X MB are always fine," define workload-specific targets, such as:

~~~text
Workload: Read last 15 minutes of one sensor
Target latency: p95 <= 100 ms (illustrative target)
Expected peak write rate: 100 events/s per heavy sensor
Query result size: max 1,000 points per API page
Bucket candidates: hour, 6 hours, day
Measurements:
  - actual partition size distribution
  - read/write p95 and p99 latency
  - partitions touched per query
  - coordinator and storage-node load
  - tombstone scans and compaction pressure
~~~

The **100 ms** figure is a hypothetical target illustrating how to write requirements, not a Cassandra guarantee or benchmark.

## 10. Timezones and Bucket Boundaries: Small Bugs Can Lose Data

**An event must always map to the same bucket under the same rule**, regardless of client, display timezone, or where the event is processed.

Suppose an event occurs at `2026-11-14T00:30:00+07:00`. That is `2026-11-13T17:30:00Z` in UTC. If the application uses **UTC day buckets**, this event belongs to `2026-11-13`, not `2026-11-14`.

Two different rules produce divergence:

~~~text
Writer computes bucket in Vietnam local time:
  2026-11-14T00:30:00+07:00 → day 2026-11-14

Reader computes bucket in UTC:
  2026-11-13T17:30:00Z      → day 2026-11-13

Result: reader may query the wrong partition.
~~~

### Practical Rules

1. **Store timestamps with clear semantics.** Use UTC for absolute instants and convert to local time only for display or when business logic requires it.
2. **Compute buckets with the exact same function/rule** across all writers, readers, backfill jobs, and consumers.
3. **Distinguish event time from ingestion time.** Late-arriving data must have a consistent bucketing policy.
4. **Use half-open intervals `[start, end)`** when defining windows; data at exact `end` belongs to the next interval.
5. **Define Daylight Saving Time handling** if bucketing by local calendar in DST regions; a local calendar day is not always 24 hours long.
6. **Version bucket rules if they change.** Switching from UTC to local time or from day to hour may require migrating historical data.

If the business requirement genuinely calls for **reporting by local business day**, the application may need a dedicated field or projection using the local calendar. Do not silently change the partition bucket of canonical data based on each viewer's display timezone.

## 11. Late-Arriving, Out-of-Order, and Retried Data

Event ingestion systems rarely receive data in strict chronological order. A device may go offline for two hours and resend old readings, or the network may duplicate a record.

Suppose:

~~~text
measured_at = 2026-11-13T23:55:00Z
received_at = 2026-11-14T02:00:00Z
~~~

If designed to **bucket by measurement/event time**, this record must still land in `2026-11-13`, even though received on the 14th. Consequences include:

- Writers must be able to compute and write into historical buckets.
- Readers or aggregation jobs need to handle late arrivals; an earlier day-13 report may need updating.
- If a job consumes only "today's bucket," it can miss late-arriving older data.
- Retention policies must account for the maximum acceptable lateness.

If choosing to **bucket by ingestion time**, the system writes the event into day 14's bucket, but queries by `measured_at` for day 13 may have to check late-arrival buckets on subsequent days as well. That alters the query model.

### Event Time or Ingestion Time?

| Bucketing Choice | Benefit | Trade-off |
| --- | --- | --- |
| By **event time** | Historical queries by occurrence time map easily to buckets | Late data may write back into older buckets |
| By **ingestion time** | Easy to bound writes by system intake time | Queries by occurrence time may need to scan additional ingestion ranges |
| Both dimensions via two read models | Supports multiple needs | Increases derived data and sync cost |

Explicitly publish `eventTime` and `ingestedAt` in the data contract. Do not use a generic `timestamp` name and let each service interpret it differently.

### Retries and Idempotency

In Cassandra, the same **full primary key** points to the same logical row. If an application resends a record with the exact same partition and clustering keys, the write can update the same row rather than creating a new one. However, this prevents duplicate records only if:

- The writer computes the **same bucket** for the same event.
- The event has a **stable identifier**, not generating a new `reading_id` on every retry.
- Update policies, write timestamps, and payloads do not produce wrong values when resent.

For systems needing exact occurrence counts, distinguish **a resent event** from **two genuinely distinct events** sharing the same measurement timestamp.

## 12. When Time Buckets Are Still Too Hot: Adding Shards

A few devices may emit so much data that **one device in one hour** still creates a hotspot. You can add `shard_id` to the partition key:

~~~text
partition_key =
  (tenant_id, device_id, bucket_hour, shard_id)

shard_id = stableHash(reading_id) modulo shard_count
~~~

Example with 8 shards:

~~~text
sensor-17 / 2026-11-14T10 / shard 0
sensor-17 / 2026-11-14T10 / shard 1
sensor-17 / 2026-11-14T10 / shard 2
...
sensor-17 / 2026-11-14T10 / shard 7
~~~

Writes are distributed across multiple partitions, yet **reading a complete hour for one device** must inspect all shards 0 through 7 and merge the results.

Trade-offs:

| Benefit | Cost |
| --- | --- |
| Reduces write concentration on a single partition | Increases the number of partitions that must be read |
| Reduces row count per partition | Requires a stable, consistent shard selection algorithm |
| Scales workloads for ultra-hot groups | Adds merge, pagination, and fan-out handling logic |

### Do Not Change Shard Count Arbitrarily

If `shard_id = hash(id) mod 8` today and next month changes to `mod 16`, the same ID can map to a different shard. This breaks reading historical data, retries, deduplication, and migrations.

A design must state the **shard policy version** and **applicable time range**. For instance, specify that buckets starting in the new month use 16 shards, while older buckets continue to be read with 8 shards. If data must be moved, plan backfill/dual-read and completion verification.

### Does Hashing by Entity Key Help Split Load?

If you hash `device_id` to compute a shard while the query targets **one device**, every event for that device still lands in the **same shard**. To split an ultra-hot event stream across multiple partitions, choose a hash input that varies across events (such as `reading_id`) while remaining deterministically reproducible on retries.

Conversely, if load is already evenly spread across many devices, adding artificial shards may only add complexity without meaningful benefit.

## 13. Data Expiration, Tombstones, and Compaction

Time-series data typically has retention policies: 30 days for granular readings, one year for hourly reports, or many years for audit events. Bucket design must pair with **TTL**, deletion, downsampling, and compaction policies.

In Cassandra, **TTL** can be set on data at write time; expired data generally involves **tombstones** and later compaction to reclaim physical space. Distinguish:

- **When the event occurred**.
- **When the application wrote the data**.
- **When TTL is computed and starts** under the write operation's semantics.
- **When data disappears from query results** and when physical storage is reclaimed.

For instance, an event from 20 days ago arrives today. If a 30-day TTL is set **from write time**, it can persist for another 30 days from today, making its total lifetime relative to `event_time` longer than 30 days.

If the requirement is "retain for 30 days from event occurrence," the application must compute the **remaining lifetime** at write time or use a suitable retention mechanism, while also deciding what to do if an event is already expired upon arrival.

### Daily Partitioning Does Not Automatically Delete Old Days

Having `bucket_day` identifies historical data by range, but **does not make old buckets vanish on their own**. Retention policies must be implemented via mechanisms supported by the DBMS; bulk deletion via many delete statements can generate heavy tombstones and hurt queries.

For time-series workloads in Cassandra, **TimeWindowCompactionStrategy (TWCS)** is an option to consider, especially when data lifecycles and TTLs align with time windows. However, TWCS does not replace partition key or retention design, and late-arriving records, out-of-window updates, or heterogeneous TTLs can complicate compaction behavior.

**Key point:** never promise that "one bucket per day makes deleting a whole day instant" without matching deletion/compaction mechanics and verifying DBMS guarantees. Nor should TTL replace legal or audit retention requirements where business rules mandate preservation.

## 14. Changing Bucket Rules Is a Data Migration

Suppose a system starts with `(tenant_id, device_id, bucket_day)`, then finds partitions for high-load devices growing too large and wants to switch to `bucket_hour`.

You cannot simply change the writer formula and expect old readers to read everything seamlessly:

~~~text
Before:
  sensor-17 / day=2026-11-13
  sensor-17 / day=2026-11-14

After:
  sensor-17 / hour=2026-11-14T09
  sensor-17 / hour=2026-11-14T10
  sensor-17 / hour=2026-11-14T11
~~~

Changing components of the **primary key** usually requires a new table/structure or a proper data migration plan; do not assume you can update rows' primary keys in place while preserving all access semantics.

A possible migration sequence:

1. **Define the new schema version:** e.g., `readings_by_device_hour` with hourly partition keys.
2. **Deploy readers able to query both old and new schemas** based on an announced cutover timestamp or version rule.
3. **Switch writers** to the new structure under controlled rollout; if dual-writing during transition, handle partial-write failures.
4. **Backfill** historical data if the new structure is required to serve all queries.
5. **Reconcile** record counts/identifiers, field values, time ranges, and query correctness.
6. **Decommission the old structure** once verified that no consumers or required data remain.

Backfills must not blindly overwrite newer records or recreate events under different IDs. Changing buckets can also entail changes to retention, read models, pagination, and operations.

## 15. Easy-to-Make Design Mistakes

| Mistake | Consequence | Mindset Fix |
| --- | --- | --- |
| Using `tenant_id` as the entire partition key for continuously growing data | One large tenant creates a massive partition | Split by child entity and/or appropriate time intervals |
| Splitting by day, yet all devices share a single `day` partition | Daily partition still gets hot/large | Include the appropriate domain key in the partition key |
| Splitting by hour for sparse data when queries often span a full year | Thousands of buckets must be read | Use wider buckets or summary tables |
| Sizing buckets solely from cluster-wide averages | Misses spiky tenants/devices | Estimate and measure distributions per group |
| Writer computes day in local time, reader computes day in UTC | Reads wrong bucket, misses results | Use consistent time conventions and interval boundaries |
| Reading only today's bucket for "last 90 minutes" | Drops data across midnight | Enumerate every bucket intersecting the range |
| Switching from day to hour without supporting old data | Readers miss history | Explicit migration and versioning |
| Generating a new event ID on every retry | Creates duplicate records | Keep event identifiers stable |
| Treating TTL as instant physical cleanup | Wrong capacity, tombstone, and read-cost forecasts | Understand DBMS TTL/compaction semantics |
| Adding many shards to every data group | Unnecessary fan-out and operational complexity | Shard only after identifying hot partitions |
| Using `ALLOW FILTERING` to "fix" queries missing the partition key | Broad scans and unpredictable latency under load | Design tables/indexes/read models around queries |
| Bucketing by mutable business status | Status changes require moving/syncing data | Use stable keys or dedicated projections |

## 16. Synthesis Scenario: Cold-Chain Warehouse Monitoring System

An enterprise has multiple tenants. Each tenant has multiple warehouses; each warehouse has hundreds of sensors. The system needs to:

- View the **last 15 minutes of a sensor** with low latency.
- View a **24-hour chart of a sensor**.
- Compute the **hourly maximum temperature across an entire warehouse**.
- Retain granular readings for a bounded period.
- Ingest delayed readings when sensors lose connectivity.

### 16.1. Choosing a Base Readings Table

You can evaluate:

~~~text
readings_by_sensor_hour
  partition key = (tenant_id, sensor_id, bucket_hour)
  clustering = (measured_at DESC, reading_id DESC)
  payload = temperature, humidity, metadata
~~~

The 15-minute read path typically touches only one or two hourly buckets; a 24-hour query touches roughly 24–25 buckets (depending on start and end times). Latency viability must be load-tested with realistic measurement counts and sensor counts.

If per-sensor rates are low and 24-hour queries dominate, daily buckets can reduce partitions read. If a subset of sensors is unusually hot, hourly buckets or secondary sharding may fit better.

### 16.2. A Warehouse–Hour Aggregation Table

The requirement "hourly maximum temperature across an entire warehouse" should not necessarily scan every sensor and every reading for that hour on every dashboard refresh. You can build a **projection**:

~~~text
warehouse_hourly_temperature
  key: tenant_id + warehouse_id + hour
  value: minTemp, maxTemp, avgTemp, sampleCount, computedAt
~~~

The projection is computed from source readings via a designed update stream. When late-arriving readings show up, the aggregator needs a way to adjust the corresponding hourly result or a watermark-based finalization rule.

Because this is **derived data**, you must know the authoritative source, update lag, idempotency, and reconciliation strategy.

### 16.3. Bounded Historical Reads

An API may expose:

~~~text
GET /sensors/S17/readings?from=...&to=...&limit=500
~~~

The application should:

1. Verify authorization to access the sensor belonging to the tenant.
2. Bound `from/to` according to retention and maximum API window policies.
3. Determine the hourly buckets intersecting the range.
4. Cap concurrency and read batch sizes.
5. Merge, sort, and paginate using an appropriate cursor.
6. Clearly indicate if data is still updating or has expired.

Putting `tenant_id` in the partition key aids data organization, **not replacing authorization checks**. Never trust a client-supplied tenant ID without verification.

## 17. Analytical Exercises

### Exercise 1 — Choosing Day or Hour

A device emits 2 records/minute, each roughly 300 bytes. The dashboard usually reads the last 7 days, and occasionally 30 days. How many buckets would an hourly-bucket design produce for a 7-day query? Should daily buckets be evaluated?

**Hint:** 7 days × 24 hours = 168 hours, plus boundary buckets if the range is not hour-aligned. Per-device rate is quite low, so daily buckets should be evaluated to reduce fan-out, then checked against actual volume and row-count estimates.

### Exercise 2 — Choosing a Domain Key

A tenant has 200,000 devices. Why might partition key `(tenant_id, bucket_day)` be insufficient, even though it splits by day?

**Hint:** all records from all devices in that tenant on the same day still land in a single partition. Splitting by `device_id` or device group may be necessary depending on primary queries.

### Exercise 3 — Late-Arriving Event

An event has `occurred_at = 2026-11-13T23:55:00Z` but is received at `2026-11-14T02:00:00Z`. If bucketing by **UTC event time**, which bucket must the event be written to? How must an already-computed day-13 report handle this?

**Hint:** the event belongs to day 13's bucket; reports/readers need a mechanism to update results when late data arrives or an explicit window-closing policy.

### Exercise 4 — An Overly Hot Device

One device writes 100,000 events in one minute, while other devices write only a few. Does adding `shard_id = hash(device_id) mod 8` distribute the hot device's traffic?

**Hint:** no, because `device_id` is constant, all events from that device still map to the same shard. You must pick a hash component that varies per event if you genuinely need to split a single device's load, and accept the cost of reading all relevant shards.

### Exercise 5 — Querying Across Month Boundaries

Table `orders_by_customer_month` is partitioned by `(tenant_id, customer_id, bucket_month)`. An API needs the 50 most recent orders for a customer on the first day of December. Why might it have to query November as well? When can it stop reading older months?

**Hint:** December may not yet have 50 orders. It must continue walking prior monthly buckets in order and stop once enough results are gathered, historical retention is reached, or no matching data remains, using proper pagination and sorting.

### Exercise 6 — TTL for Delayed Data

Requirement: "Readings must be kept for only 30 days from `measured_at`." A 25-day-old record arrives today. If the application sets a 30-day TTL from write time, is the requirement satisfied?

**Hint:** no; the record could persist for roughly 55 days from measurement time. You must calculate the remaining TTL or use another appropriate retention policy.

## 18. Sample Bucket Design Specification

A short data contract for a per-device, hourly table might read:

~~~yaml
dataset: sensor_readings
dbmsExample: Apache Cassandra
sourceOfTruth: Sensor ingestion service
partitionKey:
  - tenant_id
  - device_id
  - bucket_hour
clustering:
  - measured_at DESC
  - reading_id DESC
bucket:
  unit: hour
  timezone: UTC
  derivedFrom: measured_at
  intervalConvention: "[start, end)"
idempotency:
  stableId: reading_id
readPatterns:
  - "Read last 15 minutes of one sensor"
  - "Read last 24 hours of one sensor"
retention:
  requirement: "Policy defined relative to measured_at"
  implementation: "Must account for late arrivals and DBMS TTL semantics"
consumer:
  maxFanout: "Defined per API and observed in production"
  pagination: "Merge per-bucket ordered pages"
monitoring:
  - partition_size_distribution
  - hot_partition_throughput
  - query_fanout
  - read_write_p95_p99
  - tombstone_and_compaction_pressure
schemaMigration:
  strategy: "Version bucket policy and support old/new readers"
~~~

This is only an **illustrative specification so the engineering team agrees on data usage**, not an executable Cassandra configuration. Specific limits, retention rules, key types, and monitoring mechanisms must be established for the actual deployment.

## 19. Takeaways

**Time bucketing** caps the number of records belonging to a time interval. **Domain bucketing** narrows the entity group sharing a partition. **Combining both** typically yields better-bounded partitions for continuously growing data in the wide-column model.

When deciding partition keys and buckets, answer in order:

1. **Which keys are known to the most important queries?** Cassandra needs the full partition key to directly access a partition as designed.
2. **How large and hot can a partition get?** Estimate per **single domain group**, peak load, row count, and volume, then measure the real distribution.
3. **How many buckets does one query touch?** Overly small buckets cause fan-out; overly wide buckets cause large partitions.
4. **Is bucket calculation consistent?** Especially regarding UTC, late-arriving data, and interval boundaries.
5. **Is a separate read model needed for another query pattern?** Per-device queries and tenant/site aggregations should generally be evaluated separately.
6. **How do retention, compaction, and migration work?** Never assume buckets auto-delete, TTL alone solves historical alignment, or key changes require no data migration.

A successful design yields **partitions with predictable, controllable size and load, while keeping the number of partitions read aligned with real queries**. That is the purpose of time bucketing and domain bucketing in the wide-column model.
