# Deploying and Dropping Indexes While the Application Is Live

A continuously serving NoSQL system cannot arbitrarily stop the application every time an index needs to be added or removed. However, **creating an index on large datasets is real work**: the database must read existing data, build access structures, absorb mutations occurring during the build, synchronize replicas/partitions, and finally transition the index into a query-serving state. **Dropping an index** is not merely deleting a name from configuration either: requests relying on that index may change query plans, fail, or scan far more data.

For example, the API **"a customer's 20 newest paid orders"** is slowing down as order volume grows. The operations team wants to add a new compound index, shift read traffic onto the better plan, and then drop the old index to cut write cost and storage. Done out of order, the system can run into several failures:

- The new index build spikes **p99 latency** and I/O.
- A new **unique index** fails because historical data contains duplicate key pairs.
- Requests begin targeting an index **before it is ready** on systems with asynchronous backfill.
- The old index is dropped while a batch job still passes a hardcoded **hint** naming that index.
- A new TTL index causes millions of expired records to be purged, violating the expectation of "only adding an index."
- A rare query silently degrades into a collection/table scan after an index drop while average dashboards still look normal.

To operate safely, treat index changes as **a managed deployment with a lifecycle, measurement plan, rollback strategy, and monitoring ownership**. This lesson uses **MongoDB** as the primary hands-on example, then contrasts with **DynamoDB GSIs**, **Cassandra secondary indexes/SAI**, **Redis secondary structures**, and **search indexes/aliases**. Exact operations and guarantees depend on product version, topology, and configuration, so illustrative commands must never be run directly in production without change control.

## 1. An Active Index Is Part of the Access Contract

An **index** is a structure that helps a database locate required records without inspecting all source data. In some NoSQL engines, indexes are engine-managed; in others, the application maintains **access tables**, **Sets/Sorted Sets**, or **read models** acting as an additional query path.

Distinguish:

| Concept | Example | Who owns primary responsibility? |
|---|---|---|
| **Storage / primary key** | MongoDB `_id`; DynamoDB table PK/SK; Cassandra partition/clustering key | Schema and engine |
| **Engine-managed secondary index** | MongoDB compound index; DynamoDB GSI; Cassandra supported indexes | Engine, within product limits |
| **Application-maintained access index** | Redis Sorted Set per customer; Cassandra `by_status` table | Application/pipeline writes and reconciliation |
| **Dedicated search index** | OpenSearch/Elasticsearch text index | Search engine and data-sync pipeline |

For instance, **MongoDB `createIndex`** builds an engine-managed structure from collection documents; the application does not maintain individual index entries manually. Conversely, if orders live under Redis keys with IDs tracked in a per-customer Sorted Set, every order create/delete must update **both the value and the Sorted Set** per business contract.

**Operating an index means operating an access path.** When adding or dropping one, know which requests depend on it, verify result correctness, and bound resource overhead.

## 2. "Online" Does Not Mean Zero Resource Cost or Zero Locks

In this context, **online index deployment** means the system continues serving live traffic during the change per engine and topology capabilities, rather than shutting down the entire application for maintenance.

However, "online" still has boundaries:

- The engine may take **brief locks** at specific stages depending on version and operation type.
- Building an index reads large data volumes and consumes **CPU, RAM, disk I/O, temporary files**, or extra storage.
- Replication, change logs, compaction, and background maintenance still consume resources.
- Across multiple replicas or shards, each member may experience different progress states and load.
- The build must keep up with **concurrent inserts and updates** arriving mid-build.
- Once ready, the query planner and plan cache may switch to new plans, causing **latency shifts** for better or worse.
- Some indexes enforce **business semantics** such as uniqueness or TTL; adding them is never purely a read optimization.

Never promise "zero impact" simply because product docs describe online index builds. The realistic goal is **keeping service within SLOs, preserving data and invariants, and having a way to abort or recover if costs breach limits**.

## 3. Lifecycle of an Index Change

A safe rollout typically moves through these states:

~~~mermaid
flowchart TD
    A["Propose new index"] --> B["Inventory queries, indexes, and data"]
    B --> C["Estimate cost + rollback plan"]
    C --> D["Create index / start build or backfill"]
    D --> E["Monitor progress, errors, and load"]
    E --> F{"Index ready?"}
    F -->|"No / failed"| G["Investigate, throttle, or abort per runbook"]
    F -->|"Yes"| H["Verify query plan + canary"]
    H --> I{"Correctness & SLOs met?"}
    I -->|"No"| J["Roll back read path; keep or drop new index safely"]
    I -->|"Yes"| K["Shift traffic and monitor"]
    K --> L["Inventory old index dependencies"]
    L --> M["Hide/test removing old index if supported"]
    M --> N{"All read paths still healthy?"}
    N -->|"No"| O["Unhide/restore old read path"]
    N -->|"Yes"| P["Drop old index, monitor post-drop"]
~~~

This workflow separates **two distinct changes**: adding a new access path and removing an old access path. Never combine them into **drop old → create new** under live traffic, because doing so leaves a performance gap or risks leaving zero index if building the new one fails.

## 4. Running Example: A Customer's Order History

Suppose a MongoDB **`orders`** collection contains:

~~~javascript
{
  _id: "order-1001",
  tenantId: "shop-a",
  customerId: "customer-07",
  status: "PAID",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  totalMinor: NumberLong("240000"),
  currency: "VND"
}
~~~

A new API requires:

~~~text
Input:
  tenantId = shop-a
  customerId = customer-07
  status = PAID
  pageSize = 20

Output:
  20 newest PAID orders
  ordered by createdAt DESC, _id DESC
~~~

Query:

~~~javascript
db.orders.find(
  {
    tenantId: "shop-a",
    customerId: "customer-07",
    status: "PAID"
  },
  {
    _id: 1,
    status: 1,
    createdAt: 1,
    totalMinor: 1,
    currency: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Suppose the application currently has:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "idx_customer_recent_v1" }
);
~~~

Index v1 serves order history **without status filtering** well, yet the `PAID` query may examine many `PENDING` or `CANCELLED` orders before collecting 20 `PAID` orders. A new candidate is:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "idx_customer_status_recent_v2" }
);
~~~

