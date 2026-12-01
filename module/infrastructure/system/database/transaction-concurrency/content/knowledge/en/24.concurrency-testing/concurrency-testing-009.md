# High-Contention Load Testing with Hot-Spot Data

A system can perform smoothly when data access is evenly distributed yet degrade sharply when many requests target a handful of records. A best-selling product, a master ledger account, a promotional coupon code, a ticket launch event, or a view-count row can become a **hot spot**. When many transactions concurrently read or update such a resource, they contend for locks, wait on each other, or retry repeatedly.

High-contention load testing must reproduce the exact data distribution and operation schedule that create hot spots. Simply increasing virtual users (VUs) or requests per second is insufficient. If each request updates a distinct key, a test can generate heavy load without ever exercising the bottleneck hitting production.

A useful test must answer four questions:

1. Does load genuinely concentrate on the same key, row, index range, or business resource?
2. As contention rises, how do throughput, latency, blocking, and retries change?
3. Even with many concurrent transactions running, do data invariants still hold?
4. After applying a contention-mitigation technique, how do performance and correctness change?

## 1. What Is a Hot Spot?

A hot spot occurs when a small slice of data receives a disproportionately large share of reads or updates compared to the rest. A hot spot can be:

- An inventory row for a trending product.
- A counter row storing total view counts.
- An e-wallet account receiving heavy transaction volume.
- A coupon code with a capped redemption quota.
- A resource or event experiencing a booking spike.
- An index page or key range concurrently scanned and locked by many transactions.
- A shared status row updated by every worker to report progress.

A hot spot does not require a huge table or complex query. Even a tiny `UPDATE` targeting the same row can cap throughput because transactions must take turns winning update rights on that row.

### 1.1. Uniform vs. Skewed Distribution

Suppose there are 100,000 products and 10,000 requests per second.

**Uniform distribution:** requests spread fairly evenly across 100,000 products. The probability of two transactions updating the exact same row simultaneously is low.

**Skewed distribution:** 80% of requests target the top 10 most popular products, while the remaining 20% spread across 99,990 products. A few inventory rows can receive thousands of concurrent requests.

Both workloads have the same total requests per second, yet vastly different contention levels.

~~~text
Uniform distribution
Product 1       1% requests
Product 2       1% requests
Product 3       1% requests
...
Product 100000  tiny fraction

Skewed distribution
Hot product A   45% requests
Hot product B   25% requests
Hot product C   10% requests
Remaining products 20% requests
~~~

A load test that only fires high request volume without modeling skew can miss hot rows, hot keys, or lock convoys.

### 1.2. Types of Hot Spots

| Hot Spot Type | Example | Typically Contended Resource |
|---|---|---|
| Hot row | One inventory or balance row | Row locks, write locks, version conflicts |
| Hot key | One `customerId` or `eventId` receiving heavy traffic | Index lookups, same partition, same aggregate |
| Hot index range | Many inserts into one key range | Page latches, key-range/gap locks depending on DBMS |
| Hot counter | One row incrementing views or order counts | Same row `UPDATE` |
| Hot page | Newly inserted rows clustering on one page/index page | Page latches, page splits, I/O |
| Hot partition | Many requests routed to one shard | Partition CPU, connections, queues, and storage |
| Hot tenant | One large customer generating most of the workload | Tenant-specific rows, indexes, and workers |

Identify the exact hot-spot type before choosing a fix. Adding more connections will not fix a row that can only be updated sequentially; it may even lengthen lock wait queues.

## 2. Distinguish High Load from High Contention

High load describes how much total work the system processes. High contention describes how intensely tasks compete for the same resource.

Four combinations can occur:

| Load | Contention | Example |
|---|---|---|
| Low | Low | Few requests, each touching its own key |
| High | Low | Many requests spread across independent rows |
| Low | High | A handful of requests waiting on a lock held by a long transaction |
| High | High | Thousands of concurrent requests updating the same trending product |

Hot-spot testing focuses on the last two cases, especially high load with high contention. Still, measure throughput and contention separately. Looking only at CPU might mislead you into thinking the database is idle while most requests sit blocked on a single lock.

### 2.1. A Simple Example

Consider an ordering statement:

~~~sql
UPDATE Inventory
SET AvailableQuantity = AvailableQuantity - @quantity
WHERE ProductId = @productId
  AND AvailableQuantity >= @quantity;
~~~

When each request targets a different `ProductId`, many UPDATEs run in parallel.

When 500 requests all target `ProductId = 42`, they must coordinate on the exact same inventory row. The database preserves update correctness, yet writes to that row serialize under the DBMS's locking or concurrency control.

