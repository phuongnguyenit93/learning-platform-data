# Measuring Load Before and After Changing Indexes or Data Organization

A NoSQL query is slow. The team adds an index, runs a few commands on a laptop, sees execution drop from 500 ms to 20 ms, and declares victory. Once deployed to production, write p99 climbs, CPU and disk I/O surge, the index consumes extra storage, one large tenant stays hot, and paginated requests can return out-of-order results.

**NoSQL optimization must be proven with controlled measurements.** A new index can speed up reads while slowing writes; changing a partition key can spread write load while forcing read fan-out; embedding data in a document can reduce round trips while increasing record size and lost-update risk. Thus you cannot judge a change by timing a single isolated query before and after.

This lesson belongs to **Integrated Practice**, **Database No SQL**. The goal is designing and running a Before/After (baseline/treatment) load experiment, inspecting query plans, latency, throughput, resources, correctness, write amplification, and cost—and deciding whether to keep, tune, or roll back the change using reproducible data.

> **Key rule:** Compare **identical business outcomes, identical data distributions, identical offered loads, and identical consistency/durability levels**. Never count a faster query as a win if it introduces errors, breaks correctness, or shifts cost onto other operations.

Numbers and configs in this lesson are illustrative assumptions. Index syntax, query stats, consistency modes, and key layouts differ across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and other NoSQL engines. Verify against your engine, version, and SDK docs in real environments while respecting security, load bounds, and rollback rules.

## 1. Learning outcomes and deliverables

After this practice, learners will be able to:

1. Identify a slow query or feature and formulate a falsifiable **optimization hypothesis**.
2. Design **Before** and **After** setups differing only in the change under test.
3. Generate representative datasets covering size, tenants, time locality, skew, and lifecycle.
4. Build mixed workloads combining reads, writes, updates, deletes, concurrency, and hot keys.
5. Measure p50/p95/p99 latency, throughput, errors, bytes scanned, index/storage size, CPU/I/O, and retries.
6. Verify query semantics, returned payloads, and business invariants remain intact.
7. Analyze tradeoffs: read speedup vs. write overhead, partition skew, and index maintenance.
8. Evaluate index-build/migration overhead, rollout risk, and rollback paths.
9. Write a report with measurement tables, assumptions, GO/NO-GO decision, and next actions.

**Deliverables** include: workload description, dataset manifest, schema/index configs for both branches, measurement logs, comparison table, data-correctness report, and decision record. Templates below illustrate structure, not mandatory tooling.

## 2. Running scenario: customer order history

An e-commerce system runs these main operations:

- `CreateOrder`: creates an order with `tenantId`, `customerId`, `createdAt`, status, and amount.
- `ListOrdersByCustomer`: returns a customer's 20 newest orders in descending time order.
- `GetOrderById`: reads order details.
- `UpdateOrderStatus`: updates order status.
- `ReserveStock`: reserves stock via conditional writes on hot SKUs.
- `DeleteExpiredOrders`: deletes/TTLs per retention policy.

Sample document:

~~~json
{
  "_id": "O-10001",
  "tenantId": "t-07",
  "customerId": "c-891",
  "createdAt": "2026-11-14T08:00:00.000Z",
  "status": "CONFIRMED",
  "totalMinor": 285000,
  "itemCount": 3,
  "version": 12
}
~~~

**Invariants to preserve:** An API returning history for customer `t-07`/`c-891` must filter strictly by tenant and customer, sort descending by time with a deterministic ID tie-breaker, paginate without leaking other customers' data, and uphold the API's promised read consistency.

The goal of the experiment is observing where **adding a compound index** or **changing the storage layout to fit access patterns** helps—and what price it exacts elsewhere.

## 3. Separate two types of changes

| Change type | Example | What must be measured |
|---|---|---|
| **Index change** | Add index on tenant, customer, time | Query plan, index size, read latency, write overhead |
| **Data organization change** | Create view/partition by customer + time | Read fan-out, write fan-out, migration, consistency |
| Partition key change | Add month bucket or salt | Hot partitions, throughput, lookup scatter |
| Embedding vs. separating | Embed `OrderItems` into `Order` | Read round trips, update contention, document growth |
| Materialized projection | Dedicated `OrdersByCustomer` | Projection freshness, CDC/backfill, storage |
| TTL/retention change | Retain less history | Data footprint, correctness, compliance |
| Consistency level change | Strong → eventual | Not an equivalent optimization if contract changes |

Never bundle **adding an index + changing the data model + scaling up nodes + weakening strong reads to eventual** at the same time and credit the index for lower p99. To test multiple ideas, isolate them into **separate experiment branches or phases**.

## 4. Writing a falsifiable hypothesis

Hypothesis:

> “With 30 million Orders, where 75% of reads target the last 30 days and 20% of customers generate 80% of queries, a compound index `(tenantId, customerId, createdAt DESC, _id DESC)` will reduce `ListOrdersByCustomer` p99 from over 250 ms to under 100 ms at a 1,200 req/s peak, while `CreateOrder` p99 rises by no more than 15% and total storage/index growth stays within 25%.”

Specify clearly:

- **Inputs:** dataset, skew, engine version, topology.
- **Independent variable:** index B vs. baseline A.
- **Dependent variables:** read/write p99, bytes, CPU, index size, error rate.
- **Measurement conditions:** warm-up, concurrency, query mix, duration.
- **Hard gates:** zero missing/leaked Orders, zero duplicate intents.
- **Decision:** `PASS`, `FAIL`, or `INCONCLUSIVE` with rationale.

“The index is faster” is not a testable hypothesis because it omits **at what load, on what data, and at what cost**.

## 5. Choosing baseline and treatment

Model:

~~~mermaid
flowchart TD
    D["Dataset manifest + fixed seed"] --> A["Environment A: Before"]
    D --> B["Environment B: After"]
    W["Same workload profiles"] --> A
    W --> B
    A --> M["Measurements + business oracle"]
    B --> M
    M --> C["Paired comparison and decision"]
~~~

Two ways to organize runs:

1. **Two isolated clusters/environments:** run A and B against identical datasets and standardized configs; best isolation, though cloud noise must be managed.
2. **One cluster sequentially:** measure Before, apply index/schema change, reset seed/state per design, measure After; saves resources, though exposed to time-order effects, warm caches, and index build/compaction carryover.

When identical side-by-side environments are infeasible, document potential biases and **repeat experiments**. Never use live production traffic as an uncontrolled treatment simply because it has plenty of requests.

## 6. Controls held constant across both branches

| Factor | Rule |
|---|---|
| Logical data | Identical records, relationships, cardinalities, tombstones |
| Data distribution | Identical hot tenants, key skew, time locality |
| API contract | Identical results, filtering, ordering, auth |
| Consistency/durability | Identical requirements per operation |
| Logical workload | Identical mix, arrival schedule, hot keys, payloads |
| Infra budget | Same tier, or explicitly compare cost-to-SLO |
| Replication/topology | Identical failure-domain guarantees |
| Cache policy | Cold vs. warm runs separated and documented |
| SDK | Matching versions, retries, timeouts, connection pools |
| Security | TLS, auth, encryption, and tenant isolation |
| Background work | Backups, CDC, and compaction coordinated and logged |
| Measurement | Identical tools, clock model, sampling, and windows |
| Correctness tests | Identical expected results and business invariants |

**Do not freeze identical physical schemas across two differently modeled NoSQL engines** when testing data-organization changes. Hold **logical behavior** constant, allow physical representations to differ, and measure full conversion costs.

## 7. Equal resources vs. equal SLO budgets

Two comparison lenses:

- **Fixed hardware:** A and B share identical CPU, RAM, storage class, and topology to measure efficiency gains.
- **Fixed SLO:** B may need fewer or more nodes to meet identical throughput, latency, and durability targets, comparing minimum total cost.

In this lesson, start with fixed resources to isolate the index's effect. Afterward, if option B consumes more disk/index or RAM, run a **cost-to-SLO** check to weigh net value.

Throughput may rise after adding an index because nodes burn less CPU scanning. Yet if the dataset grows until the index spills out of RAM, gains can invert. Test sensitivity rather than extrapolating blindly.

## 8. What makes a representative dataset?

Illustrative dataset:

~~~yaml
dataset:
  seed: 5872026
  tenants: 300
  customers: 500000
  orders: 30000000
  avgOrderItems: 3.1
  orderSize:
    p50Bytes: 900
    p95Bytes: 3400
    p99Bytes: 12000
  tenantSkew:
    largestTenantWriteShare: 0.28
  customerReadSkew:
    topTwentyPercentShare: 0.80
  recency:
    readsWithinThirtyDays: 0.75
  lifecycle:
    statusUpdatesPerOrderAvg: 2.4
    includeSoftDeletes: true
    includeTtlExpired: true
  noRealPersonalData: true
~~~

These are sample numbers; profile your real product. A toy dataset of 100,000 uniform-size Orders with uniform keys can fit entirely in RAM cache and mask both index scans and hot partitions.

## 9. Generated data must respect domain causality

Test data must be valid:

- `tenantId` belongs to the tenant list.
- Each customer belongs to one tenant.
- Orders match valid customer/tenant ownership.
- `total` equals sum of `OrderItems` in fixed-point monetary units.
- `status` obeys the state machine.
- `version` increments on updates.
- Timestamps obey ordering/causal bounds.
- Deletes and TTLs never cause invalid “resurrection.”

