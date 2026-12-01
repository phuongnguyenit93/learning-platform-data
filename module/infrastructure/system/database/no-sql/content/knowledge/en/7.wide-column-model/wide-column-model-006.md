# Oversized Partitions, Tiny Partitions, and Hotspots

## 1. Why Do Partition Size and Load Determine Wide-Column Design Quality?

In **wide-column** NoSQL databases, key organization largely dictates how data is distributed, sorted, and queried. With a poor key design, even a multi-node cluster can run slowly because one slice of data is too large, data is fragmented into too many tiny pieces, or one region is accessed disproportionately.

Three issues to distinguish:

- **Oversized partition:** a single partition key collects too many rows or too much data; reads, writes, compaction/merging, replication, and repair become expensive.
- **Excessively small / tiny partitions:** data is split into too many tiny units relative to the access pattern; metadata, lookup, and cross-partition query costs rise.
- **Hot partition / hotspot:** a partition, key range, replica, or node handles a disproportionate share of requests, even when its storage size is small.

**Size and hotness are two independent axes.** A multi-GB partition that is rarely read can cause repair difficulties without creating immediate high request load; a few-MB partition receiving tens of thousands of writes per second can be a dangerous hotspot.

This lesson uses **Apache Cassandra and CQL** as a concrete example of a wide-column system distributing via partition key tokens, while also noting key differences for systems using **ordered key ranges** such as Apache HBase or Google Cloud Bigtable. Exact thresholds, tools, and guarantees depend on the specific version, configuration, and service in use.

## 2. Foundation: Partition Key vs. Clustering Key

Consider a table storing device measurements:

~~~sql
CREATE TABLE measurements_by_device (
    device_id text,
    measured_at timestamp,
    measurement_id uuid,
    temperature_c double,
    PRIMARY KEY ((device_id), measured_at, measurement_id)
) WITH CLUSTERING ORDER BY (measured_at DESC, measurement_id DESC);
~~~

In the CQL model:

- **Partition key:** `device_id`, inside the parentheses `((device_id))`. Rows sharing the same `device_id` belong to the same **logical partition** of the table.
- **Clustering columns:** `measured_at` and `measurement_id`. Rows within the same partition are sorted by these columns in declared order.
- **Regular column:** `temperature_c`, storing the measurement value.

Sample data:

| device_id | measured_at | measurement_id | temperature_c |
|---|---|---|---:|
| sensor-01 | 2026-11-14T09:00:02Z | id-b | 29.2 |
| sensor-01 | 2026-11-14T09:00:01Z | id-a | 29.1 |
| sensor-02 | 2026-11-14T09:00:01Z | id-c | 30.1 |

The two rows for `sensor-01` belong to **one partition** because they share the same partition key; `sensor-02` belongs to a different partition. Clustering columns enable locating and sorting data within a partition's scope.

~~~text
Table measurements_by_device

Partition key = sensor-01
  ├── (09:00:02, id-b) -> 29.2
  ├── (09:00:01, id-a) -> 29.1
  └── ... continues growing over time

Partition key = sensor-02
  └── (09:00:01, id-c) -> 30.1
~~~

In Cassandra, a **token** is computed from the partition key to identify the replicas responsible for storing data under the replication strategy; a logical partition can exist across multiple replicas and span multiple SSTables on disk. Do not imagine a partition is always a single physical file.

Core lesson point: **changing clustering keys does not automatically split one partition into multiple partitions**. Using only `device_id` as the partition key means millions of timestamps for that same device still pile into one logical partition.

### 2.1. Distinguishing Partition from Shard, Replica, and Node

| Concept | Function | What to Remember |
|---|---|---|
| Logical partition | Set of rows sharing a partition key value | Primary unit of querying/ordering in CQL |
| Token/range | Space used to map data onto nodes | Exact mechanism depends on DBMS, partitioner, and configuration |
| Replica | Copy of data across nodes per replication policy | Improves durability/availability, also adds write and storage cost |
| Node | Machine/process storing and serving many partitions | A node can run hot even without a single huge partition |
| Clustering row | Row inside a partition | Row count and row size affect partition size |

In Cassandra, the same partition can be stored across multiple replicas. Do not count each replica as a new logical partition when evaluating row counts per partition key.

### 2.2. Wide-Column Systems Do Not All Distribute Data the Same Way

In **Cassandra**, the partition key is typically hashed into a token and distributed across the token ring; clustering keys are ordered within the partition. Therefore, an increasing timestamp in a **clustering column** across many different partitions does not automatically funnel all writes onto one node.

In systems that **order row keys lexicographically by range**, such as HBase or Bigtable, consecutive keys can fall into the same region/tablet. If the row key starts with the current timestamp and writes increase monotonically, the newest key range can become a hotspot.