If a transaction holds that row lock for 300 ms while also updating other tables, trailing requests queue up even though the isolated `UPDATE` takes only milliseconds on its own.

## 3. Building Skewed-Distribution Workloads

A realistic workload defines not only request volume but how target data is selected. Common distributions:

### 3.1. Uniform Distribution

Every key has roughly equal selection probability. This provides the baseline when no distinct hot spot exists.

~~~text
key = random(1..100000)
~~~

### 3.2. Fixed Hot-Key Distribution

A large fraction of requests targets one key:

~~~text
If random() < 0.80:
    key = HOT_KEY
Else:
    key = random(COLD_KEY_RANGE)
~~~

This is a simple way to model a flash sale or viral item. Vary the hot-key share across 10%, 30%, 60%, 80%, and 95% to locate the threshold where the system begins degrading.

### 3.3. Zipf or Long-Tail Distribution

In real systems, traffic rarely hits only one popular key. A small set of keys receives heavy traffic, while most keys receive little. A Zipf distribution is commonly used to model this skew.

You do not need an exact mathematical Zipf generator to start. You can bucket keys:

| Tier | Share of Keys | Illustrative Share of Requests |
|---|---:|---:|
| Top 1 | 0.01% | 20% |
| Top 2–10 | 0.09% | 30% |
| Top 11–100 | 0.9% | 25% |
| Remaining | 99% | 25% |

The goal is directing most operations onto a small subset of keys, mirroring real skewed access patterns.

### 3.4. Time-Shifting Hot Keys

An event may stay hot for several minutes and cool down. A promo campaign can create multiple simultaneous hot keys. Tests should model those shifts:

- Phase 1: evenly distributed traffic.
- Sale launch: one `eventId` absorbs most traffic.
- Later phase: traffic shifts to another `eventId`.
- Cooldown: traffic drops while workers drain backlog.

This uncovers issues when the system shifts load across partitions, caches, or workers.

## 4. Define Goals and Invariants Before Running

Before generating load, explicitly write down what the system must guarantee.

Inventory example:

- `AvailableQuantity` is never negative.
- Total successfully ordered quantity never exceeds initial stock.
- Each idempotency key creates at most one order.
- Rejected requests never deduct stock.
- After all requests finish, counters match the sum of order line items.

Ticketing example:

- Active `HELD` reservations plus `CONFIRMED` reservations never exceed capacity.
- One seat never has two active reservations.
- Expired reservations release capacity only once.
- Duplicate payment callbacks never confirm or charge twice.

High throughput with broken invariants is a failed test. A test checking only HTTP status codes or latency without reconciling final data misses overselling, duplicate orders, or counter drift.

### 4.1. Correctness Metrics

| Metric | How to Measure |
|---|---|
| Oversell count | Resources allocated beyond capacity |
| Negative inventory | Rows with quantity < 0 |
| Duplicate operations | Idempotency keys producing multiple business outcomes |
| Counter drift | Mismatch between stored counter and sum of detail rows |
| Lost operations | Requests reported successful lacking committed outcomes |
| Double releases | Reservations releasing capacity more than once |
| Invalid transitions | State transitions violating the state machine |
| Unexplained outcomes | Timed-out requests whose commit status remains undetermined |

Compute these metrics after the workload stops and backlogs finish draining. Checking mid-run while workers are still active can confuse temporary consistency lag with lost data.

## 5. Preparing Test Data and Environment

### 5.1. Isolate Data per Test Run

Build a resettable dataset:

- A small set of hot keys with known names or IDs.
- A cold key pool large enough to avoid accidental secondary hot spots.
- Enough rows that the dataset does not fit trivially in cache if testing I/O.
- Related tables and indexes matching production structure.
- Counters, reservations, ledgers, and statuses initialized per scenario.

Never run write tests against real production data. A staging environment matching production schemas, indexes, configuration, and data scale yields far better insight than a tiny table with a few rows.

### 5.2. Verify Configuration Before Running

Document:

- DBMS version and isolation configuration.
- CPU, RAM, storage, and IOPS.
- Connection pool size and database max connections.
- Application instance count and worker count.
- Partition/shard count and key distribution strategy.
- Indexes covering hot keys.
- Cache, retry policies, and timeouts.
- Transaction log/WAL and replication settings if present.
- Background jobs capable of updating the same tables.

If you change configuration between two benchmark runs, record the exact change. Never compare two runs with different environments and attribute all differences to one code change.

### 5.3. Synchronize Clocks and Tag Each Test Run

