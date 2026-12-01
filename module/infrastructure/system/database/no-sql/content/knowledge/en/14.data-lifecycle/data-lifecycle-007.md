# Time-Bucket Deletion and Data Rotation Strategies

## 1. Why does NoSQL need a data lifecycle strategy?

A NoSQL system can ingest millions of events every day, yet not all data needs to live forever in the same storage tier. Application logs, IoT telemetry, active sessions, API access records, and state-change logs typically decline in **value and query demand over time**.

Suppose a sensor data platform needs to:

- Query **raw events for 30 days** to investigate recent incidents.
- View **hourly aggregated statistics for 12 months**.
- Retain certain records with long-term retention obligations for auditing.
- Delete data that has expired and is no longer subject to preservation exceptions.
- Ensure APIs never display expired data, even if physical cleanup has not finished running.

If every event is pushed into an unbounded partition or deleted via millions of item-by-item operations, I/O, indexes, tombstones, replication, backups, and operational costs can climb dramatically.

**Time-bucket deletion** organizes records into groups corresponding to defined time intervals—such as hours, days, or months. Once **an entire group** qualifies for deletion, the system can process it as a unit rather than hunting down individual records. However, actual efficiency depends on whether that group is a logical partition, a collection, a table, or a storage unit that the DBMS truly supports dropping.

**Data rotation** extends this idea: data can transition from a fast-access tier to lower-frequency tiers, be rolled up into summaries, archived long-term, or purged per policy.

This lesson focuses on designing and operating the data lifecycle, not merely `DELETE` syntax.

### Objectives

After this lesson, you will be able to:

1. Distinguish **retention**, **TTL**, **time bucket**, **archive**, **rollup**, **rotation**, and **purge**.
2. Choose timestamp fields and bucket widths suited to workload and retention duration.
3. Compare item-level deletion with periodic collection/table drops.
4. Understand engine-specific constraints in MongoDB, Cassandra, and DynamoDB.
5. Handle late-arriving data, tombstones, backups, legal holds, and individual deletion requests.
6. Build rotation pipelines with verification, retries, audits, and alerts.
7. Estimate costs and tradeoffs when queries span multiple buckets.

---

## 2. Key terminology

| Concept | Meaning | Important note |
|---|---|---|
| **Retention policy** | Rules defining how long data is or must be kept | Driven by business, contracts, and applicable obligations |
| **TTL – time to live** | Lifetime of an item/value | Physical deletion may happen asynchronously |
| **Time bucket** | Group of data within a time window | May be a partition key, collection/table, or key prefix |
| **Rotation** | Shifting data groups between states/tiers | Often includes period closing, archival, and cleanup |
| **Archival** | Moving retained data to a lower-access store | Verify recoverability before deleting the source |
| **Rollup** | Aggregating detailed records into periodic metrics | Cannot reconstruct all raw events from summaries |
| **Purge** | Removing data once eligible | Must account for replicas, indexes, caches, and backups |
| **Legal hold** | Exception requiring temporary preservation of a subset of data | Can block dropping an entire bucket |
| **Tombstone** | Deletion/expiration marker in certain storage engines | Can add read and compaction overhead before reclamation |
| **Watermark** | Threshold used to conclude older data has arrived per contract | Does not automatically force all producers to obey |
| **Late arrival** | Event arriving after its occurrence time | May need writing to an older bucket or dedicated ingest path |

Core takeaway: **no longer visible**, **expired**, and **physically deleted across all copies** are three distinct states.

## 3. Write the lifecycle policy before writing delete commands

A system may have multiple data classes:

| Class | Purpose | Illustrative retention example |
|---|---|---|
| Raw events | Incident investigation and detailed lookups | 30 days |
| Hourly aggregates | Trend charts and comparisons | 12 months |
| Daily aggregates | Long-term reporting | 3 years |
| Debug logs | Short-term troubleshooting | 7 days |
| Approved archives | Records retained per policy | Depends on record type |
| Legal-hold records | Records held under special preservation requests | Until authorized release |

**These durations are hypothetical examples for this lesson**, not universal standards applicable to every organization.

A retention policy should state:

- Name, version, and accountable owner.
- Data category, sensitivity level, and storage locations.
- Retention duration, **anchor timestamp for calculation**, and definition of "day."
- Which APIs may access data during each stage.
- Whether archival or rollup is required before purging.
- How late-arriving data is handled.
- Exceptions for legal holds, personal data deletion requests, and audits.
- All copies to handle: search indexes, caches, snapshots, backups, exports.
- Target bound between expiration and purged status.
- How completion of all steps is verified.

Example logical specification:

~~~yaml
dataClass: sensor_raw
policyVersion: 3
retentionClock: ingestedAt
retentionDurationDays: 30
archiveBeforeDelete: false
legalHoldSupported: true
sourceOfTruth: sensor_event_store
owner: data-platform
~~~

This is not a universal DBMS config file. It illustrates **separating business policy from deletion mechanics**.

## 4. Choosing the right timestamp for bucketing and TTL

Event data typically has at least three timestamps:

- `eventAt`: when the event occurred at the device or source.
- `ingestedAt`: when the system received the event.
- `expiresAt`: when the record expires per policy.

Example:

~~~text
Device lost connectivity and backfilled old readings

eventAt    = 2026-11-10T08:00:00Z
ingestedAt = 2026-11-14T08:00:00Z
~~~

If policy retains 30 days **from occurrence**, count from `eventAt`. If it retains 30 days **from system receipt**, count from `ingestedAt`. Those two choices differ by four days in the example above.

### 4.1. Bucketing by event time

~~~text
eventDay = UTC_DATE(eventAt)
partition = (deviceId, eventDay)
~~~

Pros: historical queries by occurrence day route and aggregate naturally. Cons: late arrivals may write back into older buckets; skewed device clocks can place records in the past or future.

### 4.2. Bucketing by ingestion time

~~~text
ingestDay = UTC_DATE(ingestedAt)
partition = (deviceId, ingestDay)
~~~

Pros: easy to bound which batch arrived in each period; convenient for daily ingestion-driven rotation.

Cons: a query by occurrence day may have to scan across many ingestion days if arrival lag is unbounded.

### 4.3. Expiration time is a separate decision

For a policy of 30 × 24 hours from receipt:

\[
\mathrm{expiresAt} = \mathrm{ingestedAt} + 30 \times 86400\ \mathrm{seconds}.
\]

Yet "30 local calendar days" does not always equal 30 × 24 hours if a timezone observes daylight saving time. Explicitly specify **UTC, day boundaries, and business rules**.

If client timestamps are untrusted, capture `ingestedAt` at the ingest service and validate `eventAt` against allowed clock skew.

**You cannot infer valid deletion time from collection names alone** if records inside the collection have differing `expiresAt` values.

---

## 5. Time bucketing: grouping data by hour, day, or month

Forms of time buckets:

~~~text
A partition:
  (tenantId, deviceId, eventDay)

A collection:
  events_2026_11

A table:
  events_2026_q4

A key prefix:
  TENANT#7#DAY#2026-11-14#EVENT#9001
~~~

The **logical bucket** unit does not always match the unit an engine can drop quickly.

### 5.1. Estimating size from write rate

One device writes 10 events/second, each averaging 400 logical bytes:

~~~text
One minute: 10 × 60 × 400 = 240,000 bytes
One hour:   10 × 3,600 × 400 = 14,400,000 bytes
One day:    10 × 86,400 × 400 = 345,600,000 bytes
~~~

Roughly **14.4 MB/hour** or **345.6 MB/day** in decimal units, before replication, indexes, metadata, tombstones, and compression.

Across 1,000 similar devices, logical data is around **345.6 GB/day**. Retaining 90 days at steady load yields **31.104 TB** of logical data before overhead.

Thus, even a single-device daily bucket can become large, and a system-wide daily bucket is vastly larger. Never choose bucket sizes out of habit without calculating growth rates.

### 5.2. Tradeoffs by bucket width

| Criterion | Wide bucket (month) | Narrow bucket (hour) |
|---|---|---|
| Size per group | Larger | Smaller |
| Number of groups to manage | Fewer | Many |
| Multi-day queries | Fewer groups to scan | May need to merge many groups |
| Group-level deletion granularity | Coarse | Finer |
| Late-arriving data | Writes into one large group | May reopen many older groups |
| Metadata and indexes | Fewer admin objects | Potentially huge object counts |
| Concentrated write load | Can get hot | Current bucket can still get hot |

Too narrow a bucket can spawn millions of tiny partitions or collections. Too wide a bucket makes management and deletion units misaligned with retention precision.

### 5.3. Time buckets do not automatically solve hot spots

If one tenant produces 50,000 events/second, hourly buckets still funnel every write within that hour into one partition unless the key adds a sharding component.

You can add:

~~~text
partition = (tenantId, eventHour, hashBucket)
hashBucket = stableHash(eventId) mod 16
~~~

Writes spread across 16 partitions, though APIs must merge results across those buckets. Both the hash function and `eventId` must remain deterministic across retries; otherwise, a retried event could land in a different partition and duplicate.

## 6. Item-by-item deletion versus time-group deletion

Deletion can happen at several levels:

| Deletion level | Example | Characteristics |
|---|---|---|
| Item/document | Delete one event by specific ID | Flexible, yet high write/delete volume |
| Multiple items by query | `deleteMany` or batch APIs | Cuts coordination round trips, still incurs per-item update costs |
| Logical partition | Delete data for `(deviceId, eventDay)` | Not necessarily instant physical erasure |
| Collection/table | Drop `events_2026_10` | Can remove a whole group structurally, yet requires every item to be eligible |
| Archive object | Delete an exported data bundle | Must manage manifests, versions, and storage policies |

### 6.1. Why deleting millions of items can be expensive

If 30 million documents expire on the same day:

- Each delete may update data structures, indexes, and replication logs.
- Background purge/compaction can fall behind.
- Cleanup I/O can contend with online queries.
- Data may linger in snapshots/backups.
- Retry and reconciliation overhead grows if deletes fail mid-way.

Batch commands cut network round trips compared to 30 million individual calls, yet they do not reduce internal storage I/O to zero.

