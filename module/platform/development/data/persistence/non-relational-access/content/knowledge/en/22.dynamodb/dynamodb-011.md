# Load Distribution, Throttling, TTL, and Read/Write Cost

## 1. From a Working Query to an Operable Load Model

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java learners explore document stores with MongoDB, key-value with Redis, wide-column with Cassandra, and graphs with Neo4j. **Amazon DynamoDB** is a managed NoSQL database service structured around keys, tables, and indexes. As applications scale, three questions intertwine closely:

1. **Where does load land?** The partition key governs how items and requests distribute across physical partitions; a single hot key can bottleneck even while total table capacity sits idle.
2. **Why do requests throttle?** Read/write rates, item sizes, read modes, provisioned/on-demand settings, table/index limits, and traffic skew all contribute.
3. **How are data expiration and service bills calculated?** TTL is an asynchronous cleanup mechanism, while read/write billing tracks operations in capacity units adjusted by item size and add-ons like indexes, streams, and replication.

Consider a Java system recording article views:

```text
TABLE: ArticleEvents
PK = ARTICLE#42
SK = EVENT#<timeuuid>
```

One "viral" article receives tens of thousands of events/second, while all others get only a few events/second. **Aggregate table WCU may be huge**, yet a single logical partition key `ARTICLE#42` still melts down. Trying to "fix" this by tweaking TTL or adding HTTP threads can make things worse.

### 1.1. Expected Outcomes

After this lesson, learners will be able to:

1. Distinguish **logical partition key**, **sort key**, **physical partition**, and GSI/LSI indexes.
2. Identify **hot keys/hot partitions**, choosing time buckets or write sharding alongside query trade-offs.
3. Explain **provisioned capacity**, **on-demand**, auto scaling, and adaptive capacity without mistaking them for infinite guarantees.
4. Calculate read/write units from item size, consistency level, and transaction semantics.
5. Separate **throttling**, conditional conflicts, uncertain-outcome timeouts, and configuration bugs.
6. Write Java using **AWS SDK for Java 2.x** for paginated queries, conditional writes, TTL attributes, and error classification.
7. Estimate costs across base tables, GSIs, read/write amplification, backups, streams, and cross-Region replication.
8. Design benchmarks, metrics/alerts, and incident runbooks grounded in capacity and traffic distribution.

### 1.2. Scope and Variable Conditions

Examples use core DynamoDB concepts and AWS SDK for Java 2.x. Service limits, on-demand scaling mechanics, warm throughput, Regional pricing, account quotas, managed features, and APIs can change over time. Capacity numbers in this lesson are **calculation rules and illustrative examples**, not quotes or throughput guarantees for your current account. Before deploying, verify AWS/DynamoDB policies for your exact Region and table mode.

## 2. Tables, Keys, Logical Partitions, and Physical Partitions

### 2.1. Two Forms of Primary Key

DynamoDB supports two primary key schemas:

- **Partition key only**: primary key consists solely of `PK`; each item in the table has a distinct PK value.
- **Composite primary key**: `PK + SK`, where `PK` is the partition key and `SK` is the sort key; multiple items can share `PK` with distinct `SK` values.

Example table holding multiple entity types:

```text
PK                     SK                       Data
USER#u-42              PROFILE                  displayName = "An"
USER#u-42              ORDER#o-91               state = "CREATED"
USER#u-42              ORDER#o-92               state = "PAID"
USER#u-51              PROFILE                  displayName = "Bình"
ARTICLE#a-42           VIEW#2026-11-29#00001   viewedAt = ...
```

With a composite key, two items sharing `PK` with different `SK` are distinct records. In `Query`, an equality predicate on the partition key is central, optionally combined with sort-key conditions. You cannot expect arbitrary queries across non-key attributes to run cheaply like a general-purpose search engine.

### 2.2. A Logical Key Differs from a Physical Partition

```mermaid
flowchart LR
    A["Java application"] --> B["DynamoDB table"]
    B --> C["Physical partition A"]
    B --> D["Physical partition B"]
    B --> E["Physical partition C"]
    C --> F["Many item collections"]
    D --> G["Many item collections"]
    E --> H["Many item collections"]
```

A **logical partition key** is the key value chosen by the application, such as `ARTICLE#a-42`. A **physical partition** is the underlying DynamoDB infrastructure unit managed by the service to store/route data and serve requests. Many logical partition keys can live on one physical partition, and DynamoDB can split/rebalance physical partitions as data and load evolve.

Applications **must never** hard-code assumptions like "PK starting with `A` always lives on physical partition 1" or treat physical partition count as fixed. DynamoDB owns placement; what the application primarily controls is **the distribution of logical PK values and request rates across them**.

### 2.3. Sort Keys Do Not Automatically Shard Write Load

Example:

```text
PK = ARTICLE#a-42
SK = VIEW#2026-11-29T10:00:00Z#0001
SK = VIEW#2026-11-29T10:00:00Z#0002
SK = VIEW#2026-11-29T10:00:00Z#0003
...
```

Distinct SKs help order and range-query items, **without creating distinct logical partition keys**. Under certain conditions DynamoDB can split for heat inside an item collection, yet exceptions exist (such as LSIs, contiguous sort-key ranges, and service constraints). **Never design assuming DynamoDB will split a hot PK or monotonic write stream exactly how you wish.**

If traffic hammers one logical PK, plan sharding/bucketing at the access design level rather than merely adding distinct SKs.

### 2.4. Hot Keys and Hot Physical Partitions

Two scenarios:

| Scenario | Symptom | Analytical Direction |
|---|---|---|
| One PK receives most traffic | `ARTICLE#a-42` receives all viral article events | Split PK via time buckets or shards |
| Multiple PKs share one physical partition/capacity slice | Uneven throughput even though individual PKs look moderate | Monitor key-range throttling, adaptive behavior, traffic distribution |
| Low-cardinality GSI partition key | `status='PENDING'` matches most active orders | Change GSI key, add buckets/shards, or index for another query |
| One item hammered by `UpdateItem` | Global counter or singleton settings | Consider distributed counters, conditional controls, and rate caps |

**Hot key** describes workload skew; **throttling** is the symptom of requests being rejected. Not every hot key triggers throttling, and not every throttle stems from a hot key: table-level quotas, GSI overload, or under-provisioned capacity can also cause it.

## 3. Access Patterns Dictate Key Shapes

Before choosing `PK` and `SK`, list **real queries**:

| Access Pattern | Illustrative Key/Representation | Risk If Chosen Poorly |
|---|---|---|
| Fetch a User profile | `PK=USER#u-42, SK=PROFILE` | Low risk if user IDs distribute evenly |
| Fetch User's recent orders | `PK=USER#u-42, SK=ORDER#<time>#<id>` | "Mega-user" creates huge item collection / hot key |
| Fetch an article's daily events | `PK=ARTICLE#a-42#DAY#2026-11-29` | Viral article still runs hot in a single day bucket |
| System-wide view counter | Single global counter item | Singleton hot item; update contention |
| Query orders by status | GSI keyed by `status` alone | Common status concentrates writes on few keys |
| Per-event TTL cleanup | Epoch seconds `expiresAt` attribute | TTL deletes asynchronously; expired rows still impact queries briefly |

NoSQL systems **do not require one table per Java class**, nor do they force single-table design on every app. Weigh query frequency, key access distribution, item sizes, retention, consistency, and operability.

### 3.1. Measure Distribution, Not Just Cardinality

Having one million User IDs does not imply even load if 1,000 Users drive 90% of requests. With a viral article, every view shares the same `articleId`, creating severe skew despite millions of articles in the catalog.

A helpful metric breakdown:

```text
Top logical PKs by writes/sec
PK family = ARTICLE#...       p50 2 req/s
Hot article key               30,000 req/s
Others                        < 20 req/s
```

These are hypothetical figures, not DynamoDB quotas. In production, measure key distributions via safe application metrics/sampling and Contributor Insights or equivalent tools. Never turn PII or raw customer IDs into unbounded-cardinality metric labels.

## 4. Capacity Modes: Provisioned vs On-Demand

### 4.1. Provisioned Throughput

In **provisioned capacity mode**, the table and provisioned GSIs configure explicit read/write capacity in **RCUs (Read Capacity Units)** and **WCUs (Write Capacity Units)**. For predictable workloads, you set baseline capacity and optionally enable auto scaling.

Example:

```text
Table:
  ProvisionedReadCapacityUnits  = 500
  ProvisionedWriteCapacityUnits = 200
GSI_A:
  ProvisionedReadCapacityUnits  = 200
  ProvisionedWriteCapacityUnits = 100
```

Values are purely illustrative. GSI WCUs are provisioned separately because base-table writes create or update GSI entries. If a GSI runs out of write capacity, related base-table writes can be throttled even when table WCU has headroom.

**Auto scaling does not react instantaneously per request.** It relies on metrics/targets with detection lag, cooldowns, and min/max bounds. Sharp spikes need provisioned headroom, balanced key distribution, and producer throttling.

### 4.2. On-Demand Capacity

In **on-demand mode**, DynamoDB bills per consumed read/write request units without fixed pre-provisioned RCUs/WCUs. However:

- **It does not mean infinite throughput** or instant absorption of arbitrary bursts.
- It remains constrained by configured maximum table/index throughput settings, quotas, history-based scaling/warm throughput, and hot key/partition limits.
- Sudden spikes exceeding scaling bounds or configured caps still throttle.
- For very steady workloads, provisioned capacity can be cheaper; for spiky loads, on-demand reduces capacity ops.

AWS offers **warm throughput** and specific on-demand scaling mechanics across supported service versions/features. Never treat a fixed rule like "doubles N times in M minutes" as a universal promise across every account: check current guidelines, quotas, and real table metrics.

### 4.3. Pick Modes by Workload, Not Mere Convenience

| Factor | Provisioned | On-Demand |
|---|---|---|
| Predictable, steady workload | Can optimize cost with provisioned + autoscaling | Simpler ops, though compare cost |
| Irregular hourly/daily spikes | Needs headroom and scaling policies | Usually more convenient |
| Idle cost | Configured capacity still incurs charges | Billed by actual request units, aside from storage/add-ons |
| Throughput controls | Provisioned RCU/WCU and scaling policies | On-demand max throughput/quotas and service scaling behavior |
| Hot keys/partitions | Still a problem | **Still a problem** |
| Under-capacity GSI | GSI carries dedicated capacity | GSI still has throughput limits and write amplification |
| Bill predictability | Capacity-hours plus add-ons | Request units plus add-ons |

Sound decisions compare **multi-week traffic profiles**, peak/off-peak ratios, GSI/backup/stream costs, and headroom. "On-demand means no capacity math needed" is a dangerous myth: you still need to know unit costs per API and where ceilings sit.

## 5. How DynamoDB Splits and Adapts to Load: Adaptive Capacity

DynamoDB manages physical partitions automatically and applies **adaptive capacity** to absorb uneven access patterns. Under suitable conditions, it allocates extra serving capacity to hot key ranges or splits partitions for heat.

Still, adaptive capacity **does not** mean:

- Any single logical PK can sustain unlimited traffic.
- One continuously updated singleton item splits into 16 independent items automatically.
- A hot GSI heals itself without fixing key design.
- Strong consistency becomes free across all indexes, or all partitions cost the same.

### 5.1. Per-Physical-Partition Limits Are a Design Constraint

Standard DynamoDB capacity documentation cites reference throughput per physical partition around **3,000 strongly consistent read units/s** or **1,000 write units/s** (and combined read/write caps). Interpret these figures alongside item sizes, consistency, mode, service mechanics, and current limits—**never use them as a formula proving guaranteed throughput for one hot PK**.