Equality fields precede sort fields. **V2 does not automatically replace V1 for every query**: if another screen fetches all statuses for a customer chronologically, V1 stays better because V2 inserts **`status`** between the customer key and timestamp.

This illustrates a crucial point: **two similar-looking indexes are not automatically redundant**. Before dropping V1, inventory both **with-status** and **without-status** read paths.

## 5. Inventorying Queries and Dependencies Before Adding or Dropping

A minimal **query inventory** should list:

| Query or workflow | Predicates and sort | Frequency | Current access path | Impact if path is lost |
|---|---|---|---|---|
| Order details | `_id`, `tenantId`/owner | Very high | `_id` index | Slow lookup / auth risk if fallback weak |
| History across all statuses | `tenantId + customerId`, `createdAt DESC` | Frequent | `idx_customer_recent_v1` | May fall back to scan/sort |
| PAID history | `tenantId + customerId + status`, `createdAt DESC` | Frequent | V1 + filter; planned V2 | High latency when PAID is sparse |
| Admin view by status | `tenantId + status`, `createdAt DESC` | Moderate | Dedicated index/read model if present | May scan across many customers |
| Order timeout worker | `status + updatedAt` range | Periodic | Another index | Job misses deadlines, backlog grows |
| Create / change status | `_id`, expected status | Frequent | `_id` index + conditional update | Must never break write logic |
| Monthly report | `tenantId` + time range | Daily | Analytics or separate read path | Batch runtime stretches |

Include **infrequent yet critical access paths**: month-end reconciliation batches, incident recovery scripts, admin tools, legacy app versions, and queries carrying hardcoded **`hint(indexName)`**.

If a client still passes **`hint("idx_customer_recent_v1")`** when that index is hidden or dropped, the query errors out instead of switching smoothly to the new index. Audit source code, logged queries, dashboards, and scheduled jobs per operations runbooks.

**Low usage during peak daytime hours is never sufficient proof that an index is unneeded.**

## 6. Preflight Checklist Before Running an Index Build

A **preflight check** should capture:

1. **Engine version and topology:** standalone, replica set, sharded cluster, or managed service; exact index build capabilities and limits.
2. **Data statistics:** document count, collection size, tenant skew, null/missing rates, oversized arrays, growth rate.
3. **Current index state:** names, key patterns, options, uniqueness, partial filters, TTLs, collations, and current footprint.
4. **Current query metrics:** p50/p95/p99, keys/docs examined, scan ratios, blocking sorts, throughput.
5. **Resource headroom:** free disk, RAM, IOPS, CPU, log/replication lag, peak traffic headroom.
6. **Impact forecast:** estimated index size, build duration via representative test, post-build write amplification.
7. **Data anomalies:** duplicate candidates, invalid values, incompatible array/index types.
8. **Schedule and maintenance window:** pick an appropriate traffic window, check competing heavy jobs, define abort thresholds.
9. **Rollback plan:** query feature flags, whether the old index remains, rebuild procedure if dropped, assigned owner.
10. **Alert thresholds:** latency, error rate, read/write throttling, replication lag, free disk, and build duration.

In MongoDB, in an authorized inspection environment:

~~~javascript
// List current indexes and options
db.orders.getIndexes();

// Current document count (only part of size forecasting)
db.orders.estimatedDocumentCount();

// Collection statistics and index sizes
db.orders.stats();

// How indexes were accessed during the stats window
db.orders.aggregate([{ $indexStats: {} }]);
~~~

**`$indexStats`** helps spot active indexes, yet counts apply only to **the active statistics window** and reset across restarts or topology changes. It does not measure business criticality, replace a query inventory, or prove an index with zero hits is safe to drop.

**`estimatedDocumentCount`** uses collection metadata where applicable; never treat it as an exact audit count for complex migrations.

## 7. Establishing a Baseline With `explain` and API Metrics

Before creating the new index, measure representative queries:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

Key fields in MongoDB output:

| Metric | Question |
|---|---|
| **`winningPlan`** | Which path did the query planner choose? |
| **`IXSCAN / COLLSCAN`** | Index traversal or collection scan? |
| **`SORT`** | Is there an in-memory sort outside the index path? |
| **`nReturned`** | How many documents were returned? |
| **`totalKeysExamined`** | How many index keys were examined? |
| **`totalDocsExamined`** | How many base documents were examined? |
| **`executionTimeMillis`** | Execution time recorded during that explain run? |

Never extrapolate from one **`explain`** on 10 sample documents to a 100-million-document production cluster. Selectivity, key skew, cache warmth, tenant permissions, and concurrency all alter behavior.

Also capture API-level metrics: **p95/p99 latency**, timeouts, error rates, queued requests, primary/replica load, and replication lag. **A clean read query plan that pushes write latency past SLO is still an unsuccessful rollout.**

## 8. Creating a MongoDB Compound Index While Serving Live Requests

Additive change, **keeping V1 intact**:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  {
    name: "idx_customer_status_recent_v2"
  }
);
~~~

What happens:

- MongoDB builds entries across existing documents.
- During the build, concurrent mutations are absorbed per version/topology mechanics.
- The index becomes queryable once the build completes and meets deployment commit/sync criteria.
- Disk usage, I/O, CPU, and write latency may rise.
- Once active, the planner may choose the new index for matching queries.

**Never claim this command runs "completely in the background with zero locks."** In modern MongoDB versions, builds allow concurrent access for most of the duration while still coordinating/locking briefly at specific phases, with exact details varying by version and deployment. The legacy **`background: true`** option is not a reliable universal lever across modern versions; consult your engine's exact index build mechanics.

Especially on replica sets and sharded clusters, follow proper procedures for **commit quorum, members, and shards**, rather than watching only a single node return. Always follow your running product version's official admin guidance.

## 9. Why a Long Build Does Not Mean the Command Hung

On a large collection, a build must:

~~~text
Scan existing data
    |
    v
Create/write index entries and intermediate structures
    |
    v
Track or merge concurrent mutations occurring during build
    |
    v
Coordinate commit/readiness across topology
    |
    v
Index becomes usable per engine contract
~~~

Cost depends on:

- Document count and generated index entry count.
- Array element counts in multikey indexes.
- Index key size, collation, and index type.
- Concurrent write volume, especially updates to indexed fields.
- Memory allocated to builds, temp files, and disk bandwidth.
- Replication health and topology.
- Other competing index builds or maintenance tasks.

An index on an array field can produce **many entries per document**. Ten million documents do not necessarily produce only ten million index keys.

During a build, monitor progress/duration, CPU, memory, free disk, read/write throughput, replication lag, and API tail latency. Seeing only "command hasn't returned" without progress/impact telemetry makes distinguishing a healthy build from an operational stall nearly impossible.

## 10. Ready for Use Means More Than Appearing in Schema

Once `createIndex` finishes in MongoDB, verify:

~~~javascript
db.orders.getIndexes();

db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

**`getIndexes`** output must show the exact expected **name, key pattern, and options**, not merely a similar name. Inspect the plan to verify whether queries pick the new index. An index existing does not guarantee the planner always selects it; that depends on data distribution and query shape.

In systems with asynchronously built/backfilled indexes such as **DynamoDB GSIs**, a creating index is **not equivalent** to an **`ACTIVE`** index. Never apply "the create command succeeded so clients can Query immediately" across all NoSQL engines.

## 11. Evaluating the New Index Before Full Cutover

A new index may help the target query while hurting another query or inflating write cost:

| Evaluation dimension | What to watch |
|---|---|
| **Result correctness** | Filter/status/range/sort returns exact right records and order |
| **Target read path** | Fewer keys/docs examined, no unexpected expensive sorts |
| **Legacy read paths** | Without-status queries, admin reports, and workers remain healthy |
| **Writes** | Insert/update throughput, write latency, locks/conflicts/throttling |
| **Replication** | Lag, member health, catch-up capacity |
| **Storage** | Index size, free disk, growth trajectory |
| **Data freshness** | Never shift strict invariant checks onto an unsuitable eventual source |
| **Stability** | p95/p99 under concurrency and traffic skew |

If the app uses **feature flags**, route a small share of traffic through the new query path/shape first. If only an engine-managed index was added without changing queries, monitor plan distributions and keep rollback ready in case any query regresses.

Never hardcode **`hint(newIndex)`** everywhere just to report that the index is used. Hints bypass potentially better planner choices and create fragile dependencies if the index is later hidden or dropped. Use hints only in controlled experiments and remove them before steady state.

## 12. Hidden Indexes: Testing Access Removal Before Dropping

MongoDB supports **hidden indexes** in supporting versions. A **hidden** index still exists and is maintained on writes, yet the query planner **excludes it from query plans**.

This simulates dropping an index from the **query planner** perspective without needing a full rebuild if wrong:

~~~javascript
// Run only during an approved removal trial.
db.orders.hideIndex("idx_customer_recent_v1");
~~~

Then test read paths:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

If all-status history queries degrade noticeably or a hinted client breaks, **unhide the index**:

~~~javascript
db.orders.unhideIndex("idx_customer_recent_v1");
~~~

**Critical limitations of hidden indexes:**

- The index still consumes storage and incurs write maintenance; **hiding does not test the storage or write-cost savings of dropping**.
- On a **unique** index, hiding **does not disable the uniqueness constraint**.
- On a **TTL** index, hiding **does not stop TTL expiration/deletions**.
- Queries passing an explicit **`hint`** to a hidden index fail per API rules rather than running normally.
- Plan cache and planner behavior can shift when toggling hidden state; re-measure under realistic load.

Hidden indexes are therefore a **tool to test removing an index from query plans**, not a switch to disable every side effect of an index.

## 13. Dropping an Old Index Is a Separate Deployment

Suppose V2 performs well. **Never drop V1 merely because V2 has more fields.** Confirm V1 is no longer needed for queries omitting `status`.

A sound drop sequence:

1. **Inventory** all read/write paths and hardcoded hints referencing V1.
2. **Verify** V2 or other indexes cover remaining queries.
3. **Hide V1** across a representative workload observation window if supported.
4. **Measure** latency, scanned/returned counts, errors, CPU, memory, and scheduled jobs.
5. **Unhide** immediately on regression without needing a rebuild.
6. **Only after approval**, drop V1 in its own dedicated change.
7. **Monitor post-drop** and keep index creation scripts archived if needed.

Illustrative operation:

~~~javascript
// Execute only after dependency review and approval.
db.orders.dropIndex("idx_customer_recent_v1");
~~~

**`dropIndex` is a real state change**: the index stops serving queries, stops updating on writes, and must be **rebuilt from scratch** to restore. Recovery on collections with hundreds of millions of documents takes hours; rollback of **drop** differs fundamentally from rollback of **hide**.

Never auto-drop indexes using rules like "zero accesses in 24 hours." Monthly audit queries or incident runbooks may be the sole reason an index exists.

## 14. Unique Indexes Are Not Merely Performance Optimizations

A unique index enforces a **data invariant**, such as at most one active enrollment per tuple:

~~~text
tenantId + studentId + courseId
    -> at most one enrollment per business rule
~~~

Creating a unique index on a collection with dirty existing data fails:

~~~javascript
db.enrollments.createIndex(
  { tenantId: 1, studentId: 1, courseId: 1 },
  {
    unique: true,
    name: "uniq_enrollment_pair"
  }
);
~~~

Before building, **audit for duplicates** across real data:

~~~javascript
db.enrollments.aggregate([
  {
    $group: {
      _id: {
        tenantId: "$tenantId",
        studentId: "$studentId",
        courseId: "$courseId"
      },
      count: { $sum: 1 }
    }
  },
  { $match: { count: { $gt: 1 } } },
  { $limit: 20 }
]);
~~~

**Zero duplicates in a sample does not prove the whole collection is clean.** Audit the full scope or enforce deterministic verification before building. Check **missing/`null`**, mixed types, ID normalization, and tenant boundaries too.

Even trickier is the **race window**: after the audit finishes and before the unique index build completes, live writers can still insert duplicates. When uniqueness is a hard invariant, switch writers to duplicate-safe mechanisms, coordination/locks, controlled write windows, or engine-supported migration workflows first. Running an aggregate then `createIndex` during unguarded concurrent writes does not guarantee a clean build.