Each test run needs a `RunId`. Emit `RunId` in application logs and metrics to correlate requests, transactions, DB waits, and data validation results.

Record start/end timestamps, commit windows, request counts, key distributions, random seeds, code revision, and configuration. Without saving seeds or key lists, skewed workloads are hard to reproduce accurately.

## 6. Designing Load Phases

Do not start at peak load. Step through phases to map the performance curve and saturation knee.

~~~text
Throughput
   ^
   |                         ______
   |                    ____/
   |               ____/
   |          ____/
   |     ____/
   |____/____________________________> Offered load
        steady       saturated

Latency and lock wait times typically climb steeply
as the system nears or crosses saturation.
~~~

### 6.1. Baseline

Run a light workload with uniformly distributed keys. The goal is establishing normal latency and throughput before inducing contention.

Record p50, p95, p99, error rates, CPU, connection usage, and database waits. The baseline anchors all later phases.

### 6.2. Ramp-Up

Increase load in steps—for example 10%, 25%, 50%, 75%, 100% of target load. Hold each step long enough for the system to stabilize and metrics to settle.

Gradual ramp-up pinpoints where latency bends upward, lock waits accumulate, or connection pools saturate.

### 6.3. Steady-State

Hold a constant load over a sustained window. This phase measures sustainable throughput rather than brief initial bursts.

Watch queue backlog, active transaction counts, lock wait times, and reservation release rates. If queues grow continuously, the system is failing to keep up with offered load even if initial responses look fast.

### 6.4. Spike Test

Suddenly surge traffic several times above baseline for a short burst. Simulates ticket drops, push-notification waves, or flash promos.

Observe:

- Whether requests get rejected or time out.
- Whether the connection pool exhausts.
- How rapidly lock wait queues grow.
- Whether retries amplify incoming traffic.
- How long the system takes to return to steady state.

### 6.5. Soak Test

Sustain moderate or high load for an extended period. Goals are catching issues hidden in short runs:

- Long-open transactions.
- Growing dead tuples or version stores.
- Connection leaks.
- Slowly climbing queue backlogs.
- Rising cache evictions and I/O.
- Retry storms following bursts of contention.
- Expiry-cleanup workers falling behind on expired reservations.

### 6.6. Recovery Test

After a spike, drop traffic back to a low level and watch the system recover. Measure time for backlogs to drain, connections to release, and lock waits to subside.

A system may survive a spike yet recover sluggishly, impacting new requests for minutes afterward.

## 7. Choosing the Right Load Model

### 7.1. Closed Workload

Each virtual user sends a request, waits for the response, and then sends the next request. Concurrency stays roughly bounded by VU count.

This model suits simulating active interactive users and is easy to run. However, when the server slows down, the request send rate automatically drops. That can mask the true offered load the system was supposed to withstand.

### 7.2. Open Workload

The load generator enforces an arrival rate independent of prior response times—for example, sending 500 requests per second even while earlier requests lag.

This model fits event-driven traffic or APIs receiving continuous arrivals. It reveals how much work the system absorbs before queues and latency blow up.

Open workloads require enough virtual users and resources on the load generator itself. If the generator falls behind scheduled arrivals, results fail to reflect the intended offered load.

### 7.3. Coordinated Omission

If a tool waits for one request to finish before issuing the next, whenever the server stalls it sends fewer requests. Latency histograms then omit requests that should have arrived while the server was congested. This is coordinated omission.

To avoid misinterpretation:

- Use an arrival-rate/open model when maintaining a target offered load matters.
- Monitor dropped iterations or requests missed from schedule.
- Report both scheduled request count and actual executed request count.
- Never inspect p95 alone while ignoring backlog and throughput.
- If using a closed model, explicitly note its limits and how send rate drops when the server slows.

## 8. Simulating Hot Keys with k6

Use k6 to drive load through the application API. This exercises the HTTP layer, service logic, connection pool, and database together. The script below is a skeleton for a reservation API:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    hot_key_workload: {
      executor: 'ramping-arrival-rate',
      startRate: 10,
      timeUnit: '1s',
      preAllocatedVUs: 30,
      maxVUs: 300,
      stages: [
        { target: 30, duration: '2m' },
        { target: 60, duration: '3m' },
        { target: 100, duration: '3m' },
        { target: 0, duration: '1m' },
      ],
    },
  },
  thresholds: {
    checks: ['rate>0.99'],
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
  },
};

const hotResource = 'hot-event-42';
const coldKeyCount = Number(__ENV.COLD_KEY_COUNT || 10000);