Suppose an article receives 8,000 writes/s of 800-byte events. If all writes target **one PK or monotonic key range** that cannot split effectively, setting table WCU to 20,000 **will not guarantee** every request succeeds. Distribute keys or redesign the access pattern.

### 5.2. Adaptive Capacity Does Not Cure Logical Contention

Suppose every request executes:

```text
UpdateItem
Key: PK="GLOBAL#COUNTER", SK="TODAY"
ADD viewCount :one
```

A single item suffers heavy contention and update rate. The service cannot transparently split **one atomic item holding one viewCount** across 16 physical partitions as 16 separate counters while keeping identical semantics. To distribute writes, the application must introduce **sharded counters** and accept aggregation cost.

### 5.3. LSIs Can Restrict Splitting an Item Collection

A **Local Secondary Index (LSI)** shares the base table's partition key with an alternate sort key; LSIs are defined at table creation and impose item-collection constraints. When a logical PK grows large, observe the **LSI item collection size limit**—commonly documented as 10 GB per partition-key item collection—as well as constraints on splitting for heat.

Never treat an LSI like a GSI with an independent partition key. If a user/tenant/item collection can grow very large, evaluate LSI limits upfront; unlike GSIs, LSIs cannot be added later to an existing table.

### 5.4. Hot Reads and Hot Writes Have Different Shapes

One logical PK can hold a million items while reads hit just a few SKs; another PK can hold 20 items while a single item gets UPDATED thousands of times per second. **Item count alone does not dictate heat.** Inspect:

- Cardinality of accessed partition keys.
- Distribution of read/write ops across keys and sort-key ranges.
- Byte sizes and operation types.
- Monotonically appending into ascending SK ranges.
- Read consistency levels and number of GSIs updated.
- Post-deletion load spikes from TTL or stream consumers.

## 6. Throttling: "Overload" Errors Have Multiple Causes

Throttling occurs when an operation cannot be served within current capacity or limits. Error codes and details such as **`ThrottlingReason`** can pinpoint table vs index, read vs write, and quota/provisioned/key-range causes depending on API/version.

### 6.1. Four Root-Cause Categories to Distinguish

| Category | Example | Action Needed |
|---|---|---|
| **Table-level capacity** | Provisioned WCU too low for burst | Tune workload, raise capacity/autoscaling, or switch modes if appropriate |
| **GSI-level capacity** | GSI write capacity lags index update rate | Scale GSI, trim index fan-out/projections, optimize keys |
| **Hot key/key range** | One `ARTICLE#viral` absorbs most writes | Time buckets/write sharding, revise access pattern |
| **Service/account/table quotas** | On-demand max throughput or account quota | Verify quotas/settings, request limit increase if justified |

Never respond to every throttle with "bump table WCU": if the bottleneck sits in a GSI or one hot key, raising base-table WCU raises costs with little relief.

### 6.2. SDK Exceptions Are Not All Identical

In Java SDK v2, separate:

- `ProvisionedThroughputExceededException`: insufficient capacity error type.
- `ThrottlingException` or throttling-related service errors per API/version: rate-limiting signal.
- `RequestLimitExceededException`: account/service-scope quota limits.
- `ConditionalCheckFailedException`: write precondition **unmet**—domain conflict, not missing WCU.
- `ValidationException`/input/schema errors: malformed payload/key/query.
- `SdkClientException` or network timeouts: write outcome may be unknown.

Service exceptions often expose `awsErrorDetails().errorCode()`, `statusCode()`, request IDs, and throttling details. Never branch logic by substring-matching `"throttle"` in messages; match structured classes/codes and verify real API metrics and reasons.

### 6.3. Throttling Reasons Guide Investigation

Reason structures can encode **Table/Index**, **Read/Write**, and categories like **ProvisionedThroughputExceeded/KeyRangeThroughputExceeded/AccountLimitExceeded/MaxOnDemandThroughputExceeded** where supported. Exact reason strings vary across APIs and features; parse structurally with safe fallbacks rather than inventing your own rigid string contract.

Diagnostic logic example:

```text
Throttling + TableWriteProvisionedThroughputExceeded
  -> check provisioned table WCU/autoscaling, key heat.

Throttling + IndexWriteKeyRangeThroughputExceeded
  -> check GSI key distribution and write patterns.

Throttling + TableReadMaxOnDemandThroughputExceeded
  -> check max on-demand cap + read rate.

Throttling + AccountLimitExceeded
  -> check account/Region quotas.
```

Not every example reason code appears across all APIs or versions. Start from **the failing operation**, resource ARN, reason, capacity mode, and metrics before proposing remediation.

### 6.4. Excessive Retries Trigger Retry Storms

Example:

```text
1,000 requests/s normally.
10% get throttled.
Service immediately retries 5 times without backoff.
Secondary traffic surges abruptly,
triggering worse throttling and prolonging the outage.
```

To prevent this:

1. Use **exponential backoff with jitter**, capped attempts, and deadlines.
2. Cap in-flight requests and apply upstream **backpressure**.
3. Separate retryable failures from business/validation failures.
4. Keep **operation ID, business key, and payload** unchanged across retries.
5. Monitor retry rates, queue age, errors, and p95/p99.
6. Under sustained congestion, **shed producer load** or pause low-priority jobs.

SDK v2 ships built-in retry strategies/modes. Never layer an unbounded `while(true)` loop around SDK retries expecting faster recovery.

### 6.5. Idempotent Retries and Uncertain Outcomes

A `PutItem` with a stable key and identical payload may converge to the same state (accounting for TTL, streams, updatedAt, or downstream effects). Conversely:

```text
UpdateItem
ADD viewCount :one
```

succeeding before timing out will **increment a second time** if retried. Use event ledgers/idempotency receipts or sharded counters with stable deduplicated IDs when exact-once counts matter.

In DynamoDB, single-item `ConditionExpression` supports CAS; `TransactWriteItems` provides a **client request token** for idempotency within its documented API window, yet tokens should not be assumed permanent forever. Long-running workflows require durable operation ledgers or authoritative records.

## 7. Breaking Hot Partition Keys with Time Buckets and Write Sharding

### 7.1. Daily/Hourly Time Buckets

Initial design:

```text
PK = ARTICLE#a-42
SK = VIEW#2026-11-29T10:00:00Z#req-1
```

Bucketed design:

```text
PK = ARTICLE#a-42#DAY#2026-11-29
SK = VIEW#2026-11-29T10:00:00Z#req-1

PK = ARTICLE#a-42#DAY#2026-11-30
SK = VIEW#2026-11-30T08:00:00Z#req-2
```

Benefits: item collections stay bounded in time, single-day queries are clean, and retention is easy to manage. Still, **within an active hot day, all writes still hit one PK**, so time bucketing alone cannot save a viral article receiving massive writes/s.

### 7.2. Write Sharding Adds a Shard ID

Partition by day and shard:

```text
PK = ARTICLE#a-42#DAY#2026-11-29#SHARD#00
PK = ARTICLE#a-42#DAY#2026-11-29#SHARD#01
...
PK = ARTICLE#a-42#DAY#2026-11-29#SHARD#15
```

When writing, choose a stable, evenly spread shard:

```text
shard = stableHash(eventId) mod 16
PK = article + day + shard
SK = timestamp + eventId
```

**Never use unstable randomness across attempts** if events may be checked or retried. Hashing the pre-assigned event ID routes retries of the same logical event to the exact same shard.

### 7.3. The Price of Write Sharding Is Read Fan-Out

Querying the 100 newest events today across 16 shards:

1. Must query all 16 PKs, potentially in parallel with **bounded concurrency**.
2. Each query returns results sorted by that shard's sort key.
3. Java merges/top-K sorts the combined results.
4. Must track pagination/cursors **per shard**, rather than pretending one `LastEvaluatedKey` spans all partitions.
5. Must handle latency tails and partial failures if one shard query fails.

Write sharding improves write distribution while complicating reads/aggregations and potentially consuming extra RCUs. Never pick 1,024 shards just to pick a big number: every shard adds query fan-out and sparse maintenance overhead.

### 7.4. Counter Sharding

To count views:

```text
PK = ARTICLE#a-42
SK = COUNT#SHARD#00
SK = COUNT#SHARD#01
...
```

This remains **one logical PK**. To spread write load across physical partitions, put the shard **in the partition key**:

```text
PK = ARTICLE#a-42#COUNT#SHARD#00 ; SK = STATE
PK = ARTICLE#a-42#COUNT#SHARD#01 ; SK = STATE
...
```

Each request updates one shard. Total count requires reading/summing shards or building periodic summaries. Limitations: sharded counters do not provide an atomic total snapshot, retried `ADD` calls can double-count, and changing shard count requires strategy versioning.

### 7.5. Sizing Shard Counts Grounded in Data

A sizing estimate to **form a benchmark hypothesis**:

```text
peakWriteUnitsPerSecondForHotEntity = 8_000
targetWriteUnitsPerShardPerSecond   =   500
candidateShardCount = ceil(8_000 / 500) = 16
```

This is a **preliminary sizing model**, not a per-shard throughput guarantee. The 500 target is an operator-chosen headroom budget. Account for actual item sizes, bursts, GSIs, retries, hot physical partitions, quotas, hash uniformity, and p99.

**Load test with skewed data**: many shard keys still won't balance if the hash function or event IDs skew, and heavy volume can still heat up shared physical partitions.

## 8. DynamoDB TTL: Logical Expiration vs Physical Deletion Time

**Time to Live (TTL)** lets DynamoDB mark items eligible for automatic deletion after a designated timestamp. Each item carries a table-configured TTL attribute, e.g., `expiresAt`, holding a **Number representing Unix epoch time in seconds**.

Example item:

```json
{
  "PK": "SESSION#s-42",
  "SK": "STATE",
  "userId": "u-42",
  "expiresAt": 1795946400
}
```

The number illustrates a valid epoch-second value; applications should compute timestamps using standard time libraries rather than string math or accidentally passing milliseconds.

### 8.1. TTL Does Not Vanish Items at the Exact Expiration Second

Typical lifecycle:

```mermaid
flowchart LR
    A[PutItem with expiresAt] --> B[Item usable before expiry]
    B --> C[Clock passes expiresAt]
    C --> D[Item logically expired but may still be stored]
    D --> E[DynamoDB TTL background deletion]
    E --> F[Optional stream record / downstream consumers]
```

Mandatory rules:

- TTL deletion is **asynchronous/best-effort**; items often persist well past expiration, with no exact-hour deletion SLA.
- Expired items **can still be returned by `GetItem`/`Query`/`Scan`** prior to physical deletion.
- Applications must never treat "absence after TTL" as a security invariant or sole session/OTP expiry check.
- Undeleted expired items can still contribute to **storage and read costs** depending on queries.
- Expired items can still be updated by writers before TTL deletes them; protect domain state with version/expiry conditions.

For example, session validation must check:

```text
1. Read Session by key.
2. If item absent -> reject.
3. If expiresAt <= applicationNowEpochSeconds -> reject.
4. If revoked -> reject.
5. If revocation races matter, check authoritative source
   with appropriate consistency contract.
```

**TTL is a housekeeping mechanism, not a security authorization check.**

### 8.2. TTL Value Is Epoch Seconds, Not Milliseconds

In Java:

```java
import java.time.Duration;
import java.time.Instant;

long expiresAt = Instant.now()
    .plus(Duration.ofMinutes(30))
    .getEpochSecond();
```

Wrong:

```java
long expiresAtWrong = System.currentTimeMillis();
// Epoch milliseconds, ~1000x larger than epoch seconds.
```

Wrong types or wrong units prevent TTL from expiring items when expected. The TTL attribute must be enabled on the table, and the item's attribute value must be a DynamoDB **Number** holding valid epoch seconds.

### 8.3. TTL Attribute Is Not a Partition Key

Example:

```text
PK = SESSION#s-42
SK = STATE
expiresAt = 1795946400
```

`expiresAt` is a lifecycle attribute and does not automatically create an index to "Query all sessions expiring by time". If business logic needs an expiration cleanup dashboard or expiring-soon queries, design a dedicated index/read model (accounting for cost) rather than assuming TTL enables fast `expiresAt` queries.

### 8.4. Querying Non-Expired Items Only: Why `FilterExpression` Falls Short

```text
PK = USER#u-42
SK = SESSION#s-1, expiresAt = past
SK = SESSION#s-2, expiresAt = future
```

To return only unexpired sessions, an API might add:

```text
FilterExpression: expiresAt > :now
```

However, DynamoDB **reads items matching `KeyConditionExpression` first**, then applies the filter; read capacity is already spent on filtered items. Thus:

- `FilterExpression` protects logical output at query time without **reducing read units proportionally to filtered items**.
- If 99% of sessions are expired yet not TTL-deleted, queries become very expensive.
- For frequent time-filtered queries, evaluate sort keys/time buckets, archival, or suitable GSIs.
- If expiration can occur between query and usage, validate timestamps again at the business layer.

### 8.5. TTL with Streams and Event Processing

When DynamoDB Streams is enabled appropriately, automatic TTL deletions can be identified via service-deletion metadata on stream records in supported conditions/Regions. Still:

- **DynamoDB Streams does not enable automatically with TTL**; configure the stream view type when consumers need it.
- TTL deletion stream records arrive **asynchronously**; consumers must never treat stream arrival time as session expiration time.
- In Global Tables, TTL stream record visibility/propagation across replica Regions differs; check service documentation.
- Consumers can see retries/redeliveries and must be idempotent.
- Never build exact-time cron scheduling around "when the TTL event arrives".

If an action must trigger at an exact time (e.g., "send contract expiration email"), use a dedicated scheduler/workflow with confirmation and state checks. TTL handles item housekeeping only.

### 8.6. Global Tables and Replicated TTL Deletes

In DynamoDB Global Tables:

- TTL deletes originating in the **source Region** may not consume regular WCUs in that Region per service pricing semantics.
- **Replicated writes/deletes in replica Regions** can consume capacity or incur replicated-write charges per Global Tables billing rules.
- Account for replication latency and conflict handling; Regions do not share an instantaneous synchronized snapshot.
- TTL expiring in one Region does not mean APIs in other Regions see the item vanish simultaneously.

Never claim "TTL is always free across all Regions" or "TTL deletions incur zero downstream costs across indexes/streams/backups". Separate **base TTL deletion** from replication, storage, streams, backups, and downstream consumer load.

### 8.7. TTL Can Keep Data Alive Longer Than APIs Expect

When a user requests data deletion under privacy regulations, never merely set `expiresAt = now` and wait for background TTL if timely verifiable deletion/revocation is mandated. Run explicit deletion workflows verifying state and handling copies, indexes, caches, and backups per retention/deletion policies.

Some data must also be retained for audits or legal holds; never attach TTL blindly just to trim storage bills. **Retention is a business and compliance policy**; TTL only automates part of cleanup.

## 9. Read Unit Rules: RCU and RRU

### 9.1. Baseline Provisioned RCU

For a single-item **`GetItem`** in provisioned mode:

- One **strongly consistent read** consumes 1 RCU per up to **4 KB** of item data, rounded up to 4 KB blocks.
- One **eventually consistent read** consumes 0.5 RCU per up to **4 KB**, meaning the same RCU/s serves twice as many small reads compared to strong, all else equal.
- A **transactional read** costs more, typically **2 RCUs per up to 4 KB**.

`GetItem` calculation model:

\[
\text{blocks4KB} = \left\lceil\frac{\text{itemBytes}}{4096}\right\rceil
\]

\[
\text{strong RCU}=1\times\text{blocks4KB},\qquad
\text{eventual RCU}=0.5\times\text{blocks4KB}
\]

\[
\text{transactional read RCU}=2\times\text{blocks4KB}
\]

This is a **per-item size estimate for `GetItem`**. For `Query`/`Scan`/`BatchGet`, DynamoDB calculates capacity across evaluated item aggregates/bytes per API semantics, including rounding and minimum charges; never sum individual item figures mechanically expecting exact invoice parity on multi-item operations. Verify with `ReturnConsumedCapacity`.

### 9.2. Illustrative `GetItem` Table

| Item Size | Strongly Consistent | Eventually Consistent | Transactional Read |
|---|---:|---:|---:|
| 1 KB | 1 RCU | 0.5 RCU | 2 RCUs |
| 4 KB | 1 RCU | 0.5 RCU | 2 RCUs |
| 4.1 KB | 2 RCUs | 1 RCU | 4 RCUs |
| 10 KB | 3 RCUs | 1.5 RCUs | 6 RCUs |
| 16 KB | 4 RCUs | 2 RCUs | 8 RCUs |

Billed item size **is not merely the pretty-printed JSON payload**; attribute names, type tags, encodings, and storage structures count toward item size per DynamoDB rules. Check limits and actual encodings for null/empty/complex attributes.

### 9.3. On-Demand RRU

In on-demand mode, a **Read Request Unit (RRU)** measures billed read work under the corresponding rules: strongly consistent up to 4 KB is ~1 RRU, eventually consistent up to 4 KB is ~0.5 RRU, and transactional reads cost higher. The core difference lies in **how capacity is purchased and billed per actual unit consumed**, not any notion that eventual and strong reads cost the same.

RCU/RRU terminology appears across different billing modes; when observing `ConsumedCapacity.capacityUnits`, always note the request mode and read consistency rather than estimating bills from isolated numbers.

### 9.4. Strong Consistency Does Not Apply to Every Index

| Read Path | Consistency Behavior to Know |
|---|---|
| Base table `GetItem`/`Query`/`Scan` | Supports strong or eventual per API/flag |
| LSI `Query` | Supports strong consistency per DynamoDB semantics |
| GSI `Query` | **Eventually consistent**; cannot request strong `ConsistentRead=true` |
| DynamoDB Streams | Asynchronous change feed, not a point read-after-write lookup |
| Global Tables across Regions | Asynchronous replication by default; never assume cross-Region strong consistency without explicit mode support |

If a payment workflow needs exact read-after-write, never query a GSI right after `PutItem` and treat absence as unwritten. Read the base table by key with appropriate consistency, or build a state/condition-driven workflow.

### 9.5. `ProjectionExpression` Does Not Automatically Save RCUs

Example:

```text
GetItem PK = ARTICLE#a-42, SK = SUMMARY
ProjectionExpression = title, authorId
```

Returning fewer fields trims **network bytes, deserialization overhead, and response payload**, yet base-table read capacity still bills by **total read item size**, not projected output size. **Never assume dropping 90% of JSON fields cuts 90% of RCUs.**

On a **GSI**, index items physically store projected attributes only, so index projection choices **do affect index entry size and GSI read/write costs**. That is a schema-level trade-off distinct from `ProjectionExpression` on a base-table `GetItem`.

## 10. Write Unit Rules: WCU and WRU

### 10.1. Baseline WCU

In provisioned mode, a standard write like `PutItem`/`UpdateItem` consumes **1 WCU per up to 1 KB** of item size, rounded up. Transactional writes cost more, typically **2 WCUs per 1 KB block**.

\[
\text{blocks1KB}=\left\lceil\frac{\text{itemBytes}}{1024}\right\rceil
\]

\[
\text{ordinary WCU}=1\times\text{blocks1KB},\qquad
\text{transactional WCU}=2\times\text{blocks1KB}
\]

Examples:

| Item Size | Standard `PutItem` | Transactional Write |
|---|---:|---:|
| 800 bytes | 1 WCU | 2 WCUs |
| 1 KB | 1 WCU | 2 WCUs |
| 1.1 KB | 2 WCUs | 4 WCUs |
| 2.9 KB | 3 WCUs | 6 WCUs |
| 10 KB | 10 WCUs | 20 WCUs |

Figures cover **one item write** excluding index updates, Global Tables replicated writes, Streams processing, or auxiliary charges.

### 10.2. `UpdateItem` Does Not Bill Only for the Modified Field

If an item grows from 900 bytes to 2.1 KB when updating one field, **`UpdateItem` capacity is determined by the larger of the pre-update or post-update item size per service rules**, not the handful of changed bytes. A steadily growing list attribute pushes WCU consumption up across 1 KB boundaries.

When a large-payload item has a high-frequency hot field, split them:

```text
PK=USER#u-42, SK=PROFILE     -> infrequently changed data, 12 KB
PK=USER#u-42, SK=PRESENCE    -> ephemeral status, <1 KB
```

Sharing the same logical PK does not automatically spread partition heat, yet splitting out the tiny item slashes **write units** on presence updates. If presence updates run extremely hot, consider sharding/TTL and contention separately.

### 10.3. Per-Item Size Limit

DynamoDB caps item size, typically at **400 KB**. Never treat a DynamoDB item as an unbounded document blob or append millions of events into a List attribute. Beyond failing at the size cap, repeatedly mutating huge items inflates WCUs and worsens hot-item contention.

A better pattern for event history stores multiple items under partition+sort keys with appropriate buckets/shards, clear retention, and matching access patterns. Very large blobs can live in object storage with metadata/locators in DynamoDB, managing lifecycle and cross-service boundaries explicitly.

### 10.4. Conditional Writes Also Incur Cost

```text
UpdateItem with ConditionExpression:
    attribute_exists(PK) AND quantity >= :required
```

When the condition passes, DynamoDB executes the write and charges corresponding write units. When the condition **fails**, the request can still consume **read/write capacity for checking the condition**; failed conditional writes are not "free because nothing changed", and still incur network/latency. Never use conditional conflicts as a tight polling loop.

In inventory scenarios with many concurrent writers on one item, contention itself drives latency, throttling, and domain conflicts. Separate `ConditionalCheckFailedException` from capacity throttling so you never blindly retry every error.

### 10.5. On-Demand WRU

**Write Request Units (WRU)** in on-demand mode follow the same 1 KB block model and higher transactional write multiplier; billing aggregates consumed units. A 2.1 KB `PutItem` never bills as 1 write unit just because it is "one API call".

Regions, table classes, pricing tiers, reserved/promotional rates, and replicated writes produce differing rates. **Never state one fixed USD price for WCU/WRU as globally applicable.**

## 11. Worked Capacity Calculation from a Sample Workload

### 11.1. Assumed Workload

A Product Catalog service handles:

```text
60,000 GetItem/s, each item 2 KB, eventual consistency.
5,000 PutItem/s, each item 1.5 KB.
2,000 UpdateItem/s, larger (pre/post) size 3 KB.
One GSI receives updates from a subset of those writes.
```

Looking at **base table only**, estimated needs:

1. 2 KB eventual GetItem → 0.5 RCU per read → **30,000 RCU/s**.
2. 1.5 KB PutItem → 2 WCU per write → **10,000 WCU/s**.
3. 3 KB UpdateItem → 3 WCU per update → **6,000 WCU/s**.
4. Total theoretical base-table **16,000 WCU/s**, **30,000 RCU/s**, before indexes, bursts, retries, and capacity headroom.