### Never Drop a Unique Index Like a Performance Index

If a unique index is the **sole database guard** against duplicates, dropping it allows duplicate writes immediately afterward. Application-level **`findOne` before `insert`** does not protect against concurrent requests.

To replace a unique constraint:

- Define the new invariant explicitly.
- Design the replacement unique key/index or equivalent write guard.
- Backfill and resolve non-conforming records.
- Activate the new constraint.
- Switch writers if keys or logic changed.
- Drop the old constraint only once the invariant remains enforced.

**Hiding a unique index does not disable uniqueness**, so hiding cannot test removing a uniqueness constraint. That is a business logic change, not just a query planner change.

## 15. Partial Indexes: Less Data, Yet Queries Must Match the Filter

MongoDB supports **`partialFilterExpression`** to index only documents matching a predicate:

~~~javascript
db.enrollments.createIndex(
  { tenantId: 1, studentId: 1, courseId: 1 },
  {
    name: "uniq_active_enrollment",
    unique: true,
    partialFilterExpression: { status: "ACTIVE" }
  }
);
~~~

This enforces **at most one `ACTIVE` enrollment per pair**, while historical records in other statuses do not enter the unique constraint. When the business permits multiple historical enrollments, partial uniqueness fits better than unconditional uniqueness on the ID tuple.

Understand the subtleties:

- Transitioning **`PAUSED → ACTIVE`** must still satisfy uniqueness.
- Queries lacking predicates proving they lie inside the partial filter will not use the index safely.
- **`status`** values must be normalized; **`ACTIVE`**, **`active`**, and missing are not equivalent.
- If the domain defines multiple active-like states, the partial filter must reflect the exact contract.
- Changing a partial filter alters index semantics; build a new index and drop the old one rather than assuming in-place option edits work everywhere.

During online rollout of a partial unique index, verify both **query coverage** and **write invariants**, as one index change impacts both simultaneously.

## 16. TTL Indexes: Online Deployment Triggers Data Deletion

A **TTL index** is a special case: it manages data lifecycle by having the engine delete expired documents per TTL rules.

For example, a `sessions` collection with BSON Date **`expiresAt`**:

~~~javascript
{
  _id: "session-101",
  tenantId: "shop-a",
  expiresAt: ISODate("2026-11-15T00:00:00Z")
}
~~~

Configured TTL index:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  {
    name: "ttl_sessions_expiry",
    expireAfterSeconds: 0
  }
);
~~~

This marks documents reaching **`expiresAt`** eligible for asynchronous cleanup by MongoDB's TTL monitor. There is **no guarantee** deletion occurs at the exact millisecond; TTL deletions run asynchronously.

Risks when adding a TTL index to an existing collection:

- Huge numbers of documents may **already be expired** before creation.
- Once active, the TTL monitor may purge massive batches, driving heavy I/O and replication load.
- If **`expiresAt`** has wrong timezones, wrong types, or bad writes, unintended data gets deleted.
- Deletions affect downstream read models, caches, analytics, and legal retention records.
- Deletion is **hard to reverse** without tested backups and recovery.

Before adding a TTL index, audit data queued for expiration, confirm retention policies, batch-delete historical backlog upfront if needed, and monitor delete rates. **Hidden TTL indexes still delete expired documents**, so never use **`hideIndex`** to "pause expiration." To adjust retention, follow version-specific TTL modification/removal mechanics without violating retention obligations.

## 17. Array Indexes and Unexpected Limits

A collection might contain:

~~~javascript
{
  _id: "order-1001",
  tenantId: "shop-a",
  items: [
    { sku: "BOOK-01", quantity: 2 },
    { sku: "PEN-02", quantity: 1 }
  ]
}
~~~

Indexing orders by SKU:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, "items.sku": 1 },
  { name: "idx_orders_by_item_sku" }
);
~~~

Because **`items.sku`** traverses an array, MongoDB creates a **multikey index**. One document with many SKUs generates many index entries. Never assume **document count equals index entry count 1:1** when estimating build cost.

Before putting multiple array fields into one compound index, check MongoDB's **compound multikey index** constraints against real data; disallowed parallel array combinations fail index builds or reject subsequent writes.

On large collections, **auditing data shapes and testing representative data** is essential before deploying nested/multikey indexes.

## 18. Replica Sets and Sharded Clusters: Index Rollout Is Distributed Work

In multi-node topologies, index builds involve distributed coordination:

~~~text
Application / driver
        |
        v
Replica set or mongos/sharded cluster
        |
        +-- Member/shard A: builds index
        +-- Member/shard B: builds index
        +-- Member/shard C: builds index
        |
        v
Index completes per deployment coordination mechanism
~~~

Clarify:

- Through **which endpoint** is the index build issued?
- Who coordinates builds across replica members/shards?
- What is the **commit quorum** or completion rule in your version?
- If a member is down or slow, how does the build progress?
- Does replication lag spike during or after the build?
- Is any shard hot or tight on disk/memory?
- Do queries routed by shard key still need the new index to filter within each shard?
- Do sharding rules restrict unique constraints on the collection?

Never run `createIndex` ad hoc on secondaries or individual shards via custom scripts when official docs require running through `mongos` or primary coordination. Standalone index procedures do not carry over blindly to sharded deployments.

During **rolling upgrades**, check feature compatibility versions and supported index operations first; a command valid on one version may behave differently on another.

## 19. Stop Conditions When an Index Build Impacts Production

Before rollout, write explicit **stop conditions** instead of improvising while latency is already burning:

| Signal | Example threshold per internal SLO | Action direction |
|---|---|---|
| p99 latency spikes | Sustained breach above alert threshold | Throttle load / evaluate aborting build |
| Error/timeout rate rises | Breaches rollout error budget | Halt canary expansion, investigate |
| Free disk drops | Approaches safety floor for data/index/tmp | Pause or abort per runbook |
| Replication lag grows | Exceeds app read/recovery tolerance | Ease pressure, inspect topology |
| Write throttling/conflicts rise | Impacts checkout or core mutations | Prioritize write safety |
| Background job backlog grows | Queue lag/backlog climbs fast | Stop adding extra load |
| Index build fails | Duplicates, invalid data, resource/quorum errors | Keep old index, fix root cause |
| Query plan regression | Critical query group slows down | Roll back query flag / unhide old index |