Thus, the claim "time-ordered keys cause hotspots" prompts the follow-up question: **does the DBMS distribute by hash or by range, and is the timestamp in the partition key or clustering key?**

## 3. Oversized Partitions: Symptoms and Causes

### 3.1. A Key Accumulating Data Without Bounds

With `measurements_by_device` above, all measurements of a device reside in a partition keyed by `device_id`. If the device emits continuously for years, the partition keeps growing regardless of whether the total number of devices in the system rises or falls.

Suppose a device writes **10 events per second**. In one day:

~~~text
10 events/second × 86,400 seconds = 864,000 events/day

Suppose each event takes roughly 350 bytes before
full storage overhead, indexes, and compression effects:

864,000 × 350 = 302,400,000 bytes
               ≈ 302.4 MB / day / device
~~~

Using `device_id` as the partition key without period splitting yields hundreds of MB of logical data for a single device in just one day in this example. After months, the partition can grow huge.

This is an **illustrative design calculation**, not an on-disk size forecast. Actual size depends on serialization, column counts, clustering keys, tombstones, compression, indexes, compaction, and DBMS version.

### 3.2. Where Do Large Partitions Cause Problems?

An oversized partition can lead to:

1. **Expensive reads and scans:** unbounded queries, wide range queries, or operations scanning many clustering rows may have to process large volumes of data.
2. **Higher tail latency:** certain queries hitting large partitions can become noticeably slower, degrading p95/p99 even when average load looks low.
3. **Memory and I/O pressure:** large volumes of data are read, processed, paginated, or filtered within a single partition.
4. **Compaction and tombstone costs:** deletes/TTLs and merging data across SSTables can increase load; large partitions make certain read patterns harder to control.
5. **Harder streaming, repair, and recovery:** huge data units and numerous versions/tombstones can make distribution, synchronization, and repair costly in time and resources.
6. **Concentrated write load:** if new data for the same partition is written continuously at high frequency, a large partition can also be a hotspot.

Not every read against a large partition must read the entire partition. CQL can query bounded clustering ranges. Still, **a design relying solely on reading a small slice while ignoring lifetime accumulated size carries operational risk**.

### 3.3. There Is No Single Absolute Size Limit for All Systems

Many Cassandra deployment guides recommend keeping partitions at a manageable size and warning when partitions swell. Yet a figure like "100 MB" can only serve as a **reference benchmark or warning threshold depending on version and workload**, not a hard universal limit across every Cassandra, HBase, or Bigtable deployment.

Set size targets based on:

- How large records are and how fast they grow.
- Whether query patterns usually scan part of a partition or the entire partition.
- Whether write load into individual partitions is high.
- Repair/streaming capacity, compaction, and acceptable recovery time.
- Limits published by the specific vendor or managed service.
- Testing with realistic data, replica counts, and configurations.

## 4. Tiny Partitions: Why "Split as Small as Possible" Is Wrong

One reaction to oversized partitions is stuffing more fields into the partition key until **every row becomes its own separate partition**:

~~~sql
CREATE TABLE measurements_too_fragmented (
    device_id text,
    measured_at timestamp,
    measurement_id uuid,
    temperature_c double,
    PRIMARY KEY ((device_id, measured_at, measurement_id))
);
~~~

If nearly every combination is unique, one day of a device emitting 864,000 events means **864,000 logical partitions** for that device alone.

### 4.1. Commonly Overlooked Costs

With too many tiny partitions:

- **Metadata and indexes:** each partition carries lookup overhead, index/metadata entries, Bloom filters, or equivalent engine structures.
- **Repeated lookups:** to view a device's history over a time range, the application may have to query thousands or millions of partitions unless another access structure exists.
- **Fan-out and network round trips:** querying across many partitions creates many internal/coordination tasks, raising latency and coordinator pressure.
- **Administrative overhead:** an extreme number of partitions can impact statistics, scans, backups, repairs, compaction, and query planning.
- **Loss of clustering benefits:** events of the same device no longer sit in a convenient clustering range to fetch "the 100 newest events."

However, **small partitions are not always bad**. A primary-key lookup table where each key holds one small profile, typically read one profile at a time, can fit very well. The problem arises when **partition count, query patterns, and lookup overhead** no longer align with requirements.

### 4.2. The Cost of "Many Small Partitions" Differs from "Many Small Rows"

A single partition can contain many small rows while still permitting clustering-range queries; whereas a table with the same total rows where each row is its own partition needs a completely different query strategy.

In wide-column design, do not count only **total rows**. Also watch:

- Logical partition count.
- Distribution of rows per partition.
- Average and maximum byte size per partition.
- How many partitions a single request queries.
- Ratio of continuously read partitions to rarely accessed partitions.

A system with 100 million small partitions can run smoothly if volume and queries are designed for single-key lookups. Conversely, even a few thousand partitions can perform poorly if every request must scan all of them.