**Never cite these totals as proof the workload will run** if all 60,000 reads/s hammer one key or the GSI runs hot. Capacity must work **both in aggregate and across partition distribution**.

### 11.2. Two Changes That Dramatically Alter the Bill

Switching those 60,000 reads to **strongly consistent** roughly doubles base read demand to **60,000 RCU/s** instead of 30,000 before other factors. Adding a GSI to query by category adds:

- Index storage for GSI entries.
- Extra index write units whenever base writes alter indexed attributes.
- GSI read units on index Queries—they are not free just because "we already paid table WCU".
- Potential index key skew throttling and back-pressuring base-table writes.

Optimization must weigh **cost against correctness**: switching strong to eventual saves capacity yet breaks workflows requiring read-after-write.

### 11.3. Provisioned Billing vs On-Demand Billing

In hourly fixed provisioned throughput, capacity bills by **provisioned capacity-hours** across tables/GSIs rather than only executed requests. In on-demand, request bills follow **actual consumed read/write request units**. General structure:

\[
\text{Estimated monthly cost} =
\text{Read/Write component}
+ \text{Storage}
+ \text{Indexes}
+ \text{Streams/replication/backup/other applicable features}.
\]

Never multiply "HTTP call count" by "price of 1 request" when item sizes, consistency, transactions, or index writes vary. Use cost-allocation tags, the AWS Pricing Calculator, and Region metrics for real estimates.

## 12. How `Query`, `Scan`, `FilterExpression`, and Pagination Affect Read Cost

### 12.1. `Query` Uses Keys and Sort Keys, Not Arbitrary Attributes

Suppose table:

```text
Table UserEvents
PK = USER#u-42
SK = EVENT#2026-11-29T10:00:00Z#event-42
```

A key-structured query:

```text
KeyConditionExpression:
    PK = :pk AND begins_with(SK, :prefix)
```

DynamoDB locates the item collection by PK and supported SK conditions. **`KeyConditionExpression` is not for arbitrary non-key predicates.** Conditions on regular properties belong in `FilterExpression` or require a separate index/access pattern.

### 12.2. `Scan` Reads the Entire Scanned Scope

A `Scan` on a large table traverses table/index items mechanically—not "a `Query` without a PK that costs the same". `Scan` fits maintenance, backfills, or small analytics, whereas seeing it on low-p99 HTTP request paths usually signals a missing access pattern design.

| API | Typical Use | Cost/Risk |
|---|---|---|
| `GetItem` | Full primary key known | Reads one item; size/consistency set units |
| `Query` | PK known; filter SK by supported conditions | Reads range within key; `FilterExpression` does not reduce read work |
| `Scan` | Traverse table/index, bounded admin/ETL jobs | Can read massive items pre-filter |
| `BatchGetItem` | Multiple full primary keys known | Multi-key reads; must handle `UnprocessedKeys` |
| `TransactGetItems` | Transactional multi-item read within service scope | Higher read unit cost, item count limits |

### 12.3. `FilterExpression` Applies Post-Read

Example querying all User orders and filtering `status='PENDING'`:

```text
PK = USER#u-42
FilterExpression = #s = :pending
ExpressionAttributeNames: {"#s":"status"}
```

Suppose the user has 1,000 orders and only 10 are PENDING. The Query may still read large numbers of items under that PK before filtering, so returning 10 items **does not mean paying read capacity for only 10 items**.

If pending-order queries are a core access pattern, consider:

- Encoding status in sort-key prefixes when state transitions and ordering allow.
- A GSI keyed to the query, evaluating cardinality and hot keys.
- A materialized read model by User+Status or bucket with idempotent updates.

### 12.4. 1 MB Cap per `Query`/`Scan` Page

A single `Query`/`Scan` processes up to roughly **1 MB of data before `FilterExpression`** (or stops at limit/response thresholds). It can return few or **zero items** post-filter while still returning `LastEvaluatedKey` because more items remain in range.

**Never stop paginating solely because `items().isEmpty()`.** Continue while `LastEvaluatedKey` is meaningful until traversal finishes or the request budget runs out.

```text
page 1: scanned 1 MB, filter returned 0 items, LastEvaluatedKey != null
page 2: scanned 1 MB, filter returned 3 items, LastEvaluatedKey != null
page 3: scanned 0.2 MB, filter returned 1 item, LastEvaluatedKey empty
```

Every page consumes capacity and latency. For fast APIs, cap pages/bytes and return a cursor for subsequent requests.

### 12.5. `Limit` Does Not Cap Total Request Cost

`Limit=20` on `Query` caps items **evaluated in a single page** per API semantics—not "read 20 `status=PENDING` items without charging for skipped items". If `FilterExpression` drops 19 of 20 items, one page returns 1 item; if Java loops to gather 20 matches, total work multiplies.

Parallel `Scan` across segments speeds up traversal at the risk of **capacity contention/throttling** harming production traffic. Rate-limit backfills and never use Parallel Scan as a shortcut for OLTP queries needing an index.

### 12.6. Consistency and Ordering

`Query` within one PK orders usefully by SK according to key type/encoding (Strings by byte/lexicographic order, Numbers numerically). For newest-first events, design SK encoding accordingly and set `ScanIndexForward=false` in `Query`.

Never expect automatic global ordering across **multiple PK shards** or GSIs. Java must merge by timestamp/ID with explicit tie-breakers. Under concurrent writes, multi-request pagination does not hold an immutable snapshot.

## 13. GSIs, LSIs, and Write Amplification Cost

### 13.1. GSIs Have Independent Keys and Capacity

A Global Secondary Index (GSI) enables queries by partition/sort keys distinct from the base table:

```text
Base table:
  PK = ORDER#o-42
  SK = META
  customerId = c-7
  state = PAID
  updatedAt = ...

GSI OrdersByCustomer:
  GSI1PK = CUSTOMER#c-7
  GSI1SK = ORDER#<createdAt>#o-42
```

When inserting or updating base-table items:

- If the item qualifies for the GSI, DynamoDB maintains an **index entry**.
- Index entries consume separate **storage and read/write units** per index capacity mode.
- Modifying a GSI partition/sort key can trigger deleting the old index entry and inserting a new one.
- GSIs update asynchronously, so GSI Queries may **miss recent writes** immediately after `PutItem`.
- **Throttled GSI writes** can back-pressure and throttle base-table writes.

### 13.2. Projection Choices Directly Affect Price

Secondary index projections support keys-only, include selected attributes, or all attributes per DynamoDB capabilities. An overly wide GSI projection:

```text
GSI per entry:
  customerId, orderId, status, createdAt,
  shippingAddress, largeDescription, metadata ...
```

inflates storage, write units, and read bytes. Conversely, an overly narrow projection forces the application to **`GetItem` the base table for every hit** to fetch missing fields, multiplying round-trips and RCUs.

Measure trade-offs on real queries:

| Design | Pros | Cons |
|---|---|---|
| GSI `KEYS_ONLY` | Compact index, low index write/storage cost | Requires base `GetItem` for most display fields |
| GSI `INCLUDE` display fields | Balanced for stable list APIs | UI field changes may require index replacement |
| GSI `ALL` | Queries return full fields directly | High index storage and write overhead |
| No GSI | Minimal write amplification | May fail access pattern or force Scans |

### 13.3. A GSI Can Run Hot Even When the Base Table Is Balanced

Example:

```text
Base PK = ORDER#<orderId>  -- many IDs, fairly uniform
GSI PK  = status          -- only "PENDING"/"PAID"/"FAILED"
```

Thousands of concurrent writes updating `GSI PK='PENDING'` create a **hot GSI key/range**. Good base-key spread **never guarantees** good GSI spread.

Remedies depending on query needs:

- Key GSIs by `tenantId + state + timeBucket`.
- Add shards when write rates truly demand it, accepting read fan-out.
- Use **sparse** indexes covering only items queried frequently (populating GSI keys selectively).
- Move high-churn transitions to event-driven read models instead of constant GSI key flips.

Never design a GSI solely from "the UI filters on this field" while ignoring **cardinality, access skew, item size, and write rate**.

### 13.4. Sparse GSIs Do Not Eliminate All Costs

If only Pending orders carry `GSI_PENDING_PK`, items missing the GSI key attribute stay out of the index. That shrinks index entries, yet transitioning Pending→Paid requires the application to cleanly remove/change the GSI key on the base item. Forgetting leaves stale entries in the GSI that disagree with business state.

Because GSI updates run asynchronously, APIs must still handle **index staleness** windows. Sparse indexes optimize cost and selectivity without providing strong consistency.

### 13.5. LSIs Are Not GSIs

LSIs share the **base table's partition key** with a different sort key, must be defined at table creation, and impose item-collection size caps. They support strong consistency, whereas GSIs allow independent partition keys with eventual reads.

Never pick an LSI thinking it is a "free read index"; LSIs carry base-table storage/capacity costs and rigid schema constraints. Evaluate query patterns, hot keys, and item collection limits before choosing.

## 14. Batches and Transactions Are Not Infinite Bulk Writers

### 14.1. `BatchWriteItem`

`BatchWriteItem` sends up to **25 `PutRequest`/`DeleteRequest` items** per call, capped around **16 MB** request size and **400 KB** per item. It works well for importing independent operations, yet:

- Supports neither `UpdateItem` nor single-item condition expressions.
- **Is not an atomic all-or-nothing transaction** across the batch.
- Can return **`UnprocessedItems`** even on HTTP success responses.
- Applications must retry **only `UnprocessedItems`** with backoff/jitter instead of resending the entire batch.
- Every write still bills write units for the item and any impacted GSI updates.

Never think "packing 25 writes" means "billed as one WCU".

### 14.2. `BatchGetItem`

`BatchGetItem` caps at **100 keys** and ~**16 MB** total response; it can return **`UnprocessedKeys`** due to capacity, size limits, or incomplete processing. Returned items **do not guarantee input key order**, and missing keys simply omit entries.

Applications should:

1. Maintain business key ↔ request key mappings.
2. Chunk reads by key counts and throughput budgets.
3. Retry `UnprocessedKeys` with backoff without re-reading already-fetched keys.
4. Separate "item absent" from "key unprocessed".
5. Never treat BatchGet as a multi-key transactional snapshot.

### 14.3. `TransactWriteItems` and `TransactGetItems`

DynamoDB offers transactional APIs across bounded item sets when atomicity/conditions span multiple items in one account/Region per API semantics:

- `TransactWriteItems` supports up to **100 actions** and ~**4 MB** total data, prohibiting multiple actions on the same item in one transaction.
- `TransactGetItems` supports matching item limits for transactional reads.
- Transactions carry **higher unit costs** than standard reads/writes.
- Transactions can cancel due to conditional conflicts, contention, or validation—not every failure is throttling.
- `ClientRequestToken` provides `TransactWriteItems` idempotency within its documented API window without replacing durable business ledgers indefinitely.

When a payment workflow must update stock and write a receipt inside one account/Region table scope, transactions fit cleanly. Yet they **never commit MongoDB, Redis, Cassandra, or Neo4j atomically** with DynamoDB—distributed workflows require explicit sources of truth.

### 14.4. Partial Outcomes and Double Charges

When `BatchWriteItem` returns `UnprocessedItems`, already-processed writes **consumed capacity**. Re-sending everything duplicates cost, overwrites concurrent updates, refires stream events, and doubles downstream side effects. For counters, increments, or conditional state changes, use APIs/patterns protecting idempotency.

Measure **logical items confirmed written**, not just batch call counts. Batch APIs cut HTTP round-trips without bypassing partition throughput ceilings or unit billing.