### 6.2. Dropping a whole bucket is not always safe

Drop an entire bucket only when:

1. **Every record** in the bucket has reached its retention cutoff per policy.
2. Zero records carry legal holds or retention exceptions.
3. Required archives and rollups have been verified.
4. No valid writes remain, or late arrivals are handled separately.
5. No active read paths still require accessing that group.
6. Replicas, backups, and access controls are handled per policy.
7. The drop action is authorized, audited, and post-verified.

If October's bucket holds even one document retained until December, **you cannot drop the entire October collection** in early November without losing data that must be kept.

### 6.3. DELETE a partition differs from DROP TABLE

A partition keyed by `eventDay` in Cassandra is still only a **logical partition**. Deleting a partition via CQL generates tombstones; it is not equivalent to dropping an entire table with minimal metadata cost.

Never claim in a design doc that "daily partitioning gives O(1) deletion" unless the DBMS actually provides that guarantee. Real costs must be measured against engine, retention, replication factor, and workload.

---

## 7. Tiered rotation: hot, warm, cold, archive, purge

A common lifecycle:

~~~mermaid
flowchart LR
    A["Ingestion"] --> B["Hot raw data"]
    B --> C["Warm data"]
    C --> D["Cold storage"]
    D --> E["Verified archive"]
    E --> F["Purge"]
    B --> G["Hourly rollup"]
    G --> H["Aggregated storage"]
~~~

Not every system needs all five tiers.

### 7.1. Hot

Recent, write-heavy, frequently queried data. Typically has indexes for real-time APIs, replicas meeting SLOs, and caches for critical queries.

### 7.2. Warm

Data modified less and queried more sparsely. May use fewer indexes or lower-cost storage configs, while still accounting for late arrivals and supplemental updates.

### 7.3. Cold

Data that must be kept without needing instant API serving. Aims to optimize storage costs, accepting higher retrieval latency when contracts permit.

### 7.4. Archive

Exported and verified data packages carrying schema version, checksums, manifests, access controls, encryption, and restore capability. Archives serve long-term retention and lookup, **distinct from backups** meant for disaster recovery.

### 7.5. Rollup

Raw data can be aggregated into hourly or daily summaries:

~~~json
{
  "deviceId": "sensor-01",
  "hour": "2026-11-14T08:00:00Z",
  "sampleCount": 3600,
  "minTemperatureC": 26.1,
  "maxTemperatureC": 32.4,
  "sumTemperatureC": 105120.0,
  "avgTemperatureC": 29.2
}
~~~

Once raw records are deleted, rollups cannot reconstruct the 3,600 original readings. Distinguish which data requires **raw detail** versus summarized figures.

### 7.6. Purge

Data that is expired and has no remaining retention obligation is removed per workflow. APIs no longer returning the data is a necessary condition in many systems, yet insufficient to prove all physical copies are gone.

## 8. MongoDB: monthly collections and rotation mechanics

One data layout:

~~~text
sensor_events_2026_10
sensor_events_2026_11
sensor_events_2026_12
~~~

Creating November's collection in `mongosh`:

~~~javascript
db.createCollection("sensor_events_2026_11");

db.getCollection("sensor_events_2026_11").createIndex({
  tenantId: 1,
  deviceId: 1,
  eventAt: -1,
  eventId: -1
});
~~~

Writing data:

~~~javascript
db.getCollection("sensor_events_2026_11").insertOne({
  eventId: "event-9001",
  tenantId: "tenant-7",
  deviceId: "sensor-01",
  eventAt: ISODate("2026-11-14T08:15:27.123Z"),
  ingestedAt: ISODate("2026-11-14T08:15:30Z"),
  temperatureC: 29.1
});
~~~

### 8.1. Querying the right collection

~~~javascript
db.getCollection("sensor_events_2026_11").find(
  {
    tenantId: "tenant-7",
    deviceId: "sensor-01",
    eventAt: {
      $gte: ISODate("2026-11-14T00:00:00Z"),
      $lt: ISODate("2026-11-15T00:00:00Z")
    }
  },
  {
    _id: 0,
    eventId: 1,
    eventAt: 1,
    temperatureC: 1
  }
).sort({ eventAt: -1, eventId: -1 }).limit(100);
~~~

If a query spans two months, the application reads both collections and **merges by `eventAt DESC, eventId DESC`**. Keep a deterministic tie-breaker because two events can share a timestamp.

### 8.2. Dropping an eligible collection

Once every document in October's collection has expired and safety preconditions are verified, an illustrative drop:

~~~javascript
db.getCollection("sensor_events_2026_10").drop();
~~~

**This destroys the entire collection**; never run it in live environments without approvals, dry runs, reconciliation, and operational procedures.

Pre-drop checklist:

- The collection holds only data belonging to that period and policy.
- Zero legal holds exist.
- Archival or rollup completed if required.
- The bucket is closed to writes, or late events route elsewhere.
- No API still depends on reading that collection.
- Backups/snapshots and restore policies are explicitly defined.
- The collection name comes from a validated bucket registry, never an untrusted string.