## 5. Hotspots: Concentrated Load Even When Partitions Are Small

A **hot partition** is a partition bearing unusually high query or write load compared to the rest. A **hot node** is a node receiving load beyond its serving capacity; causes may include one or more hot partitions, uneven token distribution, insufficient resources, compaction, or skewed application traffic.

For example, a system has one million customers, yet nearly all traffic targets `tenantId = "super-tenant"`. If the partition key is just `tenantId`, most writes for that tenant concentrate on one logical partition and its replicas, regardless of how many nodes the cluster has.

### 5.1. Hotness Depends on Rate, Not Only Storage Size

Four cases can occur:

| Size | Traffic | Scenario | Primary Issue |
|---|---|---|---|
| Small | Low | Rarely accessed user profile | Normally fine |
| Large | Low | Historical log of a device rarely read | Harder to handle size, scans, repair, or retention |
| Small | High | Counter for a viral campaign | Contention/throughput bottleneck at the hot key |
| Large | High | Continuous event stream of a huge tenant | Combines size and load problems |

A small partition can turn hot within seconds if hundreds of thousands of clients update the same counter concurrently. Conversely, a multi-GB partition is not necessarily hot in terms of requests/second.

### 5.2. Common Causes

- **Low-cardinality partition key:** `status = "ACTIVE"`, `country = "VN"`, or `type = "CLICK"` typically has far too few distinct values when used alone.
- **One dominant tenant or device:** request/write volume on one key is thousands of times higher than others.
- **All writes pouring into the current bucket:** a partition by `tenantId#day` gets overloaded on a big-event day.
- **Range sharding with monotonic keys:** in HBase/Bigtable, row keys starting with a timestamp can direct almost all writes to the latest key region.
- **Writes concentrated on a single row/counter:** even with small data, the exact same key is updated constantly.
- **Unbounded queries:** a UI screen repeatedly fetches large row counts from the same partition.
- **Uneven distribution/infrastructure:** replicas, disks, or network on a few nodes are already overloaded, slowing down data hosted there.

### 5.3. Why Might Adding Nodes Not Solve It?

If a partition is served only by a specific set of replicas, adding nodes to the cluster does not automatically spread that partition's traffic evenly across all new nodes. The system can rebalance token/range ownership, yet **an overly hot key still has a bounded distribution scope** defined by the data model and consistency settings.

The fix usually requires adjusting the **partition key, bucketing, query path, or write architecture**, not merely adding more machines.

## 6. Seeing the Three Problems Visually

~~~mermaid
flowchart TD
  A["Partition key design"] --> B{"How are data and load distributed?"}
  B --> C["One key collects too many rows"]
  B --> D["Every row becomes a partition"]
  B --> E["One key receives most requests"]
  C --> C1["Oversized partition: huge storage footprint"]
  D --> D1["Tiny partitions: too many partitions, fan-out queries"]
  E --> E1["Hot partition: concentrated traffic"]
  C1 --> F["Design time-based bucketing/retention"]
  D1 --> G["Group by query and clustering keys"]
  E1 --> H["Spread load via diverse keys, hash buckets, or alternate write paths"]
~~~

The diagram shows common mitigation directions. An option like time bucketing can reduce partition size, yet if all traffic still pours into **the current bucket**, the hotspot remains unresolved. Hash bucketing can cool down writes, yet forces queries to read multiple buckets and merge.

## 7. Choosing a Partition Key from Access Patterns

Before creating a table, determine:

1. **What is the primary query?** Device events for a day, a customer's history, or all events of a tenant?
2. **Does the partition key have enough distinct values?** Are values spread fairly evenly, or do a few keys dominate traffic?
3. **Can growth per partition be bounded?** What volume do average and peak write rates multiplied by retention yield?
4. **What filtering/sorting do clustering keys support?** Need newest first, time ranges, or deterministic tie-breaking on identical timestamps?
5. **How many partitions will one request touch?** Can it query a single partition or must it fan out?
6. **When does data expire?** How do retention, TTL, and late-arriving data affect bucketing?
7. **Which consistency level and replication are used?** Read/write replica cost depends on acknowledgment requirements and specific configuration.

Do not pick a partition key by randomly grabbing a column named "ID." A high-cardinality key misaligned with queries can create huge numbers of tiny partitions and force the application to scan many locations.

## 8. Time Bucketing: Bounding Storage by Period

For time-ordered streams, a common design adds a **time bucket** to the partition key.

Instead of:

~~~text
Partition key = deviceId
Clustering    = measuredAt, measurementId
~~~

You can use:

~~~text
Partition key = (deviceId, eventDay)
Clustering    = measuredAt, measurementId
~~~

Each device gets a new partition per day. When retaining data for 90 days, you can estimate partition counts and daily sizes to choose an appropriate period.