Exact numeric thresholds must derive from your service's own baseline and SLOs. Never apply one rigid CPU percentage or build-time cap to every cluster.

**Aborting an index build** is itself a version-specific admin operation. Never randomly kill a process or database node just because a build is slow; use supported abort/cancel commands and understand their effects on replica sets/shards. After aborting, verify index state and resource cleanup.

## 20. Rollback Plans Must Distinguish Change Milestones

Rollback is not a single generic button:

| Milestone | State | Candidate rollback |
|---|---|---|
| Not yet built | Proposal only | Cancel creating new index |
| Build running | Resource impact active | Abort via supported mechanism; verify cleanup |
| Build done, queries unchanged | New index exists, V1 intact | Keep or drop new index safely |
| Canary queries switched | Partial traffic on new path | Flip flag off / remove hint; revert query |
| V1 hidden | V1 exists, ignored by planner | **`unhideIndex`** for fast recovery |
| V1 dropped | V1 gone | Must **`createIndex`** again; slow rebuild |
| Unique index dropped | Business constraint may be lost | Restore write guard first; reconcile dirty writes |
| TTL index started deleting | Real data may be purged | Stop impact per policy; restore from backup if needed |

Every deployment needs a **designated rollback decision-maker**, communication channel, recovery verification criteria, and post-rollback monitoring window.

**Restoring performance** and **restoring deleted data** are completely different problems. You can rebuild a dropped index, whereas rebuilding an index cannot bring back documents deleted by TTL.

## 21. New Indexes Should Not Unintentionally Alter Business Results

In principle, indexes locate records without changing filter semantics. Yet rollout mistakes can alter results:

### Queries Applying `Limit` Before Proper Predicates

If a read model keys by customer/time and the app fetches 20 orders then **filters `status=PAID` in app code**, fewer than 20 items may return even when more `PAID` orders exist deeper down. A new access path on customer/status/time fixes that; during migration, verify **post-predicate limits**, not just latency.

### Collation Changes

An index with a different **collation** alters string comparison/sorting and only matches queries with compatible collation. Never replace an index of the same name while silently changing case/accent sensitivity without verifying result equivalence.

### Sparse/Partial Indexes

A partial index includes only documents matching its filter. Never force a query wanting out-of-filter documents to use that index and drop records.

### Unique Indexes

Adding a unique index rejects duplicate writes—an intentional API behavior change if required by contract. Prepare error codes and duplicate handling rather than benchmarking reads alone.

### TTL Indexes

TTL indexes alter **the live dataset itself** by deleting expired documents. Separate retention correctness checks from read-speed checks.

## 22. DynamoDB: Adding or Removing GSIs Under Live Traffic

A **Global Secondary Index (GSI)** lets you `Query` a table by a different partition/sort key from the base table's primary key. DynamoDB supports adding GSIs online to existing tables; while creating, the service **backfills** existing items and absorbs concurrent writes.

Suppose `Orders` keys by `orderId` while needing reads by tenant/customer/status/time:

~~~text
Table primary key:
  PK = ORDER#order-1001

Candidate GSI:
  GSI1PK = TENANT#shop-a#CUSTOMER#customer-07#STATUS#PAID
  GSI1SK = 2026-11-14T09:00:00.000Z#order-1001
~~~

Rollout sequence:

1. **Specify** GSI partition/sort keys, projected attributes, indexed items, and maintenance cost.
2. **Audit** items with wrong-type or missing key attributes; a GSI acts as a **sparse index** when key attributes are omitted.
3. **Estimate storage and write capacity** of the GSI on existing data.
4. **Create the GSI** via DynamoDB's table-update mechanism.
5. **Monitor creation/backfill status**, capacity, and throttling metrics.
6. **Route Queries only once the index reaches `ACTIVE`** per product contract.
7. **Measure latency, `ConsumedCapacity`, scanned/returned counts**, and result correctness.
8. **Delete old GSIs** only after no app traffic queries them, and monitor afterward.

In DynamoDB, **GSIs support only eventually consistent reads**; never rely on a GSI as the sole authority for hard invariants like "one ticket per user" or "non-negative stock." Enforce those via conditional writes or transactions on the authoritative source.

**Local Secondary Indexes (LSIs)** differ from GSIs: LSIs are bound to table creation and generally must be declared **when creating the table**—they cannot be added online to existing tables like GSIs. Thus "online index addition" is not universal across every DynamoDB index type.

### Backfill and Live-Write Risks

During GSI creation, index write capacity and concurrent old/new item processing add pressure to the table. If the GSI lacks sufficient write capacity, base-table writes can suffer index-driven backpressure throttling. Monitor index status and online build metrics per service rules and size capacity/traffic accordingly.

Dropping a GSI immediately breaks Queries specifying that **`IndexName`**. Deploy application/feature-flag changes **before** deleting the GSI. Deleting a GSI never automatically converts API `Query` calls into base-table scans.

## 23. Cassandra: Adding Secondary Indexes/SAI Cannot Replace Primary Key Design

In Cassandra, the foundational access path is **partition key + clustering key**. Some versions and distributions support **secondary indexes** or **Storage-Attached Index (SAI)** for suitable queries.

Example table:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Queries by customer and time already match the primary key. If the team wants to query by **status**, adding an index on `status` does not automatically make cross-customer queries cheap:

~~~text
Input:
  tenantId = shop-a
  status = PAID
  date range = 30 days

Original partition:
  tenantId + customerId

Missing customerId:
  still risks accessing very many partitions
~~~

Depending on index type and version, the engine may support certain indexed queries with varying costs and limits. Before creating one:

- Check whether your **Cassandra version/distribution** supports SAI or the intended index type.
- Confirm that the **data type and predicate** are supported by the index.
- Measure **selectivity**, partition count, and fan-out.
- Estimate the impact of building the index across existing SSTables, compaction, and new writes.
- Check build status and queryability behavior during and after construction per engine mechanics.
- Test rollback/dropping the index on the exact target version and topology.