A dataset of the right size whose foreign relationships are inconsistent can make tenant/customer queries return almost zero rows, creating artificially pretty p99 numbers. Verify **valid query distributions and hit ratios**.

## 10. Key skew can decide the outcome

Test at least:

1. **Uniform key traffic** as a baseline.
2. **Skewed customer reads:** top 20% of customers drive 80% of reads.
3. **Hot tenant writes:** one tenant drives 28% of writes.
4. **Recent-key locality:** 75% of reads target the last 30 days.
5. **Hot SKU contention:** heavy conditional reservations on one key.
6. **Cold history reads:** queries spanning several years back.

A compound index can speed up range reads while leaving hot-item write contention untouched; a monthly bucket can shrink partition sizes while inflating read fan-out on multi-month filters. Never **replace per-key/per-tenant behavior with one aggregate QPS number**.

## 11. Building the operation catalog to measure

A trustworthy benchmark starts from **logical operations**, not raw database calls.

| Operation | Normal mix | Peak mix | Illustrative SLO | Data path |
|---|---:|---:|---|---|
| `ListOrdersByCustomer` | 25% | 28% | p99 ≤ 100 ms | Index/range read |
| `GetOrderById` | 25% | 20% | p99 ≤ 70 ms | Point lookup |
| `CreateOrder` | 20% | 20% | p99 ≤ 230 ms | Insert + indexes |
| `UpdateOrderStatus` | 15% | 12% | p99 ≤ 180 ms | Update + indexed fields |
| `ReserveStock` | 10% | 15% | p99 ≤ 180 ms | Conditional write |
| `Delete/TTL` | 5% | 5% | Background budget | Delete/index maintenance |
| **Total** | **100%** | **100%** | | |

Benchmarking `ListOrdersByCustomer` alone makes an index look like an easy win while hiding 40–50% write slowdowns. **Your workload mix must reflect the whole system**, paired with isolated microbenchmarks for the target query.

### 11.1. Link operations into user journeys

A user journey might be:

~~~text
CreateOrder(K1)
  -> GET Order(K1)
  -> ListOrdersByCustomer(customer)
  -> UpdateOrderStatus(K1)
  -> ListOrdersByCustomer(customer) again
~~~

After `CreateOrder` succeeds, `ListOrders` may be expected to show the new Order per contract. If After uses an asynchronous read projection, measure propagation lag and false misses—not just low query p99.

## 12. Query shapes must match production

Logical query example:

~~~text
LIST orders
WHERE tenantId = :tenant
  AND customerId = :customer
  AND (createdAt, orderId) < (:cursorTime, :cursorId)
ORDER BY createdAt DESC, orderId DESC
LIMIT 20
~~~

This is **conceptual syntax**, not SQL portable to every NoSQL engine. Tests must preserve:

- Full tenant and customer filters.
- Two-field sort so tied timestamps stay deterministically ordered.
- Production page sizes and field projections.
- Cursor semantics under concurrent writes and deletes.
- Realistic pages per session (e.g., 1–5).
- Customers spanning wide Order counts.
- Realistic hit/miss ratios; empty-result queries must not dominate the sample.

Never shrink `LIMIT 20` to `LIMIT 1` in After or drop output fields without updating the contract; a query that is faster only because it returns less data **is not an equivalent comparison**.

## 13. Designing load phases over time

Illustrative schedule:

~~~text
Phase 0 (5 min):  start service, load data and verify readiness
Phase 1 (8 min):  warm-up, 30% peak offered load
Phase 2 (15 min): normal traffic, 60% peak
Phase 3 (20 min): steady peak, 100% peak
Phase 4 (5 min):  burst at 200% peak
Phase 5 (15 min): recovery to 100% peak
Phase 6 (30 min): soak at 70% with updates/deletes
~~~

Define:

- **Offered QPS:** logical requests scheduled by the load generator.
- **Completed QPS:** logical requests finished, broken down by success vs. failure.
- **Concurrency:** requests currently in flight or queued.
- **Queue time:** time spent waiting on pools, threads, sockets, or servers.
- **Retry attempts:** physical operations per logical intent.
- **Deadlines:** overall request timeout and per-attempt timeout.

Monitor the load generator's CPU and concurrency so **the generator never becomes the bottleneck**. Run burst and soak phases only in authorized environments with bounded scale and stop conditions.

## 14. Open-loop, closed-loop, and coordinated omission

**Closed-loop:** each virtual user sends a request, waits for the reply, then sends the next. When the DB slows down, the generator slows down too, masking unserved load.

**Open-loop:** requests are scheduled at an arrival rate independent of response times (with bounded queues and safety limits), exposing true backlog growth near saturation.

~~~text
Closed-loop:
  user sends -> waits for response -> next request
  slow DB -> offered traffic falls

Open-loop:
  schedule 1200 arrivals/s
  slow DB -> queue/errors/latency rise
~~~

**Coordinated omission** occurs when long stalls fail to record proportional samples because clients pause sending. To avoid falsely flattering p99s, record **scheduled arrival times**, actual start/finish times, timeouts, and offered-vs-completed traffic.

Both modes can answer different questions—just never blend their outputs into a single undifferentiated p99.

## 15. Measurement layers: client, query, and business journey

Three latency layers:

1. **Client end-to-end:** from scheduled/invoked time to success, error, or timeout, including queues, pools, and network.
2. **DB operation:** time for the driver/server to execute a command, including retries per policy.
3. **Business journey:** the full `CreateOrder → read → update → read` sequence across requests or stores.

An index might cut a DB query from 100 ms to 15 ms while API end-to-end drops only 5 ms if serialization, auth, or network dominates. Conversely, fast average DB queries can still yield rising API p99 due to pool contention.

Tag every metric with **consistent labels**: operation, tenant group, hot/cold, run ID, phase, candidate, and version.

## 16. Mandatory client-layer metrics

| Metric | Explanation |
|---|---|
| Offered logical ops/s | Intended arrival rate |
| Completed valid ops/s | Business requests completed accurately |
| p50/p95/p99 latency | Per operation and phase |
| Timeout/error rate | Never exclude from p99 conclusions |
| Retries per intent | Real load amplification |
| Success/rejected/unknown | Distinguish business rejections from network failures |
| Client queue wait | Load generator, threads, pools |
| Payload size | Bytes serialized/deserialized |
| Cursor pages/session | Fan-out and memory |
| Read-your-writes failures | Consistency / API correctness |
| Tenant-level p99 | Noisy neighbors and skew |
| API CPU/GC | Overhead outside the database |

**Never average a 2 ms `GetOrder` p99 with a 2 s report p99 into one blended number**; track latencies and SLOs per operation.

## 17. Database and system metrics

Capture wherever possible:

- Query plan, index selected, keys/docs scanned and returned.
- Read/write units, request charges, scans, and bytes transferred.
- Cache hits/misses, disk read/write IOPS, and storage latency.
- Index size, index count, data size, and storage growth.
- WAL/commitlog/oplog activity, compaction, and GC.
- CPU, memory, disk headroom, and network bandwidth.
- Replication lag, quorum, and member health.
- Hot partitions, throttled/failed requests.
- Connection counts, pool queues, and server selection.
- Secondary index update and backfill progress.
- CDC/outbox lag when using projections.
- TTL/tombstone cleanup and long-lived cursor resource usage.

A query plan showing “index used” is insufficient: it can still scan too many keys, fetch too many documents, or fan out heavily. Inspect the **scanned/returned ratio, server resources, and end-to-end latency**.

## 18. Before measuring: standardize environment and state

Preparation checklist:

1. Pin engine/driver versions and region/AZ topology.
2. Provision target storage class, IOPS, and memory.
3. Enable TLS, auth, replication, and consistency matching production contracts.
4. Seed data from a fixed manifest with identical IDs and histograms.
5. Build all baseline indexes and wait for completion.
6. Wait until the cluster is healthy, replicas caught up, and unexpected compaction/index jobs idle.
7. Align read/write pools, retries, backoff, and deadlines.
8. Measure baseline background metrics and idle resource usage.
9. Reset business state or clone datasets before each paired run.
10. Record environment/config fingerprints and initial record/byte counts.

If After runs on a warm cluster while Before ran cold, you cannot attribute the speedup to the index. Either **hold cache state constant** or run separate cold and warm tests.

## 19. Baseline Before: concrete steps

For branch A:

1. Confirm the new index or data representation is absent.
2. Verify record counts, types, hot groups, and query output semantics.
3. Record `ListOrdersByCustomer` query plans and scanned keys/docs.
4. Run a small smoke check per operation to confirm valid workflows.
5. Warm up for the defined duration.
6. Execute normal, peak, burst, and soak phases with fixed seeds and arrival schedules.
7. Collect client latency, errors, throughput, and system metrics.
8. Save accepted business intents and run the correctness oracle.
9. Wait for background work per protocol; log compaction and cache state.
10. Export a run-A manifest (excluding sensitive data).

The goal is a **complete pre-change cost profile**, not just one p99 number. If Before runs a full collection scan, document it as the expected bottleneck rather than presenting it as a fair comparison across arbitrary storage models.

