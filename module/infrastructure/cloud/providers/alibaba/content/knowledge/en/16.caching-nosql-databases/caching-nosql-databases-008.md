# Tablestore and Partition Key Design for High-Throughput Data Access

## 1. The Problem: A Billion-Row Table Can Still Bottleneck on One Key

An e-commerce system on **Alibaba Cloud** stores order event histories, user activity, and warehouse sensor telemetry. Data grows fast; order updates alone can reach tens of thousands of operations per second during a promotion. The engineering team wants to use **Tablestore** (also called Table Store/OTS) to store well-keyed data with fast single-row or key-range reads, without operating their own NoSQL cluster.

A naive design keys the table by `(timestamp, orderId)`. Because timestamps increase monotonically, every new record writes to the upper end of the key range. **The table may hold huge volume, yet a single partition absorbs the hot load**; automatic server splits do not cure this when all incoming writes target the tail end of the range. Another pitfall is `(tenantId, eventTime, eventId)`: most tenants generate modest load, yet one giant tenant can overheat **a single partition key value** that cannot split any further along that key.

This lesson explains how to solve these issues through **upfront key design**, query modeling, calculated hash/bucket distribution, secondary indexes, capacity units, paginated scans, and large-scale testing.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud from accounts, RAM/VPC/ECS/OSS, and databases to containers/serverless, event integration, observability, security, scaling, and cost control. This lesson belongs to the **Caching and NoSQL Databases** chapter: distinguishing key-oriented persistent storage from caches, and designing NoSQL schemas to withstand skewed traffic.

### Objectives

1. Describe the **Tablestore Wide Column model**, primary keys, partition keys, attribute columns, and *key-range* partitioning.
2. Understand why **a single partition key value cannot split further** regardless of row count; distinguish key-level hotspots from partition-level hotspots.
3. Choose keys from **access patterns**: `GetRow`, `GetRange`, index queries, and sort order requirements.
4. Evaluate `UserId`, `DeviceId`, `OrderId`, `Timestamp`, `Status`, tenant ID, hash prefixes/salts, and time buckets.
5. Design **high-cardinality, deterministic sharding** and time-based fan-out/merge with explicit trade-off analysis.
6. Distinguish **local/global secondary indexes**, search indexes, read consistency, and index maintenance costs.
7. Calculate **read/write Capacity Units (CUs)**, reserved vs. on-demand throughput, and hot-key throttling risks.
8. Use the **Tablestore Java SDK** to create tables, write/read single rows, and paginate ranges with continuation tokens.
9. Handle bursts, batch partial failures, backoffs, duplicate events, and schema/partition-key migrations.
10. Build test plans, security, monitoring, billing estimates, and runbooks for large datasets.

**Scope:** Focuses on Tablestore's **Wide Column model**, not **Time Series model**, **Search Index**, or Redis/Tair. Throughput numbers and cost scenarios are calculation examples, not guaranteed benchmarks or quotas for a specific live instance.

## 2. What Is Tablestore and Does It Fit This Problem?

**Alibaba Cloud Tablestore** is a managed NoSQL table storage service offering data models and access patterns suited for business logs, activity histories, IoT, device profiles, order records, and large-scale key lookups. In the **Wide Column model**, each row is uniquely identified by a **primary key of 1 to 4 columns**; beyond key columns, attributes are flexible per row without declaring a fixed RDS-like table schema.

| Service | Suitable Need | Do Not Confuse With |
| --- | --- | --- |
| **Tablestore Wide Column** | Durable storage, `GetRow`/range scans, massive row counts, well-designed keys | No multi-partition SQL JOINs/transactions like RDS |
| **Tablestore Time Series model** | Time-series data with specialized model and APIs | Not all telemetry tables must default to Wide Column |
| **Tablestore Search Index** | Multi-condition filters, full-text, aggregations | Supplementary index with sync lag and storage/compute charges |
| **ApsaraDB RDS** | Relational transactions, JOINs, strong constraints, ad-hoc queries | Does not scale NoSQL range partitions identically |
| **Tair / Redis** | Hot caches, counters, fast TTLs, sessions/rate limits | Caches normally shouldn't hold full durable history |
| **OSS** | Large objects/files, archives, images/videos | Not built for single-row composite-key read/write |

**Example:** store event metadata and status metrics in Tablestore; store raw JSON blobs or original images in OSS; keep financial order transactions in RDS; keep leaderboards/caches in Tair. Never blindly force payment tables needing multi-row ACID into Wide Column just to "go NoSQL."

## 3. Three Structures You Must Understand: Primary Key, Partition Key, Partition

Example Wide Column key layout:

~~~text
Table name: device_events

Primary key columns in exact order:
  1. device_id     STRING   ← partition key
  2. event_ts_ms   INTEGER  ← clustering/range key
  3. event_id      STRING   ← tie-breaker for uniqueness

Attribute columns (flexible):
  temperature_c    DOUBLE
  status           STRING
  payload_uri      STRING
~~~

**The first primary key column is always the partition key** in Wide Column—never a separate attribute chosen independently. Tablestore sorts rows lexicographically by the composite primary key; rows sharing `device_id` sort ascending by `event_ts_ms`, then `event_id`.

| Term | Practical Meaning |
| --- | --- |
| **Primary key** | 1–4 columns uniquely identifying a row. Must be supplied in full for `GetRow` |
| **Partition key** | **First column** of the primary key, used to split data into partition ranges |
| **Range/sort columns** | Remaining primary key columns defining row order within the same prefix |
| **Partition** | A contiguous range of partition key values automatically split/merged by Tablestore |
| **Partition key value** | One concrete value like `device-17`; all rows sharing it live in the **same partition** |
| **Attribute columns** | Non-primary-key values; do not route writes when keying by primary key |

### 3.1. A Partition Is Not a Single Partition Key Value

~~~mermaid
flowchart TB
    W["Rows with deviceId, eventTs, eventId"] --> PART{"Compare first partition key value"}
    PART --> A["Partition P1: device-000 ... device-099"]
    PART --> B["Partition P2: device-100 ... device-499"]
    PART --> C["Partition P3: device-500 ... device-999"]
    B --> D["device-217: many rows with varying eventTs"]
    B --> E["device-218: many rows with varying eventTs"]
~~~

Split boundaries and ranges above are **illustrative only**; Tablestore manages physical splits internally. One partition can hold many partition key values; **all rows sharing the same partition key value must stay on the same partition**, so if one value like `device-217` turns ultra-hot, normal range splitting cannot spread its rows across multiple partitions.

### 3.2. Automatic Partition Splitting Does Not Cure Every Hotspot

Tablestore splits and merges partitions automatically as storage and load grow. However:

- **Hot key:** one single partition key value takes most traffic → split the **logical key** via buckets/hashes if queries allow.
- **Hot range:** monotonically increasing partition keys (`timestamp`, `order_number`) pack writes at the tail → use hash prefixes or distributed keys.
- **Hot tenant:** few customers where one giant tenant dominates → bare `tenant_id` as partition key pins the whole tenant to one partition.
- **Cold partition:** historical ranges receive few queries while live traffic hits new ranges → uneven reserved throughput distribution.

Alibaba Cloud docs recommend **keeping data under a single partition key value below ~10 GB** to avoid oversized/hot keys. This is a **design guideline, not a hard ceiling**. Even well under 10 GB, a single partition key taking 20,000 writes/sec still bottlenecks.

## 4. Critical Schema Constraints Decided Upfront

| Property | Limit / Meaning | Design Impact |
| --- | --- | --- |
| Primary key column count | **1–4 columns** | Longer composite keys must concatenate values into one column |
| Partition key | **First** primary key column | Must be selected before creating the table |
| Primary key data types | `STRING`, `INTEGER` (signed 64-bit), `BINARY` | Cannot use `DOUBLE` or schema timestamp types directly as PK |
| Primary key completeness | No key columns may be omitted | `GetRow` requires all key columns in exact order and types |
| Auto-increment PK | Allowed only on **non-partition PK columns** | Never use an auto-increment column as the partition key |
| Attribute columns | Flexible per row, supports versions/TTL | Unlike fixed RDS table schemas |
| Predefined columns | Typed columns declared for secondary/search indexes | Declare upfront or add under supported rules |
| Row order | **Ascending** across composite primary key | Encode reversed timestamps if needing newest-first reads |
| Primary key schema/order | **Immutable after table creation** | Changing partition keys requires a **new table and migration** |

Mistake example: creating `PRIMARY KEY (timestamp_ms, device_id)` and trying to swap it to `(device_id, timestamp_ms)` via metadata update. **Impossible**; you must create a new table, backfill, sync deltas, and cut over clients.

### 4.1. Single `orderId` vs. `tenantId + orderId`

~~~text
Design A: [order_id]                    (partition key: order_id)
Design B: [tenant_id, order_id]         (partition key: tenant_id)
Design C: [order_bucket, tenant_id, order_id]
                                        (partition key: order_bucket)
~~~

- **A**: `GetRow` by `orderId` is natural, yet sequential IDs risk *tail hotspots*.
- **B**: convenient for tenant-scoped queries and ranges, yet **a hot tenant cannot split** via Tablestore auto-splitting.
- **C**: spreads one tenant's writes across buckets; single-order lookup computes the bucket from the ID, while *tenant-wide* queries fan out across buckets or use a separate index/view.

No single answer fits every app; **query patterns and traffic skew** decide.

## 5. Design from Access Patterns, Not Column Lists

For e-commerce and IoT, list patterns upfront:

| Query | Expected Output | Illustrative Frequency | Requirement |
| --- | --- | --- | --- |
| Q1: Fetch event detail by `eventId` | 1 row | High | Full primary key or lookup index |
| Q2: Fetch 100 latest events for a device | Range by `deviceId + time` | Very high | Read same prefix, reverse/encoded timestamp |
| Q3: Ingest 30,000 device events/s | `PutRow`/batch write | High | Distributed keys, retries, CU sizing |
| Q4: Fetch 1-hour history of a mega-tenant | Range or index | Medium | Never funnel mega-tenant onto one hot partition |
| Q5: Look up orders by status `PAID`/`FAILED` | Many rows | Medium | Secondary/Search index; **never use status as main partition key** |
| Q6: Aggregate regional counts/revenue | Aggregations | Periodic | Search Index/analytics pipeline—never full-scan table continually |
| Q7: Purge raw data post-retention | TTL/archival | Daily | TTL, backups, index compatibility, and compliance |

**Rule:** High-frequency queries **unable** to tolerate wide fan-outs deserve a dedicated primary key, index, or denormalized view. Never optimize solely for fast writes and force every dashboard to full-scan the table.

### 5.1. Partition Key Decision Matrix

| Candidate | Cardinality | Load Distribution | Weakness |
| --- | --- | --- | --- |
| `userId` | Usually high | Good with many evenly active users | One viral influencer/account still heats up |
| `deviceId` | High across many devices | Ideal for per-device history queries | One ultra-busy gateway/device can overheat |
| `tenantId` | Potentially low and skewed | Good for uniform small/mid multi-tenant | One enterprise mega-tenant creates a hot value |
| `status`/`gender` | Very low | Poor | Millions of rows pile onto a few values |
| `timestamp` | High yet sequential | **Very poor** when writes target current time | Tail hotspot |
| Sequential `orderId` | High yet sequential | Risk of tail hotspot | Hash prefix distributes writes, loses contiguous scan |
| `hash(orderId)` | High, distributed | Good for deterministic point lookups | Global chronological scans are harder |
| `bucket + tenant + time` | Controlled bucket spread | Good with enough buckets and even load | Tenant queries require multi-bucket fan-out |

**High distinct counts do not guarantee even distribution** if keys **increase sequentially** or traffic hits a narrow key range. Evaluate **key ordering** and **request distribution**, not just distinct counts.

## 6. Key Ordering Rules: Prefixes and Range Queries

Tablestore Wide Column sorts rows **by composite primary key order**. Given `[device_id, event_ts_ms, event_id]`:

~~~text
device-017 | 1735500000000 | e001
device-017 | 1735500001000 | e002
device-017 | 1735500002000 | e003
device-018 | 1735500000000 | e004
~~~

Queries specifying `device-017` and an `event_ts_ms` window read contiguously by prefix; conversely, querying all rows at `1735500001000` across **all** devices does not match the leading prefix and requires wide scans or an index.

### 6.1. Fetching the 100 Latest Events

Two approaches:

1. Keep `event_ts_ms` ascending and use **reverse `GetRange`** with start/end bounds and `limit` (SDK supports `FORWARD`/`BACKWARD`).
2. Store a **reverse timestamp** in the key, e.g., `Long.MAX_VALUE - eventTsMs`, and scan forward. Keep encoding consistent and guard against overflows or malformed values.

Place `event_id` after timestamp for uniqueness so two events in the same millisecond stay distinct. Ensure `eventId` is genuinely unique (e.g., ULID/UUID) per `deviceId`; relying on timestamp alone overwrites colliding events.

### 6.2. GetRange Is Not Arbitrary SQL `WHERE`

`GetRange` scans a **primary-key interval**; attribute filters do not replace secondary/search indexes for non-key predicates. If the backend reads 1,000,000 rows to filter down to 100, **CUs and latency scale with scanned data**, not returned row count. Design prefixes/indexes to minimize scanned bytes.

## 7. Four Hotspot Patterns to Distinguish

~~~mermaid
flowchart TB
    W["30,000 writes/sec"] --> X{"How are keys distributed?"}
    X --> TS["Partition key = increasing timestamp"]
    X --> LOW["Partition key = status: 4 values"]
    X --> TEN["Partition key = tenantId: 1 mega-hot tenant"]
    X --> HASH["Partition key = distributed id/hash"]
    TS --> HOT["Tail hotspot"]
    LOW --> HOT2["Low-cardinality hotspot"]
    TEN --> HOT3["Single-value hotspot"]
    HASH --> GOOD["Distributes load when ranges split"]
    GOOD -. "Still measure because skew can occur" .-> HOT3
~~~

| Scenario | Why Splitting Isn't Enough | Design Fix |
| --- | --- | --- |
| Monotonic timestamp | Writes pile at the upper end of the keyspace | Put `deviceId/userId` first or add hash prefixes |
| Only 4 statuses | Only 4 values; cannot spread widely | Never use status as main partition key |
| One tenant drives 80% traffic | Rows sharing one `tenantId` never split across partitions | Salt `tenantId` into `N` buckets by event/order |
| One device emits 5,000 writes/s | That single `deviceId` is a hot value | Salt by eventId/time if needed, fan out on read |
| Many hash buckets yet batch writes target one bucket | Client import concentrates on one group | Interleave/parallelize writes across buckets |

**A hot partition does not always mean the table lacks aggregate capacity.** Unlike scaling RDS CPU vertically, Tablestore requires fixing partition key design and per-key request skew before throwing reserved throughput at the problem.

## 8. Technique 1: Pick a Distributed Natural Key Preserving Range Locality

Across millions of evenly active devices, this key:

~~~text
PK = (device_id, event_ts_ms, event_id)
~~~

works well for:

- Ingesting telemetry from many independent `device_id`s.
- Reading one device's history over a time window.
- Reading the latest 100 events for a device (reverse range).
- Local transactions scoped to rows sharing one partition key (when enabled and supported by API).

**Drawback:** an ultra-busy `device_id` or one exceeding the ~10 GB per-value guideline creates a hotspot. In that case, switch to bucketing or day/month partitioning, accepting explicit read fan-out trade-offs.

### 8.1. Device + Date as Leading Key

If a single device's history grows indefinitely, combine:

~~~text
device_day_key = deviceId + "|" + yyyyMMdd
PK = (device_day_key, event_ts_ms, event_id)
~~~

This caps data per partition key value per day, simplifying storage and TTLs. **However**, if one device takes massive writes during the **current day**, today's `device_day_key` still heats up. Add eventId buckets/hashes or hourly splits if needed.

## 9. Technique 2: Hash Prefixes for Sequential Keys

Suppose `orderId` increments `000001`, `000002`, `000003`, ... and needs point lookups. Prepend a **deterministic hash** of `orderId`:

~~~text
orderId      hash bucket (hypothetical)    partition key
000001       11                            11#000001
000002       03                            03#000002
000003       14                            14#000003
000004       06                            06#000004
~~~

No external lookup mapping is needed to read an order: `hash(orderId) % N` always produces the same bucket if algorithm, encoding, and version remain fixed.