### 8.1. Daily CQL Table Example

~~~sql
CREATE TABLE measurements_by_device_day (
    device_id text,
    event_day date,
    measured_at timestamp,
    measurement_id uuid,
    temperature_c double,
    PRIMARY KEY ((device_id, event_day), measured_at, measurement_id)
) WITH CLUSTERING ORDER BY (measured_at DESC, measurement_id DESC);
~~~

In this design:

- `(device_id, event_day)` is the **composite partition key**.
- One partition holds measurements for **one device on one day**.
- `measured_at` and `measurement_id` are clustering columns.
- `measurement_id` is a tie-breaker distinguishing rows with identical measurement timestamps, and must stay stable across retries if re-writing the same key.

Daily query example:

~~~sql
SELECT measured_at, measurement_id, temperature_c
FROM measurements_by_device_day
WHERE device_id = 'sensor-01'
  AND event_day = '2026-11-14'
ORDER BY measured_at DESC
LIMIT 100;
~~~

This query serves **one partition**; if fetching 7 days of data is required, the application must read the relevant days and merge results, or use another explicitly designed query model.

### 8.2. Choosing Hour, Day, or Month Buckets

A rough estimation method:

~~~text
rowsPerBucket = avgRowsPerSecond × secondsPerBucket

estimatedBytesPerBucket =
    rowsPerBucket × avgSerializedRowBytes + estimatedOverhead
~~~

At 10 events/second, 350 bytes/event:

| Bucket | Illustrative Event Count | Data at 350 bytes/row, excluding overhead |
|---|---:|---:|
| 1 minute | 600 | 0.21 MB |
| 1 hour | 36,000 | 12.6 MB |
| 1 day | 864,000 | 302.4 MB |
| 30 days | 25,920,000 | 9,072 MB |

When sizing buckets, use **peak load and actual device distributions**, not just averages. Normal devices writing once/minute alongside a special device writing 1,000 times/second can still produce a huge partition even with hourly buckets.

Do not treat 1-hour buckets as a universal default for every system. Overly short buckets inflate partition counts and cross-period query costs.

### 8.3. Time Buckets Reduce Size but Do Not Always Reduce Hotness

Suppose a sensor writes 50,000 events per second:

~~~text
(sensor-99, 2026-11-14T09) -> all writes from 09:00 to 09:59
~~~

An hourly partition exists for only one hour, yet **every write during that hour still hits one logical partition**. It can still be a hot partition.

When facing that case, consider adding hash bucketing or splitting the write source into multiple independent scopes.

## 9. Hash Bucketing / Salting: Splitting Load for Hot Keys

**Hash bucketing** adds a partitioning component derived from a deterministic hash value. For example:

~~~text
Partition key = (deviceId, eventDay, bucket)
bucket       = stableHash(measurementId) mod 16
Clustering   = measuredAt, measurementId
~~~

Measurements for the same device and day are spread across **16 logical partitions**. If IDs are well distributed, write traffic can spread more evenly.

### 9.1. CQL for Combined Day and Bucket Model

~~~sql
CREATE TABLE measurements_by_device_day_bucket (
    device_id text,
    event_day date,
    bucket tinyint,
    measured_at timestamp,
    measurement_id uuid,
    temperature_c double,
    PRIMARY KEY (
        (device_id, event_day, bucket),
        measured_at,
        measurement_id
    )
) WITH CLUSTERING ORDER BY (
    measured_at DESC,
    measurement_id DESC
);
~~~

With `bucket` ranging from 0 to 15, a query reading one bucket:

~~~sql
SELECT measured_at, measurement_id, temperature_c
FROM measurements_by_device_day_bucket
WHERE device_id = 'sensor-01'
  AND event_day = '2026-11-14'
  AND bucket = 3
  AND measured_at >= '2026-11-14T08:00:00Z'
  AND measured_at <  '2026-11-14T09:00:00Z'
LIMIT 100;
~~~

This query provides all partition key components and bounds a clustering range. To fetch **the 100 newest measurements across all 16 buckets**, the application cannot treat bucket 3's output as complete. It must read all relevant buckets and **merge by the key pair `(measured_at, measurement_id)`**, with a consistent cursor or pagination strategy across buckets.

### 9.2. Bucket Calculation Must Stay Stable Across Retries

Conceptual Java example:

~~~java
int bucketCount = 16;
int bucket = Math.floorMod(measurementId.hashCode(), bucketCount);
~~~

If `measurementId` is a stable identifier for the measurement, retrying the same measurement yields the same bucket. If each retry generates a fresh random ID, the measurement can land in another bucket and get duplicated.

In polyglot systems or across version upgrades, you must **specify a uniform hash algorithm and encoding**. Do not assume every programming language produces the same hash code for a UUID or string.