## 20. Treatment After: change one variable cleanly

An index experiment:

- Keep the exact same base records.
- Add the designed compound index.
- Wait for the index build to finish and all replicas to reach ready state.
- Do not add nodes or IOPS in a fixed-resource comparison.
- Do not alter result projections, page sizes, or consistency settings.
- Record index build time, index bytes, CPU/disk/network load, and impact on writes.
- Run matching warm-up.
- Execute identical workload phases, seeds, and correctness assertions.
- Collect metrics identically.
- Repeat runs to quantify variance.

If testing a data-layout change too, create **branch C** or a separate phase from a clean snapshot/seed including full migration costs. **Never call A→B “just adding an index” if B also adds a denormalized view and extra nodes.**

## 21. MongoDB hands-on example: querying before adding the index

Suppose `orders` has only the primary `_id` index and lacks an index for per-customer order lists.

Basic query:

~~~javascript
const filter = {
  tenantId: "t-07",
  customerId: "c-891"
};

db.orders
  .find(filter, {
    _id: 1,
    createdAt: 1,
    status: 1,
    totalMinor: 1
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

In a test environment, inspect the execution plan:

~~~javascript
db.orders
  .find(filter)
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

Fields to inspect depending on version and plan shape:

- Whether the winning plan uses a collection scan or an index scan.
- `totalDocsExamined` and `totalKeysExamined`.
- `nReturned`.
- Whether sorting required an in-memory `SORT` stage.
- `FETCH`, `IXSCAN`, `SORT` stages and execution time reported by the tool.
- Does `explain` represent end-to-end API p99? **No**—`explain` never replaces client load testing.

On tiny datasets, collection scans look fast; on 30 million records under concurrent load, scans burn heavy CPU and I/O. Never treat a single query's `explain` output as complete benchmark evidence.

## 22. Adding a compound index matching the access pattern

Illustrative compound index:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    createdAt: -1,
    _id: -1
  },
  {
    name: "orders_tenant_customer_recent"
  }
);
~~~

Field ordering puts equality filters first and sort/range keys afterward; verify this against your exact query shapes, index rules, and engine version rather than treating it as a universal formula.

Measure again:

~~~javascript
db.orders
  .find({
    tenantId: "t-07",
    customerId: "c-891"
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

Look for evidence that the right index is chosen, examined keys/docs drop dramatically, and sorting avoids heavy out-of-index work. Also measure:

- How much did index size grow?
- How long did index building take on the full dataset?
- What were CPU, disk, and replica lag during the build?
- Did `CreateOrder` p99 rise due to maintaining the new index?
- How does selectivity behave for a 5-Order customer vs. a 50,000-Order customer?
- Does the index evict other hot data from RAM cache?
- In production, how will index rollout and rollback work?

Avoid forcing `hint` in production unless you proved the query planner needs it; during experiments, use hints carefully only to isolate index behavior while **explicitly noting any departure from default planning**.

## 23. Stable pagination with cursors

When multiple Orders share the same `createdAt`, sorting only by timestamp gives unstable ordering. Use a `(createdAt, _id)` cursor:

~~~javascript
const cursorTime = new Date("2026-11-13T23:30:00.000Z");
const cursorId = "O-09000";

db.orders
  .find({
    tenantId: "t-07",
    customerId: "c-891",
    $or: [
      { createdAt: { $lt: cursorTime } },
      { createdAt: cursorTime, _id: { $lt: cursorId } }
    ]
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

Generate test data with tied timestamps, concurrent inserts/deletes, and multi-page traversal to verify:

1. Zero cross-tenant leakage.
2. Zero skipped or duplicated records **within the chosen snapshot semantics**.
3. Cursor validity across read target/replica shifts.
4. Compound index plan efficiency on `$or` boundary predicates.
5. Stable deep-page latency compared to `skip`/offset.

**Keyset pagination does not create an immutable snapshot by itself.** When records are inserted or sort keys change mid-scan, cross-page visibility depends on application snapshot/consistency contracts. Low p99 never replaces this correctness test.

## 24. Measuring index write amplification

An insert writes:

~~~text
Before:
  base Order record
  primary key index

After:
  base Order record
  primary key index
  new compound secondary index
~~~

Updating `status` (outside the new index) behaves differently from updating indexed fields like `customerId` or `createdAt`, which require updating index entries. Storage engines vary, so measure **each real mutation type**.

Measurements:

- p50/p95/p99 of `CreateOrder`, `UpdateOrderStatus`, and `Delete`.
- Disk bytes written and compaction work.
- Index size and working-set cache growth.
- CPU and I/O at steady peak.
- Replication lag and write commit latency.
- GC, long transactions, or lock contention.
- Index maintenance overhead under TTLs and deletes.
- Longer backup and restore times due to larger indexes/metadata.

An index cutting read p99 from 250 ms to 50 ms while pushing write p99 from 100 ms to 240 ms **fails** if `CreateOrder`'s SLO is 200 ms. Evaluate the full operation mix and hard gates.

## 25. Redundant indexes and justifying each index

Indexes often overlap:

~~~text
Index A: tenantId, customerId
Index B: tenantId, customerId, createdAt DESC, _id DESC
Index C: status
Index D: tenantId, status, createdAt DESC
~~~

Never blindly drop Index A when adding Index B just because the prefix looks covered: verify uniqueness, sparse/partial flags, collations, other queries, and planner behavior. Maintain an **index inventory**:

| Index | Query served | Size | Write cost | Decision |
|---|---|---|---|---|
| Primary ID | `GetOrder` | Baseline | Required | Keep |
| Tenant/customer | Customer lookup | Measured | Measured | Check redundancy |
| Tenant/customer/time | Recent order list | Measured | Measured | Candidate |
| Status index | Admin status report | Measured | Measured | Workload-dependent |
| TTL index | Retention policy | Measured | Background | Keep for compliance |

An index unused during a short benchmark **is not automatically useless**: it may serve background jobs, rare endpoints, or unique constraints. Cleanup requires reviewing the full query inventory and production history.

## 26. Building indexes while traffic is running

In production, building a large index can:

- Spike disk read/write I/O and CPU.
- Increase replication lag.
- Consume temporary disk, metadata, and index memory.
- Degrade foreground query p99 via resource contention.
- Fail on low disk or schema/collation mismatches.
- Exhibit version-specific background/build behaviors.
- Require repair or retry after node failovers.
- Increase backup and replication costs.

Therefore, run two separate PoC measurements:

**A. Steady-state comparison:** index build finished; measure normal operation.

**B. Rollout/build impact:** build the index while foreground traffic runs at 50–100% peak within safe bounds; measure p99, errors, disk usage, build duration, and recovery if interrupted.

An index that performs well **once built** is unsafe to ship if building it takes down production or exhausts disk headroom.

## 27. Testing conditional partial, sparse, and covering indexes

Engines may support:

- **Partial indexes:** index only documents matching a predicate.
- **Sparse indexes:** omit documents missing the indexed field per engine rules.
- **Covering indexes:** include all needed fields to reduce document fetches.
- **Multikey indexes:** index array elements with engine-specific limits.
- **TTL indexes:** enforce retention, with different semantics/cleanup than query indexes.

A partial index on `status=CONFIRMED` speeds up confirmed queries and shrinks index size, yet queries asking for **all statuses** must never rely on that partial index if doing so omits records. Planners generally use partial indexes only when query predicates imply the index filter.

Practice steps:

1. Define which predicates and query shapes match the index.
2. Seed records with missing/null fields, all enum values, and expired states.
3. Compare index bytes, keys examined, and write overhead.
4. Test for wrong-result risks from query shapes or manual hints.
5. Check cross-engine portability if evaluating multiple databases.

**An “index optimization” that drops valid records is a correctness bug, not a latency win.**

## 28. Changing data organization: per-customer views

If base `Orders` cannot serve customer time-range queries well, a candidate is a materialized read model:

~~~text
Authoritative:
  OrdersById/{orderId} -> full Order state

Read projection:
  OrdersByCustomer/{tenantId}/{customerId}/
    {reverseTime}/{orderId} -> Order summary
~~~

Reading customer history hits one logical partition/range rather than filtering a huge collection. However, creating or updating an Order now requires:

- Writing source `OrdersById`.
- Writing projection `OrdersByCustomer`.
- Deleting/inserting entries if customer or sort attributes change.
- Coordinating via outbox/CDC or transactions.
- Propagating deletes and TTLs to both stores.
- Handling version ordering and duplicate events in the projection.

This is no longer **changing an index**—it is **changing the physical data model**. Before/After benchmarks must measure projection write fan-out, lag, storage, and operational complexity.

## 29. Same logical data, different representations

Comparing two options:

| Characteristic | A: `Orders` collection | B: `OrdersByCustomer` projection |
|---|---|---|
| Authoritative write store | `Orders` | `Orders` |
| `GetOrderById` | Point lookup | Keep `OrdersById` |
| `ListOrdersByCustomer` | Query + compound index | Partition/range read |
| `CreateOrder` | Single source + index maintenance | Source + outbox + async projection |
| `UpdateOrder` | Index maintenance | CDC/projection update |
| Read-your-writes | Per source read contract | Needs watermarks, routing, or fallback |
| Delete/TTL | On source and indexes | Propagate tombstones to projection |
| Storage | Data + indexes | Data + projections + logs |
| Failure modes | DB / indexes | DB + CDC + consumers + lag |

Load tests must enforce **matching business behavior**: if A sees new Orders immediately while B lags by 3 seconds, you cannot compare raw p99 while ignoring the **freshness contract**.

## 30. Partition design and time buckets

A single customer with millions of Orders can create an oversized partition in wide-column or partitioned stores. Bucket by month:

~~~text
Partition key:
  tenantId + customerId + yearMonth

Clustering/order key:
  createdAt DESC + orderId DESC
~~~

Benefits include bounded partition sizes, historical distribution, and bounded scans. Costs:

- Fetching the last 20 Orders may need to read both current and previous months.
- Multi-year ranges span many buckets.
- App-level query fan-out and top-K merging.
- Month-boundary handling, DST/timezones, and late-arriving events.
- Policy-compliant retention/dropping by bucket.
- Current-month buckets can still run hot.
- Salting adds read fan-out when routes are unknown.

Measure at least: **recent-only queries, cross-month queries, deep-history queries, hot-month writes, and TTL/deletes**. Never test a nearly empty month bucket and declare “partitioning solved everything.”

## 31. DynamoDB: testing GSIs and query key layouts

In DynamoDB, `PK`/`SK` design and secondary indexes decide whether requests use `Query` key conditions or expensive `Scan`s. If the app lists Orders by customer/time while the base table keys on Order ID, evaluate a **GSI**:

~~~text
Base table:
  PK = ORDER#<orderId>
  SK = META

GSI "OrdersByCustomer":
  GSI_PK = TENANT#<tenantId>#CUSTOMER#<customerId>
  GSI_SK = <createdAt>#<orderId>
~~~

This is an **illustrative layout**; verify expression encoding, sort order, projection attributes, limits, sparse-index behavior, and SDK specifics for your version.

Metrics:

- `Query` latency/RCUs vs. `Scan` on representative data.
- GSI storage footprint and WCU consumption.
- GSI update propagation lag.
- Throttling or hot partitions on GSI keys.
- Query correctness and missing projected fields.
- Pagination via `LastEvaluatedKey` per service semantics.
- GSI backfill time and resource pressure on a live table.
- Query costs vs. scans and retries.

**Consistency note:** never assume GSIs offer base-table strongly consistent reads. If read-your-writes is a hard gate, design routing/fallbacks or an alternate model and include that cost in the PoC.

### 31.1. GSIs do not fix hot business keys

Adding a `customerId` GSI speeds up customer lists, yet a hot SKU with one stock item stays a hot key; spreading customer keys does not cure conditional stock-update contention. Test **read access paths** and **hot-write contention** separately.

## 32. Cassandra/ScyllaDB: partition keys and clustering columns

In wide-column stores, partition keys and clustering order dictate most query costs.

Illustrative CQL schema:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    bucket_ym text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_ym),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

This supports ordered reads for a `(tenant, customer, month)`. It does not replace verifying schema types, duplicate timestamps, token distribution, partition sizes, or app merge logic.

**Before:** a key layout unable to serve `ListOrders` efficiently.  
**After:** data organized to match the query shape, such as the table above.

The PoC should measure:

- Read cost/latency for one partition vs. multiple buckets.
- Partition sizes/distributions and hot current buckets.
- Write rates and compaction/tombstone overhead.
- Active consistency levels, replica health, and coordinator load.
- Queries needing `ALLOW FILTERING` (a warning sign, not a scaling solution).
- Secondary indexes/SAI/materialized views if supported in your version.
- TTL and delete behavior over long soak runs.
- Schema migration, dual writes, or CDC to rebuild views.

**Never assume Cassandra and ScyllaDB share identical behavior merely because both speak CQL.** Verify index features and read/write semantics per product and version.

## 33. Redis: application-managed secondary structures

Redis excels at key lookups. To list Orders per customer, an app might maintain:

~~~text
order:<orderId> -> hash/document representation
customerOrders:<tenantId>:<customerId> -> sorted set by time
~~~

Reads pull IDs from the sorted set and fetch order details. Verify:

- Are both structures updated atomically enough for business rules?
- Where is the source of truth—is Redis a cache or authoritative?
- Large/hot sorted sets, memory growth, and eviction policies.
- TTL alignment between Order keys and index keys.
- Duplicate members, tie-breakers, and ordering.
- Persistence, replication, and backups if Redis holds critical state.
- Cache invalidation/CDC and load on the source DB.
- Multi-round-trip or pipelined query p99.
- RAM cost and write amplification.

Never pit a pre-populated Redis sorted set against a cold database table scan and declare “Redis is always better.” Include **source-of-truth, maintenance, and recovery** in the A/B comparison.

## 34. Document embedding: fewer read round trips, potentially costlier writes

An Order document can embed `OrderItems`:

~~~json
{
  "_id": "O1001",
  "tenantId": "t01",
  "customerId": "c17",
  "items": [
    {"sku": "SKU-A", "qty": 1, "priceMinor": 120000},
    {"sku": "SKU-B", "qty": 2, "priceMinor": 45000}
  ],
  "totalMinor": 210000,
  "status": "CONFIRMED"
}
~~~

Compared to separating `Orders` and `OrderItems`:

| Dimension | Embedded | Separate |
|---|---|---|
| Reading full Order | Single record | Multiple round trips / joins |
| Updating one item | Sub-document write if supported | Independent item write |
| Document growth | Size caps and rewrite cost | Easy per-item bounds |
| Cross-aggregate reuse | Data may duplicate | Normalized references |
| Atomicity | Single-document atomicity | May need transactions/outbox |
| Querying by item | May need multikey index | Dedicated model/index |
| Hot Order | Contention on one record | Writes can spread |

Test **Orders with 1, 10, 100, or realistic outlier item counts** rather than only 2 items. Measure update amplification and document-size limits, not just a small GET.

## 35. Read-your-writes when organizing data as projections

Suppose source `Orders` committed while `OrdersByCustomer` updates via CDC:

~~~text
T0: Source CreateOrder ACK
T1: Client immediately calls ListOrdersByCustomer
T2: Projection update arrives after T1
~~~

If the list must include the newly created Order, reading the projection at T1 is wrong no matter how fast it runs.

Options:

- Serve that read from the authoritative source.
- Use session/source version watermarks and wait for projection catch-up within a deadline.
- Conditionally fall back to source when version lags.
- Explicitly revise the API contract to asynchronous/pending if business allows.
- Maintain a transactionally updated read structure if supported and affordable.

Measurements must capture **freshness p50/p95/p99, false-missing rates, and write-to-visible delay**, not query latency alone. When strong reads are mandatory, **an eventual projection fits only with a mechanism that satisfies the contract**.

## 36. Migration and backfill are part of the cost of changing data models

Moving from `Orders` to `OrdersByCustomer` typically involves:

~~~mermaid
flowchart LR
    A["Authoritative Orders"] --> B["Snapshot/backfill"]
    A --> C["CDC/outbox"]
    B --> D["OrdersByCustomer projection"]
    C --> D
    D --> E["Reconciliation"]
    E --> F["Shadow/canary reads"]
    F --> G["Read cutover"]
~~~

Tests must verify:

- Snapshot + CDC handoff has zero gaps or duplicates.
- Backfilling older versions never overwrites newer CDC events.
- Updates, deletes, tombstones, and TTLs replay accurately.
- Full tenant and key-range coverage.
- Sufficient CDC backlog/lag capacity and log retention.
- Target schemas and indexes built before serving live reads.
- Clean application read cutover and rollback switches.
- Phased per-tenant vs. all-at-once read cutover.
- Background backfill does not degrade foreground source p99.

**A fast read structure with no safe online migration path may be infeasible** due to maintenance windows, RPO, or deployment risk.

## 37. Java: expressing workloads as business intents

Illustrative interfaces for an engine-agnostic harness:

~~~java
import java.time.Instant;

public enum Operation {
    LIST_ORDERS,
    GET_ORDER,
    CREATE_ORDER,
    UPDATE_STATUS,
    RESERVE_STOCK,
    DELETE_EXPIRED
}

public record BusinessIntent(
    String operationId,
    String tenantId,
    String customerId,
    String targetId,
    Operation operation,
    long expectedVersion,
    Instant scheduledTime
) {}

public enum Outcome {
    ACKNOWLEDGED,
    BUSINESS_REJECTED,
    UNKNOWN,
    ERROR
}

public record Observation(
    String runId,
    String operationId,
    Operation operation,
    Outcome outcome,
    int physicalAttempts,
    long scheduledNanos,
    long startedNanos,
    long completedNanos,
    String errorCategory
) {}

public interface NoSqlScenarioAdapter {
    Observation execute(
        BusinessIntent intent,
        String runId
    ) throws Exception;
}

public interface CorrectnessOracle {
    void verifyAfterRun(
        Iterable<BusinessIntent> submittedIntents
    ) throws Exception;
}
~~~

Adapters A and B execute engine-specific queries while sharing **the exact same logical intents and expected results**. Use a single monotonic clock for `scheduledNanos`/`startedNanos`/`completedNanos` within one process; `Instant` works well as schedule metadata, never subtract wall clocks across hosts for nanosecond durations.

This is not a complete runner: adapters, driver pools, arrival controllers, metrics, fault cleanup, and business oracles must be implemented for your environment.

## 38. Java: simple deterministic workload generator

Generating skewed hot-customer traffic:

~~~java
import java.util.SplittableRandom;

public final class CustomerSampler {
    private final SplittableRandom random;
    private final int total;
    private final int hot;
    private final double probabilityHot;

    public CustomerSampler(long seed, int total,
                           int hot, double probabilityHot) {
        if (total <= 1 || hot <= 0 || hot >= total ||
            probabilityHot < 0.0 || probabilityHot > 1.0) {
            throw new IllegalArgumentException("Invalid profile");
        }
        this.random = new SplittableRandom(seed);
        this.total = total;
        this.hot = hot;
        this.probabilityHot = probabilityHot;
    }

    public String nextCustomer() {
        int index = random.nextDouble() < probabilityHot
            ? random.nextInt(hot)
            : hot + random.nextInt(total - hot);
        return "customer-" + index;
    }
}
~~~

With `total=500000`, `hot=100000`, `probabilityHot=0.8`, 20% of customers receive ~80% of lookups in a two-tier model. This is **not a true Zipf curve**, just a reproducible skewed generator. Real PoCs must also preserve tenant ownership, per-customer Order counts, time recency, and independent seeds across repeated runs.

### 38.1. Keep seeds from mutating candidate state unevenly

Feed the same ordered intents to both branches in paired runs. Because mutations alter dataset state across runs, restore from a clean snapshot/seed or use **identical starting states on isolated partitions**. If replaying a synthetic trace, record trace version and privacy rules.

## 39. Java: capturing complete observations to avoid measurement bias

Sample observation log record:

~~~json
{
  "runId": "row587-after-r2",
  "scenario": "mixed-peak",
  "candidate": "After",
  "operationId": "intent-000082",
  "operation": "LIST_ORDERS",
  "tenantClass": "large",
  "scheduledAt": "2026-11-14T09:00:00.000Z",
  "startedAt": "2026-11-14T09:00:00.003Z",
  "finishedAt": "2026-11-14T09:00:00.088Z",
  "attempts": 1,
  "outcome": "ACKNOWLEDGED",
  "itemsReturned": 20,
  "bytesReturned": 4100
}
~~~

Why each field matters:

- Logical operation ID stays stable across retries.
- Latencies calculate both scheduled-to-finish and started-to-finish using consistent clocks.
- `itemsReturned` catches queries that look fast only because they missed records.
- `tenantClass` and `operation` break down p99 cleanly.
- `attempts` tracks physical retry amplification.
- Timestamps/correlation support driver and server tracing.
- Never log raw customer details, payment info, or PII.

Load generators must record **errors, timeouts, and unknown outcomes** alongside success latencies—never drop timed-out requests from observations.

## 40. Oracle: verify business correctness before speed

Assertions:

1. Every `ListOrders` filters strictly by `tenantId` and `customerId`.
2. Sort order `createdAt DESC, orderId DESC` is exact.
3. Within a snapshot, zero duplicates or skipped Orders across pages.
4. `OrderItems` sum matches `totalMinor` where applicable.
5. Each idempotency key creates at most one Order.
6. Conditional stock updates never oversell.
7. ACKed writes survive tests and failovers per durability contract.
8. Deletes and TTLs never resurrect via backfill or CDC.
9. Eventual read models stay within their freshness contract.
10. Zero cross-tenant access or security regressions.

A candidate with a 12 ms `ListOrders` p99 that drops 5% of records **is worse** than a 70 ms candidate that returns exact results. The oracle needs an independent source of truth rather than merely diffing A against B, since both can share a bug.

## 41. Calculating Before/After deltas properly

For any identically measured quantity:

\[
\Delta_\% =
\frac{x_{\mathrm{After}}-x_{\mathrm{Before}}}
{x_{\mathrm{Before}}}\times100\%.
\]

For latency and storage, negative deltas indicate reductions; for valid throughput, positive deltas are better. However, **percentage improvements alone never mean `PASS`**:

- p99 dropping 50% while errors jump from 0% to 4% is not a win.
- Higher read QPS while breaking write SLOs is a tradeoff, not an unconditional gain.
- Lower CPU paired with surging disk writes and index bytes can worsen TCO.
- Lower overall p50 while hot-tenant p99 rises can still breach SLOs.
- Near-zero baselines inflate percentages unhelpfully; always report absolute values too.

For duplicate business effects, tenant leaks, or lost acknowledged writes, enforce **violation counts and hard gates**—never average them into a speed score.

## 42. Sample A/B results: is the new index really worth it?

Assume both branches use identical seeds, workloads, resources, and contracts. **All numbers below are purely hypothetical**, not a benchmark of any product.

| Metric | Before A | After B | Notes |
|---|---:|---:|---|
| `ListOrders` p50 | 60 ms | 12 ms | Major reduction |
| `ListOrders` p95 | 230 ms | 36 ms | Major reduction |
| `ListOrders` p99 | 420 ms | 72 ms | Meets ≤ 100 ms goal |
| `ListOrders` completed/s | 1,145 | 1,195 | Slight increase |
| `ListOrders` error rate | 0.4% | 0.2% | Improved |
| `CreateOrder` p99 | 130 ms | 158 ms | ~21.5% increase |
| `UpdateOrderStatus` p99 | 115 ms | 128 ms | Increased |
| Peak CPU | 68% | 63% | Fewer scans likely |
| Peak disk writes | 340 MiB/s | 420 MiB/s | Index maintenance load |
| Total index storage | 35 GiB | 45 GiB | ~28.6% increase |
| Index build duration | — | 23 min | Rollout cost |
| Critical invariant violations | 0 | 0 | Both pass oracle |
| Read-your-writes violations | 0 | 0 | Contract unchanged |
| Restore rehearsal | 42 min | 47 min | Extra index/restore time |

If acceptance requires **`CreateOrder` p99 increase ≤ 15%**, After B **fails overall acceptance** despite dramatic read p99 gains.

Calculations:

\[
\frac{158-130}{130}\times100\%\approx21{,}54\%.
\]

For `ListOrders`:

\[
\frac{72-420}{420}\times100\%\approx-82{,}86\%.
\]

An ~83% read p99 improvement cannot override a breached **write hard gate**. The decision is `NO-GO` for this design as-is, or iterate on the hypothesis and retest with explicit costs.

## 43. When After does not improve as expected

If the query plan uses the index yet p99 remains high:

- A hot-key group still suffers contention.
- The index cuts scanning while fetching large documents still burns I/O.
- Cross-shard fan-out still dominates latency.
- Query predicates, sorts, or cursors do not fully align with the index.
- Most latency sits in the app, connection pool, or network.
- The dataset was small enough that Before already hit cache.
- The new index evicts hot data from the page cache.
- Index maintenance increases compaction, GC, or lock waits.
- Low-selectivity filters make index scans nearly as costly as full scans.

Next steps:

1. Slice by operation, tenant, and hot vs. cold—not just aggregate p99.
2. Compare plans and scanned/returned ratios.
3. Break down latency with distributed traces.
4. Inspect CPU, disk, pool waits, replica lag, and background tasks.
5. Re-check working-set size and key skew.
6. Formulate a refined hypothesis (covering index, bucketing, projection).
7. Timebox tuning and preserve prior measurements.

Never change schema, index, and topology simultaneously and blame only one piece.

## 44. Repeating runs and reporting uncertainty

A 70 ms p99 in B vs. 80 ms in A means little if cloud noise fluctuates ±20 ms. Do this:

- Run multiple repetitions per protocol (e.g., 3–5 runs if budget allows).
- Hold seeds, traces, durations, offered rates, and mixes constant.
- Alternate A→B / B→A order where feasible to avoid time-of-day bias.
- Record cache state, background jobs, and config fingerprints.
- Compare full per-run distributions/ranges rather than cherry-picking the best run.
- Report sample counts and confidence/variance metrics.
- Never average per-minute p99s into a global p99; merge raw samples or histograms properly.
- Report errors, timeouts, and unknowns alongside success percentiles.

Results sitting near an SLO boundary need a **safety margin** and sensitivity checks. With tiny samples or high noise, **`INCONCLUSIVE`** is far more honest than forcing a winner.

## 45. Testing sensitivity to dataset size

Run across multiple scales:

~~~text
Dataset A:   0.5 million Orders
Dataset B:   5.0 million Orders
Dataset C:  15.0 million Orders
Dataset D:  30.0 million Orders
~~~

Preserve skew, time locality, and working-set-to-RAM ratios. Measure query p99, index size, disk I/O, build duration, write amplification, and cold-customer reads.

Nonlinear cliffs arise from cache exhaustion, hot partitions, compaction, and fan-out. **Never predict production p99 by linearly scaling a tiny microbenchmark.**

## 46. Comparing maximum load that still meets SLOs

Instead of asking “what is the DB's peak raw QPS?”, ask:

> What is the highest offered load at which the system satisfies every mandatory SLO and business correctness invariant for the test window?

A load staircase:

~~~text
25% peak  -> warm/stabilize/measure
50% peak  -> stabilize/measure
75% peak  -> stabilize/measure
100% peak -> stabilize/measure
125% peak -> measure if safety guardrails allow
150% peak -> measure if safe
~~~

At each step, log **valid business completions**, per-operation p99, errors, retries, queue waits, disk/CPU saturation, and invariant violations. When offered rate rises while completed throughput stalls and p99 climbs, saturation has arrived.

If After barely passes at 100% peak with zero headroom for a projected 30% traffic growth next quarter, revisit capacity and cost rather than rubber-stamping `PASS`.

## 47. Cost per business journey

One `CreateOrder` may trigger:

~~~text
1 conditional inventory write
1 authoritative Order write
1 outbox write
1 secondary index maintenance
1 customer projection update
1 search update event
~~~

Approximate unit cost:

\[
C_{\mathrm{journey}}=
\frac{C_{\mathrm{compute}}+C_{\mathrm{storage}}+
C_{\mathrm{IO}}+C_{\mathrm{network}}+
C_{\mathrm{backup}}+C_{\mathrm{operations}}}
{N_{\mathrm{valid\ business\ journeys}}}.
\]

Define the measurement window, amortization, shared-cost allocation, and avoid double-counting. **Never count retries or duplicates as useful output.**

A new index's costs include:

- Extra index bytes at 1×, 3×, and 10× growth.
- Insert, update, and delete write amplification.
- RAM consumed by index pages displacing data cache.
- CPU, disk, and network across replicas.
- Index build, rollback, and recovery effort.
- Longer backup and restore windows.
- Potential read I/O and CPU savings from avoiding scans.

**Compare TCO at identical business SLOs**, not merely identical physical DB calls/s.

## 48. When After uses a read projection, measure the full update path

Common bias:

~~~text
Before:
  ListOrders scans base Orders.

After:
  ListOrders reads prebuilt projection.
  (Benchmark ignores how projection was populated.)
~~~

For a fair comparison, include:

1. Backfill duration and cost.
2. CDC/outbox lag and replay-gap handling.
3. Source write + projection write fan-out.
4. Duplicate and out-of-order event handling.
5. Delete, TTL, and tombstone propagation.
6. Rebuilding the projection from scratch.
7. Cold vs. steady cache behavior.
8. Privacy and tenant filtering on the view.
9. Read-routing cutover and rollback.
10. Restore/failover and consumer resumption.

If Before provides strong reads while After serves eventual reads, they are not functionally equivalent unless the business approved that contract change. **A fast projection exceeding freshness bounds is `FAIL`**—never mask a freshness failure inside an average score.

## 49. Testing interrupted index builds during rollout

A **transition-cost** experiment:

~~~text
1. Start mixed foreground traffic at controlled rate.
2. Begin supported index build.
3. Measure foreground p99/error, disk and replica lag.
4. Simulate a controlled maintenance interruption.
5. Observe index build progress/resume/rollback semantics.
6. Wait for index to reach usable state.
7. Verify query plan and record correctness.
8. Measure final headroom and cleanup.
~~~

Inject faults only in authorized environments and scopes. Engines vary widely in index build throttling, replica propagation, and interrupted-build recovery.

**An index that runs fast once built still cannot ship safely** if building it exhausts production disk or blows the error budget. Set separate GO/NO-GO gates for rollout and build impact.

## 50. Runtime benefit differs from migration feasibility

Any change carries four cost buckets:

| Category | Costs to account for |
|---|---|
| **Steady-state** | p99, throughput, CPU/I/O, storage, index maintenance |
| **Transition** | Backfill, CDC, index builds, dual-read/write protocols, warm-up |
| **Recovery** | Restore, failover, rollback/forward repair, schema compatibility |
| **Operations** | Alerts, monitoring, runbooks, on-call, training |

For instance, a projection yielding 35 ms p99 might require a 12-hour backfill against a 10-minute maintenance window. It **may** still be feasible using live snapshot+CDC migration, ACK-safe cutover, and a brief write fence—so backfill duration alone is not a veto. Conversely, lacking CDC or rollback makes it high-risk.

Practice reports need two verdicts: **steady-state runtime gain** and **safe migration/rollout feasibility**.

## 51. Sample A/B report by run and operation

~~~yaml
experiment:
  id: row587-index-order-history
  date: "2026-11-14"
  owner: backend-and-database
  scenario: mixed-peak-with-hot-tenants
  sourceOfExpectedResults: deterministic-test-ledger
  dataset:
    manifest: orders-30m-v1
    seed: 5872026
  topology:
    replicas: 3
    zones: 3
    tls: true
  contract:
    listOrdersP99Ms: 100
    createOrderMaxP99IncreasePercent: 15
    noDuplicateBusinessEffect: true
    tenantIsolation: true
  runs:
    before: [A1, A2, A3]
    after: [B1, B2, B3]
  recorded:
    - offered-and-completed-ops
    - latency-histograms-per-operation
    - timeout-and-retry-count
    - query-plans
    - keys-and-docs-examined
    - storage-and-index-bytes
    - cpu-memory-disk-io
    - correctness-oracle-results
    - index-build-logs
    - cost-and-rollback-analysis
  decisions:
    listReadGate: PASS
    createWriteOverheadGate: FAIL
    overall: NO_GO_UNTIL_REDESIGN
~~~

This is a **report template**, not runnable input for a specific tool. Adapt field names to your organization's conventions and link artifacts/commits without embedding credentials.

## 52. Multi-tier decision rules

1. **Correctness hard gates:** tenant isolation, zero lost acknowledged writes, zero duplicate intents, required consistency. Any breach → `NO-GO`.
2. **Functional hard gates:** every required query returns exact shape, sort, and filters in scope without unsupported workarounds → `FAIL` if unmet.
3. **SLOs:** per-operation p99, error budget, and throughput at target load → `PASS`/`FAIL`.
4. **Resources and recovery:** disk headroom, failover, restore, and migration within limits.
5. **Cost and complexity:** evaluate tradeoffs once mandatory gates pass.
6. **Uncertainty:** missing evidence → `INCONCLUSIVE`, with an owner and timebox to close gaps.

Never use a “weighted score” to excuse data leakage or overselling. If read p99 passes while write p99 misses, refine the index or workload assumptions and retest—**never move goalposts after seeing the numbers** unless official business requirements changed.

## 53. Practice runbook: measuring A then B on the same dataset

### Phase A — Setup

1. Identify the slow business operation and state the hypothesized cause.
2. Lock the dataset manifest: seed, tenant skew, Order sizes, time distribution, TTLs.
3. Lock query semantics: fields, sort, cursor, consistency, and auth.
4. Lock critical SLOs and hard gates for reads and writes.
5. Configure topology, TLS/IAM, driver retries, and monitoring.
6. Document baseline index inventory and query plans.
7. Set safety limits: load bounds, disk headroom, stop authority.

### Phase B — Measure Before

8. Seed or restore snapshot dataset into environment A.
9. Verify initial counters and known business intents.
10. Warm up per protocol (or run a separate cold test).
11. Run normal, peak, burst, and soak workloads.
12. Collect latency histograms, offered/completed QPS, errors, and retries.
13. Collect server query plans, index/storage bytes, CPU/I/O, cache, and replica lag.
14. Save config, logs, run ID, and correctness oracle output.

### Phase C — Measure After

15. Reset or clone dataset back to the exact starting state of A.
16. Create the new index or data representation per design.
17. Measure index build / backfill / CDC cost in a separate phase.
18. Wait for target readiness; record versions and index state.
19. Warm up using the exact same policy.
20. Run workloads with matching traces, seeds, and arrival schedules.
21. Collect identical metrics and run the business oracle.
22. Repeat runs to observe noise and variance.

### Phase D — Decision

23. Check correctness and mandatory SLOs first.
24. Compare p50/p95/p99, throughput, errors, and retries per operation.
25. Compare data/index bytes, read/write amplification, and TCO.
26. Verify hot tenants, cold history, long soak, and recoverability.
27. Assess transition and rollback risks.
28. Record `PASS`/`FAIL`/`INCONCLUSIVE`, evidence, and owner.
29. If `GO`, define rollout, canary, and monitoring gates.
30. If `NO-GO`, keep baseline and document a refined hypothesis.

This is an **experimental runbook**, not production deployment commands. Real index/partition changes in production require change approval, backups, recovery plans, and engine-specific tooling.

## 54. Gradual rollout when keeping an index

A rollout flow:

~~~mermaid
flowchart TD
    A["Index design approved"] --> B["Capacity/backup/preflight"]
    B --> C["Build index under monitored load"]
    C --> D["Verify index ready on required replicas"]
    D --> E["Shadow queries / plan comparison"]
    E --> F["Canary read traffic"]
    F --> G["Increase eligible traffic"]
    G --> H["Verify full SLO + write impact"]
    H --> I["Update runbooks and index inventory"]
~~~

Checkpoints:

- Does building the index push p99 or replica lag past thresholds?
- Does the query planner actually select the new index?
- Does the app need restarts, feature flags, or query hints updated?
- Do canary reads keep tenant, customer, sort, and cursor exact?
- What is the write impact on source and index growth?
- Does the new index regress query plans for unrelated queries?
- Is there enough storage headroom if rollback temporarily keeps two versions?
- If the build fails mid-way, how do cleanup and resume behave?

**Canary read success does not prove write safety**, because writes already began maintaining the index as soon as the build finished. Monitor write p99 and system resources throughout both canary and full steady traffic.

## 55. Rolling back when a new index falls short

A safe rollback is never just “drop the index immediately.”

Procedure:

1. **Contain:** disable any query hints or rewrites relying on the index.
2. **Verify fallback:** confirm prior query shapes remain accurate and within tolerable temporary performance bounds.
3. **Observe:** check whether any critical query or uniqueness constraint depends on the index.
4. **Plan removal:** account for I/O, locking, and engine DDL semantics.
5. **Preserve evidence:** save query plans, p99s, index sizes, and tuning/fault logs.
6. **Execute controlled removal** once approved and supported by the engine.
7. **Monitor:** track query correctness/latency, write p99, and resource recovery.
8. **Update schema inventory** so environments stay aligned.

If After altered the **physical data model** rather than merely adding an index, rollback is harder: read projections and cursors may have changed, and new writes may live only in the new representation. Plan read-route fallbacks, reverse CDC/reconciliation, or a forward-repair protocol.

**Never drop a unique or policy-critical index solely because writes are slow** without verifying the invariant it enforces.

## 56. Incident A — New index unexpectedly spikes write p99

Hypothetical scenario:

~~~text
Before:
  CreateOrder p99 110ms
  ListOrders p99 350ms

After:
  CreateOrder p99 290ms
  ListOrders p99 65ms

Other observations:
  Disk writes +55%
  Replica lag 0.3s -> 6s
  Background compaction queue grows
~~~

Likely causes:

- Index entry maintenance on every insert and update.
- Large index causing disk and page-cache pressure.
- Replication and compaction write amplification.
- Frequently mutated indexed fields.
- Concurrent index build still finishing on some nodes.
- Shifted working-set-to-RAM ratio.

Investigation: slice write paths by modified fields, inspect disk I/O, cache, compaction, and replica lag while keeping workload profiles and timestamps aligned. Never “fix” this by raising write timeouts indefinitely or weakening durability without business sign-off.

**Read `PASS` + write `FAIL`** points toward dropping the index, narrowing to a smaller/partial index, extracting a read model, or scaling with explicit cost analysis.

## 57. Incident B — Overall p99 improves while the largest tenant degrades

Hypothetical numbers:

~~~text
Overall ListOrders p99:     80ms -> 50ms
Small tenant p99:           70ms -> 25ms
Largest tenant p99:        200ms -> 450ms
Largest tenant QPS share:  28%
~~~

Aggregate p99 hides fairness issues; a large tenant can trigger hot partitions, wide fan-out, or oversized result scans. Enterprise tenants often have dedicated SLAs, or their overload spills onto other tenants.

Actions:

1. Group metrics by tenant size and high-cardinality keys.
2. Inspect per-partition throttling, query plans, and result sizes.
3. Compare Orders-per-customer distributions, TTL/age, and cache locality.
4. Check whether the model created a hot logical partition.
5. Evaluate bucketing/salting while measuring read fan-out and merge costs.
6. Apply per-tenant quotas or backpressure if allowed by contract.
7. Test noisy-neighbor isolation: does the hot tenant slow small tenants?
8. Log risks and owners if unresolved within the timebox.

Never accept an index based on aggregate p50/p99 if a critical tenant tier breaks its SLA.

## 58. Incident C — After QPS jumps because of a mismatched workload

An “After” run reports 3,000 ops/s vs. “Before” 1,500 ops/s, yet inspection shows:

~~~text
Before queries:
  90% matched existing customers.
  average 20 results per page.

After queries:
  70% targeted nonexistent customers.
  average 0.8 results per page.
~~~

After ran faster because queries **returned almost no data**, not because the index was better. Similar pitfalls:

- Same query name, smaller projection.
- Smaller `LIMIT`.
- Different cache warm-up state.
- Index or fan-out altering filter semantics.
- Dropped tenant auth predicates.
- Different read consistency levels.
- Load generator using a different key trace.
- Client timeouts excluding slow samples.
- Failed writes/retries miscounted as completed.

Fix: record logical traces/key IDs, returned item counts/hashes, and output schemas; reset state; re-run with identical seeds. **Never use mismatched-condition measurements to justify architecture choices.**

## 59. Incident D — Cache state and background jobs create fake deltas

Before ran right after seeding with a cold page cache and busy compaction. After ran an hour later with a warm working set in RAM and quiet compaction. The speedup came from **environment state**, not the index.

Separate:

- Cold-start performance.
- Warm steady-state performance.
- Background index-build, compaction, and repair load.
- Cache hit/miss ratios, evictions, and disk reads.
- Replica lag and node health.
- Storage burst credits and quotas.
- JVM, driver, and connection-pool warm-up.

Practice steps:

1. Log cache and compaction state before every run.
2. Warm up using metric-driven criteria rather than a blind fixed sleep.
3. Run dedicated cold tests or state resets in safe environments.
4. Run paired repetitions, alternating A/B order when feasible.
5. Mark any run hit by external anomalies as `INCONCLUSIVE` rather than hiding it.
6. Compare query plans and I/O alongside latency.

Conclusions must answer: **Did speed change because of the index, or because data, cache, or workload shifted?**

## 60. Sample decision record

~~~markdown
# Decision: Add compound index for Order history

## Problem
ListOrdersByCustomer p99 exceeds target under skewed peak.

## Options
A: Existing schema/index.
B: Compound tenant-customer-time-orderId index.
C: Dedicated OrdersByCustomer projection.

## Requirements
- Exact tenant/customer filtering.
- Stable descending cursor pagination.
- Read-your-writes according to API.
- No duplicate intents or acknowledged write loss.

## Experiment
- Dataset seed/version/distribution.
- Same workload and arrival schedule.
- Same topology, TLS/auth, consistency and SDK settings.
- Repeated runs: normal, peak, burst, soak.

## Evidence
- p50/p95/p99 and errors by operation/tenant.
- Query plans, documents/keys scanned.
- Storage/index bytes, CPU/disk/network, write cost.
- Correctness oracle and freshness result.
- Index build/backfill/restore/rollback costs.

## Gate results
- Read SLO: PASS or FAIL.
- Write regression: PASS or FAIL.
- Correctness: PASS or FAIL.
- Recovery/migration: PASS or FAIL.

## Decision
GO, NO-GO or INCONCLUSIVE; include owner and date.

## Rollout
Canary, stop conditions, monitoring and safe rollback.

## Open risks
Risk, evidence gap, mitigation, owner, review date.
~~~

Keep credentials, PII, and raw payment payloads out of reports. Link results to versioned logs, histograms, query plans, and schema commits for reproducibility.

## 61. Exercise A — Adding a compound index for Orders

Suppose `Orders` has 5 million records, 20% of customers drive 80% of reads, page size is 20 Orders, and 30% of writes are `CreateOrder`.

Tasks:

1. Write the query filtering by `tenantId`, `customerId`, `createdAt`, and `orderId`.
2. Propose a compound index and justify its field order.
3. Design a baseline capturing scans and plans.
4. Generate data with customer skew and tied `createdAt` timestamps.
5. Run read workloads at 100, 500, and 1,000 req/s.
6. Run mixed read/write peak traffic, not read-only.
7. Capture p50/p95/p99, errors, and completed throughput.
8. Capture query plans, keys/docs examined, and storage bytes.
9. Measure `CreateOrder` and `UpdateOrderStatus` p99 before and after.
10. Verify cursor stability under concurrent inserts and deletes.
11. Measure index-build impact and disk headroom.
12. Set gates: `ListOrders` p99, max write regression, zero tenant leakage.
13. Produce a `PASS`/`FAIL` table with evidence.
14. Write a rollback plan if the index causes a regression.

**Hint:** If read p99 drops sharply yet write p99 breaches its gate, the right answer documents the tradeoff and next experiment—not an automatic `GO`.

## 62. Exercise B — Reorganizing data into monthly buckets

Given:

~~~text
30 million Orders
Largest customer has 500,000 Orders
80% queries target last 30 days
10% queries target 12 months
10% queries target full history
One tenant contributes 40% writes
~~~

Proposed layout:

~~~text
Partition key = tenantId + customerId + YYYYMM
Sort key = createdAt DESC + orderId DESC
~~~

Tasks:

1. Diagram the source of truth and bucketed read projection.
2. Calculate how many buckets a 12-month query can touch.
3. Design a top-K merge with a deterministic tie-breaker.
4. Design a multi-bucket cursor avoiding duplicates and skips.
5. Build test cases at month boundaries and for late-arriving data.
6. Measure p99 for recent-only, multi-month, and deep-history queries.
7. Measure bytes/queries per logical `ListOrders`.
8. Measure write contention on the current bucket.
9. Design version/tombstone replay from source → projection.
10. Test read-your-writes while the projection lags.
11. Measure projection storage and write amplification.
12. If salting is added, measure the resulting read fan-out increase.
13. Compare TCO against the compound-index approach.
14. Call `NO-GO` if consistency, latency, or migration fails gates.

**Bucketing does not have to win.** Concluding that a plain compound index suffices and bucketing adds unwarranted complexity is completely valid.

## 63. Exercise C — Analyzing numbers and making a decision

Two branches running identical datasets and traces produce hypothetical results:

| Metric | Before | After |
|---|---:|---:|
| `ListOrders` p99 | 320 ms | 85 ms |
| `CreateOrder` p99 | 145 ms | 178 ms |
| `ListOrders` error | 0.3% | 0.2% |
| `CreateOrder` error | 0.1% | 0.1% |
| Peak CPU | 74% | 68% |
| Disk write IOPS | 12,000 | 16,000 |
| Total index storage | 40 GiB | 55 GiB |
| Duplicate business effects | 0 | 0 |
| Tenant leakage | 0 | 0 |
| Largest tenant `ListOrders` p99 | 380 ms | 270 ms |

Acceptance criteria:

~~~text
Overall ListOrders p99 <= 100 ms
CreateOrder p99 regression <= 15%
Largest tenant ListOrders p99 <= 200 ms
No duplicate effect or tenant leakage
Index storage increase <= 40%
~~~

Questions:

1. Does the overall `ListOrders` gate pass?
2. By what percentage did `CreateOrder` p99 increase?
3. By what percentage did index storage increase?
4. Does the largest tenant pass its gate?
5. Why does overall p99 not replace per-tenant SLOs?
6. Can After be approved as `GO`?
7. Why can disk write IOPS rise even as CPU drops?
8. If p99 came from tiny sample counts, what uncertainty must be reported?
9. Propose a hypothesis to cut write amplification.
10. If testing a projection alternative, what extra metrics are needed?
11. Define stop conditions for building the index under live traffic.
12. Write a short evidence-backed decision record.

**Hint:** 145 → 178 ms is roughly a 22.8% increase, exceeding 15%; largest-tenant p99 remains 270 ms, missing 200 ms. Even though overall read p99 fell to 85 ms, the mandatory hard gates fail.

## 64. Common misconceptions

| Misconception | Why it is wrong | Replacement |
|---|---|---|
| “Adding an index always speeds things up” | Can increase writes, storage, and cache pressure | Measure reads + writes + resources |
| “Running one query before/after is enough” | Misses workload mix effects | Mixed load and business journeys |
| “Low p99 means zero errors” | Timeouts/errors may be excluded | Measure all outcomes |
| “Same row count means identical datasets” | Skew, sizes, and age differ | Dataset manifest and histograms |
| “100k records extrapolate linearly to 30M” | Cache cliffs and index behavior are nonlinear | Multi-scale tests |
| “Index used means query is optimal” | Scans/fetches can remain huge | Inspect keys/docs examined and p99 |
| “Returning 20 records proves correctness” | Wrong tenant, order, or cursor possible | Business oracle |
| “Changing `pageSize` does not skew comparison” | Bytes and work differ | Identical API contract |
| “Cold A vs. warm B is fair” | Cache bias skews latency | Identical warm/cold protocol |
| “Write p99 is unrelated to indexes” | Writes maintain indexes | Write-amplification metrics |
| “Index build time does not matter” | Rollout can cause an outage | Measure transition cost |
| “Data-layout changes are just renaming keys” | Involves CDC, backfill, and projections | Full architectural cost |
| “An eventual view equals a source read” | Read-your-writes can fail | Freshness contracts |
| “One total QPS represents all tenants” | Hides hot tenants | Tenant/key-level metrics |
| “Adding nodes fixes any hot key” | A single key stays serialized/hot | Change partitioning or domain model |
| “DynamoDB GSIs match base-table strong reads” | Different consistency guarantees | Verify per API and index |
| “`ALLOW FILTERING` substitutes for indexes” | Can trigger costly scans | Model partitions properly |
| “Redis sorted sets are free to maintain” | Apps maintain multiple structures | Measure writes and recovery |
| “Pre-seeded read models are free” | Backfill and CDC carry cost | Include migration and steady upkeep |
| “Inspecting average latency suffices” | Hides tail p99 and errors | Per-operation percentiles |
| “Lower closed-loop QPS means better DB” | Generator slows down with the server | Track offered vs. completed |
| “One low-p99 run is solid proof” | Noise and sampling variance | Paired repetitions |
| “Averaging per-minute p99s gives global p99” | Percentiles are non-additive | Merge raw samples/histograms properly |
| “Small index growth means unchanged TCO” | Impacts I/O, replicas, and backups | Full cost-to-SLO |
| “Rollback is just dropping the index” | Dependent queries and DDL risks | Controlled fallback |
| “Two DBs returning identical data are both right” | Both can share the same bug | Independent oracle |
| “Weighted scores can offset correctness bugs” | Safety and tenant isolation are hard gates | Hard gates before scoring |
| “A 1 ms gain justifies migrating” | Migration risk can outweigh gain | Confidence + transition cost |
| “Measuring peak alone suffices” | Soak, TTL, and compaction behave differently | Long-run and maintenance tests |
| “Identically named indexes behave identically across engines” | Semantics differ | Consult engine/version docs |

## 65. Self-check questions

1. Why do we need controlled Before and After measurements?
2. How does changing an index differ from changing the data model?
3. What must stay constant for a fair comparison?
4. What two perspectives do fixed-resource vs. fixed-SLO tests offer?
5. Why must test datasets model hot tenants and recency?
6. How does working-set-to-cache ratio affect results?
7. How can queries returning 0 records skew a benchmark?
8. Why does a stable cursor need a tie-breaker?
9. How do concurrent writes affect pagination semantics?
10. When should a compound index place equality fields first?
11. What does an `explain` plan reveal—and what does it hide?
12. What do `keysExamined` and `docsExamined` tell you?
13. How can a new index slow down `CreateOrder`?
14. Why do updates to indexed fields cost differently from non-indexed updates?
15. How does index size impact RAM cache and backups?
16. Which queries cannot safely use a partial index?
17. How do index-build benchmarks differ from steady-state benchmarks?
18. Why do data-layout migrations require backfill and CDC?
19. Why can eventual projections fail read-your-writes?
20. What do time buckets solve, and how do they increase read fan-out?
21. What tradeoffs come with salting hot keys?
22. How must DynamoDB GSIs be measured for WCUs and staleness?
23. How must Cassandra partition and clustering keys align with query shapes?
24. Redis sorted sets read fast, yet what maintenance costs do they carry?
25. Which metrics compare embedded vs. separated `OrderItems`?
26. Why does a Java test harness need stable operation IDs?
27. What do scheduled start vs. actual start timestamps reveal?
28. How does offered QPS differ from completed valid throughput?
29. How do open-loop and closed-loop generators differ?
30. How does coordinated omission underreport p99?
31. Under what conditions does Little's law relate concurrency and latency?
32. Why shouldn't you compare success-only p99 when error rates differ?
33. How do you verify zero duplicate Orders and zero overselling?
34. When changing data models, what must the oracle verify?
35. Why can a query plan that uses an index still run slowly?
36. Why measure both hot tenants and cold history?
37. How do repeated runs help handle variance?
38. Why shouldn't you average per-minute p99s into a global p99?
39. How does a load staircase pinpoint SLO saturation?
40. How do you compute `CreateOrder` p99 regression percentage?
41. How does cost per business journey differ from cost per physical request?
42. What write and recovery costs must read projections include?
43. When should a new index get `NO-GO` despite faster read p99?
44. What risk-mitigation steps belong in an index rollback?
45. Why test failover and index-build impact in separate phases?
46. If the API forbids lowering consistency, can eventual reads be compared directly against strong reads?
47. How do dataset seeds and manifests make results reproducible?
48. What should you conclude when results sit near the SLO with high noise?
49. Which artifacts must a benchmark report preserve?
50. When is keeping the current index/data model the best choice?

## 66. Conclusion: load measurement proves the whole system, not one query

Adding an index or reorganizing data alters **access paths and the work the database performs**. A compound index can shrink range scans at the expense of write amplification. Buckets or materialized projections can accelerate reads at the expense of fan-out, storage, CDC lag, and migration complexity. A sound **Before/After comparison** therefore holds domain behavior, data, load, consistency, and durability constant while measuring reads, writes, resources, errors, and correctness together.

A repeatable workflow:

~~~text
1. Identify the slow query/business operation and its SLO.
2. Write a falsifiable hypothesis, hard gates, and success criteria.
3. Build a dataset manifest with accurate size, skew, recency, and lifecycle.
4. Stand up the baseline matching target topology and security.
5. Define a mixed workload with concurrency, hot keys, bursts, and soak.
6. Record query plans, p50/p95/p99, errors, resources, and correctness.
7. Run Before and preserve complete configs and outputs.
8. Add the index or change representation as one isolated variable.
9. Measure index-build/backfill impact separately from steady-state After.
10. Run identical workloads/seeds and repeat to measure variance.
11. Compare outcomes by operation, tenant, phase, and SLO.
12. Verify business oracle, read-your-writes, TTL/deletes, and tenant access.
13. Calculate storage, index, write amplification, and cost-to-SLO.
14. Evaluate migration, rollout, rollback, failover, and restore.
15. Record PASS/FAIL/INCONCLUSIVE with evidence and owner.
16. Roll out gradually with stop gates, or keep baseline if gains fall short.
~~~

**Core takeaway:** *An index or data-model change is worth keeping only when the system returns exact results and meets every business commitment under representative load at acceptable read, write, operational, and recovery cost. One fast query never represents the health of the entire system.*