Example index creation statements should always be chosen using **the exact syntax for the running version**. Never assume a generic **`CREATE INDEX`** command has identical behavior, build duration, and cost across Cassandra 4.x, Cassandra 5.x, vendor distributions, or managed services.

In many Cassandra systems, a **query-driven access table** such as **`orders_by_tenant_status_day`** fits better when requests need an explicit partition and chronological ordering. However, a derived table requires a synchronized write and reconciliation pipeline, unlike an engine-managed secondary index.

### When Dropping a Cassandra Index

Before dropping an index, verify that no critical query relies on it exclusively or falls back to an unacceptably expensive scan/filter. **`DROP INDEX`** does not automatically rewrite queries to target a different table design. Some queries may be rejected outright without a valid access path rather than merely becoming "a little slower."

## 24. Redis: Application-Maintained Secondary Indexes Need Separate Cutover

Key–value Redis does not automatically build a B-tree query index over arbitrary value fields. An application might store:

~~~redis
SET order:shop-a:order-1001 "{\"customerId\":\"customer-07\",\"status\":\"PAID\"}"

ZADD orders:shop-a:customer-07:by-time 1794646800 order-1001
~~~

If you need to move from a **`by-time`** Sorted Set to an index ordered by **status + time**, treat this as migrating **derived data**:

~~~text
Order source:
  order:shop-a:order-1001

Old index:
  orders:shop-a:customer-07:by-time

New index:
  orders:shop-a:customer-07:paid-by-time
~~~

Procedure:

1. Define the key pattern and status/time semantics.
2. **Start delta writes** so orders created or changing status mid-backfill are not missed.
3. Backfill the new index from the authoritative source in idempotent batches.
4. Use stable IDs and version/event IDs to handle retries and out-of-order events.
5. Compare counts, IDs, and sample paginated results between the new index and the source.
6. Switch the read path via a feature flag.
7. Monitor cache misses, latency, memory usage, and stale membership.
8. Delete the old Sorted Set only once no client reads it.

If two keys live in different **hash slots in Redis Cluster**, multi-key operations face specific constraints. Never assume updating the order value and both Sorted Sets is atomic across every topology. Use event pipelines or slot-aware key design/transactions suited to your consistency needs.

**Deleting a Redis index key** can sever the ability to list orders along that dimension even though the order values remain intact. Dropping a Sorted Set is therefore a production access-path change, not merely freeing RAM.

If using Redis Search / Redis Query Engine, index administration commands and source-data deletion options have their own semantics; inspect them carefully before dropping, especially flags that can touch underlying documents/keys.

## 25. Search Indexes: Build a New Version Then Switch the Alias

For Elasticsearch/OpenSearch or similar search engines, changing mappings or analyzers often requires **creating a new versioned index** and **reindexing** the data.

A standard setup:

~~~text
products_v1   <-- alias products_read

Prepare:
products_v2   (new mappings/analyzers)

Backfill / catch-up:
source of truth -> products_v2

Cutover:
products_read  --> products_v2

After observation window:
retire products_v1 per policy
~~~

An **alias switch** can be executed as an atomic alias update via the engine's API, reducing the window where clients observe a mispointed alias during cutover. However, repointing the alias **does not automatically guarantee** that all source mutations occurring during reindex were captured and applied to the new index.

Key points to verify:

- Where does the **authoritative source of truth** live?
- Which index versions receive inserts, updates, and deletes during the transition?
- What snapshot point does reindexing use, and is there catch-up/CDC?
- Do delete events carry versions or tombstones so replays do not "resurrect" deleted documents?
- Do the new mappings and analyzers intentionally alter search matches or relevance ranking?
- Do read aliases and write aliases serve separate roles?
- After cutover, can the alias be flipped back, and does v1 still receive deltas or become stale?

This follows the same **build → backfill → validate → cutover → observe → retire** discipline, though its mechanics differ completely from a MongoDB collection B-tree index.

## 26. Safe Rollout Across Multi-Version Applications

Web apps, mobile apps, workers, and scheduled jobs may deploy on different schedules. Older versions may depend on legacy indexes via **query shape** or hardcoded **`IndexName`**.

A compatibility roadmap:

~~~text
Phase A: Old server version still running
         Keep old index

Phase B: Add new index and wait until ready
         Old and new servers can coexist

Phase C: New servers read the new path via flag
         Measure requests per version

Phase D: Retire/update all clients relying on old index
         Observe across a representative workload cycle

Phase E: Hide old index (if supported), measure regressions
         Fast unhide remains possible

Phase F: Drop old index in a separate deployment
         Monitor, keep rebuild runbook ready
~~~

**Avoid letting mobile clients specify database index names directly.** Keep data access behind an API server so operations teams can switch query paths without waiting for every client device to upgrade.

If a legacy API version still depends on an older query shape, keeping the old index for a transition period is reasonable. **The cost of retaining an index temporarily is usually lower than breaking active clients**, though storage and write amplification must still be accounted for.

## 27. "Changing an Index" Sometimes Means Changing the Data Model

Suppose an API previously read:

~~~text
orders_by_customer
  PK = customerId
  SK = createdAt#orderId
~~~

Later, it needs to read:

~~~text
orders_by_status
  PK = tenantId#status#day
  SK = createdAt#orderId
~~~

In DynamoDB or Cassandra, this may require a **new GSI or access table**, not merely renaming an index. When the new read structure is a separate data copy, order mutations must be synchronized and reconciled.

Distinguish each case:

| Scenario | Nature of change | Key risk area |
|---|---|---|
| MongoDB compound index addition | Engine index on same collection | Build cost, planner choice, disk |
| MongoDB unique constraint change | Write guarantee / invariant | Duplicate data and race windows |
| MongoDB TTL addition | Data lifecycle and deletion | Bulk purges, retention compliance |
| DynamoDB GSI addition | Alternate Query path on GSI | Backfill, capacity, eventual consistency |
| Cassandra query-specific table | Separate copy under different keys | Dual write/CDC, drift, hot partitions |
| Redis Sorted Set addition | App-maintained index | Missed updates, stale membership, memory |
| Search engine reindex + alias | New versioned index copy | Catch-up, ranking/mapping, cutover |