### 9.1. Deterministic Bucket Function in Java

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class OtsShardKey {
    private OtsShardKey() {}

    public static String forOrder(String orderId) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(orderId.getBytes(StandardCharsets.UTF_8));
            int firstByte = digest[0] & 0xFF;
            int bucket = firstByte % 16; // Example 16 buckets: 00..15
            return String.format("%02d#%s", bucket, orderId);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
~~~

**Note:** Java `String.hashCode()` is also deterministic per String, yet bucket counts, encoding, and hash evolution must stay consistent across services. This is *sharding*, **not** cryptographic password hashing.

### 9.2. Choosing `N` Buckets Properly

**Never assume 16 buckets automatically create 16 physical partitions**: Tablestore partitions by key range and starts new tables with **one partition**. Hash prefixes simply give Tablestore split points to divide across as data/load grows; pair bulk loads with **supported pre-splitting**.

Changing `N` from 16 to 64 after data is written **changes old `orderId` buckets**, breaking point lookups unless keys are versioned or migrated. Store `shard_version` in metadata/keys or pick a **stable hash prefix space** upfront and evolve carefully.

## 10. Technique 3: Salting an Ultra-Hot Tenant or Device

If the app reads tenant event timelines yet one mega-tenant dominates traffic, use:

~~~text
PK = (tenant_bucket, event_ts_ms, event_id)
tenant_bucket = tenantId + "#" + (stableHash(eventId) % 32)
~~~

For `t-big`, 32 buckets spread writes **by `eventId`**. Rows inside each `tenant_bucket` remain time-ordered. This resolves a **hot single tenant value**, unlike `hash(tenantId) % 32` which still maps that tenant into **one single bucket**.

### 10.1. Read-Side Trade-Off

To fetch the **latest 20 events for `t-big`**, you must:

1. Read the latest 20 rows from **each** of the 32 buckets (32 `GetRange` calls).
2. Merge-sort the 32 ordered lists by `event_ts_ms` in the app.
3. Pick the top 20 globally, breaking ties deterministically with `event_id`.
4. Track **32 independent cursors** for subsequent pagination.

**Trade-off:** writes scale cleanly, yet reads incur **fan-out, extra read CUs, latency, and merge complexity**. If tenant timeline reads are ultra-frequent, consider a **materialized view**, **secondary/search index**, or revised access pattern rather than blindly salting everything.

### 10.2. When Is Random Salting Acceptable?

Appending a random salt spreads writes when **point lookups by logical key are never needed**, such as append-only log ingest. If you later need `GetRow` by `eventId`, you must maintain an external `(eventId → salt)` index or fan out across every salt. **Random salts cannot be recomputed from `eventId`**; deterministic hashes are superior for point lookups.

## 11. Technique 4: Time Bucketing and Hot/Cold Separation

Operational data is often time-skewed: the last 24 hours get hammered continuously while 2-year-old records are read only for audits.

~~~text
Raw recent events:
  table: events_hot
  PK: (device_bucket, event_ts_ms, event_id)
  TTL: e.g., 30-day retention, subject to index/version limits

Historical events:
  table: events_archive
  PK: (device_month, event_ts_ms, event_id)
  TTL: per compliance, potentially -1

Raw payloads:
  OSS path: oss://.../date/device/event.json
~~~

**This is a tiered architecture, not an automatic feature of `GetRange`.** Build export/stream/ETL jobs, count/checksum verification, replay handling, and safe purge timing so no data is lost. For purely analytical history, OSS/MaxCompute often beats keeping billions of cold rows hot.

### 11.1. Date-First Partition Keys Still Overheat Today

`(yyyyMMdd, eventId)` puts **date** first, giving very low cardinality when millions of today's events hit the exact same date value. Better for write-heavy global feeds:

~~~text
PK = (bucket_day, timestamp_ms, event_id)
bucket_day = yyyyMMdd + "#" + hash(event_id) % 64
~~~

However, reading all of today's events requires 64 range scans; weigh global timeline frequency first. If most queries filter by device, `(device_id, timestamp)` is far simpler and cheaper.

### 11.2. TTL and Versioning

Tablestore supports **TTL** for attribute expiration and **`maxVersions`** for multi-versioned cells. TTL is not an instant second-accurate deletion job. With **secondary indexes**, docs require the base table to set `maxVersions=1`, and either `TTL = -1` (no expiration) or **`Allow Updates = No`** when TTL ≠ `-1`. Search Indexes also enforce specific TTL/update prerequisites.

Before enabling TTL on mutable tables, check index compatibility, backups, compliance, and SDK behavior. Never shorten retention purely to save money if audits require longer history.

## 12. Secondary Indexes When the Primary Key Doesn't Fit Every Query

Primary keys optimize `GetRow` and prefix ranges. If a dashboard queries `status='FAILED' AND tenantId='t01'` where `status` is an attribute, base range scans burn excessive read CUs. **Secondary Indexes** build separate index tables keyed differently.

~~~mermaid
flowchart LR
    MAIN["Base table: PK=(bucket,eventTs,eventId)"] --> IDX1["Local index: same partition key"]
    MAIN --> IDX2["Global index: partition key can differ"]
    MAIN --> SEARCH["Search index: multi-filter, full-text, aggregations"]
    IDX1 --> CONS1["Synchronous, strong consistency"]
    IDX2 --> CONS2["Asynchronous, eventual consistency"]
    SEARCH --> CONS3["Index refresh lag and extra fees"]
~~~

| Type | Index Partition Key | Sync Mode | Best For |
| --- | --- | --- | --- |
| **Local Secondary Index (LSI)** | **Must match base table's first partition key column** | **Synchronous**, strong read consistency per docs | Extra sort/lookup dimensions inside same partition key |
| **Global Secondary Index (GSI)** | Can use another primary key or predefined column | **Asynchronous**, eventual consistency | Lookups by attributes outside base partition key |
| **Search Index** | Does not rely on composite PK ordering | Separate async index pipeline with lag | Multi-condition, full-text, geo, aggregations |

Because LSI shares the base partition key, it **never fixes a hot tenant** on the base table. For GSI, its **leading index column** must also avoid hotspots: picking 4-value `status` creates a **hot index** even if the base table is well distributed.

### 12.1. GSI for Lookup by Event ID

~~~text
events base PK:
  tenant_bucket, event_ts_ms, event_id

GSI PK:
  event_id, tenant_bucket, event_ts_ms
~~~

GSI resolves `event_id` without knowing bucket/ts, optionally fetching uncovered columns from the base table afterward. Because GSI syncs **asynchronously**, querying right after `PutRow` may miss newly written events. Flows requiring immediate read-after-write should stay on primary-key paths or appropriate consistency modes.

### 12.2. Filters Do Not Make Scans Cheap

Adding a post-scan attribute filter `status='FAILED'` does not act like an index. Range queries still consume read CUs based on scanned rows per API accounting rules. For frequent off-key queries, build a GSI, Search Index, or materialized view.

### 12.3. Never Index Every Field Blindly

Every index adds storage, write amplification, and update charges, and complicates schema evolution. Create indexes strictly for verified access patterns while tracking lag, storage, write latency, and CUs before/after.

## 13. Local Transactions, Secondary Indexes, and Consistency

Tablestore Wide Column supports **local transactions** across rows sharing the **same partition key** when enabled on the table and supported by SDK/API. It does not replace cross-partition RDS transactions.

| Scenario | Approach |
| --- | --- |
| Update two rows sharing `device_id=device-17` | Use local transaction after enabling and verifying scope |
| Transfer state from tenant-A to tenant-B | Never expect cross-partition ACID; use saga/idempotency/outbox |
| Multi-item payments and inventory | RDS transactions / invariant-enforcing workflows |
| Event bus redelivering one `eventId` | Conditional write on a deterministic row key |

**Salting one tenant into 32 buckets** separates that tenant's events across different partition keys, so local transactions can no longer span across buckets. Weigh throughput against atomicity scope.

### 13.1. `BatchWriteRow` Is Not a Transaction

Java SDK `batchWriteRow` executes each row write **independently**; one failed row does not roll back peers. Inspect `response.isAllSucceed()` and `getFailedRows()`, retrying only failed rows idempotently. For atomic multi-row updates inside one key namespace, use local transactions where suitable.

## 14. Capacity Units (CUs) and Sizing

Tablestore meters throughput in **Capacity Units (CUs)**:

- **1 read CU** covers roughly **4 KB** of read data; larger reads round up in 4 KB increments.
- **1 write CU** covers writing primary key + attributes up to roughly **4 KB**.
- Exact rules vary across `GetRow`, `GetRange`, `BatchGetRow`, and conditional writes; e.g., scanning 3.3 KB in a range consumes 1 read CU per API rules.
- **CUs do not equal QPS**: multi-row reads burn multiple CUs; a 7 KB row write burns ~2 write CUs.

### 14.1. 30,000 Writes/s Example

Assume **30,000 events/s**, each row **2 KB** (key + attributes), i.e., 1 write CU/row:

\[
30{,}000 \times 1 = 30{,}000 \text{ write CU/s}.
\]

If average row size grows to **7 KB**, needing 2 write CUs/row:

\[
30{,}000 \times 2 = 60{,}000 \text{ write CU/s}.
\]

This is a **rough estimate** before index writes, conditional read CUs, retries, duplicate events, traffic bursts, and per-key/partition caps. High table-wide reserved CUs **will not save** a single hot key.

### 14.2. Reserved vs. On-Demand

| Mode | Meaning | Trade-offs |
| --- | --- | --- |
| **Reserved read/write** | Guaranteed table CUs/s on **high-performance instances** per conditions | Billed even while idle; needs sizing |
| **On-demand/metered** | Traffic above reserved or zero reserved set | Elastic, yet higher per-CU unit rate per docs |
| **Capacity instance** | Storage/performance tier with separate config | Does not support reserved throughput per docs |
| **High-performance instance** | High read/write throughput with configurable reserved CUs | Account for storage/index/quotas |

New tables may start with **one partition**; as partitions split, reserved CUs divide across them. Thus raising reserved throughput without fixing key skew often fails to unblock a hot key.

### 14.3. When One Key Runs Too Hot

Tablestore docs note a single partition key consuming **over 10,000 CU/s** can hit `OTSCapacityUnitExhausted` because on-demand capacity cannot indefinitely scale one single key. **Never treat 10,000 as a table-wide cap or guaranteed per-key SLA**; instance mode, partition load, and reserved CUs also apply.

## 15. Pre-Splitting Before Bulk Imports

Tablestore splits partitions as tables grow, yet a **brand-new** table may lack enough partitions for sudden massive ingestion. Docs recommend:

1. Design a distributed partition key **first**.
2. Interleave writes across key groups rather than importing in strict ascending order.
3. Spread imports across rate-limited workers with backoff retries and partial-failure handling.
4. For **pre-splitting**, check `CreateTable`/API support and coordinate with Tablestore support per product terms rather than assuming partitions appear automatically.
5. Measure CUs, error codes, p95/p99, partition counts/split points, and cost.

**Pre-splitting cannot divide a single `tenantId=t-big` value across partitions** because it is one logical key value.

## 16. Java SDK: Creating a Wide Column Table with Composite Key

Sample **Tablestore Java SDK** code for a sandbox instance. Initialize `SyncClient` using the endpoint/instance and **RAM role + STS credentials** or org-approved identity—**never** hardcode AccessKeys. Class names match Tablestore SDK for Java 2026 docs:

~~~java
import com.alicloud.openservices.tablestore.SyncClient;
import com.alicloud.openservices.tablestore.model.*;

public final class OtsSchemaDemo {
    public static void createEventsTable(SyncClient client) {
        TableMeta meta = new TableMeta("device_events_lab");
        meta.addPrimaryKeyColumn(
                new PrimaryKeySchema("device_id", PrimaryKeyType.STRING));
        meta.addPrimaryKeyColumn(
                new PrimaryKeySchema("event_ts_ms", PrimaryKeyType.INTEGER));
        meta.addPrimaryKeyColumn(
                new PrimaryKeySchema("event_id", PrimaryKeyType.STRING));

        TableOptions options = new TableOptions();
        options.setTimeToLive(-1);   // Never expire in lab.
        options.setMaxVersions(1);  // Keep one version per attribute.

        CreateTableRequest req = new CreateTableRequest(meta, options);
        client.createTable(req);
        // Wait until table is READY before writing: OTSTableNotReady can occur.
    }
}
~~~

**Prerequisites before running:** compatible Java SDK installed, Region-matched endpoint, table does not already exist, and role holds `CreateTable` permission. Defining this method does nothing until invoked. Tables incur storage/throughput billing.

### 16.1. Schema Order Is Immutable

In `device_events_lab`, `device_id` is the partition key and the remaining two are sort keys. You cannot mutate `(device_id, event_ts_ms, event_id)` to `(event_ts_ms, device_id, event_id)` via `UpdateTable`. New sort orders require adding indexes or migrating to a new table.

### 16.2. `MaxVersions` and Indexes

If planning secondary indexes, set `maxVersions=1`, configure index-compatible TTLs, and declare predefined columns for indexed fields. Do not confuse attribute cell version timestamps with `event_ts_ms` in the primary key—they are **separate mechanisms**.

## 17. Java SDK: `PutRow` and `GetRow` with Full Keys

~~~java
import com.alicloud.openservices.tablestore.SyncClient;
import com.alicloud.openservices.tablestore.model.*;

public final class OtsRowDemo {
    private static final String TABLE = "device_events_lab";

    public static PrimaryKey eventKey(String device, long tsMs, String id) {
        PrimaryKeyBuilder b = PrimaryKeyBuilder.createPrimaryKeyBuilder();
        b.addPrimaryKeyColumn("device_id", PrimaryKeyValue.fromString(device));
        b.addPrimaryKeyColumn("event_ts_ms", PrimaryKeyValue.fromLong(tsMs));
        b.addPrimaryKeyColumn("event_id", PrimaryKeyValue.fromString(id));
        return b.build();
    }

    public static void write(SyncClient client) {
        PrimaryKey pk = eventKey("device-017", 1735500000000L, "e001");
        RowPutChange change = new RowPutChange(TABLE, pk);
        change.addColumn("status", ColumnValue.fromString("ok"));
        change.addColumn("temperature_c", ColumnValue.fromDouble(24.5));
        client.putRow(new PutRowRequest(change));
    }

    public static Row read(SyncClient client) {
        PrimaryKey pk = eventKey("device-017", 1735500000000L, "e001");
        SingleRowQueryCriteria q = new SingleRowQueryCriteria(TABLE, pk);
        q.setMaxVersions(1);
        return client.getRow(new GetRowRequest(q)).getRow();
    }
}
~~~

**`GetRow` requires all three primary key values** in exact order and types. If callers know only `event_id`, add an index/lookup table or change the schema. Calling `PutRow` on an existing composite key updates/overwrites attribute versions; when event buses redeliver messages, use **conditional writes and idempotency** rather than blindly overwriting.

### 17.1. Never Put PII in Primary Keys

`device-017`, `e001`, and timestamps are synthetic. In real systems, use pseudonymous IDs, explicit epoch milliseconds/UTC timezones, uniqueness checks, and schema versioning. Keys appear in logs and traces, so embedding emails, phone numbers, or national IDs leaks PII.

## 18. Java SDK: `GetRange` and `nextStartPrimaryKey`

Per Java SDK docs, a single `GetRange` returns **at most 5,000 rows or 4 MB**, whichever hits first. Always paginate using `nextStartPrimaryKey`.

~~~java
import com.alicloud.openservices.tablestore.SyncClient;
import com.alicloud.openservices.tablestore.model.*;

public final class OtsRangeDemo {
    public static void readDeviceRange(SyncClient client) {
        RangeRowQueryCriteria q = new RangeRowQueryCriteria("device_events_lab");

        PrimaryKeyBuilder start = PrimaryKeyBuilder.createPrimaryKeyBuilder();
        start.addPrimaryKeyColumn("device_id",
                PrimaryKeyValue.fromString("device-017"));
        start.addPrimaryKeyColumn("event_ts_ms",
                PrimaryKeyValue.fromLong(1735500000000L));
        start.addPrimaryKeyColumn("event_id", PrimaryKeyValue.INF_MIN);

        PrimaryKeyBuilder end = PrimaryKeyBuilder.createPrimaryKeyBuilder();
        end.addPrimaryKeyColumn("device_id",
                PrimaryKeyValue.fromString("device-017"));
        end.addPrimaryKeyColumn("event_ts_ms",
                PrimaryKeyValue.fromLong(1735600000000L));
        end.addPrimaryKeyColumn("event_id", PrimaryKeyValue.INF_MIN);

        q.setInclusiveStartPrimaryKey(start.build());
        q.setExclusiveEndPrimaryKey(end.build());
        q.setMaxVersions(1);
        q.setLimit(100); // 100 rows/page, not the entire range.

        int pages = 0;
        while (pages < 10) { // Lab safety cap against infinite scans.
            GetRangeResponse response = client.getRange(new GetRangeRequest(q));
            for (Row row : response.getRows()) {
                System.out.println(row.getPrimaryKey());
            }
            PrimaryKey next = response.getNextStartPrimaryKey();
            if (next == null) break;
            q.setInclusiveStartPrimaryKey(next);
            pages++;
        }
    }
}
~~~

This executes a **forward range** from `event_ts_ms >= startTs` up to before `endTs` for `device_id`, supplying all three PK columns. `event_id = INF_MIN` acts as a negative-infinity boundary for the third column—**not** a data value written to rows. `limit=100` caps each page, though pages may return fewer rows.

**Fetching newest first:** set `criteria.setDirection(Direction.BACKWARD)`, remembering that in backward scans, **`startPrimaryKey` must be greater than `endPrimaryKey`** (`INF_MAX` down to `INF_MIN`). Never flip Direction while keeping forward start/end bounds. Scanning across multiple device IDs requires careful composite boundary and pagination logic.

### 18.1. Paginating Fan-Out Across 32 Buckets

For a tenant sharded across 32 buckets, maintain **separate cursors per bucket**, query each bucket, merge by `(timestamp, eventId)`, and encode all 32 cursors into your API continuation token. For new writes arriving mid-pagination, define **snapshot cutoffs and deduplication**, since no single `GetRange` gives a global snapshot across 32 buckets.

## 19. `BatchWriteRow`, Partial Failures, and Idempotency

`BatchWriteRow` reduces round-trip overhead for bulk writes, yet **is not a transaction**:

~~~text
Batch request with 4 writes:
  row A: SUCCESS
  row B: SUCCESS
  row C: FAILED (temporary/throttle)
  row D: SUCCESS

Check:
  response.isAllSucceed()
  response.getFailedRows()

Retry only C when appropriate; A/B/D are not rolled back automatically.
~~~

Enforce **bounded concurrency**, sensible batch sizes, exponential backoff with jitter, and retry budgets. Use **deterministic keys**, existence conditions for immutable events, and business idempotency so retries after lost responses never overwrite or duplicate data.

| Error Code | Handling Step | Immediate Retry? |
| --- | --- | --- |
| `OTSTableNotReady` | Wait for table load after creation | Delayed retry |
| `OTSPartitionUnavailable`, `OTSServerBusy`, `OTSTimeout` | Transient; check service health | Bounded retry with backoff |
| `OTSCapacityUnitExhausted` | Check hot keys, reserved/on-demand, shed load | **Never** retry at full speed |
| `OTSFlowControl` | Rate limit; inspect traffic patterns/quotas | Do not flood; contact support if persistent |
| `OTSConditionCheckFail` | Write precondition failed | No if business conflict |
| `OTSParameterInvalid` | Wrong schema/type/bounds/syntax | No; fix request |
| `OTSRowOperationConflict` | Concurrent writes hit same row | Conditional retry after version check |

**In batch calls**, inspect every row status; an API call returning without throwing an exception can still contain partial row failures.

### 19.1. Redelivered Events

If `PutRow` committed yet the client timed out before receiving the reply, retrying with the same deterministic key writes **the same row** instead of creating a duplicate. Generating a fresh UUID per retry creates duplicate rows. Conditional writes ("row must not exist") guard immutable events; on condition failure during retry, verify the existing row matches the incoming payload.

## 20. Large Bulk Imports: Distribute Keys Before Raising Concurrency

Suppose you need to import 500 million events ordered by ascending timestamp:

~~~text
Poor import approach:
  worker-1 writes 00:00 → 01:00
  worker-2 writes 01:00 → 02:00
  ...
  Each worker pounds a hot range sequentially.

Better distributed approach:
  partition by hash(deviceId/eventId) or buckets
  workers interleave across multiple buckets
  cap max outstanding requests, rate limits, retries/jitter
  monitor CU/s, p95, and errors continuously.
~~~

Higher concurrency is not always faster; on a hot partition, extra threads worsen throttling, retry amplification, and spend. Separate **attempted QPS** from **successful QPS**. For massive imports, consider **`TableStoreWriter` or the Java async SDK** and discuss pre-splitting with product support.

### 20.1. Designing Backfill Checkpoints

Each worker should persist recoverable checkpoints: `(source partition, source offset, schema version, last successful key, batch ID)`. Post-crash replays from checkpoints must be **idempotent**. With Kafka/EventBridge/MNS, never commit/delete offsets before writes and checkpoints persist under *at-least-once* logic.

## 21. Security: VPC, RAM, Encryption, and Sensitive Data

Tablestore works alongside Alibaba Cloud's access-control stack:

| Layer | Decision | Best Practice |
| --- | --- | --- |
| **Region/instance** | Co-locate data per residency rules | Match ACK/ECS/FC Region to cut latency |
| **Endpoint/network** | **VPC** endpoint for VPC clients; HTTPS/TLS | Never use public endpoints just to ease debugging |
| **RAM roles/STS** | Short-lived app identity, narrow Action/Resource scope | Never hardcode root AccessKeys in SDK |
| **Table permissions** | Scope reads/writes to exact tables/ops | Separate reader/writer/admin roles |
| **SSE/KMS** | Encryption at rest per table/instance support | Check SSE settings at creation; some cannot change later |
| **Transport security** | HTTPS endpoints and TLS verification | Never disable TLS verification |
| **Application auth** | Tenant isolation, block IDOR | RAM policies don't validate `tenantId` inside user HTTP requests |
| **Audit/logging** | Trace request IDs, CloudMonitor/SLS/ActionTrail per support | Mask PII, secrets, and sensitive row keys |
| **Backups/retention** | TTL, OSS exports, restore tests | TTL is not a backup |

### 21.1. Why Tenant ID in the Key Doesn't Isolate Tenants

If an API accepts `tenant_id` straight from an HTTP query string and reads Tablestore without authorization, user A can fetch tenant B's rows. Partition keys **route data**, not caller identity. Derive tenant identity from verified sessions/JWTs, enforce resource policies, and audit access.

### 21.2. RAM Policies in Applications

Tablestore RAM docs define system policies like `AliyunOTSFullAccess`, `AliyunOTSReadOnlyAccess`, and custom policies. Event-ingestion workers only need `PutRow`/`BatchWriteRow` on the target table—never grant instance-wide FullAccess. Always verify exact `Action` and `Resource` names in official docs rather than inventing policy ARNs.

### 21.3. Keys Holding Sensitive Data

Avoid using emails, phone numbers, or national IDs directly as partition keys unless necessary. Hashing or opaque IDs reduce raw exposure, yet **do not provide encryption**. Apply secret management, access controls, retention, and payload auditing.

## 22. Observability: Spotting Hotspots Before Users Complain

Monitor Tablestore across **app, table, index, and partition/key distribution**. When console/CloudMonitor metrics only show table-level aggregates, add **non-PII sampled bucket metrics** in the app to spot skew early.

| Layer | Metric / Question | When Anomalous |
| --- | --- | --- |
| Client SDK | p95/p99 latency, retries, timeouts | Check retry storms, network, hot keys |
| Successful vs. attempted QPS | Completed vs. attempted calls | Attempted climbs while successful stalls → throttling |
| Table CUs | Read/write CUs/s, reserved vs. on-demand | Mis-sizing, scan filters, or growing row sizes |
| Table errors | `OTSCapacityUnitExhausted`, `OTSFlowControl`, 5xx | Inspect hot partitions and capacity |
| Key distribution | Rows/traffic by hash bucket, top heavy tenants | One bucket/tenant dominates → skew |
| Indexes | GSI lag, index write load, search query latency | Stale queries or index bottleneck |
| Range reads | Rows scanned vs. returned, bytes, pages | Over-broad scans burning CUs |
| Data lifecycle | Storage bytes, rows, TTL/archival backlogs | Hot data bloat and rising fees |
| Security | RAM denies, endpoint changes, auth failures | Misconfigured app permissions or unauthorized edits |
| FinOps | Data storage, reserved/on-demand CUs, outbound traffic | Spend exceeding forecast |

### 22.1. Recommended Alerts

- Read/write p95 breaching SLO across consecutive windows, not single spikes.
- Sudden climbs in `OTSCapacityUnitExhausted` or `OTSFlowControl`.
- Successful write QPS drops while input event rates hold steady.
- Top 1% of partition key values or buckets absorb most writes.
- `GetRange` pages per request and scanned bytes rise disproportionately to returned rows.
- GSI lag exceeds business staleness tolerance, breaking read-after-write.
- Storage/index/CU bills overshoot budget or unexpected reserved-CU changes occur.

**Do not assume the Tablestore console shows per-key metrics automatically.** To build heavy-key heatmaps, instrument low-cardinality bucket labels in the app—never attach raw `userId` labels to Prometheus/SLS metrics.

## 23. Cost, Throughput, and Row Size Estimation

Per 2026 billing docs, Tablestore bills by **storage, read/write CUs, configured reserved throughput, and metered index/traffic usage**. **Pay-as-you-go has no automatic spend cap**; traffic surges and error retries drive bills upward.

~~~text
NoSQL data tier cost ≈
    Storage (base tables, indexes, versions)
  + Reserved read/write CUs if high-performance
  + On-demand read/write CUs
  + Search index capacity/storage if used
  + Outbound public traffic per rules
  + OSS exports / archives / pipelines
  + Monitoring / SLS / ETL / supporting network
~~~

### 23.1. One-Day Estimation Example

Assume **1,000 writes/s average** at **2 KB/event** with no indexes for a rough baseline:

\[
1{,}000\times86{,}400=86{,}400{,}000\text{ rows/day}.
\]

Raw data volume:

\[
86{,}400{,}000\times 2\text{ KB}\approx 172.8\text{ GB/day},
\]

using decimal KB, before overhead, indexes, compression, and cell versions. At **1 write CU/row**, this consumes roughly **86.4 million write CUs/day** before retries. Hot/cold tiering trims active storage/index spend at the cost of ETL/OSS operations.

### 23.2. Wide Rows Carry Cost Too

Table design docs note per-attribute value limits (e.g., 2 MB in guides) and recommend **keeping attribute counts per row well bounded** (under ~10,000 per best practices). Keep large payloads in OSS and store only metadata/URIs in Tablestore; project only needed columns rather than full-row reads.

### 23.3. Never Buy Reserved CUs Blindly on 429/Throttling

First isolate whether throttling stems from **aggregate CU pressure**, a **hot logical key**, an **unsplit new table**, **index/update amplification**, or **client retry storms**. For a single unsplittable hot tenant key, raising reserved throughput helps little or not at all. Fix key distribution and access patterns before adjusting billing capacity.

## 24. Hot-Data Caching Helps Reads, Not Hot Write Keys

Tair/Redis can cache hot `GetRow` replies or precomputed aggregates:

~~~mermaid
flowchart TB
    API["Spring Boot / Function Compute API"] --> CACHE{"Tair cache hit?"}
    CACHE -->|Hit| RESP["Return response"]
    CACHE -->|Miss| OTS["Tablestore GetRow / Index Query"]
    OTS --> FILL["Cache value + TTL/jitter"]
    FILL --> RESP
    INGEST["EventBridge / IoT ingest"] --> WRITE["Tablestore PutRow/BatchWriteRow"]
~~~

This **cuts read QPS** on hot rows, yet **does nothing to relieve write hotspots** during event ingestion. For strong post-write reads, add invalidation/TTL/versioning so cache never serves stale values. Avoid stampedes by coalescing misses or capping refresh concurrency.

## 25. Multi-Region Storage/Key Design and Event Integration

Running ACK in one Region, FC/EventBridge in another, and Tablestore in a primary Region adds latency, throughput, egress cost, residency, and recovery concerns. Never assume Tablestore instances auto-replicate across Regions by default.

- Pick **Tablestore instance endpoints** matching Region/VPC (VPC endpoint for in-VPC clients) with TLS and RAM auth.
- For OSS/EventBridge/MNS ingestion, check trigger **delivery semantics**; use deterministic event keys, idempotent writes, and dead-letter/replay paths.
- For **cross-region replication**, verify Global Table features and limits or build managed sync pipelines—never assume every table/index auto-syncs cross-Region.
- Global Tables carry restrictions on **LSI/GSI, TTL, versioning, and time-series models** per docs. Never rely on cross-region links for instant strong consistency.
- Maintain backups/exports and restore drills per RPO/RTO; replication does not guard against accidental deletes or bad writes.

## 26. Lab 1: Choosing a Partition Key from Access Patterns

**Goal:** Decide analytically among `timestamp`, `deviceId`, and hash buckets. Requires **no Alibaba Cloud account**.

### 26.1. Hypothetical Dataset

Assume **100,000 devices**, each averaging one event/minute, plus one aggregator gateway emitting **3,000 events/second**. Dashboard mix:

- 70% reads: "Latest 100 events for a `deviceId`."
- 20% reads: "Details of one `eventId`."
- 10% reads: "All events in the last 5 minutes for aggregation."
- 90% writes are append-only telemetry.

Comparison:

| Option | PK | Pros | Cons |
| --- | --- | --- | --- |
| A | `(eventTsMs, deviceId, eventId)` | Easy global time-range reads | Tail hotspot on current-time ingest |
| B | `(deviceId, eventTsMs, eventId)` | Ideal for Q1; thousands of `deviceId`s spread well | Ultra-hot gateway and oversized single-device history |
| C | `(deviceBucket, eventTsMs, eventId)` | `hash(eventId)%N` splits gateway load | Reading gateway history needs fan-out; Q2 needs GSI |
| D | `(bucketDay, eventTsMs, eventId)` | Spreads writes by day and buckets | Q1 requires fan-out or separate index/view |

**Guided solution:** Use **B for normal devices**, while routing the 3,000 events/s gateway through **`eventId`-bucketed keys** in a separate table or routing branch. This avoids forcing all 100,000 normal devices into complex fan-out queries just for one outlier.

### 26.2. Follow-Up Questions

1. With `(deviceId, eventTs)` only, if 2 events arrive in the same millisecond from one device, can a row be lost? **Yes—overwrite risk** on duplicate primary key; add `eventId`.
2. Does `hash(deviceId) % 32` split the hot gateway's load? **No**: one `deviceId` always hashes to one bucket.
3. How do you look up `eventId` when it isn't the leading PK column? Add a **GSI/lookup** keyed on `eventId` or redesign the key.
4. How do you aggregate all events per hour? Use **Search Index/analytics** or bucketed range fan-outs—never force a global timestamp partition key.

## 27. Lab 2: Creating a Sandbox Table, Writing, and Reading with the Java SDK

**Prerequisites:** Authorized Alibaba Cloud sandbox account, Tablestore instance in a supported Region, VPC/HTTPS access, secure RAM roles/STS, and approved table/CU budget. **Do not run** create/put operations while only reading. Zero production data and never grant account-wide FullAccess to apps.

### 27.1. Setup

1. Create/select a **sandbox Tablestore instance** (capacity or high-performance per goal) in the chosen Region.
2. Restrict the RAM role to only lab-table actions, including `CreateTable` if creating tables yourself.
3. Add a compatible **Tablestore SDK for Java** to your Java project, configuring endpoint, instance name, and STS/credentials securely.
4. Reuse a **singleton `SyncClient`** across the app lifecycle—never open a new TCP client per row; close on app shutdown per SDK docs.
5. Run `OtsSchemaDemo.createEventsTable(client)` **once** in sandbox and wait for Ready.
6. Run `OtsRowDemo.write(client)` then `read(client)`, verifying `status=ok` and `temperature_c=24.5`.
7. Run `OtsRangeDemo.readDeviceRange(client)` to check prefix rows and pagination cursors—never full-scan production tables.

### 27.2. Testing Key Construction

| Input | Composite PK | Expected |
| --- | --- | --- |
| `device-017`, 1735500000000, `e001` | `(device-017, 1735500000000, e001)` | Writes and reads exact row |
| `device-017`, 1735500000000, `e002` | Same timestamp, different `eventId` | Both rows coexist cleanly |
| `device-018`, 1735500000000, `e001` | Different `deviceId` | Independent row in separate key namespace |
| `e001` alone | Incomplete PK | Cannot `GetRow` directly under this schema |

**Avoid setting short TTLs** if planning secondary indexes; check `maxVersions` and index prerequisites first.

### 27.3. Cleanup

Only after saving outputs and confirming the lab table **holds nobody else's data**, the DBA/platform owner may drop **only the sandbox table/instance** created for this lab. Dropping tables is **destructive**; never put unconfirmed `DeleteTable` commands in copy-paste scripts.

## 28. Lab 3: Modeling Hotspots via Spreadsheet Without Heavy Cloud Load

Goal: quantify **traffic skew** without generating 30,000 live QPS or burning money.

Assume 10,000 writes/second: 50% from one mega-tenant, 50% spread across many tenants.

### 28.1. Design A: `tenantId` as Partition Key

~~~text
Total workload:         10,000 writes/s
Tenant t-big:            5,000 writes/s (50%)
Other tenants:           5,000 writes/s

PK = (tenantId, ts, eventId)
=> t-big pins 5,000 writes/s onto 1 partition key value.
~~~

Even if Tablestore splits partitions for other tenants, **`t-big` remains a single key value**. At 2 KB/row, `t-big` needs ~5,000 write CU/s; at 7 KB/row, ~10,000 write CU/s on that single key before retries/index writes.

### 28.2. Design B: Salt by Event ID Across 16 Buckets

~~~text
PK = (tenantId#hash(eventId)%16, ts, eventId)

With uniform hash distribution:
  Tenant t-big 5,000 writes/s / 16 ≈ 312.5 writes/s/bucket
  Each bucket is a distinct partition key value.
~~~

That is an **expected average**, not a guarantee every bucket gets exactly 312.5; hash correlations, retries, and physical partition merges can skew load. Check **physical partition split points** and measure live behavior rather than treating 16 logical buckets as 16 dedicated servers.

### 28.3. Read Trade-Off

If `t-big`'s history screen fetches the latest 100 events:

- Design A: one range scan by tenant prefix (if unthrottled).
- Design B: up to 16 range scans merged/sorted to return 100 rows, plus 16 cursors for pagination.

**Exercise:** Raise buckets to 64 in your spreadsheet, calculate expected writes/s/bucket and fan-out cost. Explain why more buckets aren't free and why **changing `N` requires versioning and a migration plan**.

## 29. Lab 4: Measuring CUs and Latency Under a Bounded Workload

**Prerequisites:** Sandbox table holding a few thousand dummy rows and an approved budget. Never intentionally exhaust CUs or trigger `OTSCapacityUnitExhausted` on shared accounts.

1. Seed synthetic rows across 100–1,000 `deviceId`s, tens of `eventId`s each (no need for millions).
2. Run a **rate-limited** batch, e.g., max 20 writes/s for 60 seconds; record successful QPS, latency, and consumed CUs.
3. Call `GetRow` on known keys; measure latency/CUs.
4. Call `GetRange` **within one device** (`limit=100`, 1–3 pages); log scanned vs. returned counts.
5. Call a broader range (in sandbox) and compare CUs against scanned byte size.
6. If approved to create a GSI, look up `eventId` via index and check lag/read-after-write behavior without mistaking one run for guaranteed consistency.
7. Extrapolate to 1,000 or 30,000 QPS on paper—**never** push live lab load that high.
8. Inspect CloudMonitor/instance usage and billing to connect CUs to spend.

**Expected outcome:** A comparative measurement table across `GetRow`, `GetRange`, and index queries demonstrating why broad scans cost more than targeted key reads and require pagination bounds.

## 30. Partition-Key Design Test Matrix

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| K01 | Create PK `[deviceId, ts, eventId]` | `deviceId` is partition key; column order immutable |
| K02 | Write two events with same device/ts, different `eventId` | Both rows coexist without overwriting |
| K03 | `PutRow` omitting a PK column | Rejected per schema rules |
| K04 | `GetRow` with full PK | Returns exact row or null if absent |
| K05 | `GetRow` using `eventId` alone | Unsupported directly on base PK |
| K06 | `GetRange` with device prefix and time bounds | Ordered rows without scanning other devices |
| K07 | Range > `limit` / 4 MB | Returns `nextStartPrimaryKey` to continue |
| K08 | Reverse `GetRange` | Uses `BACKWARD` direction with `start > end` |
| K09 | Partition key = monotonic timestamp | Tail hotspot; requires redesign |
| K10 | Partition key = `tenantId` with mega-tenant | Hot key persists despite table splits |
| K11 | `hash(eventId) % 16` inside tenant bucket | Spreads writes; measure physical skew |
| K12 | `hash(tenantId) % 16` for one mega-tenant | Does not split a single-tenant hot value |
| K13 | Change `N` buckets 16 → 64 without versioning | Old point lookups break |
| K14 | Query GSI right after write | Eventually consistent; read-after-write not guaranteed |
| K15 | Query Local Secondary Index | Synchronous strong consistency within same partition key |
| K16 | Secondary index with `maxVersions > 1` | Violates index prerequisite per docs |
| K17 | `BatchWriteRow` with one failed row | Successful peer rows are not rolled back |
| K18 | Conditional `PutRow` when `eventId` already exists | Fails condition cleanly per business logic |
| K19 | Local transaction on same PK value | Atomic when enabled and API-compliant |
| K20 | Local transaction across two salted buckets | Unsupported cross-partition ACID |
| K21 | On-demand hot key exceeds limit | Can throw `OTSCapacityUnitExhausted`; investigate skew |
| K22 | Insufficient RAM permissions | `AccessDenied`; raising CUs won't help |
| K23 | TTL expires audit-required rows | Check retention/backups before enabling TTL |
| K24 | App scales out 10× | CUs and successful QPS remain within SLO/quotas |
| K25 | Transient failover/5xx | Bounded backoff retries + idempotency |

Test reports must record **UTC timestamps, Region/instance/table, PK schema, `N` buckets, row counts, row sizes, CUs, successful QPS, p95/p99, error codes, and billing**. Never claim "achieved 30,000 QPS" solely from spreadsheet math.

## 31. Runbook: Diagnosing Tablestore Errors at the Right Layer

### 31.1. Symptom Matrix

| Symptom | Likely Cause | First Step |
| --- | --- | --- |
| `OTSCapacityUnitExhausted` | Hot key/partition or insufficient throughput | Check key distribution, CUs, reserved capacity, retries |
| `OTSFlowControl` | Request rate hits throttling ceiling | Slow down, review quotas/traffic patterns, contact support if sustained |
| `OTSPartitionUnavailable` | Partition loading/rebalancing | Bounded backoff retries and alert |
| `OTSServerBusy`, `OTSTimeout` | Transient server fault | Bounded retries; cross-check CloudMonitor |
| `OTSTableNotReady` | Newly created table still initializing | Wait for ready; avoid rapid recreate loops |
| `OTSParameterInvalid` | Wrong PK names/types/order, missing bounds/columns | Fix request/schema |
| `OTSConditionCheckFail` | Row existence/condition mismatch | Check idempotency/business preconditions |
| `OTSRowOperationConflict` | Concurrent writers collide on same row | Conditional/serialized updates, controlled retries |
| `OTSObjectNotExist` | Wrong instance/table/index name | Verify Region, endpoint, resource names |
| `AccessDenied` / auth error | Missing RAM action/resource or expired STS | Check role/session/endpoint—never broaden permissions recklessly |
| `GetRow` returns null right after write | Wrong composite PK, short TTL, or eventual index | Check full PK and query path |
| Search Index / GSI missing new row | Async index propagation lag | Inspect sync status; never rely on eventual for strong reads |
| p99 climbs as one tenant scales | Hot logical key, slow range scan, retry storm | Measure per-key QPS, scanned/returned ratios, CUs/request |
| Bill spikes despite low successful writes | On-demand CUs, retries/scans, storage/index fees | Audit consumed CUs, traffic, and index footprint |

### 31.2. Recommended Diagnostic Sequence

1. **Gather evidence:** UTC timestamp, instance/table, request ID, API, error code, SDK version, latency, attempted vs. successful throughput.
2. **Check access:** VPC Region/endpoint and RAM/STS role; fix `AccessDenied` via IAM, not partition keys.
3. **Verify schema:** primary key **order, types, completeness**, and TTL/version/index prerequisites.
4. **Check row sizes and CUs:** data size, read/write CUs, reserved/on-demand settings, and scan behavior.
5. **Check skew:** inspect anonymized key-distribution samples to spot hot tenants/devices or *tail ranges*.
6. **Check partition stats/split points** via `DescribeTable` and console where supported; never assume 16 buckets equal 16 partitions.
7. **Inspect app retries:** are infinite/tight retries amplifying 403/429/503s?
8. **Inspect indexes:** GSI eventual lag, index partition keys, write amplification, search memory/cost.
9. **Mitigate impact:** rate-limit hot tenants/workers, cache hot reads, reduce batch concurrency, pause imports—never delete data.
10. **Fix root cause:** redesign keys, salt mega-tenants or add hash prefixes, add indexes/materialized views, migrate if needed.
11. **Verify:** before/after successful QPS, p95/p99, error rate, data completeness, and bill.
12. **Write postmortem:** trigger, key design, guardrails, missing tests/alerts.

### 31.3. Why Never Retry Infinitely?

If a partition only accepts a fraction of attempted writes, retrying every failed request **5× immediately** multiplies attempted QPS far above successful QPS and worsens throttling. Enforce **concurrency caps, retry limits, backoff + jitter, and timeout budgets**; use DLQs/idempotent replay on event buses to prevent data loss.

## 32. Changing Partition Keys on a Live Table: Safe Migration

**Primary key schemas and column order are immutable** once a Wide Column table exists. Switching `(timestamp, deviceId, eventId)` to `(deviceId, timestamp, eventId)`, or introducing 64-bucket salting, requires migrating to a new table.

~~~mermaid
flowchart TB
    OLD["Old table: hot partition key"] --> NEW["Create new table with approved key"]
    NEW --> BACK["Checkpointed historical backfill"]
    BACK --> DUAL["Delta sync: dual-write or supported stream/CDC"]
    DUAL --> VERIFY["Compare counts/checksums, query accuracy, p95/CUs"]
    VERIFY --> CANARY["Canary reads/writes via feature flag"]
    CANARY --> CUT["Cut over read/write routes"]
    CUT --> MON["Monitor and hold rollback window"]
    MON --> ARCH["Archive/retire old table upon approval"]
~~~

### 32.1. Non-Skippable Steps

1. Profile live workloads, **access patterns**, and **top heavy keys**; verify the new schema resolves the hotspot.
2. Lock down **hash/shard function versions**, key encodings, separators, and legacy lookup logic.
3. Provision the new table with proper `maxVersions`, TTLs, indexes, pre-splits, and reserved CUs.
4. Backfill history across parallel key ranges using **rate-limited, checkpointed, idempotent writes**.
5. Capture **deltas** via CDC or dual-writes so mutations during backfill aren't lost; handle update/delete ordering, late events, and retries.
6. Reconcile counts/checksums per tenant/time bucket, accounting for **TTL-expired or deleted tombstones**.
7. Run shadow reads/canaries comparing pagination, ordering, consistency, and GSI lag.
8. With business approval, cut over progressively via feature flags while preserving a safe rollback window.
9. Never drop the old table until **zero missing rows**, idempotency, and RPO/RTO are confirmed.
10. Shut down dual-write/archival cleanly and update billing/monitoring.

### 32.2. Dual-Write Is Not Exactly-Once

Writing one event to two tables can leave **one succeeding and one failing**. Use outboxes/streams/replays, unique event keys, and reconciliation jobs. `BatchWriteRow` does not provide cross-table transactions. If cross-table strong consistency is mandatory, revisit data ownership and transaction boundaries instead of hoping dual-writes stay atomic.

### 32.3. Scaling from 16 Buckets to 64 Buckets

Switching `hash(eventId)%16` to `%64` remaps existing keys. Maintain `schemaVersion`/`shardVersion` with ordered fallback lookups, or migrate all rows into a new table under a consistent hash function. **Never** roll out a hash-function change across mismatched app Pods without a compatibility plan.

## 33. Case Study: Large-Scale Retail Logistics Logs

**Hypothetical scenario:** A logistics network runs 50,000 devices/scanners averaging 1 event per 10 seconds plus sync bursts. One special hub gateway emits 2,000 events/second; APIs routinely ask for "the latest 100 events for a device," while ops investigates failed deliveries by status or order ID.

### 33.1. Initial Sizing

Across 50,000 devices at 0.1 events/s/device:

\[
50{,}000\times0.1=5{,}000\text{ events/s steady state}.
\]

At ~2 KB/row, that's **5,000 write CU/s** before indexes/retries. Adding the 2,000 events/s gateway totals ~7,000 events/s. Measure peak bursts separately rather than assuming Tablestore guarantees a static number.

### 33.2. Splitting Access Across Two Tables When Justified

| Table / View | Primary Key | Serves | Conditions |
| --- | --- | --- | --- |
| `device_events` | `(deviceId, eventTsMs, eventId)` | Most devices, fast per-device history | Devices stay under hot-key bounds |
| `gateway_events` | `(gatewayBucket, eventTsMs, eventId)` | Ultra-hot gateway burst writes | `gatewayBucket=gatewayId#hash(eventId)%32` |
| `events_by_order` | `(orderIdHash, eventId)` or GSI | Lookup events by order | Pick materialized view vs. eventual GSI by consistency needs |
| `events_search` | Search index on `status`, `deviceId`, `orderId`, time | Ops error dashboards | Index delay, storage, and query fees |
| OSS archive | Objects by time/device | Raw historical payloads | Export/checksum/retention |

Splitting into two tables isn't mandatory if a single salted schema meets read/cost targets. However, separate tables avoid forcing **32-bucket fan-outs onto 49,999 normal devices** solely for one heavy gateway.

### 33.3. Data Flow

~~~mermaid
flowchart TB
    DEV["Devices / gateways"] --> ING["IoT/EventBridge/MNS ingestion"]
    ING --> VALID["Validate + normalize event + idempotency key"]
    VALID --> ROUTE{"Ultra-hot gateway?"}
    ROUTE -->|No| NORMAL["Tablestore device_events"]
    ROUTE -->|Yes| SALT["Compute stable event hash bucket"]
    SALT --> HOT["Tablestore gateway_events"]
    NORMAL --> SEARCH["Secondary/Search Index"]
    HOT --> SEARCH
    NORMAL --> ARCH["OSS archive per retention"]
    HOT --> ARCH
    API["Spring Boot API / ACK"] --> CACHE["Tair cache for hot reads"]
    CACHE --> NORMAL
    CACHE --> HOT
    DASH["Operations dashboard"] --> SEARCH
~~~

App logic guarantees deterministic event IDs across retries/routes, tracks schema versions, protects data privacy, and commits archive syncs only after verification.

### 33.4. Design Acceptance Criteria

- 99th-percentile read/write latency meets SLO **in sandbox benchmarks**, not just theoretical QPS.
- Hot gateway traffic splits across multiple logical bucket values with verified physical partition distribution.
- Device and gateway reads return complete, properly ordered, accurately paginated results.
- `orderId`/`status` index lag fits ops expectations; eventual indexes never gate payment/read-after-write flows.
- Batch partial failures and retries create zero duplicate events.
- RPS/CU/storage/cost fit budget with alerts on partition or CU saturation.
- TTL/retention/OSS archiving never purges data early.
- Rate limits prevent a retry-storming worker or API consumer from degrading the instance.

## 34. Pre-Production Checklist

- [ ] Documented **point lookups, range scans, multi-condition filters, aggregations**, and QPS share of each.
- [ ] Confirmed **Wide Column** model fit rather than confusing with Time Series/Search models.
- [ ] Defined 1–4 PK columns with **partition key first** and valid column types.
- [ ] Analyzed **distinct key counts, key ordering, and traffic skew**, not just storage GB.
- [ ] Avoided unmitigated monotonic timestamps, statuses, or low-cardinality partition keys.
- [ ] Handled **single hot tenants/devices**, accounting for read fan-out and merge cursors if salted.
- [ ] Locked down **hash version, bucket count, encoding, separator**, and scaling/migration plan.
- [ ] Checked **single-key-value size** (keep well under ~10 GB guideline) and per-key CU pressure.
- [ ] Configured `GetRow`/`GetRange` with proper prefixes, pagination, `limit`, versions/TTL, and read consistency.
- [ ] Selected LSI/GSI/Search Index by query and consistency needs; checked `maxVersions`/TTL rules.
- [ ] Separated **`BatchWriteRow` partial failures** from local transactions.
- [ ] Implemented bounded retries, backoffs, idempotency, and DLQs on ingestion.
- [ ] Estimated row sizes, CUs, reserved/on-demand capacity, index storage, and traffic costs.
- [ ] Planned initial import pacing/pre-splitting—no sequential bulk loading into hot tail ranges.
- [ ] Configured VPC endpoints where needed, least-privilege RAM/STS, TLS, and encryption/backups.
- [ ] Built dashboards for attempted vs. successful QPS, p95/p99, CUs, errors, index lag, key skew, and cost.
- [ ] Executed staging load tests, failover/retry drills, retention checks, and **migration plans** given immutable PK schemas.

## 35. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| "Tablestore auto-splits every hot key value." | One partition key value cannot split further | Salt into buckets or redesign schema |
| "Just use timestamp as the partition key." | Tail hotspot | Distributed natural key or hash prefix |
| "Status `FAILED` has millions of rows so cardinality is high." | Status still has only a few distinct values | Use status on secondary/search indexes |
| "Hashing `tenantId` solves mega-tenants." | One tenant still maps to one bucket | Hash `eventId`/`orderId` within the tenant |
| "16 buckets guarantee 16 physical partitions." | New table may still have one partition | Inspect split points and pre-split |
| "Salting has zero impact on reads." | Fan-out, cursor merging, extra CUs/latency | Benchmark both reads and writes |
| "Changing `N` from 16 to 64 won't affect old keys." | Point lookup hashes break | Version shards and plan migrations |
| "`GetRow` only needs `eventId` in column 3." | Missing primary key prefix | Use GSI/lookup or redesign key |
| "One `GetRange` call reads the whole table." | Capped at 5,000 rows / 4 MB | Paginate with `nextStartPrimaryKey` and `limit` |
| "Attribute filter after range acts like an index." | Scans excessive rows, burning CUs | Add GSI or Search Index |
| "GSI reads immediately after writes always show new rows." | GSI is eventually consistent | Read base PK or LSI where needed |
| "LSI fixes a hot partition key." | LSI shares the same base partition key | Split the base logical key |
| "`BatchWriteRow` is transactional." | Partial failures leave subsets committed | Inspect failed rows; use local txns where scoped |
| "Raising reserved CUs cures every 403/throttle." | Hot single key remains throttled | Fix key skew/CU distribution |
| "Retrying faster pushes through throttling." | Retry amplification and rising bills | Rate-limit, backoff with jitter |
| "TTL = backup." | TTL deletes rows permanently | OSS export/backup aligned with RPO/RTO |
| "Stuff every payload into attribute columns." | Oversized rows, slow reads, high cost | Store large payloads in OSS |
| "Partition key enforces tenant security." | Risks IDOR/cross-tenant leaks | App-layer auth + RAM policies |
| "Serverless NoSQL needs no FinOps." | On-demand CUs/indexes/traffic blow budgets | Quotas, alerts, budget tracking |

## 36. Self-Check Questions

**1. Which column is the partition key in Tablestore Wide Column?** The **first** primary key column.

**2. How many primary key columns can a table have?** From **1 to 4**.

**3. Can one partition hold multiple partition key values?** Yes, because a partition covers a range of first-column values.

**4. Do rows sharing the same `tenantId` partition key split across multiple partitions?** No; one partition key value is the smallest indivisible unit under range partitioning.

**5. Why do monotonic timestamps easily become hot keys/ranges?** Live writes concentrate at the trailing edge of the sorted keyspace.

**6. Does `hash(tenantId) % 32` solve a mega-tenant hotspot?** No; the mega-tenant still lands in one bucket. Hash **`eventId`** or a finer-grained key.

**7. How does 32-bucket salting change tenant history reads?** Typically requires fanning out 32 range scans, merge-sorting results, and managing 32 cursors.

**8. Do 32 buckets force 32 physical partitions?** No; Tablestore allocates and splits partitions based on actual size/load.

**9. Why does `GetRow` need all of `(deviceId, ts, eventId)`?** Because the composite PK requires every column in full.

**10. How do GSI and LSI differ in synchronization?** LSI syncs synchronously and keeps the base partition key; GSI syncs asynchronously and can pick a different partition key.

**11. Does GSI suit flows requiring immediate read-after-write?** Not by default, due to eventual consistency.

**12. What are `GetRange`'s return limits?** Up to 5,000 rows or 4 MB per call per 2026 Java SDK docs; use `nextStartPrimaryKey`.

**13. Is `BatchWriteRow` atomic across the whole batch?** No; each row executes independently and partial failures must be inspected.

**14. Can a local transaction span two different salted buckets?** No; local transactions are bounded to rows sharing one partition key.

**15. Roughly how many write CUs does a 2 KB row consume?** Roughly **1 CU/row** under the simplified 4 KB block rule.

**16. If 50% of writes hit one tenant, is raising reserved CUs enough?** Not necessarily; inspect the hot key and add salting/redesign keys.

**17. Why does changing primary key column order require migration?** Because PK schemas and column order are immutable after table creation.

**18. What role should Tair play alongside Tablestore?** Accelerate hot reads; never replace Tablestore for durable history or cure hot writes.

**19. How should apps handle `503 OTSPartitionUnavailable`?** Bounded backoff retries while checking service health and partition loading—never flood.

**20. What signals must be monitored together?** Client p95/QPS, key skew, CUs, errors, index lag, storage, throughput settings, and spend.

## 37. Official Alibaba Cloud Documentation

References used to verify **Tablestore Wide Column** and Java SDK behavior, mostly updated in **2026**. Before production deployment, verify Region, instance type, SDK/API versions, quotas, and index/transaction support:

1. [Tablestore – Function and model overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/overview-of-tablestore-function) – serverless table models, use cases, and capabilities.
2. [Tablestore – Wide Column model](https://www.alibabacloud.com/help/en/tablestore/overview-of-widecolumn/) – 1–4 PK columns, leading partition key, range sort, attribute columns.
3. [Tablestore – Primary key, partitions, partition key](https://www.alibabacloud.com/help/en/tablestore/table-store-service/support/what-are-primary-key-partition-and-partition-key) – partition ranges, shared key values, and local transactions.
4. [Tablestore – Table design best practices](https://www.alibabacloud.com/help/en/tablestore/table-store-service/use-cases/table-design) – hotspots, hash prefixes, device keys, hot/cold separation, pre-splitting.
5. [Tablestore – Table creation considerations](https://www.alibabacloud.com/help/en/tablestore/support/what-do-i-need-to-specify-when-i-create-a-table) – partition key selection, high vs. low cardinality, random/calculated suffixes.
6. [Tablestore – Table operations](https://www.alibabacloud.com/help/en/tablestore/table-store-service/table-operations) – PK options, auto-increment, and table settings.
7. [Tablestore – General limits](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/general-limits-of-tablestore/) – primary key/data sizes, attribute constraints, and quotas.
8. [Tablestore – Basic concepts and CUs](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/basic-concepts) – endpoints, 4 KB/CU, reserved/on-demand, and hot-key limits.
9. [Tablestore – Reserved read/write throughput](https://www.alibabacloud.com/help/en/tablestore/product-overview/what-is-reserved-read-or-write-throughput) – high-performance reserved CUs and billing.
10. [Tablestore – Billing overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/billing-overview/) – storage, throughput, traffic, and pay-as-you-go.
11. [Tablestore – Secondary index overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/overview-of-secondary-index/) – LSI vs. GSI, consistency/sync, prerequisites.
12. [Tablestore – Secondary index usage](https://www.alibabacloud.com/help/en/tablestore/table-store-service/use-secondary-indexes-in-the-tablestore-console) – TTL/maxVersions, predefined/indexed columns.
13. [Tablestore – Choosing indexes](https://www.alibabacloud.com/help/en/tablestore/use-cases/index-selection-best-practices) – secondary vs. search indexes, access patterns, query trade-offs.
14. [Tablestore Java SDK – CreateTable](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-create-table) – composite PK, TableOptions, reserved throughput.
15. [Tablestore Java SDK – PutRow](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-put-row) – `RowPutChange` and primary keys.
16. [Tablestore Java SDK – GetRow](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-get-row) – full PK, maxVersions, and returned rows.
17. [Tablestore Java SDK – GetRange](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-get-range) – direction, pagination, 5,000 rows/4 MB.
18. [Tablestore Java SDK – BatchWriteRow](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-batch-write-row) – per-row partial failures.
19. [Tablestore – Error codes](https://www.alibabacloud.com/help/en/tablestore/developer-reference/error-codes) – throttling, transient, schema, conflict, and permission errors.
20. [Tablestore – RAM Policy](https://www.alibabacloud.com/help/en/tablestore/tablestore-ram-policy/) – identity permissions and resource policies.

**Summary:** To make Tablestore sustain high-throughput access, treat the **partition key as an architectural decision**, not a technical column you can swap later. **The first composite PK column** governs partitioning; **one logical key value never splits automatically**. Favor naturally distributed keys, identify hot tenants/devices early, apply hash prefixes or controlled salting where warranted, embrace explicit fan-out/index/consistency trade-offs, and keep migration plans ready. Measure **successful QPS, CUs, per-key skew, latency, partial failures, retry budgets, and cost** to run NoSQL safely rather than just cranking up concurrency or reserved throughput.