### 8.3. Why not create a collection per tenant-day?

10,000 tenants with 90-day retention could generate up to **900,000 collections** if each tenant-day has data. Every collection and index adds metadata and operational overhead.

Consequently, **system-wide** monthly collections with tenant indexes inside are often easier to manage—or pick another layout for your scale. Measure quotas, overhead, and multi-collection query patterns before choosing rotation granularity.

## 9. MongoDB TTL: deleting by per-document deadline

MongoDB supports TTL indexes on timestamp fields with compatible types.

### 9.1. TTL via `expiresAt`

~~~javascript
db.sensor_events.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

Write:

~~~javascript
db.sensor_events.insertOne({
  eventId: "event-9001",
  eventAt: ISODate("2026-11-10T08:15:27Z"),
  ingestedAt: ISODate("2026-11-14T08:15:30Z"),
  expiresAt: ISODate("2026-12-14T08:15:30Z"),
  temperatureC: 29.1
});
~~~

`expireAfterSeconds: 0` marks documents eligible at `expiresAt`. However, **the TTL monitor runs asynchronously**, so documents can remain present past expiration. APIs forbidden from returning expired records must filter by expiration timestamp themselves rather than relying solely on background cleanup.

Technical requirements:

- The TTL field must use a type supported by TTL indexes, typically BSON Date.
- Documents missing the field or using the wrong type will not expire as intended.
- Mass simultaneous expirations can create backlogs and cleanup load.
- Timezones and `expiresAt` formulas must be standardized.
- TTL indexes do not automatically handle preservation exceptions or backups.

### 9.2. Fixed TTL from ingestion time

When every record in a collection stays for 30 × 24 hours from `ingestedAt`:

~~~javascript
db.sensor_events.createIndex(
  { ingestedAt: 1 },
  { expireAfterSeconds: 2592000 }
);
~~~

This is simple yet inflexible if some records stay 7 days and others 90 days. Separate collections by policy or use per-document `expiresAt` as requirements dictate.

### 9.3. MongoDB time-series collections

Example:

~~~javascript
db.createCollection("device_measurements", {
  timeseries: {
    timeField: "eventAt",
    metaField: "metadata",
    granularity: "hours"
  },
  expireAfterSeconds: 2592000
});
~~~

Internal buckets of a time-series collection are managed by MongoDB; time-series TTL follows engine expiration/cleanup semantics and does not promise physically purging individual measurements at the exact second of day 30.

**Distinguish three kinds of buckets:**

1. Internal buckets managed by the time-series storage engine.
2. Logical buckets inside keys, e.g., `(deviceId, eventDay)`.
3. Periodic collections created and dropped by the application.

They serve related goals yet are not equivalent.

---

## 10. Cassandra: TTL, partitions, and tombstones

Daily CQL table:

~~~sql
CREATE TABLE sensor_events_by_day (
    tenant_id text,
    device_id text,
    event_day date,
    event_at timestamp,
    event_id text,
    temperature_c double,
    PRIMARY KEY (
      (tenant_id, device_id, event_day),
      event_at,
      event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    event_id DESC
);
~~~

### 10.1. Writing with TTL

~~~sql
INSERT INTO sensor_events_by_day (
  tenant_id, device_id, event_day,
  event_at, event_id, temperature_c
) VALUES (
  'tenant-7', 'sensor-01', '2026-11-14',
  '2026-11-14T08:15:27Z', 'event-9001', 29.1
) USING TTL 2592000;
~~~

`2592000` seconds equals 30 × 24 hours. Using a fixed TTL at write time means a late event from days earlier sent today stays 30 days from write time, **not strictly 30 days from `eventAt`**.

### 10.2. Tombstones and physical cleanup costs

Cassandra uses tombstones and expiration metadata so replicas process deletions under its distributed guarantees. An expired record stops appearing in reads yet persists inside SSTables until compaction and safety conditions are satisfied.

Consequences:

- Scanning many tombstones raises query p95/p99 latencies.
- Compaction must process old versions and dead rows.
- Repair and replica synchronization govern deletion safety.
- Never arbitrarily shrink tombstone retention settings just to "clean faster."

### 10.3. Deleting a partition is not DROP TABLE

~~~sql
DELETE FROM sensor_events_by_day
WHERE tenant_id = 'tenant-7'
  AND device_id = 'sensor-01'
  AND event_day = '2026-10-01';
~~~

This is a logical partition delete by full partition key. It creates tombstones and **does not equate to dropping a periodic table with tiny metadata cost**.

Partitioning by day aids queries and bounds partition size, yet does not eliminate internal purge costs. If you create periodic tables to drop them whole, accept the extra schema, routing, index/metadata, and management overhead.

### 10.4. TimeWindowCompactionStrategy

For predominantly append-only time-series workloads with matching retention, consider TWCS:

~~~sql
ALTER TABLE sensor_events_by_day
WITH compaction = {
  'class': 'TimeWindowCompactionStrategy',
  'compaction_window_unit': 'DAYS',
  'compaction_window_size': '1'
};
~~~

TWCS assumes predictable write order, timestamps, and SSTable windows. Late arrivals, out-of-order overwrites, mixed TTLs, and frequent updates/deletes reduce its effectiveness. **Having a timestamp column does not automatically make TWCS optimal.** Evaluate against your DBMS version, repair strategy, and real workload.

## 11. DynamoDB: asynchronous TTL and table rotation

DynamoDB TTL uses a **Number attribute containing Unix epoch time in seconds**.

Logical item example:

~~~json
{
  "PK": "TENANT#7#DEVICE#sensor-01#DAY#2026-11-14",
  "SK": "EVENT#2026-11-14T08:15:27.123Z#event-9001",
  "eventId": "event-9001",
  "temperatureC": 29.1,
  "expiresAtEpoch": 1790000000
}
~~~

`1790000000` is **strictly illustrative of numeric format**; in production, compute exact deadlines from your retention policy instead of copying sample values.

Two required steps:

1. Enable TTL on the table for the `expiresAtEpoch` attribute.
2. Write accurate epoch seconds on every item.

Simply naming an attribute `expiresAtEpoch` **without enabling TTL** will never make DynamoDB delete items.

DynamoDB TTL cleanup is **asynchronous**. Eligible items can remain queryable until swept; if APIs must not return expired items, enforce timestamp filters explicitly.

### 11.1. Periodic tables

You can organize tables as:

~~~text
sensor_events_2026_10
sensor_events_2026_11
sensor_events_2026_12
~~~

Once an older table is fully eligible for deletion, dropping the table is an operational option. Tradeoffs:

- Clean unit for wiping a whole period.
- Requires managing many tables, permissions, billing modes, quotas, and monitoring.
- Cross-period queries must read multiple tables and merge results.
- Late data may reopen older periods or require a late stream.
- Backups/PITR and GSIs have separate lifecycles; dropping a table does not prove backup copies vanished.

Comparison:

| Single table + TTL | Multiple periodic tables |
|---|---|
| Simple routing | Clear drop unit |
| Supports per-item deadlines | Drop only once all items expire |
| TTL has cleanup lag | Overhead creating/managing tables |
| Queries hit one table | Multi-period queries need fan-out/merge |
| Supports mixed policies via `expiresAt` | Needs uniform policy per table |

Neither is universally superior; choose based on retention, queries, and operational costs.

## 12. Key-range systems and garbage collection

In systems like HBase or Bigtable, row keys might look like:

~~~text
sensor-01#2026-11-14T08:15:27Z#event-9001
~~~

Nearby row keys are stored and routed in key-range order. Note:

- Keys starting with monotonically increasing timestamps can cause write hotspots under range partitioning.
- Cell age limits or max version counts may be configured per product.
- Physical deletion / garbage collection does not necessarily occur at the exact expiration moment.
- Never assume an "atomic, cheap drop arbitrary key range" primitive exists across all engines.

Using hash prefixes to spread writes forces time-range queries to scan across multiple key ranges—a tradeoff between **write distribution** and **time-based management/reads**.

---

## 13. Late arrivals: what happens once a bucket is closed?

Suppose a sensor goes offline for 5 days and backfills its readings.

If buckets use `eventAt`, events may belong to an older bucket. If that bucket is already `SEALED` or `ARCHIVED`, late writes violate the assumption that "old data never changes."

Strategies:

| Strategy | Handling | Tradeoff |
|---|---|---|
| Write to old bucket | Accept late events in original period | Hard to know when a bucket is truly immutable |
| Late-arrival collection | Store late events separately | Queries and rollups must merge multiple sources |
| Reject overly late events | Clear cutoff boundary | Risk losing valid business events |
| Bucket by ingestion | Store in receipt period | Event-time queries become more complex |

### 13.1. Watermarks

If producers guarantee **at most 48 hours of delay**, Day 10's bucket may be eligible to close once the day boundary plus 48 hours pass, **provided queues, backfills, and clock skew also stay within contract**.

Watermarks depend on:

- Producer compliance with delay bounds.
- Queue residency and retry durations.
- Source clock accuracy.
- Historical backfill pipelines.
- Handling of out-of-bounds events.

Never confuse:

- **Allowed lateness:** window accepting events for an older period.
- **Retention:** how long data must or may be kept.
- **Purge lag:** time between eligibility and policy-driven removal.

These three numbers can all differ.

### 13.2. A sealed bucket is not yet a deleted bucket

Normal writes may stop while the bucket stays readable for 30 days. A bucket is purged only after retention and all exception rules are independently verified.

## 14. State machine for rotation

A bucket can move through states:

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CLOSING
    CLOSING --> SEALED
    SEALED --> ARCHIVING
    ARCHIVING --> ARCHIVED
    ARCHIVED --> PURGE_ELIGIBLE
    PURGE_ELIGIBLE --> PURGED
    CLOSING --> OPEN: Controlled reopen
    ARCHIVING --> ARCHIVING: Retry
    PURGE_ELIGIBLE --> SEALED: Hold detected
~~~

| State | Meaning | Behavior |
|---|---|---|
| `OPEN` | Bucket accepting writes | Normal reads and writes |
| `CLOSING` | Period ending soon | Drain queues, check late arrivals |
| `SEALED` | Closed to normal writes | Readable; ready for archive/rollup |
| `ARCHIVING` | Exporting and verifying | Do not purge if export fails |
| `ARCHIVED` | Archive verified | Reduces reliance on hot tier |
| `PURGE_ELIGIBLE` | Meets policy cutoff | Final check before destructive action |
| `PURGED` | Purge completed per system definition | Emit audit; track copies per separate contracts |

### 14.1. Bucket registry

Metadata:

~~~json
{
  "bucketId": "sensor_events_2026_10",
  "intervalStart": "2026-10-01T00:00:00Z",
  "intervalEnd": "2026-11-01T00:00:00Z",
  "policyVersion": 3,
  "retentionClock": "eventAt",
  "state": "SEALED",
  "legalHoldCount": 0,
  "archiveManifestId": "archive-202610",
  "archiveVerified": false,
  "pendingWrites": 0
}
~~~

This is an application-managed logical registry, not a built-in object in every NoSQL engine.

### 14.2. Purge preconditions

~~~text
canPurge(bucket) =
  bucket.state == PURGE_ELIGIBLE
  AND bucket.intervalEnd <= retentionCutoff
  AND bucket.archiveVerifiedIfRequired
  AND bucket.legalHoldCount == 0
  AND bucket.pendingWrites == 0
  AND bucket.deletionApproved
~~~

In production, re-verify metadata right at execution time and prevent concurrent workers from mutating the bucket simultaneously. A stale registry snapshot may no longer be accurate.

## 15. Archive before delete: two phases with reconciliation

### 15.1. Phase 1 — Copy and verify

1. Select only `SEALED` buckets matching policy.
2. Export using a snapshot or method with clear consistency semantics.
3. Write data with schema version, compression, encryption, and manifest.
4. Compute checksums, record count, key bounds, and metadata.
5. Validate file format and readability/decryption.
6. Reconcile IDs/counts/checksums commensurate with risk.
7. Mark archive succeeded only after verification passes.

**A successful upload does not prove an archive is accurate or restorable.**

### 15.2. Phase 2 — Delete source

1. Perform a final check on policy, deadline, legal holds, and late writes.
2. Verify manifest/rollup completion.
3. Cut off read/write traffic to the source slated to drop.
4. Execute under granted permissions with dry runs and audit logs.
5. Verify operation outcome.
6. Track backups/snapshots and physical reclamation per separate policies.

If archive checksums fail or records are missing, **do not purge**. Workers may retry without duplicating corrupted data, or halt in a failed state for operator intervention.

### 15.3. Archives differ from backups

Backups exist for incident recovery and rolling back system state over a window. Archives store data for long-term policy retention or rare queries. The latest backup is not automatically a compliant archive with proper schema, integrity, and searchability.

## 16. Rollups and deleting raw data

Suppose one hour contains 3,600 readings. A rollup should store:

~~~text
count = 3600
sum = total value
min = minimum
max = maximum
average = sum / count
~~~

If events arrive late or retry:

- Each event needs a stable ID.
- The pipeline needs idempotency or bucket recomputation.
- Events arriving after a rollup seals need an explicit update path.
- Never delete raw data until rollups are verified.
- If statistics depend on units, preserve unit/conversion metadata.

Rollups may be retained longer than raw events, yet are not automatically anonymous; summaries can still pertain to sensitive individuals or entities.

## 17. Legal holds and per-user deletion requests

### 17.1. Legal holds block dropping an entire bucket

October's collection contains one record under preservation hold. Dropping the entire collection would wrongly destroy that record.

Options to consider:

- Copy the held record to an isolated hold store **if policy permits**.
- Retain the entire bucket and document the reason and exception cost.
- Design finer-grained retention/policy buckets for future periods.

Never mechanically "copy held record then drop" if policy forbids moving locations, changing formats, or creating extra copies.

### 17.2. Individual deletion requests before bucket deadline

A user requests erasure while a monthly bucket is still within general retention. You cannot wait for the end-of-month drop if regulations mandate earlier fulfillment.

You need selective deletion paths able to locate every related copy:

~~~text
userId
  ├── raw events
  ├── related aggregates
  ├── search index
  ├── cache
  ├── exports / archives
  └── backups / snapshots per policy
~~~

A system should log deletion requests so restoring an older backup never reintroduces validly deleted records back to users against policy.

### 17.3. Logical deletion versus physical deletion

Three states:

1. **Expired:** past deadline.
2. **Not visible:** APIs no longer return the data.
3. **Physically purged:** engine and in-scope copies have removed the data.

A `deleted: true` flag or empty query result captures only part of the picture. Never report physical purge complete if backups, caches, or archives remain unverified.

## 18. Rotation schedulers must be safe

A daily cron job should never compute "current month minus one" and blindly drop that collection name.

### 18.1. Recommended workflow

~~~text
1. Load active policy and policyVersion.
2. Compute retentionCutoff in UTC.
3. List buckets from the registry.
4. Select buckets with intervalEnd <= cutoff.
5. Exclude unsealed buckets, holds, or pending writes.
6. Confirm archive/rollup verification.
7. Produce dry-run report: bucket, period, size, owner, eligibility reason.
8. Check approvals/safety gates.
9. Claim bucket via lease or conditional state transition.
10. Revalidate and execute DBMS drop/delete.
11. Record audit log and reconcile results.
12. Alert if cleanup fails or purge lag breaches threshold.
~~~

### 18.2. Pseudocode

~~~python
def rotate_buckets(registry, policy, now_utc):
    cutoff = policy.retention_cutoff(now_utc)

    for bucket in registry.list_candidates(cutoff):
        if bucket.interval_end > cutoff:
            continue
        if not bucket.is_sealed:
            continue
        if bucket.has_legal_hold or bucket.has_pending_writes:
            continue
        if not bucket.archive_verified_if_required:
            continue

        # Claim must be concurrency-safe.
        if not registry.claim_for_purge(bucket.id):
            continue

        try:
            registry.revalidate(bucket.id, policy)
            delete_or_drop_bucket(bucket)
            verify_purge_request(bucket)
            registry.mark_purged(bucket.id)
        except Exception as exc:
            registry.mark_failed(bucket.id, str(exc))
            raise
~~~

This is **pseudocode**, not a production script. `verify_purge_request` must reflect engine semantics: an accepted command does not necessarily mean all physical copies are gone.

### 18.3. Preventing two workers from colliding

Use leases/locks or conditional state transitions. If Worker A sees a bucket as eligible and Worker B places a legal hold before the drop fires, the stale check is invalid. **Revalidation must happen immediately adjacent to the destructive step** with coordination blocking concurrent state changes.

Retries must be idempotent at the target level: never drop a newly recreated collection sharing the same name or delete the wrong bucket version.

## 19. Observability and cost control

Never monitor only cron exit code `0`. A command-level success can still leave expired records sitting for days or degrade queries with tombstones.

| Metric | Meaning |
|---|---|
| `oldestLiveRecordAge` | Age of oldest data still served |
| `purgeLagP95/P99` | Time from deadline to contracted cleanup |
| `archiveLag` | Sealed buckets awaiting archival |
| `rawBytesByAge` | Raw storage footprint by age |
| `bucketCount` | Active buckets/collections managed |
| `largestBucketBytes` | Groups risking overgrowth |
| `lateArrivalRate` | Arrivals violating watermark |
| `legalHoldBucketCount` | Groups retained under exceptions |
| `tombstoneScan/CompactionBacklog` | Cleanup overhead in tombstone engines |
| `readFanoutBuckets` | Buckets scanned per API request |
| `archiveVerificationFailures` | Checksum mismatches or missing data |
| `purgeRetryRate` | Cleanup failures |
| `restoreTestSuccess` | Whether archives actually restore cleanly |

### 19.1. Retention drift

Example:

~~~text
Policy: raw expires after 30 days
Observed: 36-day-old raw data still present
~~~

Drift may stem from TTL monitor backlogs, active holds, wrong `expiresAt`, failed archives, or halted schedulers.

Distinguish **valid exceptions** from **policy violations**; some overdue buckets are intentionally held rather than broken automation.

### 19.2. Measuring cross-bucket read costs

A "latest 100 events" query might hit today's bucket, yesterday's bucket, and several older ones for quiet devices. With hash buckets, a single period adds multiple partitions to merge.

Track **end-to-end** p95/p99 latency, buckets queried per call, rows examined, and response sizes. Time-based rotation must not make read APIs unpredictable.

---

## 20. Strategy selection matrix

| Criterion | Per-item TTL | Key bucket + TTL | Periodic collection/table |
|---|---|---|---|
| Per-item deadlines | Flexible | Flexible if TTL fits | Hard to drop if items mix deadlines |
| Cleanup unit | Item | Item/partition per engine | Whole collection/table |
| Time-range queries | Needs suitable index | Routes by period | Routes across collections/tables |
| Late arrivals | Easy if not rejected | May write old bucket | May reopen period or use late stream |
| Admin metadata | Usually lower | Many logical partitions | Potentially many schemas/indexes/objects |
| Tombstones/cleanup | DBMS-dependent | Not immune to tombstones | Drop has dedicated semantics |
| Legal holds | Manageable per item | May block partition purge | One hold blocks entire collection |
| Deletion granularity | Per TTL, async sweep | Per TTL and key | Width of period |
| Cross-period queries | Single query/index | Scans multiple partitions | Scans multiple collections |
| Implementation cost | TTL policy/monitoring | Bucket router, partition sizing | Bucket registry, create/drop/index/backup |

You can combine patterns: TTL for item-level deadlines, daily buckets for reads, monthly collections for archival/drops, and hourly rollups for longer history. Each layer adds operational complexity—add one only for clear benefit.

## 21. Exercise: IoT platform data lifecycle

Hypothetical system:

- 50,000 devices.
- Each emits an average of 1 event/second.
- 1% of devices burst up to 100 events/second.
- Average logical event size: 300 bytes.
- Raw online retention: 30 days.
- Hourly rollups kept for 18 months.
- Contracted max lateness: 48 hours; historical backfills take a separate path.
- Legal holds apply to selected events.
- APIs read latest 100 events or last 24 hours.
- Expired data must not appear even while physical deletion lags.

### 21.1. Analysis tasks

1. Choose `eventAt` or `ingestedAt` for bucketing, and specify which drives expiration.
2. Calculate hourly/daily bucket sizes for normal versus bursty devices.
3. Design Cassandra partition and clustering keys.
4. Propose MongoDB TTL indexes or collection rotation.
5. Explain how DynamoDB TTL can still return expired items without filtering.
6. Define bucket states and the 48-hour watermark.
7. Handle legal holds before dropping buckets.
8. Verify rollups before deleting raw data.
9. Design a multi-bucket query API with deterministic ordering.
10. List the three most critical metrics to catch retention drift and runaway costs.

### 21.2. Average capacity calculation

~~~text
50,000 devices × 1 event/second
= 50,000 events/second

50,000 × 86,400 × 300 bytes
= 1,296,000,000,000 bytes/day
≈ 1.296 TB/day of logical data
~~~

Retaining 30 days equals **38.88 TB** of raw logical data before indexes, replicas, compression, backups, and peak surges. Retention and bucket design directly govern capacity.

### 21.3. Peak-device calculation

~~~text
100 events/second × 86,400 × 300 bytes
= 2,592,000,000 bytes/day
≈ 2.592 GB/day for one device
~~~

Partitioning by `(device, day)` can grow too large for some workloads. Hourly buckets shrink each unit without distributing intra-hour write spikes; add hash buckets when needed, accepting read fan-out.

### 21.4. Reference design sketch

~~~text
Raw:
  partition = (deviceId, eventDay)
  sort = (eventAt DESC, eventId DESC)

Policy:
  30-day retention from defined anchor
  expiresAt/TTL aligned with anchor

Late arrivals:
  within 48 hours -> update valid bucket
  beyond 48 hours -> late stream or dedicated handling rule

Rollup:
  (deviceId, eventHour) -> count, sum, min, max
  eventId used to prevent double counting

Rotation:
  OPEN -> SEALED -> ROLLUP_VERIFIED
       -> ARCHIVE_VERIFIED_IF_REQUIRED
       -> PURGE_ELIGIBLE -> PURGED
~~~

Discussion point: if bucketing uses `eventAt` while retention counts from `ingestedAt`, events in the same bucket get different deadlines. You cannot safely decide when to drop an entire bucket solely from its event-date name unless arrival delay is strictly bounded and verified.

## 22. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "TTL deletes at the exact second of expiration." | Physical cleanup may be asynchronous. |
| "Missing from queries means gone from backups." | Read visibility and physical copy cleanup differ. |
| "Daily partitioning makes dropping partitions free." | Logical partitions and tables/collections are distinct units. |
| "Partition DELETE in Cassandra avoids tombstones." | `DELETE`/TTL generates tombstones and compaction overhead. |
| "Shorter collection intervals are always better." | Too many collections/indexes add metadata and fan-out overhead. |
| "Late arrivals just write back to the old bucket." | That bucket may already be sealed, archived, or purged. |
| "Retention always runs on event time." | It may run on ingestion, commit, or business milestones. |
| "Rollups contain no sensitive data." | Aggregated data may still fall under protection policies. |
| "Archive upload success means you can delete the source." | Must verify schema, counts, checksums, and restore capability. |
| "At month-end, drop last month's collection." | Must check deadlines, legal holds, late arrivals, and archives. |
| "Just lower tombstone grace to clean Cassandra faster." | Changes risk deletion/repair safety; understand engine behavior. |
| "Bucket drops satisfy individual erasure requests." | Selective deletion may be required before bucket deadlines. |
| "Cron exit 0 proves retention works." | Track actual data age, backlogs, and purge lag. |
| "Backups and archives are the same thing." | Purposes, policies, and queryability usually differ. |

## 23. Conclusion

**Time-bucket deletion and data rotation** connect **retention policies, key design, DBMS deletion capabilities, and safe operations**.

Core principles:

1. **Define policy before choosing TTL:** which data, kept until when, counted from which clock, and subject to which exceptions.
2. **Size buckets to the workload:** write rates, tenant skew, partition size, read fan-out, and desired deletion granularity.
3. **Separate TTL from group drops:** item TTLs sweep asynchronously; dropping collections/tables is valid only when every record inside is eligible.
4. **Understand engine traits:** MongoDB TTL/time-series, Cassandra tombstones/TWCS, and DynamoDB TTL/table rotation work differently.
5. **Handle late events:** define watermarks, sealed-bucket rules, and backfill streams.
6. **Reconcile archives/rollups:** never purge raw data before retained outputs are verified.
7. **Respect exceptions:** legal holds, personal erasure requests, authorization, and backups can block drops.
8. **Automate safely:** registries, dry runs, leases, checkpoints, audits, and retries.
9. **Measure real outcomes:** data age, purge lag, storage cost, tombstones, and cross-bucket p95/p99 latency.

A strong data lifecycle design does more than write and read fast; it **retains what must be kept, tiers data cleanly as it ages, and deletes what is eligible through verifiable workflows**.