Every scenario shares the pattern **create new first, validate, switch traffic, then retire old**, yet validation must match the specific type of change.

## 28. Measure Before and After With the Same Workload

A post-deployment report should never just state **"index created successfully."** It needs evidence that the target read path improved without materially harming other workloads.

| Metric | Before | After | Interpretation |
|---|---:|---:|---|
| API PAID history p95 | 210 ms | 35 ms | Target path faster on illustrative workload |
| API PAID history p99 | 850 ms | 90 ms | Tail latency reduced |
| Keys examined/request | 12,000 | 22 | Eliminated excess index traversal |
| Docs examined/request | 400 | 20 | Avoided unnecessary document fetches |
| API all-status history p95 | 40 ms | 41 ms | Legacy path largely unaffected |
| Write p95 | 15 ms | 19 ms | Added index maintenance cost |
| Free disk | 180 GB | 162 GB | Storage consumed by new index |
| Replication lag p95 | 1 s | 2 s | Requires post-build monitoring |

**All numbers above are purely hypothetical examples for presentation**, not MongoDB benchmarks or recommended thresholds.

Compare using **the same query shape, tenant/data distribution, page size, traffic hour, and sufficient request volume**. A post-build query hitting warm cache may look faster because of cache warmth rather than the index. Likewise, lower late-day traffic can mask write amplification.

The core principle is **balancing read gains against write impact, storage, replication health, and operational risk**.

## 29. Decision Table: Add, Keep, or Drop an Index?

| Question | If "Yes" | Candidate decision |
|---|---|---|
| Must a critical query scan/sort broadly while breaching SLO? | Yes | Evaluate adding a suitable index |
| Does the proposed index serve clear filter/sort predicates with sufficient selectivity? | Yes | Run build test/benchmark |
| Does adding the index overload writes or replicas? | Yes | Adjust schedule, design, or workload |
| Does an old index merely show 0 accesses over a few hours? | Yes | **Insufficient** justification to drop |
| Does any client/job pass `hint(oldIndex)`? | Yes | Remove dependency first |
| Does the old index enforce a unique constraint? | Yes | Never drop it like a performance index |
| Is the old index a TTL index? | Yes | Review retention/deletion rules; do not rely on hide |
| Is the new index `ACTIVE` and passing canary checks? | Yes | Shift traffic under controlled rollout |
| Does hiding the old index cause regressions? | Yes | Unhide and retain or adjust |
| Has a full traffic cycle passed with zero remaining dependencies? | Yes | Schedule a separate drop deployment |
| Do you lack rebuild/rollback capability if dropped? | Yes | Defer drop or strengthen recovery readiness |

Not every "suboptimal" index must be deleted immediately. An index serving a rare incident-recovery query may justify keeping if storage and write overhead are reasonable. Conversely, a genuinely unused index growing continuously with new writes is operational waste worth reviewing.

## 30. Production Index Deployment Runbook

Below is a **runbook template** adaptable to your engine and organization—not automated commands to execute without approval.

### Phase A — Preparation

~~~text
Change ID:
  orders-index-customer-status-v2

Goal:
  Reduce latency of customer PAID order history query

New index:
  idx_customer_status_recent_v2

Existing index:
  idx_customer_recent_v1 (retained)

Baseline:
  API p95/p99, keys/docs examined, write p95,
  replication lag, index size, free disk

Testing:
  Representative dataset, multi-tenant skew,
  queries with and without status, canary

Rollback:
  Disable new query flag, keep V1 index;
  if V1 was hidden, unhide it;
  if V1 was dropped, rebuild per runbook

Owners:
  Database owner + application owner + on-call
~~~

### Phase B — Building the Index

Execute during an appropriate traffic window using authorized admin credentials and endpoints. Monitor system resources and confirm the index build succeeds. If duplicate, option, or resource errors occur, keep the legacy path and fix root causes—never drop V1 to "free space" without verifying remaining read paths stay functional.

### Phase C — Verification and Read Cutover

Measure query plans and latency on representative data. Run a feature-flagged canary while watching p95/p99, errors, and sibling read paths. Once evidence holds, shift traffic gradually while keeping the old path ready for rollback.

### Phase D — Trial Retirement of the Old Index

Audit dependencies after a full workload cycle including periodic jobs. If the engine supports hidden indexes, hide the old index for a trial period, watch for regressions, and unhide if needed. Never use this step to disable uniqueness or TTL behavior.

### Phase E — Dropping and Monitoring

Drop the old index in its own deployment, then monitor APIs, batch jobs, query planners, write throughput, and free disk. Archive the index creation definition and change timestamp, because effects of a drop may surface only when an infrequent job runs again.

## 31. Misconceptions That Lead to Incidents

| Misconception | Consequence | Sound practice |
|---|---|---|
| "Online build means zero traffic impact" | CPU/I/O/locks and p99 may spike | Measure load, define stop conditions |
| "`createIndex` returned success so all queries are fast" | Planner may pick another index | Run explain and benchmark query shapes |
| "A wider new index makes the old one redundant" | Queries omitting middle fields can slow down | Audit equality/sort shapes for all queries |
| "Zero hits today means safe to drop" | Monthly reports or recovery jobs break | Observe full cycles and inventory dependencies |
| "Hide equals drop" | Storage/write cost stays; unique/TTL keep running | Remember hide only excludes from planner |
| "Hiding a unique index disables uniqueness" | Duplicates are still rejected | Plan constraint changes explicitly |
| "Hiding a TTL index stops deletions" | TTL expiration keeps deleting data | Change TTL policy through supported commands |
| "Clean sample guarantees unique build succeeds" | Historical duplicates or concurrent race | Audit full scope, guard live writers |
| "GSI Query works right after create call" | Index may still be backfilling/`CREATING` | Wait for `ACTIVE` and verify |
| "GSI supports strongly consistent reads" | Decisions act on stale reads | Enforce invariants at authoritative source |
| "`FilterExpression` makes Query read only 20 items" | Reads/filters many items; sparse pages | Choose proper keys/GSI and check `ScannedCount` |
| "A Cassandra index speeds up any cross-partition query" | Heavy fan-out or unsupported query | Benchmark and consider query-specific tables |
| "Deleting a Redis index key leaves orders accessible" | Values remain but API cannot list them | Cut over read paths before deleting keys |
| "Alias switch ensures reindex missed zero events" | Writes/deletes mid-reindex may drift | Run catch-up, versioning, reconciliation |
| "Drop can always be rolled back with one button" | Rebuilds take hours; TTL deletes are irreversible | Follow hide → observe → drop |
| "Having an index provides authorization" | Cross-tenant/owner data leaks | Authenticate and authorize separately |
| "`Limit 20` always reads just 20 records" | Scan/read amplification can still be huge | Measure actual keys/items examined |
| "Indexes only affect reads" | Unique, TTL, and write overhead alter behavior | Classify every index by full function |