function chooseResourceKey() {
  if (Math.random() < 0.90) {
    return hotResource;
  }

  const n = Math.floor(Math.random() * coldKeyCount);
  return 'cold-event-' + n;
}

export default function () {
  const resourceId = chooseResourceKey();
  const idempotencyKey = 'vu-' + __VU + '-iteration-' + __ITER;

  const response = http.post(
    __ENV.BASE_URL + '/reservations',
    JSON.stringify({
      resourceId: resourceId,
      quantity: 1,
    }),
    {
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': idempotencyKey,
      },
    }
  );

  check(response, {
    'business response is accepted or sold out': (r) =>
      r.status === 201 || r.status === 409,
  });
}
~~~

This script directs 90% of requests onto one resource and 10% across cold resources. Adjust the 90% ratio to tune skew intensity. In practice, replace `chooseResourceKey` with a Zipf generator, a hot-key list, or a time-varying key schedule.

URLs, status codes, and payloads must match your actual API. Here `201` marks a successful reservation and `409` marks sold-out; other systems may use different statuses or response bodies.

In k6, HTTP `409` is normally counted under `http_req_failed` by default even when it is a valid business outcome. The script uses `check` to separate valid outcomes from technical errors. When setting thresholds, interpret `http_req_failed` separately or configure expected statuses for your k6 version; never treat every `409` as a server error.

The idempotency key in this snippet is unique per iteration. If you want to test retrying the same business intent, resend that exact key across retries rather than generating a new key.

### 8.1. Separate Business Success Rates from Technical Failures

A `409` "sold out" response can be completely right when capacity is full. A `500` or timeout is typically a technical failure. Never merge both into a single "request failed" metric.

Track separately:

- Requests granted a reservation.
- Requests rejected due to exhausted capacity.
- Requests replaying a duplicate idempotency key.
- Requests failing validation.
- Requests timing out or hitting server errors.
- Requests retried due to deadlocks/serialization failures.

Measuring only HTTP 2xx can falsely fail tests when the database properly protects capacity and rejects excess requests. Conversely, measuring only valid 2xx/4xx responses can miss excessive timeouts.

## 9. Hot-Spot Scenarios to Run

There is no single kind of hot key. Build a scenario matrix to see which contention patterns your design withstands.

| Scenario | Workload | What to Look For |
|---|---|---|
| Uniform baseline | Evenly distributed keys | Reference performance under low contention |
| Single hot row | 90–100% writes to one row | Throughput ceiling imposed by serialization |
| Few hot keys | 80% requests to top 10 keys | Contention across a key cluster |
| Long-tail | Zipf or heavily skewed distribution | Performance close to real production traffic |
| Hot-key migration | Hot spot shifts from key A to B | Cache, routing, and partition rebalancing |
| Read-heavy hot key | Heavy reads, light writes on one key | MVCC, cache, and read contention |
| Write-heavy hot key | Heavy UPDATEs on the same row | Lock waits, log flushes, serialization |
| Mixed read/write | Read state then update | Snapshots, stale decisions, lost updates |
| Long transaction | One transaction holds a lock long | Lock convoys and tail latency |
| Retry storm | Induce conflicts plus aggressive retries | Amplified offered load |
| Burst + recovery | Sudden surge then drop | Recovery time and backlog drain |

### 9.1. Single Hot Row

All requests update the same row. This is the cleanest scenario for seeing serialization cost directly.

Example view-count increment:

~~~sql
UPDATE dbo.ArticleCounter
SET ViewCount = ViewCount + 1
WHERE ArticleId = 42;
~~~

Under heavy traffic, row `ArticleId = 42` becomes a hot spot. Although atomic incrementing prevents lost updates, writers still serialize on that single row.

### 9.2. Hot Key in Inventory

Many requests buy the same trending product concurrently:

~~~sql
UPDATE dbo.Inventory
SET AvailableQuantity = AvailableQuantity - @quantity
WHERE ProductId = @productId
  AND @quantity > 0
  AND AvailableQuantity >= @quantity;
~~~

This scenario tests both contention and the non-negative `AvailableQuantity` invariant. Afterward, reconcile confirmed order quantities against deducted stock.

### 9.3. Hot Range on Inserts

A write stream can cluster on the same index range or page—such as monotonically increasing IDs, current timestamps, or a single tenant. Even across distinct rows, inserts can contend on page latches, index page splits, or range locks depending on DBMS and query patterns.

Measure page latch waits, page splits, log throughput, and insert latency. Watching only row locks can miss page/index-layer bottlenecks.

### 9.4. Hot Tenant