## 15. Java AWS SDK 2.x: Client Setup and Bounded Reads

Examples use **AWS SDK for Java 2.x** (`software.amazon.awssdk.*`) on Java 17+. Externalize table names and Regions in config; never hardcode access keys in source.

### 15.1. Create `DynamoDbClient` Once

```java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class DynamoClientFactory {
    public static DynamoDbClient create(String regionName) {
        return DynamoDbClient.builder()
            .region(Region.of(regionName))
            .build();
    }
}
```

The SDK uses the **default credentials provider chain** when none is passed. In production, use least-privilege IAM roles/identities, TLS, Region-matched endpoints, and environment secret management. Never commit AWS access keys/secrets in `application.yml` or source.

Reuse `DynamoDbClient` across requests and close it on shutdown. Never instantiate a new client per item inside a 100,000-write loop.

### 15.2. Paginating Queries Only While `LastEvaluatedKey` Remains

Assuming `UserEvents` has String `PK` and `SK`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

final class UserEventReader {
    private final DynamoDbClient dynamo;
    private final String tableName;

    UserEventReader(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    List<Map<String, AttributeValue>> readAtMost(
            String userId, String day, int maxPages) {
        if (maxPages < 1 || maxPages > 20) {
            throw new IllegalArgumentException("Invalid page budget");
        }
        String pk = "USER#" + userId;
        String skPrefix = "EVENT#" + day + "#";

        List<Map<String, AttributeValue>> result =
            new ArrayList<>();
        Map<String, AttributeValue> cursor = Map.of();

        for (int page = 0; page < maxPages; page++) {
            QueryRequest.Builder builder = QueryRequest.builder()
                .tableName(tableName)
                .keyConditionExpression(
                    "#pk = :pk AND begins_with(#sk, :prefix)")
                .expressionAttributeNames(Map.of(
                    "#pk", "PK",
                    "#sk", "SK"))
                .expressionAttributeValues(Map.of(
                    ":pk", AttributeValue.fromS(pk),
                    ":prefix", AttributeValue.fromS(skPrefix)))
                .consistentRead(false)
                .limit(100)
                .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

            if (!cursor.isEmpty()) {
                builder.exclusiveStartKey(cursor);
            }

            QueryResponse response = dynamo.query(builder.build());
            result.addAll(response.items());

            if (response.consumedCapacity() != null) {
                double units =
                    response.consumedCapacity().capacityUnits();
                // Emit units to low-cardinality metrics.
                recordReadUnits(units);
            }

            cursor = response.lastEvaluatedKey();
            if (cursor == null || cursor.isEmpty()) {
                break;
            }
        }
        return result;
    }

    private void recordReadUnits(double units) {
        // Illustrative metrics hook; implement per monitoring stack.
    }
}
```

Key takeaways:

- Query uses **PK equality** and `begins_with(SK, prefix)`—never a full-table Scan.
- `limit(100)` caps evaluated items per page, **not guaranteeing 100 final items**.
- Hitting `maxPages` may return **incomplete data**; real APIs should expose a cursor or `hasMore` flag instead of pretending the list is complete.
- `PK`/`SK` are aliased via `ExpressionAttributeNames`; values pass through `AttributeValue` rather than raw string concatenation.
- `ReturnConsumedCapacity.TOTAL` monitors per-call cost; avoid logging raw event payloads or high-cardinality PKs.
- `consistentRead(false)` requests eventual reads as illustrated; do not flip to strong without weighing access patterns, cost, and GSI constraints.
- Collecting all items in a list **fits only small bounded page budgets**. Large exports need streaming/paginators/iterators with backpressure and checkpoints.

### 15.3. Strongly Consistent `GetItem` When Needed

Single item by exact key:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

GetItemResponse read = dynamo.getItem(
    GetItemRequest.builder()
        .tableName(tableName)
        .key(Map.of(
            "PK", AttributeValue.fromS("USER#u-42"),
            "SK", AttributeValue.fromS("PROFILE")))
        .consistentRead(true)
        .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
        .build());

if (!read.item().isEmpty()) {
    // Item present. Enforce authorization and schema checks before use.
}
```

`consistentRead(true)` on a **base table** provides DynamoDB strong-read semantics within supported scope; never enable it carelessly on GSIs. Strong reads never create cross-store transactions between DynamoDB and Redis/MongoDB.

### 15.4. Never Call `Scan` Inside HTTP Request Loops

Anti-pattern:

```java
// NEVER do this on a hot endpoint:
// dynamo.scan(ScanRequest.builder()
//     .tableName("Orders")
//     .filterExpression("#s = :pending")
//     .build());
```

Under high traffic, each request reads massive numbers of non-matching items, inflating read costs and throttling unrelated workloads. Build a GSI/read model serving the access pattern while accounting for index write amplification.

## 16. Java: `PutItem` with TTL and Conditional Updates

### 16.1. Putting an Item with Epoch-Second Number `expiresAt`

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

final class SessionWriter {
    private final DynamoDbClient dynamo;
    private final String tableName;

    SessionWriter(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    void create(String sessionId, String userId) {
        if (sessionId == null || sessionId.isBlank()
                || userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("Invalid identity");
        }

        long expiresAt = Instant.now()
            .plus(Duration.ofMinutes(30))
            .getEpochSecond();

        PutItemRequest request = PutItemRequest.builder()
            .tableName(tableName)
            .item(Map.of(
                "PK", AttributeValue.fromS("SESSION#" + sessionId),
                "SK", AttributeValue.fromS("STATE"),
                "userId", AttributeValue.fromS(userId),
                "expiresAt", AttributeValue.fromN(
                    Long.toString(expiresAt))))
            .conditionExpression(
                "attribute_not_exists(#pk) AND attribute_not_exists(#sk)")
            .expressionAttributeNames(Map.of(
                "#pk", "PK", "#sk", "SK"))
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
            .build();

        dynamo.putItem(request);
    }
}
```

Notes:

- `expiresAt` is a DynamoDB Number, not a String.
- Table TTL **must be enabled** on `expiresAt` via infrastructure/config; writing that field alone **does not activate TTL**.
- Conditional Put prevents overwriting existing keys; `ConditionalCheckFailedException` is a business outcome, not a capacity error.
- If TTL has passed while the item awaits deletion, the condition still rejects re-creation **because the item remains stored**. Define a session-ID reuse policy instead of blindly overwriting old items.
- Calling `Instant.now()` inside this method produces a different `expiresAt` on retries. For **idempotent creation**, compute `expiresAt` once on the original command and reuse the same ID/payload/TTL across retries.
- In production, never log raw session IDs/tokens and never rely on DynamoDB TTL for exact-time expiration enforcement.

### 16.2. Reading Sessions and Checking Expiration in Application Code

```java
import java.time.Instant;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

boolean sessionUsable(
        DynamoDbClient dynamo, String tableName, String sessionId) {
    GetItemResponse response = dynamo.getItem(
        GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "PK", AttributeValue.fromS("SESSION#" + sessionId),
                "SK", AttributeValue.fromS("STATE")))
            .consistentRead(true)
            .build());

    Map<String, AttributeValue> item = response.item();
    if (item.isEmpty() || !item.containsKey("expiresAt")) {
        return false;
    }

    long expiry;
    try {
        expiry = Long.parseLong(item.get("expiresAt").n());
    } catch (RuntimeException invalidSchema) {
        return false; // Emit schema-mismatch metric/alert.
    }
    return expiry > Instant.now().getEpochSecond()
        && !"REVOKED".equals(
            item.containsKey("state")
                ? item.get("state").s()
                : "");
}
```

This illustrates **expiry checks**, not a complete session authentication system. Production must check principals, token hashes, revocation, permissions, clock skew, and security rules. Never fail open (`catch(Exception) { return true; }`) on network errors.

### 16.3. Atomic Conditional Update on One Item

Deducting stock:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemResponse;

final class InventoryWriter {
    private final DynamoDbClient dynamo;
    private final String table;

    InventoryWriter(DynamoDbClient dynamo, String table) {
        this.dynamo = dynamo;
        this.table = table;
    }

    long reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity < 1) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        UpdateItemRequest request = UpdateItemRequest.builder()
            .tableName(table)
            .key(Map.of(
                "PK", AttributeValue.fromS("STOCK#" + sku),
                "SK", AttributeValue.fromS("STATE")))
            .updateExpression("SET #q = #q - :amount")
            .conditionExpression(
                "attribute_exists(#pk) AND #q >= :amount")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#q", "quantity"))
            .expressionAttributeValues(Map.of(
                ":amount", AttributeValue.fromN(
                    Integer.toString(quantity))))
            .returnValues(ReturnValue.UPDATED_NEW)
            .build();

        UpdateItemResponse response = dynamo.updateItem(request);
        return Long.parseLong(
            response.attributes().get("quantity").n());
    }
}
```

This is a **single-item atomic conditional update**, preventing quantity from dropping below zero when types and inputs are validated. Still, it is **not idempotent under unknown-outcome retries**: if deducting 2 succeeded and the client timed out, calling `reserve(sku, 2)` again deducts 2 more whenever stock remains.

For critical order flows, pair operation IDs and receipts or transactions updating stock+receipt within DynamoDB limits, testing concurrent reservations and release/compensation paths. Never claim one `UpdateItem` gives an entire order/payment workflow exactly-once execution.

### 16.4. Condition Errors Differ from Throttling Errors

```java
import software.amazon.awssdk.services.dynamodb.model
    .ConditionalCheckFailedException;

try {
    long remaining = inventoryWriter.reserve("p-42", 2);
    // Continue workflow using remaining stock.
} catch (ConditionalCheckFailedException conflict) {
    // Out of stock, missing item, or condition failed.
    // Do not retry with exponential backoff like infrastructure errors.
}
```

To distinguish **missing item** from **insufficient stock**, re-read when appropriate or model explicit domain statuses. Never leak inventory or user details to unauthorized callers.

## 17. Java: Handling Throttling, Uncertain Outcomes, and `BatchWriteItem`

### 17.1. Classifying Errors Before Retrying

Illustrative classifier (does not replace full SDK retry strategies):

```java
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;
import software.amazon.awssdk.services.dynamodb.model.DynamoDbException;

enum WriteOutcome {
    APPLIED, CONDITION_FAILED, THROTTLED, UNKNOWN, PERMANENT_FAILURE
}

final class DynamoWriteClassifier {
    static WriteOutcome classify(DynamoDbException error) {
        if (error instanceof ConditionalCheckFailedException) {
            return WriteOutcome.CONDITION_FAILED;
        }

        String code = error.awsErrorDetails() == null
            ? ""
            : error.awsErrorDetails().errorCode();

        if (error.statusCode() == 429
                || "ProvisionedThroughputExceededException".equals(code)
                || "ThrottlingException".equals(code)
                || "RequestLimitExceeded".equals(code)) {
            return WriteOutcome.THROTTLED;
        }

        if (error.statusCode() >= 500) {
            return WriteOutcome.UNKNOWN;
        }
        return WriteOutcome.PERMANENT_FAILURE;
    }

    static WriteOutcome classifyClientFailure(
            SdkClientException failure) {
        // Network timeout / connection reset:
        // server may have already applied the write.
        return WriteOutcome.UNKNOWN;
    }
}
```

Real services inspect full exception types, error codes, status codes, **throttling reasons** available in the SDK/server version, plus metrics and request IDs. The example omits several cases (transaction cancellations, resource not found, schema mismatches, credential errors, item collection limits). Specifically:

- `UNKNOWN` **never means definitive failure**.
- `THROTTLED` can retry **when commands are idempotent or receipt-backed**, with jittered backoff, deadlines, and budgets.
- `CONDITION_FAILED` typically calls for business decisions, not blind automatic retries.
- `PERMANENT_FAILURE` needs proper logging/alerting; never "retry every 5xx infinitely" or swallow errors.

### 17.2. AWS SDK Built-In Retries

AWS SDK v2 supports retry strategies/modes (standard/adaptive per version and config). Never blindly wrap unbounded retry loops **on top of SDK retries** for every method. When adding application retries outside the SDK:

1. Compute true total attempts and overall request deadline.
2. Apply backoff, jitter, and concurrency/bulkhead limits.
3. Separate **idempotent vs non-idempotent operations**.
4. Never generate fresh business IDs on retries.
5. Add circuit breakers/bounded queues when DynamoDB degrades.
6. Emit metrics per retry and per unknown outcome.

The SDK handles transient transport/request retries without understanding **business side effects**. Retrying `ADD count :one` can double-increment on a lost ACK; no SDK setting turns it into a business-level once-only operation.

### 17.3. `BatchWriteItem` and `UnprocessedItems`: Java Example

A batch holds at most 25 write requests. Here the input is capped at `<=25` items with stable business keys and no conditions:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

final class SmallBatchWriter {
    private final DynamoDbClient dynamo;

    SmallBatchWriter(DynamoDbClient dynamo) {
        this.dynamo = dynamo;
    }

    Map<String, List<WriteRequest>> writeWithLimitedRetries(
            String table, List<Map<String, AttributeValue>> items)
            throws InterruptedException {

        if (items.isEmpty() || items.size() > 25) {
            throw new IllegalArgumentException("Require 1..25 items");
        }

        List<WriteRequest> writes = new ArrayList<>();
        for (Map<String, AttributeValue> item : items) {
            writes.add(WriteRequest.builder()
                .putRequest(PutRequest.builder().item(item).build())
                .build());
        }

        Map<String, List<WriteRequest>> pending =
            Map.of(table, writes);

        final int maxRetries = 5;
        for (int attempt = 0; attempt <= maxRetries; attempt++) {
            BatchWriteItemRequest request =
                BatchWriteItemRequest.builder()
                    .requestItems(pending)
                    .build();
            BatchWriteItemResponse response =
                dynamo.batchWriteItem(request);

            pending = response.unprocessedItems();
            if (pending == null || pending.isEmpty()) {
                return Map.of(); // All items processed.
            }

            if (attempt == maxRetries) {
                break;
            }
            long capMillis = Math.min(2000L, 100L << attempt);
            long delay = ThreadLocalRandom.current()
                .nextLong(capMillis + 1);
            Thread.sleep(delay); // Sync job demo; never block event loops.
        }
        return pending; // Caller must persist/requeue, never ignore.
    }
}
```

**Important caveats:**

- This only demonstrates **`UnprocessedItems`** when DynamoDB returns a normal response. If the SDK throws an exception for the whole request, handle **unknown outcomes** of writes that may have landed—never assume none applied.
- Items in `BatchWriteItem` must obey request/item size and API rules (no duplicate keys per API restrictions). Validate inputs upfront.
- Tables can throttle via GSIs even with spare base WCU.
- `PutRequest` can overwrite existing items; when business rules need "create if absent", `BatchWriteItem` **lacks conditions** unlike standalone `PutItem`.
- Ensure stable IDs and safe side effects prior to retries; `UnprocessedItems` lists unexecuted requests from that response.
- Production async importers need **durable queues/ledgers**, rate limits, and schedulers; blocking sleep suits simple batch demos rather than high-performance async pipelines.

### 17.4. An SDK Call Failure Differs from an Item Failure

With `BatchWriteItem`:

```text
Case A: SDK returns response, UnprocessedItems holds 4 writes.
  -> The other 21 writes may already have applied.
  -> Retry only the remaining 4 requests with backoff.

Case B: Client times out before receiving a response.
  -> Unknown whether the server processed 0, some, or all writes.
  -> Reconcile business keys/idempotency before retrying side effects.

Case C: ValidationException because request exceeded limits.
  -> Fix request/chunking; do not increase retries.
```

Never count "API call returned" as all logical records written without checking `UnprocessedItems`.

### 17.5. Async Clients and Backpressure

For high throughput, use `DynamoDbAsyncClient` or Enhanced Async Client with bounded in-flight operations rather than spawning infinite futures:

```text
Kafka / event source
    -> bounded buffer
    -> max N DynamoDB requests in flight
    -> collect response + consumed capacity
    -> classify processed / throttled / unknown
    -> checkpoint source once recoverable
```

If `N` is too large, network saturation, SDK retries, cost, and sustained throttling spike. An adaptive concurrency controller lowers `N` as error rates/latency climb and gently ramps back up once stable.

Never checkpoint the source as "written" upon firing a `CompletableFuture`; wait for confirmed success or a durable retry/compensation guarantee.

## 18. Real-World Cost: Unit Billing Is Only One Component

A DynamoDB cost breakdown usually includes at least:

| Cost Category | Driver | Optimization When Appropriate |
|---|---|---|
| Base table reads | `GetItem`/`Query`/`Scan`, strong/eventual/transactions | Right keys, controlled caching, avoid Scan/filter waste |
| Base table writes | `Put`/`Update`/`Delete`, item sizes, transactional writes | Shrink items, split hot fields, skip redundant updates |
| GSI reads/writes/storage | Index queries, maintaining projected index entries | Selective indexes, lean projections, avoid hot GSIs |
| Base table storage | Stored bytes over time | Retention policies, TTL, archival (remember TTL lag) |
| Backups/PITR/on-demand restores | Backup/recovery policies | Match RPO/RTO; never drop protection blindly for savings |
| DynamoDB Streams / CDC | Stream enabled, reader/consumer load, integrations | Enable only needed streams, batch/idempotent consumers |
| Global Tables | Replicated writes, multi-Region storage, cross-Region traffic | Replicate per SLA; watch replicated TTL deletes |
| Export/import/ETL | Exports, backups, data movement, related services | Use bulk export mechanisms instead of production Scans |
| Network and external services | Cross-Region transfers, Lambda, queues, logs | Co-locate workloads, trim retries and verbose logs |

Whether each line item applies depends on enabled features, Region, and pricing models. **Never assume every charge always applies**, nor ignore auxiliary costs just because RCU/WCU math was done.

### 18.1. One "Convenient" Index Can Cost More Than the Base Data

Example:

```text
Base table per write = 1 KB -> ~1 WCU.
Two GSIs with projected entries >1 KB and <=2 KB each.
If one write updates both indexes:
    GSI1: ~2 WCUs
    GSI2: ~2 WCUs
Total work: table 1 + GSI 2 + GSI 2 = ~5 WCUs.
```

This is purely **a write-amplification illustration**, omitting index-key moves, deletes, transactions, or version specifics. It shows why a small product item carrying several GSIs costs far more to write than an unindexed table.

Leaner GSI projections shrink write costs, yet omitting needed fields increases base-table read lookups; model **the entire workload**, not writes alone.

### 18.2. TTL Saves Storage Late and Never Makes Queries Free

Suppose 10 million sessions expire in a day:

- TTL cleans up gradually; unpurged items still occupy storage while waiting.
- `Query`/`Scan` reading expired-but-unpurged items still consumes RCUs.
- Source-Region TTL deletes follow specific pricing rules, yet GSI, Streams, Global Tables, and downstream effects still matter.
- If business logic requires immediate cleanup, explicit deletes consume WCUs and operational work.

Never budget assuming "`expiresAt = 00:00` means storage drops at `00:00`". Measure `TimeToLiveDeletedItemCount`, item counts, storage trends, and real retention lag.

### 18.3. Is a Redis Cache More Economical?

For a heavily read, rarely updated Product item, Redis can cut DynamoDB reads:

```text
Client -> API -> Redis cache
                  | cache miss
                  v
               DynamoDB