## 32. Practice Exercises

### Exercise 1 — Adding a Compound Index for Order History

Collection **`orders`** has V1 **`(tenantId, customerId, createdAt DESC, _id DESC)`**. A new API adds **`status=PAID`**. Propose index V2, explain its field ordering, and list queries that may still need V1.

### Exercise 2 — Measuring Before and After

A query returns 20 documents, yet before indexing it examines **15,000 keys** and **700 docs**, dropping to **25 keys** and **20 docs** afterward. Build a before/after evaluation table and explain why write p95, disk space, and replication lag still need monitoring.

### Exercise 3 — Hidden Indexes

A team wants to remove a rarely used index. Write a MongoDB workflow covering **hide → explain/measure → unhide on regression → drop after sufficient evidence**. Explain why hiding does not measure write-cost savings and does not disable unique or TTL behavior.

### Exercise 4 — Unique Indexes on Historical Data

Collection `enrollments` holds 3 million documents, with duplicate **`(tenantId, studentId, courseId)`** tuples from legacy imports. Write an aggregation to detect duplicate groups, propose a strategy to pick the surviving source record, and explain how to handle concurrent live writers before creating the unique index.

### Exercise 5 — Status-Scoped Partial Unique Index

A student may re-enroll multiple times over time, yet cannot hold more than one **`ACTIVE`** enrollment for the same course. Propose a partial unique index and explain what happens when transitioning **`PAUSED → ACTIVE`** while another `ACTIVE` record exists.

### Exercise 6 — TTL Migration

A `sessions` collection has 20 million documents, many with old **`expiresAt`** timestamps or timezone mistakes. Design a preflight checklist before creating the TTL index, describe bulk-deletion risks, and explain why `hideIndex` is not a pause switch for TTL deletions.

### Exercise 7 — Traffic Spike Mid-Build

While MongoDB builds an index, checkout p99 triples, free disk drops rapidly, and replication lag climbs. Define stop conditions, rollback ownership, metrics to capture, and why operators must not arbitrarily kill database processes.

### Exercise 8 — DynamoDB GSI

A table uses `orderId` as its primary key yet needs Queries by **`tenantId + status + createdAt`**. Propose GSI keys, attribute projections, build/backfill monitoring, `ACTIVE` gating, and risks of GSI eventual consistency in a payment workflow.

### Exercise 9 — Dropping a DynamoDB GSI

An older app release still passes **`IndexName=OrdersByStatus`** in Queries. What happens if the GSI is deleted before deploying the updated client? Outline the proper order for API cutover, canarying, observation, and deletion.

### Exercise 10 — Cassandra

A table has partition key **`(tenantId, customerId)`** and clustering key **`createdAt`**. A new screen needs all `PAID` orders per tenant by day. Compare a secondary index/SAI against an **`orders_by_tenant_status_day`** table, and explain why a single index on `status` cannot be assumed sufficient.

### Exercise 11 — Redis

Order values are keyed by `orderId`, alongside a per-customer chronological Sorted Set. The team wants a Sorted Set by customer/status/time. Design dual writes/deltas, backfill, idempotency, event ordering, query cutover, and cleanup of the old key.

### Exercise 12 — Search Alias

A product search index needs updated analyzers and mappings. Describe building **`products_v2`**, backfilling, capturing live mutations, comparing results, switching the alias, and rolling back. Why doesn't switching an alias automatically capture events arriving during reindexing?

### Exercise 13 — Evaluating Apparently Unused Indexes

**`$indexStats`** shows zero hits for an index over 3 days, yet a monthly financial report relying on it runs on the first of each month. Explain what conclusions are valid, what claims lack evidence, and how to size the observation window.

### Exercise 14 — Every Added Index Has a Cost

A collection sustains 15,000 inserts/s with 12 existing indexes, and a team proposes adding 5 more. List the cost dimensions to measure—index entries, footprint, I/O, write latency, cache pressure, build resources, and read gains—and define criteria for keeping vs dropping indexes.

### Exercise 15 — Distinguishing Indexes From Invariants

Given three indexes—a compound read index, a unique enrollment index, and a sessions TTL index—identify which change **primarily affects query plans**, which **blocks duplicate writes**, and which **deletes data**, then propose an appropriate rollback policy for each.

### Exercise 16 — Writing a Complete Runbook

A service with 100 million orders must transition from index v1 to v2 under continuous writes. Write a runbook covering **query inventory, baseline, capacity preflight, index build, monitoring, canary, hidden index trial, rollback, hint dependencies, unique/TTL audits, observation window, and drop criteria**. Name who owns the stop decision and how to verify zero data loss or SLO breach.

---

**Summary:** Deploying and dropping indexes while an application is live is a **controlled access-path change**, not two isolated **`createIndex`/`dropIndex`** commands. A safe sequence typically follows **understand the workload → measure baselines → build the new index while keeping the old path → monitor build/backfill → validate query behavior and write impact → shift traffic → trial-hide the old index if supported → drop only after dependencies clear and rollback is ready**. With **unique indexes**, protect invariants and eliminate duplicates/races; with **TTL indexes**, govern deletion policies carefully; and with **GSIs, read models, and search aliases**, manage readiness state, synchronization, and data freshness. The goal is not merely faster queries, but **keeping the service accurate, stable, and recoverable throughout the entire index change lifecycle**.