If one tenant accounts for 70% of requests, tables indexed with `TenantId` as the leading key receive concentrated activity on one range. Test one huge tenant alongside many small tenants to evaluate resource isolation, fairness, and noisy-neighbor impact.

## 10. Measuring Application and Database Behavior

### 10.1. Load Generator Metrics

- Offered request rate: scheduled send rate.
- Actual request rate: achieved send rate.
- Throughput: completed requests or business operations per second.
- p50, p95, p99 latency.
- Error rates broken down by response class.
- Active VUs and dropped iterations.
- Load generator CPU and network utilization.

If the load generator hits 100% CPU or runs out of sockets, the benchmark is no longer measuring the application/database limit.

### 10.2. Application Metrics

- HTTP request latency per endpoint and resource key.
- Thread pool active/queued/rejected counts.
- Connection pool active, idle, pending, and timeout counts.
- Transaction duration.
- Retry counts by root cause.
- Queue depth and oldest message age.
- Cache hit/miss and invalidation rates.
- Rates of business success, sold-out, duplicate replay, and timeout.

An endpoint might respond quickly by enqueueing work while the queue grows unboundedly. Measure both response latency and end-to-end completion time from arrival to committed outcome.

### 10.3. Database Metrics

| Group | Metrics to Observe |
|---|---|
| CPU & I/O | CPU utilization, read/write IOPS, latency |
| Locking | Lock wait count, wait duration, blocked sessions, deadlocks |
| Transaction | Active transactions, transaction age, rollback rate |
| Log | Transaction log/WAL flush latency, bytes written, log waits |
| Connection | Active sessions, max connections, pool waits |
| Query | Execution count, mean/p95 duration, rows scanned |
| Versioning | Version store, dead tuples, vacuum lag (DBMS-dependent) |
| Index/page | Page latch waits, page splits, buffer hit ratio |
| Replication | Replication lag, retained WAL/log backlog |
| Contention | Requests hitting the same key, row, or partition |

Do not log only aggregate lock wait counts. Tag with query fingerprints, resource keys, or transaction types to pinpoint which workload drives contention. Avoid logging sensitive raw keys; hash or group into buckets instead.

## 11. Observing Contention in SQL Server

Inspect currently blocked requests:

~~~sql
SELECT
    session_id,
    blocking_session_id,
    status,
    wait_type,
    wait_time,
    wait_resource,
    command
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

Inspect active locks:

~~~sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_description
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID();
~~~

Inspect top wait statistics:

~~~sql
SELECT TOP (20)
    wait_type,
    waiting_tasks_count,
    wait_time_ms,
    signal_wait_time_ms
FROM sys.dm_os_wait_stats
WHERE wait_type NOT LIKE 'SLEEP%'
ORDER BY wait_time_ms DESC;
~~~

Wait statistics accumulate since the last reset or restart, not solely during your latest test run. Capture snapshots before and after the test or use interval-based collectors. Never draw conclusions from a single unbaselined snapshot.

For deadlocks, capture Extended Events deadlock graphs to identify statements and lock acquisition order. DMVs reveal live blocking; deadlock graphs reveal completed wait cycles and which transaction became the victim.

## 12. Observing Contention in PostgreSQL

Inspect waiting sessions and active queries:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY xact_start NULLS LAST;
~~~

Inspect blocking relationships:

~~~sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    blocked.wait_event_type,
    blocked.wait_event,
    blocked.query AS blocked_query,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
JOIN pg_stat_activity AS blocker
  ON blocker.pid = ANY(pg_blocking_pids(blocked.pid));
~~~

Inspect active locks:

~~~sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name,
    page,
    tuple,
    pid
FROM pg_locks
WHERE NOT granted
   OR locktype IN ('relation', 'tuple')
ORDER BY granted, pid;
~~~

`pg_stat_activity` and `pg_locks` help observe blocking, yet not all contention surfaces as ungranted row locks. Also check `pg_stat_statements`, CPU, I/O, WAL, buffer activity, and serialization failures (SQLSTATE `40001`).

Under PostgreSQL SERIALIZABLE, transactions can abort via SSI without waiting on a conventional lock. Track `40001` counts separately from `40P01` deadlocks.

## 13. Observing Contention in MySQL InnoDB

Query Performance Schema for lock waits:

~~~sql
SELECT
    REQUESTING_ENGINE_TRANSACTION_ID,
    BLOCKING_ENGINE_TRANSACTION_ID,
    REQUESTING_THREAD_ID,
    BLOCKING_THREAD_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE
FROM performance_schema.data_lock_waits;
~~~

Inspect active locks:

~~~sql
SELECT
    ENGINE_TRANSACTION_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS
FROM performance_schema.data_locks;
~~~

`SHOW ENGINE INNODB STATUS` also surfaces details on the latest deadlock and engine state. Ensure Performance Schema is enabled with appropriate privileges in the test environment.

In InnoDB, distinguish consistent reads from locking reads. Gap locks and next-key locks can widen contention during range queries. Indexes and isolation levels heavily influence which locks are acquired.

## 14. Reading Latency and Throughput Curves

As offered load grows, throughput initially scales nearly linearly. At some knee, the hot resource saturates: transactions queue, lock waits surge, and p95/p99 latency climbs rapidly.

A typical curve:

~~~text
Latency
   ^
   |                               /
   |                            __/
   |                         __/
   |________________________/____________> Offered load
                           saturation knee
~~~

Signs of a hot spot:

- Throughput plateaus while offered load keeps climbing.
- p95/p99 climbs much faster than p50.
- Lock waits or row version conflicts spike.
- One key group shows noticeably higher latency than others.
- Connection pool pending requests climb while database CPU remains unsaturated.
- Retry counts climb, driving effective database load higher than user traffic.
- One long transaction stalls a queue of same-key requests behind it.

If throughput actually drops as load rises, check for retry storms, connection pool starvation, lock convoys, log flush bottlenecks, or load-generator limits.

### 14.1. Tail Latency Matters More Than Averages

Suppose 95% of requests finish in 30 ms while 5% on a hot key take 3 seconds. The average may look healthy while buyers of the hot product suffer frequent timeouts.

Always slice latency by:

- Endpoint.
- Operation type (read/write).
- Hot keys vs. cold keys.
- Accepted vs. rejected outcomes.
- First attempts vs. retried requests.
- Tenant or partition.

An aggregated histogram can hide a localized yet severe hot spot.

## 15. Comparing Contention-Reduction Techniques

Once you have a baseline, change one design element at a time and re-run the exact same workload.

### 15.1. Atomic Updates

Combine condition and mutation into a single `UPDATE`:

~~~sql
UPDATE Inventory
SET AvailableQuantity = AvailableQuantity - @quantity
WHERE ProductId = @productId
  AND AvailableQuantity >= @quantity;
~~~

Pros:

- Concise and protects single-row invariants cleanly.
- Eliminates the gap between `SELECT` and `UPDATE`.
- Database performs arithmetic against coordinated current state.

Limits:

- Writers on the same row still serialize.
- Does not automatically solve multi-row invariants.
- A single hot row still hits a throughput ceiling.

### 15.2. Pessimistic Locking

Lock the row or guard row before checking and updating.

Pros:

- Explicit serialization order.
- Fits workflows that must read multiple values before deciding writes.
- Easy to guard invariants via a single guard row.

Limits:

- Subsequent requests must wait.
- Long transactions elongate lock queues.
- Locking multiple rows in inconsistent orders risks deadlocks.

### 15.3. Optimistic Concurrency

Use a version or concurrency token to detect writes based on stale reads.

~~~sql
UPDATE Inventory
SET AvailableQuantity = @newQuantity,
    Version = Version + 1
WHERE ProductId = @productId
  AND Version = @versionRead;
~~~

Pros:

- Avoids holding locks while the application computes.
- Performs well when conflicts are rare.
- Catches stale writes.

Limits:

- Under heavy hot-key write contention, many transactions fail and retry.
- Repeated retries can amplify load.
- Must re-read and recompute against fresh state.

### 15.4. Sharded or Striped Counters

Replace one hot counter row with multiple buckets:

~~~text
Total counter
  |
  +-- Bucket 1
  +-- Bucket 2
  +-- Bucket 3
  +-- ...
  +-- Bucket N

Each request updates one chosen bucket.
Total = SUM(Bucket)
~~~

Pros:

- Reduces concurrent updates on a single row.
- Increases write throughput when updates are independent across buckets.

Limits:

- Reading the total must sum across buckets.
- Uneven hashing can create a new hot bucket.
- Global capacity limits are harder to enforce.
- Rejecting when a global threshold is reached requires a quota-allocation protocol or final coordination step.

One approach allocates quota slices per bucket. Allocated quotas sum to no more than capacity, and each bucket consumes only its own slice. The trade-off is that one bucket can run out while others still hold spare quota, requiring a rebalancing process.

### 15.5. Key-Based Queues or Partitioning

Enqueue requests and process sequentially per resource key. Requests for the same key route to the same partition; different keys run in parallel.

Pros:

- Smooths concurrency for hot keys.
- Limits simultaneous transactions contending on one row.
- Can enforce per-key processing order.

Limits:

- Adds queuing latency.
- Queues build backlogs if arrival rate exceeds processing rate.
- Messages can be redelivered; consumers must be idempotent.
- Does not establish global ordering across distinct keys.

### 15.6. Caching

Caches offload reads, yet are not a source of truth for inventory, balances, or capacity updates. Caches can go stale, and multiple instances can overwrite each other.

Use caches for display data or reducing read queries. Resource allocation decisions still need protection via the database, an atomic primitive, or a coordinator with clear semantics.

## 16. Verifying Correctness After Load Ends

After stopping the load generator, wait for workers and queues to finish draining all accepted work. Then run reconciliation queries.

### 16.1. Non-Negative Inventory

~~~sql
SELECT ProductId, AvailableQuantity
FROM dbo.Inventory
WHERE AvailableQuantity < 0;
~~~

The result must be empty if negative stock is forbidden.

### 16.2. Reconcile Ordered Quantities

~~~sql
SELECT
    i.ProductId,
    i.InitialQuantity,
    i.AvailableQuantity,
    COALESCE(SUM(
        CASE WHEN o.Status IN ('PAID', 'CONFIRMED')
             THEN oi.Quantity ELSE 0 END
    ), 0) AS CommittedOrderQuantity
FROM dbo.Inventory AS i
LEFT JOIN dbo.OrderItem AS oi
    ON oi.ProductId = i.ProductId
LEFT JOIN dbo.Orders AS o
    ON o.OrderId = oi.OrderId
GROUP BY
    i.ProductId,
    i.InitialQuantity,
    i.AvailableQuantity;
~~~

Adjust this illustrative query for your schema, order statuses, and refund/cancellation rules. Never compare inventory counters against total orders without filtering order statuses.

### 16.3. Detect Duplicate Idempotency Keys

~~~sql
SELECT IdempotencyKey, COUNT(*) AS OperationCount
FROM dbo.Reservation
GROUP BY IdempotencyKey
HAVING COUNT(*) > 1;
~~~

If idempotency keys are unique in the database, this query must return zero rows. If keys live in a dedicated operations table, reconcile against that table.

### 16.4. Check Active Reservations Exceeding Capacity

~~~sql
SELECT
    rc.ResourceId,
    rc.Capacity,
    SUM(r.Quantity) AS ActiveReserved
FROM dbo.ResourceCapacity AS rc
JOIN dbo.Reservation AS r
    ON r.ResourceId = rc.ResourceId
WHERE r.Status = 'CONFIRMED'
   OR (r.Status = 'HELD' AND r.ExpiresAt > SYSUTCDATETIME())
GROUP BY rc.ResourceId, rc.Capacity
HAVING SUM(r.Quantity) > rc.Capacity;
~~~

Time and status predicates must match actual business rules. If a post-test verification query returns rows, capture the `RunId` and trace which operations broke the invariant.

## 17. Reading Results and Pinpointing Bottlenecks

When tests run slowly, do not jump to "the database needs more CPU or connections". Identify where requests are waiting.

| Observation | Likely Cause | Investigation Path |
|---|---|---|
| High CPU, low lock waits | CPU-heavy queries or computation | Execution plans, indexes, code paths |
| Low CPU, high lock waits | Hot rows, long transactions, lock convoys | Blocking chains, transaction scope, key distribution |
| High connection pool pending | Connections held too long or undersized pool | Pool metrics, transaction duration, query latency |
| Flat throughput, climbing p99 | Hot resource saturated | Hot-key share, per-key lock waits, queues |
| Deadlocks rising with load | Inconsistent lock acquisition order | Deadlock graphs, table update ordering |
| Sharp retry surge | Optimistic conflicts or serialization failures | Retry reasons, backoff, transaction boundaries |
| High log/WAL flush latency | Log writes bottlenecked | Commit rate, batching, storage latency |
| Rising page latches/page splits | Hot index page or insert pattern | Index design, key pattern, fill factor |
| Continuously growing queue depth | Consumer throughput below producer rate | Partitioning, worker count, processing time |
| Only one tenant slow | Hot tenant or skewed partition | Tenant distribution, shard routing, quotas |

Sometimes a change lowers lock waits while p99 stays high because requests now wait in a queue. Sometimes sharding increases write throughput while slowing total read aggregations. Evaluate the entire business journey rather than a single metric.

## 18. Reproducible Benchmark Process

A benchmark run should follow clear steps:

1. **Define the workload:** request count, read/write ratio, key distribution, transaction length, and offered rate.
2. **Reset data:** restore capacity, inventory, counters, and business statuses.
3. **Verify environment:** code revision, DBMS, indexes, pools, workers, caches, and resources.
4. **Run warm-up:** prime connection pools, JIT, and caches if part of test conditions.
5. **Run baseline:** uniform workload for reference numbers.
6. **Run hot-key tests:** ramp hot-key concentration in stages.
7. **Run spike/soak:** check bursts, endurance, and recovery.
8. **Collect metrics:** generator, app, DB, queues, and lock waits.
9. **Reconcile invariants:** verify data once all work completes.
10. **Save results:** `RunId`, seed, config, throughput, latency, errors, retries, and reconciliation results.
11. **Change one design variable:** apply atomic updates, guard rows, sharding, or queuing.
12. **Re-run the identical workload:** compare on the same environment and starting state.

Never change multiple factors simultaneously—such as indexes, connection pools, transaction isolation, and key distribution. Changing everything at once hides which change caused the improvement.

## 19. Common Mistakes When Testing Hot Spots

| Mistake | Why It Skews Results | How to Fix |
|---|---|---|
| Using uniformly distributed keys | Fails to create real hot rows | Model hot-key share and long-tail skew |
| Raising VU count alone | Raises load without raising contention | Control key distribution and shared resource targeting |
| Bottlenecked load generator | Offered rate falls below target | Monitor CPU, sockets, dropped iterations; isolate generator |
| Checking only average latency | Hides severe tail latency on hot keys | Inspect p50/p95/p99 sliced by key tier |
| Not measuring retries | Retries quietly amplify database load | Track retry counts and causes |
| Checking only HTTP status | Misses overselling or lost updates | Reconcile database invariants |
| Using tiny datasets | Caching and index behavior diverge from production | Use realistic data sizes |
| Overly short test transactions | Fails to trigger lock convoys | Test varying transaction durations and lock hold times |
| Ignoring queue backlogs | Fast HTTP responses while work stays unfinished | Measure queue depth and end-to-end completion |
| Running tests in parallel | Tests pollute each other's metrics | Isolate workloads and account for shared resources |
| Failing to reset state | Each run starts with different conditions | Reset fixtures or create fresh data namespaces |
| Running arbitrary write tests on prod | Alters live data and hurts real users | Use isolated environments, synthetic data, and controlled plans |

## 20. Exit Criteria for a Load Test

A test run passes only when both performance and correctness requirements are satisfied simultaneously.

Example criteria:

- Target offered rate sustained over the test window.
- p95 and p99 within agreed SLOs.
- Technical error rate below threshold.
- Load-generator dropped request rate is 0 or accounted for.
- Business throughput remains steady without unbounded queue growth.
- Lock waits and retries remain within operational budgets.
- Inventory/capacity/counters preserve all invariants.
- Idempotency produces zero duplicate operations.
- After spikes, the system recovers within target duration.
- Results are reproducible using the same code, seed, and configuration.

Concrete thresholds must come from your system's requirements. No universal p95, VU count, or retry rate fits every application.

## 21. Principles to Remember

- A hot spot is a key, row, range, page, partition, or tenant receiving disproportionate read/write traffic.
- High load does not equal high contention; workloads must model skewed key distributions.
- Establish a uniform baseline, then step up hot-key concentration to find the degradation threshold.
- Combine ramp-up, steady-state, spike, soak, and recovery phases to observe both saturation and recovery.
- Open workloads keep offered rate independent of response time; closed workloads can mask load when the server slows.
- Monitor dropped iterations and coordinated omission to verify the load generator actually delivered the target load.
- Measure p50/p95/p99, throughput, retries, blocking, connection pools, queues, and database waits sliced by key tier.
- Verify invariants after backlogs drain; valid HTTP responses do not prove data wasn't oversold.
- Atomic updates protect single-row mutations cleanly, yet hot rows still serialize writers.
- Optimistic retries, sharded counters, and queues trade off retry overhead, read aggregation cost, latency, and ordering.
- Caches reduce reads but never replace the source of truth for inventory, balances, or capacity.
- Every benchmark requires a `RunId`, seed, initial state, configuration, and reproducible results.
- Change one variable at a time so you know which design change actually relieved the bottleneck.
- Evaluate performance, correctness, and recovery time after bursts together.

High-contention testing must force concurrent requests onto the exact hot resource while keeping measurement repeatable. By combining realistic key distributions, controlled load schedules, application and database metrics, and post-test invariant reconciliation, you uncover precisely where the system saturates and which solutions improve throughput without corrupting data.
