# Cassandra or HBase Examples and Differences to Reconcile

**Apache Cassandra** and **Apache HBase** are both commonly classified as **wide-column** NoSQL databases. Both can store large volumes of data, distribute data across many machines, and serve key-based access paths. However, they differ significantly in **key models, on-disk data organization, partitioning mechanics, read/write paths, consistency, query interfaces, and operational responsibilities**.

Therefore, never pick one over the other merely from a generic label like "columnar NoSQL that scales horizontally." This lesson uses a sensor-data problem to construct both approaches, then contrasts the trade-offs you must verify in real designs.

> **Scope:** Cassandra CQL statements and HBase shell/API snippets in this lesson are instructional examples. Product versions, cluster configurations, and drivers can alter specific features or limits. Load and capacity numbers are hypothetical scenarios, not product benchmarks.

## 1. Same Wide-Column Family, Different "Schema" Models

A relational table is typically pictured as rows with a pre-declared set of columns. In wide-column systems, data is organized around **access keys**, while grouping and sorting values can be more flexible or distributed.

Conceptual view:

~~~text
Key: device-42
  timestamp 10:01
    temperature = 24.1
    humidity    = 65
  timestamp 10:02
    temperature = 24.3
    humidity    = 64

Key: device-57
  timestamp 10:01
    temperature = 26.0
~~~

The key distinction is that **Cassandra does not store everything under the same physical model as HBase**:

- **Cassandra** provides schema-defined tables via **CQL (Cassandra Query Language)**. Each CQL row has declared columns; the **partition key** determines which rows share a logical partition and **clustering columns** govern row order within the partition. Data can still be sparse and tables extended as needed, yet it is not "every row can invent arbitrary fields."
- **HBase** models a table as an **ordered set of row keys**, where each row contains **column families**. Within each family, **column qualifiers** can vary freely from row to row; values are stored as **timestamp-versioned cells**. Families must be defined upfront; qualifiers do not have to be pre-declared like CQL columns.

The label "wide-column" thus identifies a technology family, **not a shared API contract**. To compare accurately, start from each engine's query patterns and keys.

### 1.1. Visualizing the Two Structures

~~~text
CASSANDRA (logical model)

Partition key = (device_id, day)
┌─────────────────────────────────────────────────┐
│ device-42, 2026-11-14                           │
│ clustering: event_time DESC, event_id DESC      │
│ 10:02:00, e2  → temperature=24.3; humidity=64    │
│ 10:01:00, e1  → temperature=24.1; humidity=65    │
└─────────────────────────────────────────────────┘

HBASE (logical model)

Row key = device-42#20261114#<reversed-time>#e2
  family m
    qualifier temp   → cell(value=24.3, version=...)
    qualifier humid  → cell(value=64,   version=...)

Row key = device-42#20261114#<reversed-time>#e1
  family m
    qualifier temp   → cell(value=24.1, version=...)
    qualifier humid  → cell(value=65,   version=...)
~~~

The notation **reversed-time** denotes a time value inverted per the formula shown in the HBase section. HBase cell timestamps are cell-version metadata; they do not automatically equal the sensor measurement time or the time the system ingested the event.

## 2. Shared Problem: Storing Device Measurement Events

Suppose a service receives payloads like:

~~~json
{
  "deviceId": "device-42",
  "eventId": "evt-a93",
  "eventTime": "2026-11-14T10:02:00Z",
  "temperature": 24.3,
  "humidity": 64,
  "quality": "OK"
}
~~~

The application has these access paths:

1. Write each event once, while potentially receiving duplicate messages from retries.
2. Read the **100 newest events of one device**.
3. Read data for one device over a **bounded time range**.
4. Occasionally read aggregates across multiple devices, by day or location.
5. Keep hot data for 30 days; long-term data can move to another store by design.

Assume 50,000 devices averaging 1,000 events per day per device:

~~~text
50,000 × 1,000 = 50,000,000 events/day

At an average payload of 1 KiB:
50,000,000 × 1,024 bytes ≈ 47.7 GiB raw data/day
~~~

The **47.7 GiB/day figure is raw payload only**. Actual storage depends on replication, keys and metadata, indexes, compression, tombstones, compaction, WAL, duplicates, backups, and operational overhead. More importantly, **an average of 1,000 events/day hides peak load**: one device might send thousands of events in a single minute, and a handful of devices may account for most of the traffic.

Both systems can solve parts of this problem, yet how keys are constructed and which risks must be measured differ.

## 3. Cassandra Approach: Designing Partition Key and Clustering Key

In Cassandra, a **CQL PRIMARY KEY** can consist of:

- **Partition key:** one or more columns identifying the logical partition and used by the partitioner for token computation/routing.
- **Clustering columns:** order rows **within the same partition** and support designed ordering/range queries.

For data by device and day, you can choose:

~~~sql
CREATE KEYSPACE telemetry
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE telemetry.events_by_device_day (
  device_id text,
  day_bucket date,
  event_time timestamp,
  event_id uuid,
  temperature double,
  humidity int,
  quality text,
  PRIMARY KEY ((device_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

**Deployment note:** Datacenter name **dc1**, replication factor **3**, and the table declaration are illustrative only. A real cluster must have a datacenter with the matching name and enough nodes per topology. Choosing replication factor, consistency level, and datacenter count is a decision driven by availability/latency/cost requirements.

### 3.1. Why Does the Partition Key Include the Day?

If **device_id** alone is the partition key, years of events for one device can accumulate into a huge logical partition. Oversized partitions increase read, streaming, compaction, and repair costs.

Adding **day_bucket** splits each device's data by day:

~~~text
(device-42, 2026-11-13) → partition A
(device-42, 2026-11-14) → partition B
(device-42, 2026-11-15) → partition C
~~~

These partitions are hashed by the composite key and may reside on different replicas. **One day is not automatically the right size**: if a hot device writes millions of events per day, smaller buckets or another distribution strategy are needed.

### 3.2. Why Use `event_time` and `event_id` as Clustering Keys?

**event_time DESC** organizes rows inside a partition in descending chronological order. **event_id** serves as a tie-breaker when multiple events share the same timestamp and uniquely identifies a CQL row across the full primary key.

If only **event_time** were used as the clustering key, two events from the same device on the same day with identical timestamps would share the same primary key and one write could overwrite the other's logical data. **Timestamps are not inherently unique IDs.**

Example insert:

~~~sql
INSERT INTO telemetry.events_by_device_day (
  device_id,
  day_bucket,
  event_time,
  event_id,
  temperature,
  humidity,
  quality
) VALUES (
  'device-42',
  '2026-11-14',
  '2026-11-14T10:02:00Z',
  550e8400-e29b-41d4-a716-446655440000,
  24.3,
  64,
  'OK'
);
~~~

Example query for the **100 newest events on a day**:

~~~sql
SELECT event_time, event_id, temperature, humidity
FROM telemetry.events_by_device_day
WHERE device_id = 'device-42'
  AND day_bucket = '2026-11-14'
LIMIT 100;
~~~

Example reading a time range **within the same daily partition**:

~~~sql
SELECT event_time, event_id, temperature
FROM telemetry.events_by_device_day
WHERE device_id = 'device-42'
  AND day_bucket = '2026-11-14'
  AND event_time >= '2026-11-14T09:00:00Z'
  AND event_time <  '2026-11-14T10:00:00Z';
~~~

If a query spans multiple days, the application must read **multiple day_buckets** and merge results. Global ordering does not happen automatically just because each partition is locally sorted.

### 3.3. One Table for One Critical Access Path

The table design above optimizes:

- Finding events **by device and day**.
- Retrieving data chronologically **within a partition**.

It **does not natively support efficiently**:

- Finding "all devices with temperature > 40 on that day."
- Finding all events for a location without knowing `device_id`.
- Finding the 100 newest events **across all devices**.

In Cassandra, you usually need additional **query-specific access tables**, aggregation pipelines, or an appropriate analytics/search system. CQL looks like SQL, yet you cannot arbitrarily JOIN, GROUP BY, and filter every column like a relational engine with a general query optimizer. Index and query features depend on specific versions/capabilities; never treat enabling **ALLOW FILTERING** as a default solution for scanning large data.

## 4. How Does Cassandra Execute Writes and Reads?

At a high level:

~~~mermaid
flowchart LR
    A["Application / Driver"] --> C["Coordinator"]
    C --> R1["Replica 1"]
    C --> R2["Replica 2"]
    C --> R3["Replica 3"]
    R1 --> M1["Commit log + Memtable"]
    R2 --> M2["Commit log + Memtable"]
    R3 --> M3["Commit log + Memtable"]
    M1 --> S1["SSTables"]
    M2 --> S2["SSTables"]
    M3 --> S3["SSTables"]
~~~

Cassandra follows a *peer-to-peer* distributed architecture. Drivers are typically topology/token-aware to route requests effectively; any node can act as a **coordinator** for a request. Data is replicated according to the replication strategy and factor.

On each replica, writes pass through the **commit log** for crash recovery and an in-memory **memtable**; data is later flushed into **SSTables**. SSTables are merged and stale data reclaimed via **compaction**. Therefore:

- Writes can suit heavy workloads with predictable access patterns, yet latency still depends on replication, consistency level, disk/network, and compaction.
- Old or deleted values can remain in SSTables until compaction and cleanup safety conditions allow reclamation.
- Reads may have to inspect multiple SSTables, tombstones, and replica responses; partition and clustering key design is critical.
- Partition sizes, compaction strategies, tombstones, and repairs directly impact operations.

### 4.1. Cassandra Consistency Must Be Read Per Request

Cassandra lets you choose read/write consistency levels such as **ONE, QUORUM, LOCAL_QUORUM, ALL** (depending on request type and topology). For instance, with **RF=3 in one datacenter**, a quorum write normally requires acknowledgment from **2 replicas**; a quorum read also contacts **2 replicas**.

When replicas and operations share compatible scope, quorum reads and writes overlap on at least one replica to reduce the risk of reading stale versions. However, **never generalize this into "every operation is linearizable"**: concurrent writes, timestamp/conflict resolution, multi-datacenter topologies, and special execution paths must still be accounted for. When conditional writes are needed, Cassandra provides **lightweight transactions (LWT)** using consensus, in exchange for higher latency and coordination cost than regular writes.

Design questions:

- Must a user who just wrote an event read it back immediately?
- Must the system tolerate losing one replica and still succeed on writes?
- Must overwrites on the same key/`event_id` be prevented under duplicate or concurrent arrivals?
- Are consistency levels for normal operations and conditional operations properly configured in the **driver**?

A well-schema'd CQL table **does not enforce business deduplication rules** if the application generates a new `event_id` on every retry. Keep IDs stable across retries of the same event or design explicit idempotency.

## 5. HBase Approach: Row Key, Column Family, Qualifier, and Versions

HBase is influenced by the **Google Bigtable** model: a table is organized by **lexicographically byte-ordered row keys**, with each row holding column families/qualifiers containing versioned cell values.

For a device and timestamp, you can construct a row key:

~~~text
device-42#20261114#<reverse-time-padded>#evt-a93
└─ device ─┘└─ day ─┘└── newest first ───┘└─ ID ┘
~~~

Notes:

- **Row keys are byte sequences.** To preserve sort order, encode components with fixed widths/consistent rules, especially numeric timestamps.
- One row key represents **one event**, not a device's entire history stuffed into one unbounded row.
- Include **`event_id`** as a tie-breaker so two events at the same timestamp do not collide on one row key.
- Row key layouts can evolve across design versions; changing them requires migration/dual-read if historical data stays live.

### 5.1. Column Family Design

For instance, use a single family **`m`** (*measurements*) containing qualifiers:

~~~text
row key: device-42#20261114#...#evt-a93

family m:
  m:temperature → 24.3
  m:humidity    → 64
  m:quality     → "OK"
~~~

A column family is HBase's core physical storage configuration unit. Different families can have separate settings for versions, compression, TTL, and serving behavior. **Do not create one column family per sensor or per arbitrary attribute.** Keep family counts small and stable; meanwhile, new **qualifiers** can appear dynamically without altering CQL-style column schemas.

Each HBase cell is logically identified by:

~~~text
(row key, column family, qualifier, timestamp) → value
~~~

The timestamp is the **cell version**. Multiple versions can be kept if the column family configuration allows. That differs from using **`eventTime` as a row-key component**:

- **Multiple versions of the same cell** are useful when keeping prior states of that exact value.
- **Multiple independent events** usually deserve separate row keys or structures if you need to list/query individual events.

Do not cram all events into one cell as multiple versions and expect HBase to behave like a richly queryable time-series table.

### 5.2. Illustrative HBase Shell Commands

Create a table with one family:

~~~ruby
create 'telemetry_events', { NAME => 'm', VERSIONS => 1 }
~~~

Write three values to the same row key:

~~~ruby
put 'telemetry_events',
    'device-42#20261114#99999999999999999#evt-a93',
    'm:temperature', '24.3'

put 'telemetry_events',
    'device-42#20261114#99999999999999999#evt-a93',
    'm:humidity', '64'

put 'telemetry_events',
    'device-42#20261114#99999999999999999#evt-a93',
    'm:quality', 'OK'
~~~

The value **`99999999999999999`** here merely illustrates the width of a reversed-time field; **it is not a timestamp computed from 2026-11-14**. In real deployments, generate row keys using a deterministic encoder preserving width and sort order. HBase shell treats these string literals as UTF-8 bytes; real applications may use binary serialization.

Read by exact row key:

~~~ruby
get 'telemetry_events',
    'device-42#20261114#99999999999999999#evt-a93'
~~~

Scan rows across a prefix range:

~~~ruby
scan 'telemetry_events',
     { STARTROW => 'device-42#20261114#',
       STOPROW  => 'device-42#20261115#',
       LIMIT => 100 }
~~~

**STARTROW and STOPROW** bound the scan by row-key byte order; using the next day's prefix as an exclusive upper bound depends on the agreed key format and only holds when the key range is designed that way. In HBase, scans read in row-key order; `LIMIT` above caps the illustrative scan output. To read across multiple days or multiple devices, design tailored scans while avoiding unintended full-table scans.

### 5.3. Why Invert Time?

If row keys sort ascending by **real-time timestamp**, scanning a device prefix encounters oldest records first. To place newer events first in byte order, use:

~~~text
reverseTime = MAX_TIME_VALUE - epochMillis
rowKey = deviceId + "#" + day + "#" +
         fixedWidthUnsigned(reverseTime) + "#" + eventId
~~~

Within the same `device/day` prefix, **newer `eventTime` produces smaller `reverseTime`**. Scanning from the start of the range encounters newer data first as long as byte encoding preserves numeric order and fields have fixed widths.

However, **`reverseTime` does not guarantee the most recently committed event comes first**. A late-arriving event carrying an older `eventTime` still lands at its event time, not when the server received it. If receipt order is required, pick `serverAcceptedAt` or an authoritative sequence.

Moreover, all new writes continually hitting the head/tail of a `device/day` range can create a hotspot under **range partitioning**. Read-friendly sort order must be weighed against write sustainability.

## 6. HBase Partitions Data by Regions

In standard HBase deployments, row keys are split into **contiguous key-range regions**. **RegionServers** serve regions while HDFS typically stores **HFile** data files; writes hit the **WAL (write-ahead log)** and **MemStore**, then flush to storage files. Files undergo compaction via HBase mechanisms.

~~~mermaid
flowchart LR
    C["HBase Client Application"] --> R["RegionServer hosting row key's region"]
    R --> W["WAL"]
    R --> M["MemStore"]
    M --> F["HFiles in storage/HDFS"]
    F --> K["Compaction"]
~~~

**Key differences from Cassandra:**

- HBase **partitions by row-key ranges**; monotonically increasing prefixes/numbers can funnel new traffic into one hot region, even with many RegionServers.
- As a region grows, the system can **split** it into smaller regions and balance regions across servers. However, automatic splitting **does not always cure a moving hotspot** if all new writes keep hitting one edge of the range.
- HBase tracks region metadata and coordination; clients contact the RegionServer currently hosting the target region. This differs from Cassandra's token ring and peer replica model.
- Because row keys are range-ordered, HBase excels at carefully designed **row-key or prefix Gets/Scans**. Unbounded scans remain expensive.

You can add a **salt/bucket** prefix to the row key to spread writes:

~~~text
bucket#deviceId#day#reverseTime#eventId

bucket = stableHash(eventId) % 16
~~~

For a very hot device, bucketing by **`eventId`** spreads distinct events across multiple prefixes. If you bucket only by **`deviceId`**, all events for that device still hit one bucket, leaving the hot device unresolved.

The trade-off is that fetching the 100 newest events for one device requires scanning **multiple buckets** and merging chronologically. Adding buckets, changing bucket counts, and computing scan bounds must all be handled in key formatting and application logic.

## 7. Direct Comparison: Cassandra vs. HBase

| Aspect | Cassandra | HBase |
|---|---|---|
| **Logical model** | CQL tables with column schemas, partition keys, and clustering columns | Row keys, column families, qualifiers, cell timestamps/versions |
| **Routing key** | Partition key mapped via partitioner/token to replicas | Row-key range determines region and RegionServer |
| **Ordering** | Clustering order **within one partition** | Row keys sorted **in byte order** across the entire logical table and regions |
| **Primary interface** | CQL and corresponding drivers | HBase client API, Get/Put/Scan, shell; SQL typically via an external layer |
| **Write path** | Coordinator/replicas, commit log, memtable, SSTables | RegionServer, WAL, MemStore, HFiles |
| **Replication/availability** | Replicas distributed per replication strategy; per-request consistency level | Regions served by a cluster host; HDFS storage and failover; cross-cluster replication has its own contract |
| **Core consistency** | Tunable read/write consistency levels; LWT for conditional writes | Single-row operations are generally atomic and strongly consistent on the primary row server |
| **Lookup by ID/key** | Efficient when full partition key is known | Efficient via Get by row key |
| **Range scans** | Efficient **within a partition** via clustering key; no default cluster-wide global clustering scan | Efficient across sorted row-key ranges; can span multiple regions |
| **Flexible fields** | CQL columns follow declared schema; extra fields via maps/UDTs/schema evolution | Column qualifiers inside a family can be sparse and vary per row |
| **Value versioning** | Mutation timestamps for reconciliation, not an HBase-style versioned-cell API | Cells have version timestamps; retained version count is configurable |
| **TTL/deletes** | Data TTL, tombstones, compaction/repair govern physical cleanup | Family-level TTL/versions and cell rules, delete markers, compaction |
| **Multiple query paths** | Typically query-specific tables; secondary index features depend on version | Typically row-key design or secondary tables/indexes; layers like Phoenix possible |
| **Operations** | Managing Cassandra cluster, compaction, repair, tokens/replicas, coordinators | Managing HBase and underlying infrastructure (usually HDFS), regions, WAL, compaction, splits/balancing |
| **Typical fit** | Heavy distributed reads and writes with partition-known queries | Row-key Get and range Scan, very sparse data, or cell-versioning needs |

This comparison describes **typical architectures**, not claims that products lack exceptions. Releases, cloud-managed options, index features, SQL layers, underlying storage, and deployment patterns can alter specifics.

### 7.1. Do Not Misunderstand "Cassandra Has CQL, So It Is Like SQL"

CQL resembles SQL in `SELECT`, `INSERT`, and `CREATE TABLE` syntax, yet querying is tightly constrained by keys and access paths. Example:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE device_id = 'device-42'
  AND day_bucket = '2026-11-14';
~~~

This query fits the key model.

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE temperature > 35;
~~~

The second query cannot be treated as optimal on the designed table merely because a `temperature` column exists. Consider another table design, a version/limit-appropriate index, an aggregation pipeline, or dedicated search/analytics.

### 7.2. Do Not Misunderstand "HBase Sorts Data, So Arbitrary Queries Are Fast"

HBase sorts **row keys**, not every qualifier automatically, nor does it provide a general query optimizer across all fields. If row keys start with `deviceId`, querying events by **`temperature > 35` system-wide** still lacks a selective row-key access path. HBase server-side filters can trim returned data in some cases, yet do not automatically turn a full scan into an indexed lookup.

New queries demand **a secondary row-key/table design**, another data-processing system, or a deliberately chosen indexing layer.

## 8. Consistency: Examine the Unit of Atomicity

A common question is: "Cassandra is eventually consistent while HBase is strongly consistent, right?" That distinction is a helpful starting point, yet **far too simplistic for business decisions**.

### 8.1. In Cassandra

- Applications select consistency levels per read/write operation aligned with topology and requirements.
- Success at `ONE`, `QUORUM`, or `ALL` means different replica-acknowledgment counts and availability trade-offs.
- Reconciliation, read repair/anti-entropy repair, and conflict resolution affect replica synchronization.
- Conditional writes require evaluating **LWT**, carrying higher coordination latency than regular operations.
- **`BATCH`** in CQL must not be treated as a general SQL transaction with full isolation across partitions. Batching must match its intended scope, semantics, and workload.

For example, the rule "create an event only if `eventId` does not yet exist" needs a different design than a plain `INSERT` when multiple writers can race on the same key. Define the duplicate-update policy explicitly: idempotent identical writes, duplicate rejection, or accepting newer versions only.

### 8.2. In HBase

- Under standard primary-region serving, operations such as `Put`/`Get`, `CheckAndMutate`, or multi-cell mutations **within the same row** can rely on API-defined row-level atomicity and consistency.
- Single-row guarantees **do not automatically extend to atomic transactions across multiple rows/regions**.
- Cross-cluster replication or secondary replica reads can exhibit lag, so never assume every read path everywhere observes new state instantaneously.
- Checking conditions against another row or external service requires a separate consistency mechanism.

Example:

~~~text
Requirement: device-42 may have only 1 ACTIVE status record
during a given time window.

If the invariant spans 2 distinct row keys:
  checking each row independently
  + writing each row independently
does not protect the invariant under 2 concurrent requests.
~~~

Examine the **atomicity boundary—row vs. multi-row, partition vs. multi-partition, single datacenter vs. multi-datacenter**—rather than slapping one consistency label onto an entire product.

## 9. Deletes, TTL, and Versioned Data

### 9.1. Cassandra: TTL, Tombstones, and Compaction

Event records can carry a table-level retention duration:

~~~sql
INSERT INTO telemetry.events_by_device_day (
  device_id, day_bucket, event_time, event_id,
  temperature, humidity, quality
) VALUES (
  'device-42',
  '2026-11-14',
  '2026-11-14T10:02:00Z',
  550e8400-e29b-41d4-a716-446655440000,
  24.3, 64, 'OK'
) USING TTL 2592000;
~~~

**2,592,000 seconds = 30 days** illustrates TTL units. In Cassandra, TTLs and deletes generate **tombstones** marking expired/deleted data; disk space is not necessarily reclaimed the moment TTL expires. High tombstone counts can hurt reads and compaction.

A critical operational point is understanding **repair and tombstone retention**. Purging tombstones too early while a long-offline replica remains unsynced risks deleted data "coming back to life" (*zombie data*) in certain scenarios. Never tune parameters like **`gc_grace_seconds`** solely to save disk space without matching repair schedules and operational prerequisites.

TTL policies should be cross-checked against:

- How late-arriving data or re-updates behave.
- Query windows and long-term retention policies.
- Partition size, compaction strategy (such as time-window options for time-series workloads), and cleanup/repair throughput.
- Real storage footprint, including replicas and shadowed data.

### 9.2. HBase: Family-Level TTL/Versions and Delete Markers

HBase typically configures **TTL and retained version counts** at the **column family** level. Illustrative family creation:

~~~ruby
create 'telemetry_history',
       { NAME => 'm', VERSIONS => 3, TTL => 2592000 }
~~~

This differs from Cassandra in that HBase natively models **multi-versioned cells**:

~~~text
row:  device-42#...
cell: m:temperature

version timestamp T3 → "24.3"
version timestamp T2 → "24.1"
version timestamp T1 → "24.0"
~~~

If the application only records immutable events, keeping 3 versions of the same cell **is not automatically necessary**. If the application wants an update history of the same field, cell versioning becomes worth considering.

TTL and physical reclamation in HBase also depend on compaction and version-retention rules. **Do not use TTL as a precise timer to trigger business workflows**, nor assume "expired values instantly vanish from every file, backup, and replica."

### 9.3. Questions to Ask Before Enabling TTL

1. Is TTL measured from **storage write time**, cell timestamp, or the event timestamp attached by the application?
2. If an event arrives one day late, should it live 30 days from write time or expire by business date?
3. Does updating a record extend TTL? Could some columns lose TTL after an update?
4. Do any queries need data older than 30 days and have to read from cold storage?
5. How long after expiration is physical storage reclaimed? What is the compaction/repair cost?

Two engines may both support a "30-day TTL," yet **their semantics and cleanup costs differ**.

## 10. Hot Partitions and Hot Regions: Same Symptom, Different Fixes

Suppose one test device sends **10,000 events/second**, while all other devices send very little.

### 10.1. Cassandra: Oversized or Overly Hot Partition

With key **`(device_id, day_bucket)`**, every event for that device on that day enters the same **logical partition**, served by that partition's replica set. Even if the cluster has 100 nodes, 100 nodes do not automatically split a single ultra-hot partition.

One mitigation is splitting by hour or adding buckets:

~~~text
partition key = (device_id, day_bucket, bucket)
bucket = stableHash(event_id) mod 16
~~~

Then one device-day spans 16 logical partitions. Yet querying "the 100 newest events for device-42 today" must read multiple buckets and **merge by `(event_time, event_id)`**; changing from 16 to 32 buckets also requires handling older data. Hashing only **`device_id`** for the bucket sends every event of that device into the same bucket, failing to fix a hot device.

Do not pick bucket counts by intuition: benchmark partition sizes, token distribution, write throughput, read p99, and fan-out cost before deciding.

### 10.2. HBase: Prefix/Range Absorbing Too Many Writes

With row key:

~~~text
device-42#20261114#reverseTime#eventId
~~~

keys for this device share a prefix and new writes cluster in adjacent regions of the key space. A **region** can run hot. HBase splitting/balancing helps distribute ranges across servers, yet if all new writes keep targeting an ascending/descending edge, the hotspot can keep shifting to the boundary region.

A mitigation is prepending a **bucket prefix** from `eventId` or another well-distributed value:

~~~text
00#device-42#20261114#reverseTime#eventId
01#device-42#20261114#reverseTime#eventId
...
15#device-42#20261114#reverseTime#eventId
~~~

Reading that device's data now requires scanning 16 prefixes. HBase does not automatically merge those ranges chronologically into a single stream; application logic or a read model must do that.

### 10.3. Do Not Overlook Hot Keys When All Writes Hit the Same ID

Bucketing by **`event_id`** spreads distinct events apart. Yet if the workload actually updates **the exact same row** or counter continuously, hashing IDs does not disperse those writes because they all share one key. Rethink the **write unit**, batching strategy, distributed counters, or business model—not just the ID hashing formula.

## 11. Read Paths Needing Many Devices or Many Days

Both initial examples prioritized reads by device/day. Now a dashboard wants:

> Count how many times temperature exceeded 40°C in each city over the last 7 days.

There is no reason to expect a `device/day`-keyed table to answer this efficiently in either Cassandra or HBase. Architectural options include:

- **Read model / periodic aggregation:** store pre-computed counts by `city/day` derived from the event stream.
- **Secondary access table:** keyed by `city/day` and buckets if volume warrants, updated by a pipeline.
- **Data lake / OLAP:** store partitioned raw data for batch analytics, controlling freshness expectations.
- **Search / analytics engine:** used when flexible multi-attribute or full-text queries are needed, with sync and reconciliation workflows.

Derived data may lag by seconds or minutes. Explicitly state the **freshness SLA for the dashboard** and keep the authoritative source on the write path. Do not proliferate secondary tables and indexes before confirming which queries are hot paths and measuring copy-update costs.

### 11.1. Cassandra and Query-First Modeling

In Cassandra, table design usually starts from a concrete query:

~~~text
I need: Get events for device X on day D, newest first.

Partition key: (device_id, day_bucket)
Clustering:    (event_time DESC, event_id DESC)
Query:         device_id = X AND day_bucket = D
~~~

Adding a requirement for "devices in city H" means a `city` column in the row does not automatically provide an efficient access path. You can add another table, combine source mappings, or optimize a separate read path.

### 11.2. HBase and Row-Key Ordering

In HBase, the corresponding question is:

~~~text
I need: Scan events for device X on day D.

Row key prefix: deviceId#day
Sort suffix:    reversedTime#eventId
Scan bounds:    exact prefix range, bounded row count
~~~

Switching to "all devices in city H" makes the per-device row key unsuitable for direct scanning. Designing another table/index requires weighing sync complexity, recovery, and updates when a device moves cities.

## 12. Choosing Based on Workload and Operational Capability

When both engines satisfy key-based access, the choice hinges on factors **beyond the technology name**.

### 12.1. Signals Favoring Cassandra Evaluation

- The system needs **large-scale distributed reads/writes by known partition keys**, with datacenter-aware replication.
- The team prefers declaring tables and querying via **CQL** with clear query patterns.
- You need per-request trade-offs among **latency/availability/consistency** and can operate repairs, compaction, replicas, and tombstones.
- You accept denormalizing into query-specific tables and actively manage updates across those copies.

These are **hypotheses to verify**, not a promise that Cassandra always outperforms another system on throughput or latency.

### 12.2. Signals Favoring HBase Evaluation

- Workloads center on **row-key Gets**, **row-key range Scans**, and data suited to lexicographic ordering.
- Data is **sparse**, with many varying qualifiers under a few stable families, or the business genuinely needs **cell versions**.
- Infrastructure and team expertise align with regions, RegionServers, and underlying storage (commonly HDFS) or an equivalent managed service.
- Row keys can be designed to control locality, region hotspots, and scan bounds effectively.

Never assume "HBase is stronger than Cassandra because it uses HDFS" or "Cassandra is easier to operate in every environment." Factor in product release, managed-service support, team skills, backup/monitoring tooling, upgrade procedures, and failure recovery costs.

### 12.3. Preliminary Decision Matrix

| Requirement Question | Verify in Cassandra | Verify in HBase |
|---|---|---|
| Single-key lookup | Partition key and coordinator/replica latency | Get by row key and region placement |
| Chronological listing | Clustering order inside partition, partition fan-out count | Row-key order, scan bounds, regions traversed |
| Ultra-hot write source | Partition size/write rate per replica set, bucketing | Region hotspots, prefix salting, splitting and balancing |
| Concurrent writes on same key | Write resolution, LWT/conditional writes | Atomic row mutations, `CheckAndMutate` |
| Late data or bulk deletes | TTL, tombstones, compaction, repair | TTL, cell versions, delete markers, compaction |
| Read-after-write needs latest state | Choose consistency level and read path; test concurrency | Target primary row vs. secondary replica/cluster, API guarantees |
| Query on non-key attributes | Query-specific tables, suitable indexes, analytics | Secondary structures, row-key redesign, Phoenix/analytics |
| Failure recovery | Replicas, repair, snapshot/restore, recovery time | WAL, region recovery, HDFS/backups, table/region restore |
| Controlling storage cost | Compaction, replication, compression, tombstones | HFiles, versions, compression, compaction, HDFS replication |

If evidence is missing for the decisive rows of this matrix, the right conclusion is **run a benchmark**, not pick whichever system sounds nicer on paper.

## 13. Designing a Fair Benchmark Comparison

To compare both options, **you cannot use the same physical schema and assume fairness**. Because the two engines route data differently, **design an appropriately optimized schema for each against the same requirements**, then measure under identical workloads, SLOs, and cost envelopes.

### 13.1. Test Dataset and Load Profile

An illustrative workload:

~~~yaml
dataset:
  devices: 50000
  eventsPerDay: 50000000
  payloadBytesAverage: 1024
  hotDeviceShareOfWritesPercent: 30
  eventTimeOutOfOrderPercent: 10
queries:
  - "point lookup by event identifier and device"
  - "latest 100 events of one device"
  - "device events in 1-hour range"
  - "device events across 7 days"
workload:
  writesPerSecond: 15000
  readsPerSecond: 20000
  peakMultiplier: 3
  durationMinutes: 45
consistency:
  - "define acknowledged-write contract"
  - "define read-after-write requirement"
  - "define allowable replication/index lag"
measure:
  - "p50/p95/p99 end-to-end latency"
  - "offered and achieved throughput"
  - "error rate, throttling, retries"
  - "hottest partition/region load"
  - "disk, CPU, memory, network"
  - "storage amplification and compaction"
  - "read fan-out and scan bytes"
  - "recovery time and data correctness"
~~~

All numbers are **scenarios for building a test**. Adjust if production data has a different distribution. Also record driver config, node/RegionServer count, disk type, network, replication, consistency, compression, caching, connection limits, and test environment.

### 13.2. Essential Test Scenarios

1. **Baseline:** normal load, data warmed under matching conditions.
2. **Ramp:** gradually raise traffic until p99 or error rate breaches SLO.
3. **Skew / hot device:** same total requests/s, shifting an increasing share onto one device.
4. **Growth:** scale dataset from 1× to 5× or 10×, measuring impact on partitions/regions and scans.
5. **Cross-day reads:** measure fan-out/merge cost when reading across multiple days/buckets.
6. **Deletes / TTL:** run an expiration workload long enough to observe tombstones/compaction and measure read latency.
7. **Failure:** simulate losing a node/RegionServer in a controlled test environment; measure errors and recovery time.
8. **Recovery:** verify backup/restore, repair/replay, and data reconciliation.
9. **Maintenance load:** run compaction, repair/snapshots, or region splits/balancing under live traffic.

**Measure on both client and server.** Do not report only "ops/sec" while ignoring timeouts, write errors, scan duration, tail latency, or data staleness. In multi-node tests, measure per-node/partition/region load to spot bottlenecks hidden by cluster averages.

### 13.3. How to Read Results?

Suppose after testing, Cassandra hits 60 ms read p99 on `device/day` reads while HBase hits 35 ms scanning a row-key range. That is **not enough** to declare HBase better if:

- The two setups used different replica counts or durability settings.
- Data or device skew differed.
- Cassandra was running compaction/repair while HBase was not, or vice versa.
- HBase scanned one region while Cassandra read multiple daily partitions.
- One side reported only successful request latency and dropped timeouts.
- Operational/storage costs vastly exceeded project thresholds.

Conversely, fast prefix scans in HBase do not prove it suits arbitrary queries on any field. Comparisons are valid **only under explicitly documented conditions, data scopes, queries, and guarantees**.

## 14. Common Mistakes When Moving Between Systems

### 14.1. Carrying CQL Thinking Verbatim to HBase

In Cassandra, you think in **partition key + clustering order** to satisfy queries. In HBase, you must encode **byte-ordered row keys**, plan Get/Scan bounds, and manage region distribution. There is no 1-to-1 translation from a CQL table to an HBase table preserving every read/write property.

### 14.2. Carrying HBase Row-Key Design Verbatim to Cassandra

In HBase, an ascending/descending row key enables range scans yet risks hot regions. In Cassandra, hashing that entire string as a partition key scatters rows across tokens; **you lose global range-scan order** from key string order alone. To read chronologically per device, choose partition and clustering keys purposely.

### 14.3. Thinking "Wide-Column" Means No Schema or Constraints

Cassandra has CQL schemas; HBase has pre-defined families and flexible qualifiers. Both still require:

- Encoding contracts for value types, null/missing values, and timestamps.
- Unique ID generation and retry handling.
- Rules preventing overwrites of events sharing the same timestamp.
- Multi-record update rules and derived-data reconciliation.
- Corruption detection and schema migration procedures.

No wide-column database automatically enforces correct business logic just because rows can expand across columns.

### 14.4. Optimizing Writes While Forgetting Reads

16-bucket salting distributes writes nicely, yet turns one scan into 16 scans plus a merge step. Conversely, packing all device data together for easy scans can overheat a single partition or region. **Partitioning units must be chosen alongside queries and load distribution**, not record counts alone.

### 14.5. Treating Deletes and TTL as Instant Disk Reclamation

Cassandra has tombstones/compaction/repair; HBase has delete markers/TTL/versions/compaction. Budgeting disk solely as "30 days × daily data" can miss substantial overhead. Measure replicated footprints, indexes, WALs, historical files, and real cleanup progress.

### 14.6. Assuming Every System Supports the Same Transaction Semantics

A valid `UPDATE` statement does not guarantee cross-partition/cross-row invariants. Explicitly identify **atomicity boundaries**, engine-supported conditional operations, and failure/retry paths before building critical transactional workflows.

## 15. Scenario Exercise

A delivery-fleet monitoring system has:

- 120,000 vehicles, each reporting GPS coordinates 1 to 10 times/second depending on state.
- 1% of vehicles operate heavily in urban hubs and generate most of the traffic.
- A screen needs the **50 newest positions of one vehicle**.
- Operations needs **24-hour history of one vehicle**.
- Analysts need **hourly counts of vehicles passing through each zone**, tolerating a few minutes of lag.
- Data may arrive duplicated or delayed when vehicles lose connectivity and reconnect.

**Task A — Cassandra Design**

Propose the partition key and clustering key for the position history table. Explain why an unbucketed **`vehicle_id`** partition can grow too large and when bucketing must be added. Write a `SELECT` for one vehicle's positions on a day; state how to read across multiple days and handle multiple events with identical timestamps.

**Task B — HBase Design**

Propose a row key supporting scans of the 50 newest positions and a 24-hour range. Explain the impact when all new writes concentrate at one end of a row-key range. If adding a prefix salt, state how many branches must be scanned and how results are merged.

**Task C — Correctness Verification**

Define the idempotency/`eventId` key so retries do not create duplicate events. Distinguish **`eventTime`** (GPS reading on the vehicle) from **`serverAcceptedAt`** (server receipt/commit). If a vehicle uploads stale data after 30 minutes offline, which timestamp should screens sort by?

**Task D — Dashboard Design**

Why does "count vehicles per zone per hour" poorly fit a table/layout optimized for **`vehicleId + time`**? Design a separate projection or aggregation pipeline and specify allowable sync lag.

**Task E — Benchmark Verification**

Specify at least five metrics to measure: offered/achieved writes per second, p99 read for 50 positions, p99 write, hottest partition/region load, disk usage post-TTL, scan fan-out, and node/RegionServer loss errors or recovery time. Set thresholds from system requirements and test under both uniform and skewed traffic.

### Answer Guide

| Requirement | Cassandra Hint | HBase Hint |
|---|---|---|
| 50 newest vehicle positions | Partition by vehicle + time bucket, descending clustering by `eventTime + eventId` | Row key `vehicle + time bucket + reverseTime + eventId` |
| 24-hour vehicle history | Read daily/hourly partitions and merge | Scan corresponding row-key ranges; may span multiple regions |
| Hot vehicle | Smaller time buckets or add hash buckets if needed | Prefix salting or row-key distribution, handle scan fan-out |
| Duplicate events | Stable event ID and idempotent write policy | Stable row key/event ID and appropriate write conditions |
| Hourly zone statistics | Zone-keyed table/projection or separate analytics system | Zone-keyed table/projection or separate analytics system |

**Key takeaway:** Cassandra and HBase share the wide-column label yet require different key-design mindsets. **Cassandra** organizes access around partition keys and clustering columns, with per-request consistency levels. **HBase** organizes data around byte-ordered row keys and ranged regions, with column families, qualifiers, and cell versions. Picking the right system is not hunting for whichever name sounds "faster"—it is proving that **read/write paths, load distribution, consistency, storage cost, and operability** fit real requirements.