Another option is storing `bucket` as a determined attribute when the event is first received and passing it consistently across all subsequent operations.

### 9.3. The Price Paid for Hash Bucketing

- Each device-day creates more partitions, raising the system-wide partition count.
- "Newest" queries must fan out across multiple buckets and merge-sort results.
- Older data may use a different bucket count than newer data if the strategy evolves; the application must track rule versions.
- If one bucket becomes skewed due to the hash function or input data, hotspots can still occur.
- Picking a fresh random bucket per write destroys query determinism and undermines idempotency.

**Hash bucketing is a trade-off between write dispersion and read cost**. Add it when measured concentrated load or capacity projections demand it—not with large bucket counts by default.

## 10. Comparing Three Key Designs for the Same Problem

Suppose the primary query is "get the 100 newest measurements for a device."

| Design | Partition Key | Advantage | Potential Issue |
|---|---|---|---|
| A: unbucketed | `deviceId` | One partition to fetch device history | Unbounded partition growth; hot devices cause overload |
| B: daily | `(deviceId, eventDay)` | Bounds size per period, easy daily queries | Current day can still run hot; multi-day queries need merging |
| C: daily + bucket | `(deviceId, eventDay, bucket)` | Further splits traffic of hot devices | Read fan-out; extra metadata and result-merging cost |

Illustrative distribution example:

~~~text
A. Unbucketed:
sensor-01
  └── [massive events over many years]

B. Time bucket:
sensor-01#2026-11-13
sensor-01#2026-11-14
sensor-01#2026-11-15

C. Time + hash bucket:
sensor-01#2026-11-14#00
sensor-01#2026-11-14#01
...
sensor-01#2026-11-14#15
~~~

The finer you fragment, the better writes can distribute, but reading an ordered list across all fragments becomes more complex. Therefore, design **both read and write paths** before picking a key.

## 11. When Is the Bucket Count Too High or Too Low?

A system with 100,000 devices, one partition/day per device, can create roughly 100,000 new partitions per day if all are active. Adding 16 buckets **for every device** creates populated partitions depending on event distribution; for devices with enough data to touch all buckets, that can jump to 1.6 million partitions/day.

Meanwhile, most devices may emit only a few dozen measurements per day. For those devices, 16 buckets add negligible write benefit while making queries far more complicated.

Options to consider:

- Use **time bucketing only** for low- and medium-load devices.
- Design a **dedicated pattern for ultra-hot devices** if the product and application tolerate separate read/write paths.
- Choose **bucket count based on peak traffic** and acceptable fan-out, not merely how easy it is to number buckets.
- Cap the number of partitions read per request; use secondary query models if multiple access directions are needed.
- Define a **bucket-count migration policy**: changing from 4 to 16 does not automatically migrate older data to the new keys.

Do not count partitions purely from theoretical key combinations if many combinations remain empty. Instead, estimate **populated partitions** using the actual traffic distribution.

## 12. Hotspots in Range-Partitioned Systems: An Important Difference

In Cassandra, the partition key is normally hashed before token placement; an increasing timestamp key does not necessarily funnel every partition onto the "last node."

In HBase/Bigtable, row keys are sorted lexicographically and key ranges are assigned to regions/tablets. Example row keys:

~~~text
20261114T090000000Z#sensor-01
20261114T090000001Z#sensor-34
20261114T090000002Z#sensor-12
...
~~~

New keys with close timestamp prefixes continuously hit the tail end of the key space; the newest region can absorb nearly all write traffic.

Strategies in range-partitioned systems include:

- Placing **device/tenant ID** or a meaningful dispersing component ahead of the timestamp.
- Using a **hash prefix/salt** before the timestamp to split data across multiple ranges.
- Using **reverse timestamps** when newest-first scans are needed, while still evaluating range hotness.
- Designing row keys around **dominant queries**, not solely for sequential append convenience.
- Checking limits of the specific service: region/tablet counts, splitting, hotspots, and distribution rules of the active version.

Example row key with a hash prefix:

~~~text
03#sensor-01#20261114T090000000Z
11#sensor-34#20261114T090000001Z
07#sensor-12#20261114T090000002Z
~~~

Hash prefixes distribute load, though a cluster-wide chronological query must scan multiple ranges and merge results. Prefix count and derivation rules must remain stable and match how the DBMS manages region/tablet splits.

Do not mechanically apply Bigtable "row-key salting" to every Cassandra table: exact techniques and distribution mechanics can differ.

## 13. TTL, Tombstones, and Partition Size

For event data, retention often needs to be bounded with TTL. Example writing a measurement in Cassandra:

~~~sql
INSERT INTO measurements_by_device_day (
    device_id,
    event_day,
    measured_at,
    measurement_id,
    temperature_c
) VALUES (
    'sensor-01',
    '2026-11-14',
    '2026-11-14T09:00:02Z',
    11111111-1111-4111-8111-111111111111,
    29.2
) USING TTL 2592000;
~~~