```

Yet caches are not free:

- Redis memory, networking, persistence/replication, and ops.
- Cold misses and stampedes after restarts.
- Invalidation races serving stale data.
- Cache TTL cannot replace strong consistency where orders/payments require current values.
- Low hit ratios or tiny payloads can make caching costlier overall.

Compare **saved DynamoDB read units** against **cache cost and consistency complexity**. For authoritative decisions like order inventory, still enforce conditional writes or source-of-truth checks in DynamoDB.

### 18.4. Comparing DynamoDB with MongoDB, Cassandra, and Neo4j

| Access Pattern | DynamoDB Fits When | Another Store May Fit Better When |
|---|---|---|
| Lookup/key-range by PK/SK | Clear key patterns/distribution and managed scaling desired | MongoDB for ad-hoc multi-attribute filters/queries |
| High-volume event timelines | Bucketed/sharded item collections with key-based retention/queries | Cassandra when custom partition/clustering/infrastructure tuning is needed |
| Low-latency key-value cache | DynamoDB works as durable backing store | Redis for ephemeral caching, specialized structures, and tight TTLs |
| 2–5 hop relationships, shortest path | Only for highly specific pre-computed read models | Neo4j for general graph traversals |
| Multi-record transactions | Within `TransactWriteItems` boundaries | MongoDB/JPA SQL when complex joins or multi-record constraints dominate |

DynamoDB is neither "Cassandra with a different API" nor "durable Redis". It has its own **capacity, indexing, consistency, managed scaling, and pricing model**. Choose by real access needs rather than SDK availability.

## 19. Observability: Measuring Resources, Units, and Root Causes

To diagnose "why is DynamoDB expensive?" or "why is Java throttling?", inspect **both layers simultaneously**:

- **Client/application:** operation, table/index, estimated/consumed capacity, latency, retry counts, status/error codes, in-flight ops, queue backlogs, logical PK distribution.
- **DynamoDB/CloudWatch:** table/GSI consumed read/write capacity, provisioned capacity (if any), throttled requests/events, successful request latency, service/system errors, item counts/storage, TTL deletions, and feature metrics.

### 19.1. Minimum Dashboard Panels

| Dashboard Panel | Metrics / Questions |
|---|---|
| Throughput by table & GSI | `ConsumedReadCapacityUnits`, `ConsumedWriteCapacityUnits`, requests/s |
| Throttling | Read/Write throttling by resource and reason; correlates with retry rate? |
| Provisioned vs consumed | Saturating table/GSI WCU/RCU? Auto scaling fast enough? |
| On-demand max/warm settings | Hitting configured caps, account limits, or steep bursts? |
| Latency | DynamoDB service latency, Java end-to-end p50/p95/p99, SDK attempts |
| Hot keys | Top key families/keys via safe sampling / Contributor Insights where appropriate |
| GSI replication/write pressure | Key skew, throttling, or write amplification on GSIs? |
| TTL | Expired items / TTL deletions, retention backlog, storage trends |
| Cost | Read/write request units or provisioned capacity-hours, storage, indexes, global tables |
| Backlog | Queue age, retry queue, pending `UnprocessedItems`, checkpoint lag |

Verify exact metric names, units, and dimensions in your deployment's CloudWatch/monitoring setup. For example, `ConsumedReadCapacityUnits` is often emitted as **summed units over an interval**; to plot "units per second", divide by interval seconds or use the appropriate rate statistic instead of comparing 1-minute sums directly against RCU/s.

### 19.2. `ReturnConsumedCapacity` Measures Individual Access Patterns

In Java requests, set where supported:

```java
.returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
```

or request finer breakdown (splitting table vs indexes) when supported. This validates Queries by key, consistency, and item size against estimates. **Never enable logging of raw payloads/keys on every production request** just to tie units to PII. Use operation names, table/index aliases, item-size buckets, and safe sampled metrics.

### 19.3. Contributor Insights and Privacy

Mechanisms analyzing hot keys/access patterns help pinpoint hot PKs and key ranges. However, **key values sometimes carry user-identifying info**. When configuring logs, Contributor Insights, or metric labels:

- Avoid raw emails, access tokens, session IDs, or phone numbers inside keys.
- Never emit every PK as a long-term metric label: high cardinality and privacy risk.
- To spot hot keys, use controlled sampling, hashed/aliased tokens, and restricted dashboard access.
- Never log AWS credentials or response payloads during throttling errors.

### 19.4. Runbook: Requests Throttling Despite Remaining Table WCU

Checklist:

1. **Confirm the error:** SDK exception/code, `ThrottlingReason`, operation, resource ARN, Region, and timestamp.
2. **Check mode:** provisioned, on-demand, separate GSI limits, configured max throughput/account quotas.
3. **Compare table vs GSI:** consumed vs provisioned; is a GSI running hot?
4. **Inspect PK distribution:** does one article/customer/status key dominate read/write rates?
5. **Inspect item sizes and GSI write amplification:** request counts alone understate WCUs.
6. **Check retries:** are SDK/application retries amplifying load into a retry storm?
7. **Mitigate cleanly:** throttle producers, buffer/backpressure, raise capacity/quotas on the true bottleneck, or shard keys.
8. **Verify consistency post-error:** timeouts/partial batches may have partially applied; never retry side effects with fresh IDs.
9. **Monitor recovery:** retry rate, queue lag, p99, consumed units, throttling events, and correctness.
10. **Post-incident:** update benchmarks, alert thresholds, key-distribution tests, and runbooks.

Never raise table WCU before inspecting GSIs and hot keys; nor switch all reads to eventual consistency if business logic requires strong reads.

### 19.5. Runbook: TTL Not Deleting Items on Time

When items with past `expiresAt` still return from `GetItem`:

1. Verify TTL **is enabled** on the exact table and attribute name.
2. Verify the attribute is a **Number in epoch seconds**, not String or milliseconds.
3. Verify expiration timestamps and clock consistency.
4. Confirm the application still **filters by `expiresAt`** when reading data.
5. Check TTL deletion trends/latency and storage metrics.
6. If revocation/hard deletion is mandatory, execute an authorized active deletion workflow rather than waiting for background TTL.
7. Under Global Tables, inspect replicated delete status/costs and cross-Region read sources.

**Never schedule a table-wide `Scan` every second** to "fix" delayed TTL; that creates massive read cost and throttling. For fast cleanup, design bounded time-keyed cleanups or separate workflows.

## 20. Testing and Benchmarking: Correctness Before Cost Optimization

### 20.1. Correctness Test Matrix

| Scenario | Result to Verify |
|---|---|
| `PutItem` with valid PK/SK | Item readable by exact key |
| Two writes sharing logical event ID | No duplicate events when API specifies once-only |
| Conditional Put duplicate key | `ConditionalCheckFailedException` classified as conflict |
| `UpdateItem` deducting insufficient stock | Quantity never drops negative |
| `UpdateItem` succeeded before timeout | Retries do not deduct twice when idempotency required |
| TTL `expiresAt` epoch seconds | App treats item as expired on time |
| TTL item lingering post-expiry | `GetItem` can return item; app still rejects expired session |
| TTL attribute as String/milliseconds | Test catches misconfiguration/wrong schema |
| `Query` with `FilterExpression` dropping all items | Never assumes read cost is 0 |
| `Query` returns 0 items with `LastEvaluatedKey` | Client continues or returns cursor per policy |
| `Query` GSI right after write | Does not rely on strong read-after-write on GSI |
| `BatchWriteItem` returns `UnprocessedItems` | Retries only unprocessed subset within attempt cap |
| `BatchGetItem` returns `UnprocessedKeys` | Never treats unread keys as non-existent |
| Global Tables TTL delete | Verifies replicated deletion behavior and cost |
| Sufficient table throughput, hot GSI | Test catches GSI throttling instead of blindly raising table WCU |
| One hot PK + many cold PKs | Measures skew, hotspots, and key-range throttling |

### 20.2. Throughput/Cost Benchmark Matrix

| Test | Design A | Design B | Metrics |
|---|---|---|---|
| Hot event writes | Single PK for viral article | 16 PK shards by event ID | Successful writes/s, throttling, p99, fan-out read cost |
| Profile reads | Strong `GetItem` | Eventual `GetItem` | Read units, latency, data freshness |
| Presence updates | Single 12 KB profile item | Separate <1 KB presence item | WCU per update, p99, TTL |
| Query pending orders | Query all + `FilterExpression` | Sparse GSI by status | Read units, index write units, stale reads |
| Data import | Scan + individual `PutItem` | Backpressure + `BatchWriteItem` | Units, success, unprocessed/retry rate |
| Caching | Direct DynamoDB | Redis read-through | Total cost, hit rate, miss storms, freshness |

Never benchmark solely with uniform key distribution. Run both **uniform** and **Zipf/skewed distributions** (1–5% of keys taking most reads/writes); hot keys are the real stress test.

### 20.3. Generating a Skewed Workload

Test setup:

```text
100,000 user keys
1,000 article keys
10 article keys receive 80% of events
  5-minute x5 write-rate burst
  0.8 KB, 1.5 KB, 3 KB writes
  eventual / strong reads
  KEYS_ONLY / INCLUDE GSI projections
  1-day TTL / 7-day TTL