`2592000` seconds equals **30 days**. In Cassandra, expired data is not necessarily removed from every SSTable the exact second it expires. Deletes and TTLs create expiration markers/tombstones that the system must safely process during compaction and repair.

### 13.1. TTL Does Not Turn an Unbounded Partition into a Good Design

A partition spanning years of data can still suffer tombstone costs and unpredictable queries before old records are purged. Keeping live rows in the same partition alongside continuous writes/deletes and late updates can degrade compaction efficiency.

Time bucketing gives clearer size and lifecycle boundaries, though TTL still must be configured and monitored properly.

### 13.2. Tombstones Affect the Read Path

When a query must scan past large numbers of deleted/expired entries to locate live rows, latency can climb and the DBMS may emit tombstone warnings per configuration.

Questions to inspect:

- Do delete patterns or TTLs create too many tombstones in the clustering range being scanned?
- Does the queried data range traverse expired historical slices?
- Does the compaction strategy match the time-series workload, TTL, and late-arrival profile?
- How are repairs and tombstone grace periods operated to avoid unintended resurrection of deleted data?

Cassandra offers different compaction strategies, among which **TimeWindowCompactionStrategy (TWCS)** is often considered for time-series data with matching TTLs and write patterns. However, TWCS carries its own assumptions/pitfalls around updates, timestamps, and late-arriving data; do not switch strategies merely because a table has a timestamp column.

### 13.3. Late-Arriving Data and Partition Periods

An offline device backfills measurements recorded last week. If `event_day` in the key comes from `measured_at`, those events are written into **last week's partition**, not today's ingestion partition.

This can suit queries by measurement time, yet affects:

- Old data arriving after a partition was expected to be largely immutable.
- TTL running from **write time** if applied at insert time, so "30 days from measurement time" retention must be handled explicitly.
- Time-window compaction behavior when affected by late data and write timestamps.
- Incorrect client clocks potentially placing events into unwanted past/future buckets.

Decide whether to partition by **event time** or **ingestion time** based on queries, clock reliability, and retention. Both timestamps may need to be kept in the payload.

## 14. Observe the Right Signals Before Changing the Design

Looking only at cluster-wide average CPU is insufficient. A few hot partitions can make specific requests very slow while aggregate resources still look underutilized.

### 14.1. Metrics to Watch

| Group | What to Look For | Meaning |
|---|---|---|
| Partition size | Mean, max, high percentiles, growth rate | Detects unbounded partitions or outliers |
| Rows per partition | Mean, max, distribution by tenant/device | Explains footprint and cardinality |
| Read/write latency | p50, p95, p99 per table, endpoint, and key group | Identifies user-facing impact |
| Throughput | Requests/sec by partition key, tenant, or node | Reveals skew and hot keys |
| Resource | CPU, disk I/O, network, heap, cache, compaction backlog | Pinpoints resource bottlenecks |
| Tombstones | Tombstone warnings/scans and affected queries | Reveals cost of reading expired/deleted data |
| SSTable/read path | SSTables touched/read, cache hits, query path | Identifies read amplification |
| Coordinator/fan-out | Partitions touched per request, timeouts, paging | Detects tiny-partition scatter-gather overhead |
| Replica/repair | Sync lag, repair failures, streaming, disk usage | Assesses sustainability during scaling or recovery |

Metric names and collection methods depend on the DBMS. In Cassandra, you can use node metrics, tracing, SSTable/partition statistics tools, and hot-query/hot-partition detection features depending on version or monitoring stack. Do not rely on one specific CLI command as a stable API across all releases.

### 14.2. Read Distributions Instead of Only Averages

Suppose 99% of partitions are 3 MB and 1% are 800 MB. The average may look acceptable, yet that 1% easily triggers incidents.

Likewise, 100,000 ops/sec total throughput might be spread evenly or have 80,000 ops concentrated on one tenant. Two systems with identical total throughput carry completely different hotspot risks.

Inspect **top partitions by size**, **top keys by access rate**, and **p99 latency tied to large keys/tenants**.

### 14.3. Measure Both Reads and Writes

A hash-bucket design may lower write p99 while raising read p99 due to fan-out and merging across buckets. Measure **reads, writes, deletes, backup/repair, and migrations together**, not just a single improved metric.

## 15. Workflow for Fixing Oversized Partitions

Suppose the system currently uses `PRIMARY KEY ((device_id), measured_at, measurement_id)`, and some devices have multi-GB partitions.

Step-by-step approach:

1. **Measure size and growth:** which devices produce the most data, and what are current write rates and retention?
2. **Review query patterns:** fetching latest, daily scans, event lookups, or multi-year historical analytics?
3. **Choose time buckets:** day or hour based on projected size of the largest device and partitions read per query.
4. **Check current-bucket hotness:** if write load remains concentrated, consider adding hash buckets.
5. **Design new query-specific tables:** Cassandra favors access-pattern-aligned tables; avoid expecting cheap ad-hoc cross-partition queries.
6. **Build a data migration plan:** backfill history, manage dual-read/dual-write transition cleanly, validate completeness, then shift traffic.
7. **Monitor after cutover:** p95/p99, new partition sizes, partitions per request, repair lag, and tombstones.

You cannot change the **partition key of existing data** simply by renaming a column and expecting automatic redistribution into the new layout. Typically, you must create a new table/model and run a controlled migration.

## 16. Workflow for Fixing Too Many Tiny Partitions

Suppose each event is its own partition and a "24-hour history of sensor-01" screen has to fetch huge numbers of keys.

Remediation steps:

1. Identify which queries fan out to many partitions and the average/peak partitions per request.
2. Identify the **natural grouping unit**: one device in an hour/day, one tenant in a period, or a bounded event group.
3. Group related rows under a **composite partition key**; use clustering columns for time ranges and ordering.
4. Bound growth with time buckets or bounded groups, avoiding swinging from too small to too large.
5. Migrate data to the new table and update API pagination, cursors, and queries.
6. Measure partitions/request, rows/partition, storage, and latency before and after.

A separate lookup table keyed by `measurement_id` can still exist to serve "fetch one exact measurement by ID." In wide-column systems, **multiple tables designed around different queries** can be a sound choice, even though it introduces cross-table synchronization cost.

## 17. Workflow for Fixing Hot Partitions

If one tenant writes too much data into a daily bucket:

1. **Find the actual hotspot:** specific partition key, node/replica, operation type, and peak window.
2. **Distinguish size-driven from traffic-driven hotness:** inspect bytes/partition and ops/s per partition.
3. **Check single-row/counter contention:** if present, daily partitioning is not enough; distribute updates across aggregatable keys.
4. **Consider hash buckets by a stable ID:** increase the number of partitions absorbing writes in the same period.
5. **Account for read-back cost:** how many buckets must each query read, how are they merged, or is a secondary read table needed?
6. **Evaluate consistency and retries:** unstable bucket derivation writing the same event into two buckets breaks correctness.
7. **Test under realistic skewed load:** measure p99, compaction, replica load, and concurrent fan-out requests.

If a single record/counter is continuously updated by many sources, a **sharded counter** or distributed counter with periodic aggregation may work, trading off latency and result freshness. Do not split copies of a single value and sum them if business rules require strict transactional invariants such as non-negative inventory.

## 18. Migration: Partition Key Changes Require Stable Identifiers

Example from an old table:

~~~text
old: partition = deviceId
     clustering = measuredAt, measurementId
~~~

To a new table:

~~~text
new: partition = (deviceId, eventDay, bucket)
     clustering = measuredAt, measurementId
~~~

Explicitly specify:

- Is `eventDay` derived from `measuredAt` in UTC or from `ingestedAt`?
- From which stable attribute is `bucket` computed, and how many buckets?
- Will a retried event hit the **exact same partition and primary key** as before?
- How will legacy multi-year history queries change?
- While backfill and live traffic run together, which source is authoritative for each time window?

A transition plan might look like:

~~~mermaid
flowchart LR
  A["Design new keys and queries"] --> B["Create new table"]
  B --> C["Backfill historical data"]
  C --> D["Sync writes occurring during transition"]
  D --> E["Reconcile data and measure load"]
  E --> F["Switch read path"]
  F --> G["Retire old write path when safe"]
~~~

The diagram only illustrates the concept. Actual backfill/dual-write/change-capture sequencing depends on the system. For data with strong consistency needs, design transition states, error handling, retries, and reconciliation criteria explicitly; never assume naive dual-writes guarantee atomicity across two tables.

### 18.1. Idempotency on Retries

If `measurementId` is generated stably once at the source and both `eventDay` and `bucket` are derived deterministically, retries hit the same primary key in the CQL table. If each retry generates a new `measurementId` or picks a random bucket, one measurement can become multiple rows.

At the same time, **a stable key only identifies a single record**. It does not automatically resolve conflicts over payload changes, write timestamps, TTL, or concurrent updates; overwrite rules, versioning, and consistency behavior must be explicitly defined.

## 19. Exercise: Multi-Tenant Event Table Design

A platform has 10,000 tenants:

- 9,900 small tenants, averaging 20 events/minute each.
- 99 medium tenants, reaching 1,000 events/second at peak each.
- 1 large tenant, capable of generating 50,000 events/second at peak.
- Data must be retained for 90 days.
- The API frequently fetches the 100 newest events of **one tenant**.
- Some queries need events from the last 24 hours.
- Network errors cause event retries; business IDs must remain stable.

### 19.1. Candidate Options

**Option A**

~~~sql
PRIMARY KEY ((tenant_id), event_time, event_id)
~~~

**Option B**

~~~sql
PRIMARY KEY ((tenant_id, event_day), event_time, event_id)
~~~

**Option C**

~~~sql
PRIMARY KEY ((tenant_id, event_day, bucket), event_time, event_id)
~~~

**Questions:**

1. Which option easily creates oversized partitions over time?
2. Is Option B sufficient for the 50,000 events/second tenant?
3. With Option C using 32 buckets, what must an API fetching the 100 newest events do?
4. Should the same bucket count be used for both small and large tenants?
5. Does a 90-day TTL replace choosing the right bucket size?
6. Which metrics help validate the chosen design?

### 19.2. Analysis Guide

- A collects all history by tenant: risks unbounded partition growth and a massive hot partition for the large tenant.
- B splits by day, capping historical growth, yet **the current day of the large tenant can still run extremely hot**.
- C distributes load across deterministic buckets, but with 32 buckets the API must read relevant buckets and **merge-sort** to determine the 100 newest events. Each bucket also needs pagination/cursor tracking for continuous scrolling.
- Using 32 buckets for every tenant can over-fragment the 9,900 small tenants unnecessarily. Tiered traffic profiles or per-tenant-tier bucket policies may be warranted, provided routing and config transitions are handled safely.
- TTL is an expiration/deletion policy; it does not by itself keep the active partition small or cool.
- Measure partition sizes, partitions/request, read/write p95/p99, skew ratio, per-replica CPU/I/O, compaction, tombstones, errors, and fan-out cost.

**Quick estimate for the ultra-large tenant:** 50,000 events/sec × 86,400 sec = 4.32 billion events/day. At 300 bytes/event, logical data alone before overhead is roughly **1,296 GB/day**. Daily bucketing alone is clearly unsuitable for this illustrative load; even with 32 buckets, that is still roughly 40.5 GB of logical data/bucket/day if distributed evenly. Storage policies, node capacity, throughput, finer time splits, and even ingestion-stream splitting must be evaluated before deciding.

These numbers are **hypothetical calculations** showing why bucket sizing must stem from real capacity and data volume, not advice about a fixed universal threshold for Cassandra.

## 20. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "A wide-column table can hold unlimited rows in one partition without trade-offs." | Storage capability does not remove operational limits of scans, compaction, repair, tombstones, and hot keys. |
| "Adding a clustering column automatically splits the partition." | Clustering only orders rows **inside** a partition; the partition key defines data grouping. |
| "Small partitions are always good." | Too many tiny partitions inflate metadata and fan-out query costs. |
| "A large partition is always a hotspot." | Size and access traffic are two separate axes; a small partition can also be very hot. |
| "Just adding nodes fixes every hot partition." | A hot key still has bounded replica/distribution scope; key models or write paths may need changing. |
| "Time buckets always solve hotspots." | All writes during the current bucket can still hit the exact same partition. |
| "The more hash buckets, the better." | More buckets raise partition counts and read/merge overhead; balance is required. |
| "All wide-column NoSQL systems hotspot when keys start with a timestamp." | Hash partitioning and range partitioning exhibit different hotspot behaviors. |
| "TTL deletes data physically right at expiration and prevents large partitions." | TTL can create tombstones, data is reclaimed later via compaction, and proper partition design is still required. |
| "Having an index makes cross-partition queries always cheap." | Cost depends on index type, routing, fan-out, result size, and consistency. |
| "Picking a random bucket on each retry spreads load evenly with no downside." | Unstable randomness creates duplicate records and breaks deterministic partition reads. |
| "One storage-size threshold applies to every cluster." | Thresholds must reflect the actual product, release, configuration, workload, and SLOs. |

## 21. Conclusion

In the wide-column model, the partition key defines data boundaries; clustering keys support sorting and querying **within** those boundaries. Consequently, the same dataset can fail in three distinct ways:

1. **Oversized partitions:** one key accumulates too many rows, inflating read, compaction, tombstone, repair, and recovery costs. Time buckets and retention can bound periodic growth.
2. **Tiny partitions:** data is fragmented too finely, inflating metadata and forcing single requests to touch many partitions. Group data by access pattern and use clustering keys for related rows.
3. **Hot partitions:** a key or key range absorbs disproportionate traffic, even when data size is small. Address key distribution, hash bucketing, write paths, or access models.

**Time bucketing bounds size; hash bucketing splits load; clustering keys provide order; no single technique fully replaces the others.** The right combination must be decided from real queries, data growth rates, tenant skew, the DBMS's distribution model, and p95/p99 targets. When changing keys, prepare a data migration plan, deterministic IDs across retries, and multi-partition read logic.