```

Run across modes (provisioned with autoscaling, on-demand), fix topology/Region/size assumptions, and run long enough to observe scaling and retention behavior.

Measure:

- Confirmed logical writes/s and reads/s.
- Requested/consumed capacity units per table and GSI.
- Throttled requests/errors, SDK retry counts, end-to-end latency.
- Java producer memory/network/thread pressure.
- Hot-key distribution, shard count, and read fan-out Query counts.
- Post-expiry TTL item persistence, deletion lag, and storage trends.
- Estimated cost across request units/capacity-hours, indexes, storage, and add-ons.

### 20.4. Controlled Fault Testing

In staging/test environments:

1. Cap capacity or drive a controlled hot key to observe throttling and SDK retries/backoff.
2. Intentionally bottleneck a GSI to observe base-table write back-pressure.
3. Exceed throughput on `BatchWriteItem` to test `UnprocessedItems` without losing records.
4. Use a proxy/fault injection to drop the response after `UpdateItem` to test idempotency/receipts.
5. Write expired TTL items and confirm the app does not trust synchronous TTL deletion.
6. Paginate multi-page `FilterExpression` Queries to confirm empty pages keep cursors.
7. Benchmark strong vs eventual reads and confirm index consistency boundaries.
8. Test global-table replication when using multi-Region deployments rather than simulating with two independent tables.

Never induce capacity limits, load bursts, or fault injection directly against production without approved plans, permissions, and safety controls.

### 20.5. DynamoDB Local and Mocks Do Not Prove Every Service Characteristic

DynamoDB Local and SDK mocks help verify key schemas, expressions, serialization, and read/write logic. Yet they **do not fully simulate**:

- Physical partition placement, adaptive capacity, and real service throttling.
- On-demand warm throughput/quotas and CloudWatch autoscaling.
- TTL background deletion latency and Global Tables replication.
- Regional and feature-specific billing/pricing.

Treat local tests as one layer; verify performance and cost assumptions in a **controlled, budgeted managed AWS DynamoDB test environment**. Never claim "DynamoDB never throttles" just because DynamoDB Local ran 10,000 writes on a laptop.

## 21. Common Misconceptions and Corrections

| Misconception / Anti-Pattern | Consequence | Fix |
|---|---|---|
| "Table has 20,000 WCU so one PK can write 20,000 items/s." | Hot key/range still throttles | Inspect distribution, physical partition limits, shard/bucket PK |
| "Different sort keys mean writes go to different shards." | Same logical PK still runs hot | Put shard in PK and account for read fan-out |
| "Adaptive capacity removes all hot keys." | Singleton items still bottleneck | Use sharded counters or different coordination |
| "On-demand throughput is infinite." | Spikes, quotas, and configured caps still throttle | Understand scaling/warm throughput/quotas and test bursts |
| "Provisioned autoscaling reacts instantaneously." | Spikes fail before scaling catches up | Keep headroom, queues/backpressure, load forecasts |
| "Throttling always means low table WCU." | Can stem from GSI, hot key, or account quota | Inspect `ThrottlingReason` and per-resource metrics |
| "GSIs use table capacity for free." | Underestimates write/read/storage cost | Account separately for GSI entry units and projections |
| "GSI PK=status is good because we query by status." | Low cardinality, hot index | Add tenant/time bucket/shard, or purpose-built sparse GSI |
| "ProjectionExpression takes 2 fields so it reads 2 bytes." | RCUs still bill by read items/bytes | Use projections for payload reduction; optimize item/index layout |
| "FilterExpression lowers read cost linearly." | Query/Scan still reads items before filtering | Design keys/indexes to match access patterns |
| "LIMIT 10 means I'll get 10 matches." | Items filtered out, empty page, cursor remains | Handle `LastEvaluatedKey` and page budgets |
| "Scan is small because the API returned 20 items." | Scan still read vast items | Use Query/Index, rate-limit backfills |
| "Strong reads work on GSIs." | GSIs are eventual only | Read base table by key/strong when needed |
| "TTL deletes on the exact `expiresAt` second." | Expired items linger and remain queryable | Check `expiresAt` in app; never trust TTL for auth |
| "TTL uses ISO Strings or epoch milliseconds." | DynamoDB TTL ignores invalid formats | Number in epoch seconds, enabled on table |
| "TTL is instant hard-delete for privacy requests." | Deletion lag across replicas/backups | Explicit delete/compliance workflows and validation |
| "TTL is free everywhere." | Replicated TTL deletes and add-ons incur cost | Account for Global Tables/Streams/storage/backups |
| "Updating 10 bytes in a 5 KB item costs 10 bytes of WCU." | Write cost tracks full item size, not diff size | Split hot fields into separate items or read models |
| "BatchWriteItem costs 1 WCU for the whole batch." | Every write consumes capacity | Calculate units per item, GSI updates, and retries |
| "BatchWriteItem HTTP OK means all items saved." | `UnprocessedItems` silently ignored | Retry only unprocessed subset, durable queues |
| "BatchGetItem returns items in key order." | ID mapping breaks | Correlate results by primary key |
| "Request timeout means nothing wrote." | Non-idempotent ADD can repeat | Operation IDs, receipts, state reconciliation |
| "ConditionalCheckFailed is a throttling error." | Retry loops spike load needlessly | Classify as domain conflict and handle cleanly |
| "Generating a new eventId per retry is fine." | Duplicate events, bad metrics, higher bills | Stable ID/fingerprint per logical event |
| "DynamoDB Local proves real AWS partition behavior." | Misses hot keys, scaling, TTL lag | Safe benchmarks/tests on AWS |

## 22. Hands-on Exercises

### Exercise 1 — Calculating RCU, WCU, and Choosing Consistency

A service reads Products by full key:

```text
15,000 GetItem/s, each item 3 KB.
2,000 PutItem/s, each item 1.5 KB.
500 UpdateItem/s, larger pre/post item size = 3.1 KB.
```

Requirements:

1. Calculate **base-table** provisioned capacity units if GetItem uses strong consistency.
2. Recalculate when GetItem uses eventual consistency.
3. Calculate WCU/s for PutItem and UpdateItem; note 1 KB rounding.
4. Adding a GSI whose projected entry is 1.2 KB per write, estimate index write units for a simple index update and state the estimate's assumptions.
5. Explain why calculated aggregate capacity **does not guarantee** execution if all writes hit one PK.

**Check hints:** 3 KB GetItem → 1 RCU strong or 0.5 RCU eventual; 1.5 KB PutItem → 2 WCU; 3.1 KB UpdateItem → 4 WCU. Check item size, mode, and GSI behavior against real metrics.

### Exercise 2 — A Viral Article

Article `a-42` receives 12,000 events/s at 900 bytes each. Initially:

```text
PK = ARTICLE#a-42
SK = VIEW#<timestamp>#<eventId>
```

Tasks:

1. Explain why distinct SKs do not distribute write load.
2. Propose keys with daily buckets and 16 shards.
3. Write a Java function picking a deterministic shard by `eventId`; ensure retries of the same event stay on the same shard.
4. Design a query returning the 100 newest events via fan-out + merge across shards.
5. Measure added RCUs, latency, Query count, and cursor complexity.
6. Identify when 16 shards are too few or too many.

### Exercise 3 — Investigating Throttling

Assumptions:

```text
Table Provisioned WCU: 8,000
Table Consumed WCU: 3,000 (1-minute average)
GSI Provisioned WCU: 1,000
GSI key status=PENDING receives very high update rate.
Java logs: throttling errors rising, retry attempts rising.
```

1. Why should you not conclude "table isn't full so DynamoDB is broken"?
2. Which table/index/key-range metrics and `ThrottlingReasons` should you inspect?
3. Propose ways to relieve the hot GSI key while still supporting Pending order queries.
4. Design producer backpressure and capped retries.
5. Pick three alerts confirming recovery.
6. A/B test an alternate index key and compare write/read cost.

### Exercise 4 — Session TTL and Access Control

A Session has a 30-minute TTL:

1. Write Java using `Instant.now().plus(Duration.ofMinutes(30)).getEpochSecond()`.
2. Store `expiresAt` as a DynamoDB Number.
3. Enable the TTL attribute in table config (per lab environment).
4. Past expiration, simulate DynamoDB still returning the item; what must the app do?
5. Compare `FilterExpression` vs application-side expiry checks on correctness and cost.
6. If a User revokes a session immediately, why can't you wait for background TTL deletion?
7. With Global Tables, explain replica consistency and replicated TTL delete costs.

### Exercise 5 — Multi-Page Queries and `FilterExpression`

Orders table:

```text
PK = USER#u-42
SK = ORDER#<time>#<orderId>
state = PENDING / PAID / CANCELLED
```

Requirement: fetch 50 PENDING orders:

1. Write a `Query` by PK with `FilterExpression` on state.
2. Demonstrate a page returning 0 items while `LastEvaluatedKey` remains.
3. Write a Java pagination loop with `maxPages`, deadline, and client cursor.
4. Measure `ConsumedCapacity`; why can 50 returned items not imply 50 read units?
5. Propose a GSI/sparse index for Pending orders by User+time, noting GSI eventual consistency.
6. Verify index keys do not run hot when one tenant owns most orders.

### Exercise 6 — `BatchWriteItem`, Retries, and Idempotency

Import 2,000 independent audit events with stable event IDs:

1. Split into `BatchWriteItem` requests of at most 25 writes/request.
2. If a response returns 7 `UnprocessedItems`, retry only those 7 items.
3. Design exponential backoff + jitter, max attempts, and a durable retry queue.
4. If the client times out before receiving a response, explain unknown outcomes and duplicate prevention.
5. Reconcile final state by event ID rather than counting batch calls.
6. Measure WCU, GSI amplification, and error rates under skewed load.

### Exercise 7 — Conditional Inventory

An SKU has quantity 10; two concurrent HTTP requests try to deduct 8:

1. Write `UpdateItem` with `ConditionExpression quantity >= :amount`.
2. Explain why both cannot succeed with a valid single item and condition.
3. When the condition fails, return domain conflict rather than throttle retries.
4. When the first request times out after succeeding, why is retrying another deduction of 8 wrong if remaining stock still covers 8?
5. Design an operation ID and `TransactWriteItems` updating inventory + receipt within AWS scope, evaluating client tokens.
6. If authoritative orders live in MongoDB, define transaction boundaries and required outboxes/sagas.

### Exercise 8 — Overall Cost Estimation

A Java app holds three datasets:

```text
Profiles: 1,000,000 items, 2 KB/item, rarely updated.
Sessions: 5,000,000 items, 0.8 KB/item, 24-hour TTL.
Events: 10,000,000 items/day, 1.1 KB/item, 7-day retention.
GSI_1: projected 0.9 KB entry per Event.
```

1. Estimate required WCU/WRU when ingesting Events based on real events/s.
2. Estimate separate GSI write units and storage.
3. Estimate approximate steady-state storage from retention **after** TTL cleanup catches up, noting overhead and deletion lag.
4. Compare provisioned vs on-demand for flat load vs load concentrated into 2 hours/day.
5. Factor in backups/PITR, Streams, and Global Tables if enabled.
6. If tasked with cutting cost by 30%, choose data-driven optimizations instead of blindly slashing TTLs.

### Exercise 9 — Comparing with Other Module Stores

Suppose the platform needs:

```text
Multi-attribute user document         -> ?
Product cache with few-minute TTL     -> ?
Audit events by user and day          -> ?
3-hop social graph                    -> ?
Order state lookup by key             -> ?
```

For each case:

1. Recommend DynamoDB, MongoDB, Redis, Cassandra, or Neo4j based on access patterns.
2. State strengths and operational/cost trade-offs.
3. Where DynamoDB applies, design PK/SK, required GSIs, and TTL policies.
4. Explain consistency and idempotency requirements.
5. If projecting across stores, identify the source of truth, outbox, and rebuild path.

### Self-Check Questions

1. How do a DynamoDB logical partition key and a physical partition differ?
2. Do distinct sort keys automatically distribute writes across multiple physical partitions?
3. Can a viral article throttle even while the table has remaining capacity? Why?
4. What does adaptive capacity solve, and what can it never guarantee?
5. How do provisioned mode and on-demand mode differ in purchasing and billing?
6. Why can on-demand still throttle?
7. How does GSI throttling affect base-table writes?
8. What does `ThrottlingReason` help identify?
9. Why must jitter and backpressure accompany retries?
10. Which read units does a 5 KB strong/eventual `GetItem` consume under the sizing rules?
11. How many WCUs does a 1.5 KB `PutItem` consume?
12. Is an `UpdateItem` changing 10 bytes billed for only 10 bytes?
13. Does `ProjectionExpression` shrink `GetItem` RCUs proportionally to returned fields?
14. Does `FilterExpression` make DynamoDB read fewer items pre-filter?
15. Why can `Query`/`Scan` return 0 items while still carrying `LastEvaluatedKey`?
16. Do DynamoDB GSIs support strongly consistent reads?
17. Should a TTL attribute be ISO String, epoch milliseconds Number, or epoch seconds Number?
18. Why must TTL never be the sole check for session expiration?
19. Do source TTL deletes and replicated TTL deletes have identical billing behavior?
20. Does `BatchWriteItem` support conditions and all-or-nothing transactions?
21. How does `UnprocessedItems` differ from a pre-response client timeout?
22. How can a conditional update succeeding before timeout get misprocessed on retry?
23. Why can an index on status become a hot index?
24. How does write sharding help writes while complicating reads?
25. Can DynamoDB Local test real AWS warm throughput, adaptive capacity, and TTL deletion timing?

## 23. Pre-Deployment Design Checklist and Conclusion

### 23.1. From Access Pattern to Load Distribution

```mermaid
flowchart TD
    A[List queries and business invariants] --> B[Choose PK/SK and item size]
    B --> C[Estimate traffic and key distribution]
    C --> D{Hot key or range?}
    D -->|Yes| E[Time buckets / write sharding / revise access pattern]
    D -->|No| F[Size table and GSI capacity]
    E --> F
    F --> G[Pick provisioned/on-demand + quotas/headroom]
    G --> H[Design retries, idempotency, backpressure]
    H --> I[Retention/TTL and consistency contracts]
    I --> J[Estimate read/write/index/storage costs]
    J --> K[Benchmark skew/bursts, TTL, throttling]
    K --> L[Dashboards, alerts, runbooks, production rollout]
```

### 23.2. Handoff Checklist for Java and Operations Teams

| Question | Required Evidence |
|---|---|
| Which keys do APIs query with? | Access pattern list, PK/SK/GSI query examples |
| Are partition keys balanced at peak? | Key distribution histogram, hot-key tests |
| Can a single hot item receive excessive updates? | Per-entity write rates, contention tests |
| If sharded, how does the read path work? | Fan-out/merge/pagination strategy and cost |
| Why provisioned vs on-demand? | Peak/off-peak stats, cost + capacity model |
| Do GSIs have key skew or write amplification? | GSI consumed units, sizes/projections, bottleneck tests |
| Is throttling classified by resource? | Error reasons, operation metrics, runbooks |
| Are SDK retries idempotent? | Stable event IDs/tokens/receipts and timeout fault tests |
| Is backpressure active under overload? | Bounded queues/in-flight limits and queue-age metrics |
| Is TTL properly typed and enabled? | Number epoch seconds, table configuration, expiry logic tests |
| Do security sessions avoid trusting instant TTL purge? | Business expiry checks, revocation semantics |
| Do Query/Scan paths enforce page/cost budgets? | `LastEvaluatedKey` handling, `ReturnConsumedCapacity` metrics |
| Do cost estimates include indexes/replication/storage? | Estimates per Region, mode, resources, and features |
| Tested in an AWS-like environment? | Throttling, bursts, GSIs, retention, skewed workloads |
| Can multi-store failures recover cleanly? | Source of truth, outboxes, idempotent projection consumers |

### 23.3. Non-Negotiable Principles

**First, optimize load distribution before merely raising capacity.** A table with high WCU yet one hot PK/GSI key will still throttle. Apply time buckets, shards, and access-pattern redesigns when needed, explicitly accounting for read fan-out costs.

**Second, distinguish read/write work from API call counts.** An 8 KB `GetItem` does not cost the same units as a 1 KB `GetItem`; a large `UpdateItem` bills by item size rather than diff bytes; a 25-item `BatchWriteItem` still bills capacity per write.

**Third, TTL is an asynchronous retention tool, never instant deletion or a security guard.** Applications must enforce `expiresAt`, revocation policies, and lag across Global Tables or downstream consumers.

**Fourth, throttling must be diagnosed across table, GSI, key range, and quotas.** Measure units, retries, hot keys, p99, and error reasons. Jittered exponential backoff must pair with **bounded concurrency**; retries must never mint new business IDs or double-apply counter/stock deductions.

**Fifth, total cost extends well beyond base-table RCU/WCU.** Index projections, GSI writes, on-demand vs provisioned, storage, TTL lag, backups/restores, Streams, replicated writes, and integrated services all shape the bill.

**Conclusion:** Sound DynamoDB design in Java goes far beyond getting `PutItem`/`GetItem` to succeed. You must choose keys from queries, measure traffic distribution, respect service limits, and select matching consistency guarantees. When applications also integrate MongoDB, Redis, Cassandra, and Neo4j, preserve clear authoritative sources and stable business IDs, pick the right store per workload, and design idempotent cross-store recovery. **A solid design avoids hot-key bottlenecks, bounds read/write cost, and remains accurate even when TTL lags or requests throttle and time out.**
