# Metrics Across Application, Driver, Server, and Operating System

An order-lookup API backed by NoSQL can run smoothly for months and then suddenly jump from 40 ms to 900 ms at the 99th percentile (p99). The database dashboard reports 45% CPU, the application reports timeouts, and the server query log shows most commands finishing in 12 ms. Looking at only one metric makes it easy to draw the wrong conclusion: if CPU is not high then "the database has no issue", or if the API times out then "the query is too slow". In reality, the remaining time may sit in the connection pool, driver queue, DNS/TLS handshake, retries, network, serialization, or blocked threads.

To diagnose a **Database No SQL** system, you must observe multiple layers and correlate them around **one request, one operation, one timeline, and one set of resources**. This lesson belongs to the **Observability and Diagnosis** chapter and covers metrics from the application, NoSQL driver, database server, and OS/container, along with latency accounting, contention detection, incident handling, and verification.

The goal is not to collect as many metrics as possible. The goal is to answer actionable questions:

1. Which operation and to what extent are users affected?
2. Does wait time occur **before, during, or after** the query reaches the database?
3. Is the fault isolated to a key/partition/tenant, a single node, or the whole cluster?
4. Is the system constrained by CPU, memory, I/O, network, connections, or quota capacity?
5. Are retries, timeouts, or background jobs amplifying load?
6. Which emergency mitigation is safe and what is the long-term fix?
7. After a change, which metrics prove that p99 and correctness improved?

**Note:** metric names, collection capabilities, and sampling limits vary across MongoDB, Cassandra, ScyllaDB, DynamoDB, Redis, CouchDB, Elasticsearch/OpenSearch, JVM drivers, and managed services. The thresholds, charts, and metric names in this lesson are architectural examples; when implementing, verify against documentation for your exact version and system state.

## 1. Four Observability Layers and the Timeline of a Request

A typical read:

~~~mermaid
flowchart LR
    U["Client"] --> A["Application/API"]
    A --> P["Driver + connection pool"]
    P --> N["Network / OS"]
    N --> S["NoSQL server/coordinator"]
    S --> D["Storage / replica / index"]
    D --> S
    S --> N
    N --> P
    P --> A
    A --> U
~~~

Each layer sees a different slice:

| Layer | Question | Key signals |
|---|---|---|
| **Application** | How long did the user wait, and did the request succeed? | Request rate, p50/p95/p99, errors, timeouts, queues, cache hit, business outcome |
| **Driver/client SDK** | Where did the DB call wait before and during the network round trip? | Pool wait, in-use/idle connections, retries, request latency, errors, timeouts, topology refresh |
| **NoSQL server** | How much work is each node/shard/partition performing? | Query latency, active ops, scans, cache miss, compaction, replication lag, disk queue, throttling |
| **OS/runtime** | What underlying resource limits exist? | CPU/user/system/steal, memory pressure, GC, page faults, disk latency, network drops, file descriptors, cgroup limits |

**One healthy layer does not prove another layer is healthy.** Server p99 under 20 ms does not rule out a 500 ms driver pool wait; 40% average CPU does not rule out a saturated core or shard.

## 2. SLI, SLO, and Alerts: Measuring What Users Actually Receive

A **Service Level Indicator (SLI)** is a quantitative measure of service quality, such as p99 latency of `GET /orders/{id}` or the ratio of requests served successfully.

A **Service Level Objective (SLO)** is a target for an SLI over a defined window, for example:

~~~text
Over 30 days:
  99.9% of GET /orders/{id} complete validly under 300 ms.

During peak hours:
  checkout is accepted/committed per the business contract,
  without confirming an invalid order due to cache errors.
~~~

Example SLIs:

- **Availability:** fraction of valid requests served per contract, not merely HTTP 200.
- **Latency:** total duration of the user-facing operation, including pool/network/retries.
- **Correctness:** no duplicate writes from retries, no overselling inventory, no cross-tenant reads.
- **Freshness:** how far behind the source a read/projection lags when the application uses eventual reads.
- **Durability/replication:** whether acknowledged data survives failover per contract.

SLOs should be **tied to endpoints and business semantics**, rather than merging fast cached reads with slow checkout transactions into one "average DB latency" curve that hides problems.

### 2.1. Why Not Use a Fixed CPU Threshold as an SLO?

"DB CPU below 70%" is a **resource guardrail**, not user-facing quality. A query locked on a hot partition can time out while cluster CPU is still low; conversely, 85% CPU with high throughput and p99 within target may not be an incident.

Good alerts typically tie together **error budget burn rate**, SLI degradation, and supporting resource signals to pinpoint cause. CPU/disk/throttle alerts remain useful proactively, but should have defined thresholds and actions.

## 3. Three RED Signals and Four USE Groups

**RED** for services:

- **Rate:** requests/s, broken down by key operations.
- **Errors:** errors/s or error ratio, including timeouts and unknown outcomes.
- **Duration:** latency distribution p50/p95/p99 and request count.

**USE** for resources:

- **Utilization:** fraction of capacity currently in use.
- **Saturation:** work waiting or rejected due to insufficient capacity.
- **Errors:** resource-layer errors.

Examples:

| Layer | Observable RED/USE signals |
|---|---|
| API | `http_requests_total`, error rate, duration histogram |
| Driver | Calls/s, pool wait histogram, connection utilization, failed acquisitions |
| NoSQL server | Op latency, active operations, queue depth, rate limiting/throttling |
| CPU | Utilization, scheduler run queue, throttling |
| Disk | Utilization, await/latency, pending I/O, errors |
| Network | Bytes/s, retransmissions, drops/errors, queues |
| Heap/cache | Used/max, GC pauses, cache hit/miss/evictions |

Do not force every component into a single metric. A **timeout counter** does not tell you whether the timeout occurred in the application queue or on the server; that is where traces and per-layer metrics are needed.

## 4. Counter, Gauge, Histogram, and Timer Metrics

| Type | Meaning | Example |
|---|---|---|
| **Counter** | Cumulative value, monotonically increasing until process reset | Total requests, retries, errors |
| **Gauge** | Point-in-time value that can go up or down | Queue length, active connections, memory used |
| **Histogram** | Distribution of observations across buckets | Latency, request size, pool wait |
| **Summary** | Distribution summary, optionally with quantiles depending on library | Per-process duration summary |
| **Timer** | Abstraction recording duration/count, optionally exporting histograms | DB call duration |

A counter `requests_total=500000` does not mean 500,000 requests/s right now. To compute **rate**, take the change in counter over time and handle resets properly.

A gauge `db_pool_active=12` is meaningless without knowing whether `db_pool_max=12` or `100`. Histograms are what let you inspect the latency tail instead of only the average.

### 4.1. Do Not Average Per-Instance p99 Values

Suppose two pods:

~~~text
Pod A: 100,000 requests, p99 = 30 ms
Pod B:     100 requests, p99 = 2,000 ms
~~~

The mean p99 = 1,015 ms **is not the system-wide p99**. Percentiles are not additive under averaging; you need raw distributions/buckets or a supported sketch/aggregation mechanism to combine across traffic.

Similarly, HTTP p99 and DB p99 cannot be summed mathematically into an end-to-end p99. You need request tracing or an end-to-end histogram.

## 5. Latency Components to Separate

Request duration can be decomposed approximately as:

\[
T_{\mathrm{request}} \approx
T_{\mathrm{routing}}
+T_{\mathrm{app\ queue}}
+T_{\mathrm{pool\ wait}}
+T_{\mathrm{network}}
+T_{\mathrm{DB\ service}}
+T_{\mathrm{decode}}
+T_{\mathrm{response}}.
\]

This formula is a conceptual model, not an exact sum for every implementation: some stages overlap, retries repeat multiple segments, connection establishment may sit inside pool wait, and a query may fan out into parallel calls.

A request might break down as:

~~~text
Total HTTP duration:        850 ms
App routing/validation:      10 ms
Driver pool wait:           520 ms
One DB round trip:           24 ms
Retry/backoff wait:         270 ms
Decode + response:           26 ms
~~~

Looking at server query = 24 ms and concluding "the database is super fast" misses 826 ms of the path. Measure from the **user's perspective**, while keeping sub-timers to isolate faults.

## 6. Latency Percentiles: p50, p95, p99, and Worst-Case

- **p50:** half of requests have latency less than or equal to this value.
- **p95:** roughly 5% of requests are slower than this value.
- **p99:** roughly 1% of requests are slower than this value.
- **Max:** single slowest sample, sensitive to outliers; useful as a clue but not a replacement for percentiles.
- **Tail distribution:** buckets/traces of slow requests to reveal patterns.

For example, with one million GETs/day, 1% is roughly **10,000 requests**. A bad p99 can significantly hurt users even when most requests remain fast.

### 6.1. Why Average Latency Misleads

~~~text
990 requests: 10 ms each
10 requests:  2,000 ms each
~~~

The mean is roughly 29.9 ms, yet 10 users waited about 2 seconds. If a commerce application has a 300 ms SLA, watching mean latency misses the severely affected cohort.

Do not rely on p99 alone when traffic is very low: with 20 requests in a window, p99 fluctuates due to sampling and statistical uncertainty. Use event counts, distributions, longer windows, and error rates as well.

## 7. Request Rate, Concurrency, and Queues

Key metrics:

- Arrivals/s: incoming requests from clients.
- Completed requests/s: finished requests.
- In-flight: currently executing requests.
- Queue length/age: requests waiting to be processed.
- Rejected/429/503: requests rejected by admission control.
- Per-operation mix: proportion of key lookups, range queries, scans, writes.
- Client timeouts and cancellations.

In steady state, Little's Law states:

\[
L=\lambda W,
\]

where `L` is average work in the system, `λ` is completed throughput, and `W` is average residence time. If 1,000 requests/s complete and each takes 50 ms, average in-flight requests are roughly 50 over the corresponding measurement boundary.

This is an average; bursts, retries, queuing, and arrival variability shift instantaneous values. When arrival rate persistently exceeds processing rate, **queues grow**; adding threads may not help if the bottleneck is in the DB or capacity.

## 8. Application Metrics: Request Success Must Carry Business Meaning

A `POST /reservations` call returning HTTP 200 does not necessarily mean stock was reserved if the payload carries status `REJECTED`. Conversely, an HTTP 504 after the source commits may be an **unknown outcome**, not proof that the write failed.

Measure:

- `business_operation_total{operation,outcome}` with a small outcome set: accepted, rejected, unknown, failed.
- Idempotency-key duplicate attempts and replays.
- Conditional write conflicts or optimistic concurrency failures.
- Invalid state transitions.
- Tenant authorization failures (do not put raw identities in metric labels).
- Queue wait and backlog by work type.
- Source write result reconciliations after timeouts.

**HTTP status and business outcome are two different axes.** Business-aware NoSQL monitoring must surface both; otherwise a retry storm can make requests look successful while duplicate side effects still occur.

## 9. Application Metrics: Cache and Read Models

An application with a cache in front of NoSQL:

~~~mermaid
flowchart LR
    A["GET"] --> K{"Cache L1/L2"}
    K -->|Hit| R["Response"]
    K -->|Miss| DB["NoSQL"]
    DB --> K
~~~

Metrics:

- Cache hit/miss ratio **by data group**.
- L1 hit, L2 hit, and source miss separated.
- Cache GET/SET/invalidate p95/p99.
- Cache pool connections and timeouts.
- Cache evictions, memory usage, and hot-key pressure.
- Concurrent fills per key, stampede/coalescing effectiveness.
- Source read QPS triggered by cache misses.
- Data age/version mismatch or stale responses per contract.
- Reporting projection lag/watermark when reading derived data.

**A high hit rate is not enough:** 99% cache hits can hide a very slow 1% miss tail, or hits returning stale data that violates business rules. Track end-to-end p99 and correctness.

## 10. Application Metrics: Thread Pools, Executors, and Event Loops

For Java/Spring or similar runtimes:

- Active threads, configured max, queued tasks.
- Queue wait duration and task execution duration.
- Rejected task count.
- Event-loop lag/blocking duration in async runtimes.
- HTTP connection/server thread pool saturation.
- JVM heap, allocation rate, GC pauses, safepoints.
- Async callback/coroutine backlog.
- CPU time/thread and blocked/waiting thread count.

If API p99 rises while the DB server is fast, workers may be waiting in an executor queue before the driver is even invoked. An event loop blocked by large JSON serialization can stall many requests while the DB has not changed at all.

Use **trace spans** to confirm delays occurring before the DB call rather than inferring everything from average CPU.

## 11. Grouping Application Metrics by Operation

Do not put raw URLs into metric labels:

~~~text
Bad:
  path="/orders/O1001"
  path="/orders/O1002"
  path="/orders/O1003"

Better:
  route="/orders/{orderId}"
  operation="order-get"
  status_class="2xx"
~~~

Group by **low-cardinality** labels:

- Operation: get-order, list-products, reserve-stock.
- Logical route/template.
- Response class or normalized error type.
- Service/environment/region/zone where needed.
- Database operation category (get, query, scan, insert, update).
- Tenant tier (free/business) if tiers are few, rather than unbounded tenant IDs.

Do not put order IDs, user IDs, raw SQL/CQL queries, raw filters, tokens, exception messages, or stack traces into metric labels. High-cardinality fields belong in **controlled, redacted tracing/logs**, not time-series tags.

## 12. The Driver Is More Than a Network Bridge

A NoSQL driver/SDK typically handles:

- Connection pooling, keepalive, and DNS/endpoint discovery.
- Load balancing, topology/leader/shard routing.
- Serialization/deserialization and request buffering.
- Timeouts, retry/backoff, and error categorization.
- Server selection and failover.
- Batching, pipelining, or multiplexing.
- Per-API consistency/read preference/transaction context.
- TLS handshakes and authentication refresh.

Therefore, separate the **application timer** from the **driver timer**. A request can time out **before a command is ever sent to the server**, for instance when the pool is exhausted. DB metrics do not record requests that never arrived.

## 13. Driver Metrics: Connection Pool and Acquire Time

A baseline metric set:

| Metric | Question |
|---|---|
| Pool maximum/size | How many connections are available in the pool? |
| Active/in-use | How many connections are currently busy? |
| Idle | How many connections are unused? |
| Waiters/pending acquisition | Are requests queuing for the pool? |
| Acquire latency histogram | How long does acquiring a connection take at p95/p99? |
| Acquire timeout/rejections | Are requests dropped when the pool is exhausted? |
| Connection created/closed | Is there abnormal churn/reconnection? |
| TLS handshakes/auth failures | Is connection establishment slowing down? |
| Connection max lifetime/idle expiry | Are many connections rotating simultaneously? |
| Per-endpoint pool distribution | Are connections piling up on one node/endpoint? |

Example:

~~~text
pool.max = 50
pool.active = 50
pool.waiting = 400
pool.acquire.p99 = 700 ms
server.query.p99 = 15 ms
~~~

Requests are very likely slow **waiting for a connection**. Still, the root cause could be occasional long queries, slow origin holding connections longer, an undersized pool, or a connection leak. Do not blindly raise the pool to 500: that can push too many requests onto the DB and overload the server.

## 14. Driver: Distinguishing Timeouts by Stage

Timeouts can arise at different stages:

| Timeout type | When does it happen? | What to check |
|---|---|---|
| HTTP deadline | Client/gateway stops waiting | Total request budget |
| Application operation timeout | Whole business operation times out | App queue + all DB calls |
| Pool acquire timeout | Could not borrow a connection/slot | Pool wait, active, max |
| Server selection timeout | No eligible host found | Topology, DNS, failover |
| Connect/TLS timeout | Transport could not be established | Network/handshake/auth |
| Socket/read timeout | Waiting for response after send | Network/server/unknown write outcome |
| Driver command timeout | DB operation exceeds SDK limit | Specific timer scope |
| Transaction timeout | Transaction exceeds budget | State/commit outcome |

Do not treat `socketTimeout=500ms` as the deadline for the whole request. If the SDK retries three times or the app waits on the pool, total elapsed time can be much larger.

A write timeout after the command was sent **may already have committed**, so the error must be classified as an unknown outcome when appropriate and resolved via an idempotency key or authoritative lookup rather than blindly issuing a new business write.

## 15. Driver: Retries, Backoff, and Load Amplification

One logical read can produce multiple physical attempts:

~~~text
API GET R1
  -> DB attempt 1: timeout 200 ms
  -> backoff: 100 ms
  -> DB attempt 2: transient unavailable
  -> backoff: 200 ms
  -> DB attempt 3: success 40 ms
~~~

The final server query took only 40 ms, yet the user waited more than 540 ms.

Track:

- Logical operations/s and physical attempts/s.
- Retry count per logical request, retry success/failure rate.
- Error class triggering retries: timeout, throttle, leader switch, network.
- Backoff latency and total retry budget.
- Speculative/hedged requests if enabled.
- Retry amplification on a cluster or hot partition.
- Unknown write outcomes and reconciliation results.

A useful ratio:

\[
A=\frac{\mathrm{physical\ attempts}}{\mathrm{logical\ operations}}.
\]

With 1,000 logical operations/s and 1,600 attempts/s, `A=1.6`. When the origin is already overloaded, unbounded retries can push it into deeper overload.

~~~mermaid
flowchart TD
    A["Server slow"] --> B["Driver timeout"]
    B --> C["Burst of retries"]
    C --> D["Server load rises"]
    D --> A
~~~

Use exponential backoff with jitter, retry budgets, deadlines, circuit breakers/admission control, and semantically sound idempotency. Conditional business conflicts are not errors you should always retry.

## 16. Driver: Topology, Server Selection, and Read Routing

Depending on the engine, the driver may select a primary, secondary, local-DC host, leader, coordinator, or managed endpoint.

Useful metrics:

- Server selection wait/errors.
- Discovery/topology refresh time.
- Number of healthy/unhealthy hosts.
- Connection churn and reconnect rate after failover.
- Client-selected region/DC/AZ, local-vs-remote calls.
- Read preference/consistency level per operation.
- Per-host load-balancing skew.
- Cross-region network latency/retries.
- DNS/TLS/auth refresh errors.

If an operation is routed to another region, round-trip time can jump sharply while **server execution time stays unchanged**. If the driver is searching for a valid node, requests slow down before the server ever receives a command.

Reading from an eventual replica does not guarantee read-your-writes by default; topology metrics must be evaluated against the API's consistency contract.

## 17. Driver: Payload Size and Serialization

Observe:

- Request/response bytes and item count.
- Encode/decode duration and CPU allocation.
- Compression ratio and compression CPU.
- Batch size/count, batch latency, and partial failures.
- Page count and continuation token requests.
- Buffered bytes, streaming queues, and backpressure.
- Network send/receive queues and pending responses.

A query returning 20,000 documents may be prepared relatively fast by the server, yet the client spends substantial time transferring and decoding tens of MiB. If the API only needs a name and status, **projection, limits, and keyset pagination** are usually far more effective than enlarging the pool.

## 18. Driver: Error Classification Points to the Fix

| Error class | Signal | Action |
|---|---|---|
| Input/serialization | Invalid query/data shape | Fix code/input |
| Authentication/authorization | Expired credential, denied | Check secrets/roles |
| Pool exhausted | Acquire timeout | Pool waiting/active, slow holders |
| Topology/selection | No suitable endpoint | Failover/DNS/cluster health |
| Network/TLS | Reset/handshake/timeout | Network/OS/connectivity |
| Throttling | Capacity exceeded | Quota, hot partition, rate |
| Conditional conflict | Compare-and-set failed | Business concurrency |
| Storage/resource | Disk full, OOM, unavailable | Node/OS/storage |
| Unknown write outcome | Timeout after write sent | Reconcile/idempotency |

A CAS failure caused by two requests contending on the same entity can be a normal business outcome, not an outage. Conversely, node down, pool resets, or DNS failures require operational alerts. Use metric labels with **stable error categories**, not raw error messages.

## 19. NoSQL Server: Throughput, Service Time, and Query Work

On the server, observe:

- Reads/writes/queries/scans per second.
- Service latency histograms by operation.
- Active operations and pending queues.
- Rejections/throttled operations.
- Query plans, scanned records/bytes, returned records.
- Write amplification and index maintenance.
- Hot shard/partition throughput distribution.
- Compaction/repair/index rebuild impact.
- Long-running queries and cancellations.

**Server service time differs from driver round-trip** because the driver includes network/queue/decode and potentially multiple attempts. Correlate on the same operation ID and time window during investigation.

### 19.1. Scan Cost Does Not Equal Returned Rows

An admin aggregation scanning 10 million documents and returning 20 rows is still a heavy query.

A directional metric:

\[
\mathrm{scan\ amplification}=
\frac{\mathrm{rows\ examined}}{\max(1,\mathrm{rows\ returned})}.
\]

Not every NoSQL engine exposes this exact metric, and scanned/index key accounting varies. Use the corresponding query plan, index selectivity, data scanned, and per-partition fan-out for your product.

## 20. NoSQL Server: Indexes and Query Planner

Track:

- Index hit/miss and index size/residency.
- Documents/keys examined vs. returned.
- Collection/table scan count.
- Query plan changes and plan cache churn.
- In-memory/disk sorts and aggregation spills.
- Secondary index update lag where applicable.
- Index write amplification.
- Queries not targeting the partition/shard key.
- Background load from index builds/rebuilds.

If an API slows down after adding a new filter, inspect the query plan before adding resources. The filter may have disabled index usage or triggered scatter-gather.

Do not put raw queries containing emails, tokens, or user values into labeled metrics. Use normalized query shapes or query hashes, plus controlled and redacted logs/traces.

## 21. NoSQL Server: Hot Partitions and Load Distribution

A cluster with 45% average CPU can still have one shard at 98%:

~~~text
Shard A CPU:  18%
Shard B CPU:  27%
Shard C CPU:  98%   <-- hot owner
Shard D CPU:  37%
~~~

Track QPS, bytes, throttles, coordinator fan-out, partition sizes, and replica placement **per node/shard/range**. One hot tenant or partition key can drive high p99 for a specific slice of users.

Do not blindly add nodes if all traffic still hammers a single partition key. Consider key bucketing, changing the schema access pattern, caching hot reads, bounding write bursts, or isolating reporting workloads.

Do not export every `userId` or `orderId` as a metric label: cardinality explodes quickly. Use top-K diagnostics or sampled traces with data protection.

## 22. NoSQL Server: Replication and Consistency

Essential signals:

- Replication lag in time/bytes/offset with clear semantics.
- Replica apply backlog and catch-up rate.
- Leader election/failover count where applicable.
- Quorum availability and requests failing due to insufficient replicas.
- Repair/anti-entropy/pending mutations/hinted handoff where applicable.
- Cross-region traffic and network retries.
- Rebalance/reshard progress.
- Stale read violations via synthetic tests if available.

A 5-second lag may be acceptable for a dashboard but unacceptable for read-your-writes. **Zero lag does not by itself guarantee the API reads correctly**: the driver may route elsewhere, indexes may lag, or a consumer may drop events.

Tie replica lag to each operation's consistency/read preference rather than staring at a single average lag figure.

## 23. NoSQL Server: Compaction, Flush, WAL, and Write Amplification

In LSM-tree storage engines, writes flow through the commitlog/WAL, memtables/SSTables, and then flush/compaction.

Track where supported by the engine:

- Memtable size and pending flush tasks.
- SSTable/segment count and size.
- Compaction queue, bytes read/written, and duration.
- Tombstone scan/drop counts.
- WAL/commitlog fsync latency and backlog.
- Storage read/write amplification.
- Free disk space, indexing pressure, and repair load.

Example:

~~~text
Writes stable at 2,000/s
Compaction backlog grows for hours
Disk write p99 increases
Read p99 increases due to SSTable/tombstone scans
CPU remains near 55%
~~~

This can be a storage bottleneck rather than CPU. The fix depends on specific compaction, data layout, TTL, tombstone, and indexing behavior—not just raising thread counts.

## 24. NoSQL Server: Memory, Page Cache, and Internal Caches

Track:

- Internal block/buffer/index cache hit/miss and evictions.
- Cache occupancy and read-through misses.
- Heap, off-heap/direct memory, and RSS.
- GC pauses and allocation rate if JVM-based.
- Page faults, dirty pages, and writeback pressure.
- Process OOMs/restarts.
- Memory fragmentation and limit headroom.

A warm cache usually keeps read p99 low; after a restart or failover, a cold cache drives up disk reads. Do not lump OS page cache and internal DB block cache together as if they were the same pool. Measure each cache's scope.

## 25. NoSQL Server: Queues and Saturation

A DB has multiple queues:

- Pending requests/active commands.
- Coordinator/thread pool queues.
- Flush, compaction, and repair queues.
- Indexing/bulk write queues.
- Network backlog.
- Admission control rejections/throttling.

When arrivals exceed service capacity, queues grow and latency climbs. Enlarging queue capacity often just delays failure; reduce incoming work, optimize queries, add real capacity, or enforce limits.

**Rising latency + flat throughput + growing queues** is a classic saturation pattern, though you still need to verify CPU, disk, contention, and request mix.

## 26. Background Work Is an Easily Overlooked Source of Contention

Background activities can impact foreground requests:

- Snapshots/backups/exports.
- Compaction/cleanup.
- Cluster rebalancing/resharding.
- Index builds/reindexing.
- Repair/anti-entropy.
- CDC replay/backfill.
- Expiration/TTL cleanup.
- Search segment merges.
- Admin report scans.

Annotate deployments, failovers, and maintenance windows on dashboards. If p99 rises right when an index build starts, that is a strong clue; verify by checking shared I/O, CPU, and queues.

Background jobs need **quotas, pause controls, and stop conditions tied to OLTP SLOs**, not just "run during off-peak hours".

## 27. OS: CPU Utilization Does Not Tell the Whole Story

Key metrics:

- User/system CPU utilization per core and per process.
- Load average or runnable thread queue, interpreted relative to core count.
- CPU saturation: run queue length and scheduler wait.
- VM CPU steal time if exposed.
- Context switches and thread migration.
- Cgroup/container CPU quota throttling.
- CPU time per application, driver, and DB process.
- IRQ/softIRQ load under heavy network/disk traffic.

Example:

~~~text
Host has 16 cores.
CPU average utilization: 48%.
DB process uses heavy CPU on 1 busy thread.
That core reaches 100%.
One shard/request queue becomes saturated.
~~~

Average CPU at 48% **does not rule out a single saturated thread or core**. A query coordinator or event loop can be a single-threaded bottleneck. Conversely, high CPU while requests still meet their SLO is not necessarily an incident.

Correlate CPU with throughput, pending queues, and p99 to confirm saturation; do not use 70% as a universal hard threshold across platforms.

## 28. OS: Memory Pressure, RSS, and Swap

Track:

- Process RSS and container memory allocation.
- Working set/anonymous/file-backed memory and OS page cache.
- Available memory and reclaim activity.
- Major/minor page faults.
- Swap in/out (if enabled).
- OOM kills and process/container restarts.
- Memory limits and cgroup OOM events.
- Direct/off-heap allocations and mapped files.
- Kernel slab/socket buffers when relevant.

Interpretation:

- **Rising RSS** is not necessarily a memory leak; the database may be using mmap/page cache.
- **Used page cache** does not mean RAM is "wasted"; it may be the normal data path.
- **Major page faults/swap-in rising alongside p99** points to storage reads or memory pressure.
- **OOMKilled** is a hard-failure signal, though you must identify which container was OOM-killed.

If a NoSQL JVM process uses a 4 GiB heap inside a 5 GiB container limit, account for **off-heap memory, thread stacks, page cache, and native buffers**. Do not set heap equal to total container memory and be surprised by OOMs.

## 29. JVM GC: Reading Pauses and Allocation in Scope

If the application or database runs on the JVM, collect:

- Heap used/committed/max.
- GC count/time by collector.
- Pause time histograms (p95/p99 if available).
- Allocation rate (bytes/s).
- Live set and old-gen pressure.
- Promotion failures/GC overhead.
- Safepoint pauses if exposed by the runtime.
- Thread count and direct buffer usage.
- Controlled OOM/heap dump events.

Example:

~~~text
HTTP p99 spikes to 800 ms every 3 minutes.
DB server command time stays around 15 ms.
Application stop-the-world pauses reach 600 ms.
Request latency spikes align with GC pauses.
~~~

This points to application GC rather than the DB. If GC pauses occur on the database JVM, server p99 can spike too. Identify **which JVM process** experienced the pause and verify time alignment.

Do not infer from GC count alone; many short collections may hurt far less than one long pause. Keep default telemetry low-overhead instead of leaving verbose GC logging on indefinitely in production.

## 30. Disk: Throughput, IOPS, Await, and Queues

OS/storage signals:

- Reads/s and writes/s (IOPS).
- Bytes read/written per second.
- Read/write latency distribution and average await.
- Disk utilization/busy time, knowing NVMe/parallel-disk semantics.
- Outstanding I/O and queue depth.
- Device errors and filesystem errors.
- Free capacity/inodes.
- Filesystem writeback and dirty pages.
- Fsync/write flush latency.
- Burst/credit limits on cloud volumes if applicable.
- Storage throttling or latency from shared tenancy.

A disk with modest throughput can still have bad I/O p99 if requests are small, random, or queued. 100% disk utilization on some devices does not automatically mean throughput is exhausted in every sense; inspect queues, latency, and workload.

### 30.1. Separating Read I/O, Write I/O, and Compaction

An LSM-based NoSQL store can generate background I/O:

~~~text
Foreground writes:  100 MiB/s
Compaction reads:   250 MiB/s
Compaction writes:  220 MiB/s
Total device work:  >500 MiB/s
~~~

Looking only at 100 MiB/s of application writes makes it hard to see why the disk is saturated. Combining OS disk metrics with server compaction/flush metrics reveals **write amplification**.

## 31. Network: Latency, Retransmissions, and Connections

Track:

- Network receive/transmit bytes/s and packets/s.
- Packet drops, errors, and retransmissions.
- TCP connect/reconnect/reset rates.
- RTT distribution by zone/endpoint.
- Socket send/receive queues and accept backlog.
- TLS handshakes and failures.
- DNS lookup duration/errors.
- MTU issues/fragmentation when symptoms appear.
- Cross-zone/region traffic and egress cost.
- Connection counts and TIME_WAIT/CLOSE_WAIT where relevant.

Example:

~~~text
DB command p99 at server:     12 ms
Driver round-trip p99:       320 ms
Pool acquire p99:             10 ms
TCP retransmissions:      elevated
Cross-region RTT:         elevated
~~~

You may need to inspect the network path, routing, NAT/gateway, TLS, or cross-region traffic. Still, **elevated TCP retransmissions are a symptom**, not automatic proof that they are the sole root cause. Correlate affected connections and timelines.

## 32. Containers/Kubernetes: Host and Container Metrics Can Differ

For containerized applications/databases, inspect:

- Container CPU usage **and CPU throttled periods/time**.
- Requested vs. limit CPU/memory.
- Pod restarts, OOMKilled, CrashLoopBackOff.
- Node allocatable vs. pod resource requests.
- Ephemeral storage quota and volume capacity.
- Pod networking latency/drops/errors.
- HPA/VPA changes and autoscaling lag.
- Pod evictions and scheduling pending duration.
- Readiness/liveness probes and connection churn after restarts.
- Cgroup memory events and filesystem writeback.

A pod capped at 1 CPU can suffer **cgroup throttling** even on a 32-core host at 20% host-wide CPU. When app p99 climbs, checking only host CPU misses container quotas.

### 32.1. Autoscaling Can Shift the Bottleneck to Another Layer

Adding 20 application pods lets the API accept more requests, but if each pod creates a pool of 50 connections:

\[
20\times 50=1{,}000\ \text{potential connections}.
\]

If the DB previously handled 200 active calls comfortably, scaling the app can trigger a retry/pool storm. Measure aggregate connections per database node, client concurrency, and source QPS after autoscaling rather than watching only per-pod CPU drop.

## 33. OS: File Descriptors, Ports, and Clocks

Limits often hidden from high-level dashboards:

- Open file descriptors vs. ulimit.
- Socket counts and ephemeral port exhaustion.
- DNS resolver cache/timeouts.
- Clock synchronization and time jumps.
- TLS certificate expiry/rotation.
- Kernel OOM logs and disk filesystem errors.
- Process restarts and service manager events.

Clock skew makes log timestamps across application/driver/DB servers hard to align accurately. In tracing, timestamps can drift; use monotonic clocks for intra-process durations while monitoring NTP/clock sync health to correlate across nodes.

**Never rely solely on wall-clock timestamps to establish distributed transaction ordering.** They are for observability, not a substitute for the database's commit/causal order.

## 34. Managed NoSQL Services: OS Metrics May Be Hidden

In a managed database, you usually lack root access on DB hosts and see only the metrics exposed by the provider:

- Request count/latency and errors.
- Provisioned/consumed capacity or quota usage.
- Throttling and hot partition diagnostics (if offered).
- Replication/index lag.
- Storage/backup usage.
- Network data transfer.
- Connection counts or system load at provider granularity.
- Service events/maintenance/failover.

Do not **invent OS metric names** like `db_disk_await_p99` if the service does not emit them. When server/OS telemetry is unavailable, use:

1. Application + driver histograms.
2. Official service/managed database metrics.
3. Controlled probes or synthetic transactions.
4. Provider-supported query profiling/logs.
5. Vendor support and service health events during incidents.

Metric names, resolution, and semantics can vary by version, tier, and region. Document the data source and sampling granularity on dashboards.

## 35. MongoDB: Coordinating Operation, Replication, and Host Metrics

A MongoDB deployment offers observable groups via the appropriate interfaces and monitoring tools:

- Command/operation counts and latency.
- Query profiler/slow query logs within configured limits and permissions.
- `docsExamined`/`keysExamined`, sorts/spills, and query plans.
- Current operations, connections, and queued work.
- WiredTiger cache, dirty bytes, and eviction activity.
- Replication lag/oplog window and election events.
- Shard targeting, scatter-gather, and chunk migrations.
- Disk I/O and host/container memory.
- Driver connection pool, command monitoring, and server selection.

Example: API GET is slow, yet the profiler shows 12 ms execution, driver acquire p99 is 500 ms, and server connections are high. Investigate pool saturation, connection churn, and active slow holders before tuning indexes.

If an admin reporting collection scan evicts the WiredTiger cache, point reads can slow down due to extra disk reads; examine cache misses, read I/O, and query plans in the same window.

**Do not leave full query profiling enabled at high levels indefinitely in production** without accounting for overhead and sensitive data in logs. Use appropriate sampling and scope.

## 36. Cassandra/ScyllaDB: Coordinator, Partitions, and Repair

Signal groups aligned with wide-column architecture:

- Read/write latency and throughput at coordinator/replica where available.
- Client request timeouts/unavailables and consistency level.
- Pending tasks/thread pools and queued mutations.
- Pending compactions, SSTables, memtables, and flushes.
- Tombstones scanned per query and large partition warnings.
- Bloom filter/cache behavior and disk reads.
- Repair/streaming/hinted handoff backlog where applicable.
- Driver speculative execution/retries.
- Hot partitions/ranges and per-node skew.
- JVM GC for JVM-based deployments, or the engine's corresponding runtime/allocator.

Example:

~~~text
CQL read p99 increases.
NoSQL coordinator pending tasks rise.
Tombstone scanned per query spikes.
Disk read latency also rises.
Application connection pool wait increases afterward.
~~~

The query is likely reading many tombstones or hitting compaction/read amplification. The root cause may be TTL/deletes/data modeling, **not merely an undersized connection pool**.

Driver consistency level and token-aware routing govern where requests land. Do not use cluster-wide average CPU as a proxy for a hot partition.

## 37. DynamoDB: Capacity and Throttling Must Tie Back to the API

When using DynamoDB, key metric groups include:

- `SuccessfulRequestLatency` or per-operation service latency, using the exact names/sources provided for your account.
- Read/write request rates and consumed capacity.
- Provisioned capacity/utilization if using provisioned mode.
- Throttled requests/events and provider-reported reasons.
- Conditional check failures, distinguishing normal contention from operational bugs.
- System errors, user errors, and SDK retry attempts.
- GSI update/query behavior and published index usage/lag metrics.
- Scan/parallel scan consumed capacity.
- Hot partition/partition key diagnostics if supported by tooling.
- Streams iterator age or backlog for CDC consumers when used.

Having 90% aggregate table capacity remaining does not guarantee every partition key avoids throttling. A hot key can hit internal per-partition limits; inspect key distribution/access patterns and throttle reasons.

**SDK client latency can exceed service request latency** due to local queues, network, and retries. With managed services, driver + API + provider metrics are especially critical because host OS metrics are not directly exposed.

## 38. Redis: Event Loop, Hot Keys, and Evictions

Redis typically achieves low latency for simple commands, yet you must monitor:

- Command rates and latency distributions.
- Slow log and supported latency diagnostics.
- Connected clients, blocked clients, and rejected connections.
- Network in/out and output buffer usage.
- Used memory and fragmentation ratio.
- Evicted/expired keys and keyspace hits/misses.
- CPU per instance/core and event-loop pressure.
- Persistence/replication lag or AOF/RDB impact if enabled.
- Hot keys, large values, and cluster slot skew.
- Failover/reconnections and client retry load.

High p99 on `GET` is not always Redis command execution: network, pool wait, or app serialization can dominate. Conversely, one expensive slow command can block all other requests on the server process.

**Eviction and TTL expiration are different.** An entry can be evicted due to memory limits before its TTL expires, triggering a miss storm against the NoSQL origin.

## 39. Elasticsearch/OpenSearch: Search Fan-Out and Indexing Pressure

When a NoSQL-adjacent search index serves a read model:

- Search requests/s and p95/p99.
- Shard-level search queues/rejections.
- Query vs. fetch phases where exposed.
- Indexing throughput, refresh, and merge pressure.
- Heap/GC, fielddata/request cache, and circuit breakers.
- Shard count, replica placement, and hot shards.
- Disk watermarks, segment counts, and I/O.
- Bulk indexing partial errors.
- Snapshots/reindexing/background tasks.
- Read model lag compared to source-of-truth CDC.

A search aggregation returning 20 buckets might scan many shards and spike heap usage. If analytics queries share the user-facing cluster, isolate batch analytics or cap concurrency.

Search query latency does not prove the index reflects recent source writes; freshness/CDC lag is a **separate metric**.

## 40. Symptom Map to Guide Root-Cause Hypotheses

| Combined observation | Initial hypothesis | Next check |
|---|---|---|
| High HTTP p99, high driver pool wait, low server p99 | Pool saturation/leak/slow holders | Active connections, thread dump, in-flight ops |
| High HTTP p99, large app GC pauses, low DB p99 | Application GC | Heap allocation, pauses, request traces |
| High driver RTT, low server execution, rising TCP retransmits | Network path | RTT, routing, drops, DNS/TLS |
| High server p99, high disk queue and compaction backlog | Storage contention | I/O latency, SSTables/tombstones, background jobs |
| Low cluster average CPU, one shard at 100% | Hot partition | Key distribution, shard routing |
| High read p99 after failover, high cache misses | Cold cache | Disk reads, warm-up, failover events |
| Rising API timeouts, rising retry amplification | Retry storm | Physical attempts, backoff, throttle reasons |
| Driver server selection failures, rising elections | Topology/availability | Node health, leader/DC routing |
| Source reports current, dashboard stale | CDC projection lag | Consumer offset, watermark, DLQ |
| High HTTP 200s while business rejects spike | Domain-level failure | Conditional conflicts, invariants, outcome ledger |

This is a **hypothesis table**, not a definitive diagnosis. Two incidents can overlap, or one symptom can be a downstream consequence of another. Use traces and controlled isolation checks to distinguish them.

## 41. Correlation: Same Time, Same Operation, Same Scope

To infer causes, charts must share **compatible time windows and scopes**:

- Same time range, timezone, and resolution.
- Same environment/region/cluster.
- Same service, operation, and status group.
- Same node/shard/endpoint when investigating hotspots.
- Same read preference/consistency class if applicable.
- Same load mix or traffic level.

Example:

~~~text
10:00-10:05 UTC:
  GET /orders/{id} p99 rises to 850 ms.
  Driver acquire p99 rises to 500 ms.
  Driver in-use equals configured max.
  MongoDB execution p99 remains at 18 ms.
  App pool waiting spikes.
~~~

The aligned data supports the pool-saturation hypothesis. Check which requests are holding connections, whether the server has separate slow operations, and whether pool size or traffic changed.

### 41.1. Correlation Is Not Causation

A CPU curve rising alongside p99 **does not prove CPU caused p99**. p99 might have risen first, causing requests to hold threads longer and driving up CPU via retries; or a compaction job caused I/O contention and elevated CPU as a side effect.

To distinguish them, examine **temporal ordering, traces with the same failure, deployment annotations, unaffected cohorts**, or controlled experiments in an authorized environment.

## 42. Distributed Tracing: From HTTP Span to DB Attempt

An illustrative trace:

~~~text
Trace: GET /orders/{orderId} [820 ms]
  AuthN/AuthZ [7 ms]
  OrderService.lookup [805 ms]
    Cache.GET [3 ms, MISS]
    DB.logicalOperation [786 ms]
      Driver.poolAcquire [490 ms]
      DB.attempt#1 [22 ms, TIMEOUT/NETWORK]
      Retry.backoff [250 ms]
      DB.attempt#2 [24 ms, SUCCESS]
  SerializeResponse [5 ms]
~~~

From an HTTP p99 chart, inspect **slow exemplars/traces** to see which phase introduced the delay. Spans should capture:

- Normalized operation name.
- Service and logical database name.
- Peer host/region within safe and necessary bounds.
- DB operation type and sanitized query shape if permitted.
- Outcome/error category.
- Retry attempt count.
- Pool wait and query round trip if supported by the driver.
- Sampling flag and trace/span IDs.

Never record raw credentials, tokens, customer payloads, emails, or secrets in span attributes. **Tracing is sampled**: at 1-in-1,000 sampling, a rare error may not appear; use aggregate metrics as the source of truth for rates and traces as path evidence.

## 43. Structured Logs: Fields Needed to Correlate Events

A structured log record, assuming sensitive data is redacted:

~~~json
{
  "ts": "2026-11-14T10:00:12.320Z",
  "level": "WARN",
  "service": "order-api",
  "operation": "order-get",
  "traceId": "ab12cd34",
  "requestId": "req-1001",
  "dbOperation": "get",
  "dbErrorClass": "pool_acquire_timeout",
  "elapsedMs": 420,
  "attempts": 0,
  "environment": "production"
}
~~~

Here `attempts=0` indicates no physical attempt was sent to the DB, so the server profiler will not necessarily see the request. Another log with `attempts=3` and throttling points down a different path.

Criteria:

- Standard timestamps, with clock skew monitored.
- Trace/request correlation IDs.
- Normalized error class; never leak raw exceptions containing sensitive data.
- Operation/route template rather than arbitrary business IDs.
- Actor/tenant context only when needed and protected by policy.
- Log sampling/rate limiting so I/O and log cost do not explode.
- Security logs/audit trails separated from debug logs.

Logs do not replace metrics because a high-throughput incident can emit millions of lines; metrics show scale, while logs and traces provide concrete examples.

## 44. OpenTelemetry/Micrometer: Instrumenting Around Logical Operations

In Java, you can use an instrumentation framework to collect histograms/counters, but the core principle is **measuring at the right boundary**. A simple standard-Java wrapper for illustration:

~~~java
import java.util.concurrent.TimeUnit;

public final class MeasuredOrderLookup {
    public interface OrderRepository {
        String readById(String id) throws Exception;
    }
    public interface MetricsSink {
        void recordDuration(
            String operation, String outcome, long nanos);
        void increment(String metric, String outcome);
    }

    private final OrderRepository repository;
    private final MetricsSink metrics;

    public MeasuredOrderLookup(
            OrderRepository repository, MetricsSink metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    public String getOrder(String id) throws Exception {
        long start = System.nanoTime(); // monotonic duration
        String outcome = "success";
        try {
            return repository.readById(id);
        } catch (Exception e) {
            outcome = "failed";
            metrics.increment("order_lookup_error", "failed");
            throw e;
        } finally {
            metrics.recordDuration(
                "order-get", outcome, System.nanoTime() - start);
        }
    }
}
~~~

What this snippet **measures** is the repository call duration, which may include driver pool wait, network, DB, and deserialization. It **does not isolate DB server execution**. To see pool wait and physical attempts, add driver hooks/timers or inner trace spans.

A production implementation chooses an appropriate metric/tracing library, aligns histogram buckets with the SLO, bounds labels, and avoids putting order IDs into labels. Never compute duration by subtracting two `Instant.now()` calls and hoping wall-clock time does not jump.

### 44.1. Sample Metric Names and Labels

A logical schema:

~~~text
http.server.request.duration
  labels: service, route, method, status_class

db.client.operation.duration
  labels: service, db_system, operation, outcome

db.client.pool.acquire.duration
  labels: service, pool, outcome

db.client.retry.total
  labels: service, operation, reason

nosql.projection.lag.seconds
  labels: pipeline, source, region
~~~

Actual names depend on Prometheus/OpenTelemetry/Micrometer exporters and unit conventions. **This is a suggested schema only, not a claim that every driver emits these exact names.**

## 45. Prometheus: Computing Rates and Quantiles from Histograms

If the system exports a Prometheus histogram `http_request_duration_seconds_bucket` with labels `route` and `le`, a directional query for p99 by route:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

An error ratio when a counter has label `outcome="error"`:

~~~promql
sum(rate(http_requests_total{outcome="error"}[5m]))
/
clamp_min(sum(rate(http_requests_total[5m])), 1)
~~~

**These are examples for classic histograms and custom-defined metrics.** Adjust label/metric names, native histograms, and exporter conventions as needed. `clamp_min` in the denominator can mask near-zero traffic; dashboards and alerts must check for sufficient sample count before drawing conclusions from thin data.

### 45.1. Do Not Compute p99 by Averaging Per-Pod p99

Wrong in principle:

~~~text
avg(p99_of_pod_A, p99_of_pod_B, ...)
~~~

System-wide percentiles must aggregate distributions or histogram buckets sharing the same units and boundaries before estimating the quantile. `histogram_quantile` itself is also an **estimate constrained by bucket resolution**; overly coarse buckets near the SLO make alerts inaccurate or insensitive.

### 45.2. Rate, Increase, and Counter Resets

A counter can reset after a restart. Use `rate()`/`increase()` with proper Prometheus semantics rather than subtracting two raw samples directly and treating negative deltas as business bugs. For a very brief traffic spike, a 5-minute window can smooth out the burst; multiple windows can help while balancing noise.

## 46. Four-Layer Dashboard: One Screen to Isolate Scope

A useful dashboard can be organized into clear sections:

| Section | Charts | Question |
|---|---|---|
| **Impact** | API SLO p95/p99, errors, business failures | What are users experiencing? |
| **Traffic** | Requests/s, operation mix, top tenants/tier | Did load change? |
| **Client** | Driver pool wait, retries, timeouts, bytes | Slow before DB or after DB? |
| **Server** | Query p99, active ops, scan/index, shard skew | What is the DB doing? |
| **Replicas** | Lag, elections, repair | Did consistency/topology change? |
| **Host** | CPU per core, disk latency, memory/GC, network drops | Resource bottleneck? |
| **Background** | Backup/compaction/replay/index jobs | Competing work? |
| **Data quality** | Cache stale/CDC watermark/unknown writes | Is correctness affected? |

Ensure panels clearly state **units and scope**: ms vs. seconds, avg vs. p99, process vs. node, and which region. Overlay deployment/failover annotations on the same timeline.

A cluttered dashboard full of ungrouped charts slows operators down; prioritize the trace line **user impact → client wait → DB work → OS pressure**.

## 47. Alerts: From User Impact to Supporting Causes

Alerts should map to actions:

| Alert | Example criteria | First action |
|---|---|---|
| API error-budget burn | High error/timeout rate in defined windows | Identify impacted operations |
| Checkout p99 beyond SLO | Tail latency breaches threshold with sufficient samples | Open traces and pool/DB overlays |
| Driver pool acquire p99 high | Pool wait rises + high waiter count | Check in-use/slow holders |
| Retry amplification high | Physical/logical attempts ratio rises | Check throttles/errors/backoff |
| DB throttling sustained | Throttles rise and source p99 rises | Shed load, check hot partitions |
| Replication lag beyond contract | Replica lag exceeds freshness budget | Check routing/lag/CDC source |
| Disk pressure | High I/O queue/latency, low free disk | Check storage/compaction/backups |
| JVM GC pause regression | Bad pauses align with API/server p99 | Check heap/alloc/GC tuning |
| CDC watermark stale | Oldest unprocessed age grows | Check consumer/backpressure/retention |
| OOM/restarts | Pod/process killed or crash-looping | Check memory/cgroup/limits |

Thresholds are examples only: **there is no universal ms/CPU threshold** across all NoSQL workloads. Base alerts on baselines, SLOs, traffic volume, and failure impact.

Avoid paging separately on every crossed metric: a full disk can trigger 20 alerts across app, driver, and server. Use correlation/grouping so one incident routes to one central runbook.

## 48. Sampling, Retention, and Observability Cost

Telemetry collection itself consumes CPU, memory, network, and budget. Tier it deliberately:

- **Aggregated metrics:** right resolution, low-cardinality tags, retained long enough for trends.
- **Sampled traces:** retain more slow/error traces if supported, accounting for sampling bias in statistics.
- **Selective logs:** capture errors, security events, and slow queries with redaction and quotas.
- **On-demand profiling:** during incidents or experiments, not left at high overhead permanently.
- **Histograms:** place buckets around the SLO boundaries you care about.
- **Long-term trends:** controlled downsampling when retaining months of history.

An endpoint creating one metric series per `orderId` can generate millions of time series, making the observability backend cost more than the NoSQL database and causing cardinality exhaustion. Granularity must balance **cost against diagnostic power**.

### 48.1. Know What Cannot Be Measured

A managed DB might not expose per-core CPU or raw disk await. Never fill missing values with zero or guess them from request latency. Mark **data gaps** clearly on dashboards and combine driver telemetry, managed service metrics, and synthetic probes to bound hypotheses.

## 49. Layered Diagnosis Workflow

When users report "the app is slow", proceed in order:

1. **Scope the impact:** endpoint, tenant tier, region, time window.
2. **Verify the SLI:** p50/p95/p99, errors/outcomes, traffic volume.
3. **Isolate app queues:** are requests waiting in an executor or event loop?
4. **Isolate the driver:** pool acquire, server selection, retries, bytes sent/received.
5. **Compare server service time:** which queries are slow, which node/shard, scan vs. index?
6. **Check replicas/consistency:** elections/lag/routing/throttling.
7. **Check the OS:** CPU saturation, GC, disk I/O, memory pressure, TCP drops.
8. **Check background work:** compaction, reindex, backups, CDC replay.
9. **Compare a representative slow trace and a fast control trace.**
10. **Form testable hypotheses;** avoid changing multiple variables at once.
11. **Mitigate safely:** throttle reports/replays, stop retry storms, scale the true bottleneck.
12. **Verify after the change:** matching workload, p99/end-to-end outcome, and no data correctness regressions.

For multi-factor incidents, multiple layers may need attention. For example, slow server disk holds connections open longer, filling the driver pool; enlarging the pool relieves one symptom briefly while pushing even more load onto the disk.

## 50. Runbook A — High API p99 with Fast Database Queries

Scenario:

~~~text
GET /orders/{id} p99:        780 ms
DB server command p99:       16 ms
Driver pool acquire p99:    510 ms
Driver waiters:              300
Pool active/max:           50/50
Driver retries:              low
~~~

Steps:

1. Confirm the same API, region, and time window.
2. Inspect traces: does pool wait account for most of the time?
3. Check why 50 connections are held: rare slow queries, open streams, leaks, long transactions, batch jobs, read preference/node routing.
4. Check pool cap and application concurrency; do not raise max connections without bound.
5. Check DB node saturation before expanding the pool.
6. Separate pools for heavy reporting vs. transactional paths if shared.
7. Set bounded acquisition deadlines and admission control to fail cleanly under overload.
8. Re-measure p99, pending acquisitions, and DB I/O after changes.

Key takeaway: fast server command time **does not mean users aren't waiting on the database path**; the driver pool can be the bottleneck.

## 51. Runbook B — High Server p99 with Compaction and Disk I/O

Scenario:

~~~text
Read p99:                35 ms -> 450 ms
Write QPS:               unchanged
Disk read await:         risen sharply
Compaction pending:      rising steadily
SSTable count:           rising
Driver retries:          rising after p99 degraded
Source CPU average:      55%
~~~

Steps:

1. Identify the affected table/collection, node, and partition.
2. Correlate when compaction/flush tasks started.
3. Inspect tombstone scans, partition sizes, and read amplification.
4. Check disk queue depth, free space, filesystem errors, and throughput.
5. Check whether backups, repairs, or index rebuilds are competing for I/O.
6. Throttle or pause background work **only if safe per engine and runbook**.
7. Limit retries, batch scans, and reporting load to prevent feedback overload.
8. Review TTL/data model/indexes for a durable fix.
9. Re-measure p99 and backlog after mitigation.
10. Never manually alter compaction or delete storage files without understanding recovery semantics.

This is a case where **OS/disk and server storage metrics** matter far more than average CPU.

## 52. Runbook C — Rising Timeouts from Replication Failover

Suppose:

~~~text
Leader election count:     rising
Driver server selection:   slow
Connection created/s:      spiking
Replica lag:               rising
API error:                 timeout/unknown write outcome
CPU:                       still normal
~~~

Approach:

1. Check service/cluster events to confirm a real failover.
2. Verify whether the driver refreshed topology properly and selected a valid endpoint.
3. Check whether pool reconnections, TLS, or auth created a burst.
4. Separate retries for idempotent reads from writes with unknown outcomes.
5. Verify quorum/consistency and availability per business contract.
6. Dampen retry/request storms using deadlines and jitter.
7. Do not weaken consistency or force stale reads on transaction confirmation just to "save latency".
8. Reconcile unknown write outcomes using stable operation/idempotency IDs.
9. Monitor replica catch-up and cold-cache reads post-failover.
10. Record the event, recovery time, and affected request count.

A timeout is not always a "too-complex query"; failover/topology shifts can prevent requests from ever reaching a chosen server.

## 53. Runbook D — Hot Key, Throttling, and Retry Amplification

Suppose:

~~~text
Application requests:       4,000/s
SDK physical attempts:      9,000/s
DynamoDB/source throttles:  rising
One partition or tenant:    accounts for most requests
Average cluster CPU:        not high
~~~

Diagnostic approach:

1. Classify operation/key access patterns without logging raw sensitive keys.
2. Compute amplification = attempts / logical operations.
3. Inspect throttle reasons, service capacity, and per-key skew.
4. Check whether clients share proper retry policies, backoff, and jitter.
5. Reduce retry budgets and add rate limiting and backpressure.
6. For hot reads, consider caching consistent with the freshness contract.
7. For hot writes, revisit partitioning, bucketing, batching, and invariants.
8. Avoid raising concurrency to mask throttling.
9. Track business errors/unknown outcomes and preserve write safety.
10. Verify post-fix: attempts/request, throttles, p99, and source capacity.

The root cause may be **key distribution**, while the retry storm acts as the amplifier—both must be addressed.

## 54. Observability Workflow When Rolling Out NoSQL Changes

Before changing a driver, index, schema, cache, or pool:

- Capture a 24-hour baseline or representative load windows (depending on traffic).
- Identify operations, regions, tenant tiers, and SLOs to protect.
- Track p50/p95/p99, errors, retry amplification, and pool wait.
- Measure query execution, index scans, hot partitions, and OS signals.
- Annotate the deployment/version on dashboards.
- Roll out a canary to a representative traffic slice.
- Observe across warm-up, peak, and background job windows as appropriate.
- Prepare rollback if business outcomes or performance regress.
- Compare metrics under **equivalent request mix and capacity**.
- Never declare improvement from a better median while p99 worsens.

Use before/after trace exemplars to see which layer saved time. If a new driver version increases connection churn, looking solely at DB server p99 can miss the regression.

## 55. Hands-On Exercise A — Decomposing the Latency Budget

An API `GET /products/{id}` has this trace:

~~~text
Total request:              620 ms
Application queue:           30 ms
Driver pool acquire:        380 ms
DB round trip:               28 ms
Retry backoff:              150 ms
Decode/serialize:            22 ms
Other routing/network:       10 ms
~~~

Tasks:

1. Check whether the segments sum to the total in the example.
2. Which phase accounts for most of the duration?
3. Does a DB server service time of 14 ms change the conclusion?
4. Which pool metrics must be collected to verify?
5. If pool active=max, could the cause be an undersized pool or slow DB holders?
6. What is the risk of doubling pool max?
7. If retries are caused by throttling, will enlarging the pool help?
8. Draw a trace span tree for this request.
9. Propose two mitigations that do not increase DB overload.
10. Define an SLI and a post-change canary check.

## 56. Hands-On Exercise B — Distinguishing CPU, Disk, and GC

Given hypothetical data:

| Signal | Normal value | During incident |
|---|---:|---:|
| API GET p99 | 90 ms | 900 ms |
| DB average CPU | 43% | 48% |
| DB disk await | 4 ms | 110 ms |
| Compaction pending | 2 | 850 |
| DB heap used | 65% | 68% |
| DB GC pause p99 | 12 ms | 14 ms |
| Server read latency p99 | 24 ms | 700 ms |

Requirements:

1. Which layer shows the clearest abnormal signal?
2. Why is average CPU insufficient to rule out a bottleneck?
3. In this table, is GC the primary hypothesis? Why?
4. How does pending compaction relate to disk latency?
5. Which tables/partitions should be investigated first?
6. How could running a concurrent backup affect things?
7. Should you immediately enlarge all thread pools?
8. Propose a safe load-shedding step to verify.
9. Choose 5 metrics to monitor after mitigation.
10. If p99 recovers when report scans are paused, how far does that prove causality?

## 57. Hands-On Exercise C — Retry Storms and Unknown Write Outcomes

Data:

~~~text
Business reservation rate:         400 intents/s
Driver physical write attempts:    950 attempts/s
Timeout after send:                 8% of intents
Conditional conflicts:             15% of intents
Success responses:                 70% of intents
Remaining outcomes:                unknown / other
~~~

Tasks:

1. Compute attempt amplification.
2. Why can't physical attempts be used to count granted reservations?
3. Is a conditional conflict an outage?
4. Does a timeout after send guarantee the write failed?
5. Which intent should carry the idempotency key?
6. When the client retries with the same key, what outcome must the server return?
7. Choose metrics to classify accepted/rejected/unknown.
8. If the driver retries three times and the app also retries three times, how can attempts multiply?
9. What alert is needed when retries and throttling rise simultaneously?
10. What load test proves p99 improved without overselling?

## 58. Hands-On Exercise D — Designing a Four-Layer Dashboard

You own a cached, multi-region NoSQL lookup API. Design a dashboard containing:

1. Request rate by route template and region.
2. API p95/p99 and error-budget burn.
3. Business outcomes (accepted/rejected/unknown).
4. L1/L2 cache hit/miss and data age.
5. Driver pool utilization/wait p99.
6. Driver retry amplification and error classes.
7. DB server query p99/scan amplification.
8. Node/shard QPS/CPU skew.
9. Replication lag/quorum health.
10. Disk I/O, memory/GC, and network errors.
11. Background compaction/backfill annotations.
12. Representative slow traces/logs.

For each panel, specify **unit, metric type, aggregation window, allowed labels, and action when abnormal**. Identify three high-cardinality labels to avoid and explain how to use traces/logs instead.

## 59. Common Misconceptions

| Misconception | Why it is wrong | Right approach |
|---|---|---|
| "Low CPU means the database isn't slow" | I/O, locks, hot shards, or queues can bottleneck | Inspect USE and per-node distributions |
| "10 ms DB command means API must be ~10 ms" | App/driver/network/retries add latency | Trace end-to-end |
| "Low average latency means users are fine" | Tail p95/p99 can be terrible | Histograms and SLOs |
| "Averaging per-pod p99 gives total p99" | Quantiles do not average linearly | Merge compatible histograms/sketches |
| "HTTP 200 means business transaction succeeded" | Business outcome differs from transport | Track accepted/rejected/unknown |
| "Timeout means write failed" | Write may have committed | Idempotency/outcome reconciliation |
| "Enlarging the pool always raises throughput" | Can push overload onto the server | Measure active/wait + source capacity |
| "Driver retries fix every error" | Can amplify overload or duplicate effects | Retry budgets, idempotency |
| "Server latency equals SDK round-trip" | Pool, network, decode differ | Separate timers |
| "All errors should be summed together" | CAS rejection differs from node unavailable | Error taxonomy |
| "Few returned rows means a cheap query" | May scan millions of rows | Plan/scan amplification |
| "Cluster average CPU describes hotspots" | One shard can be saturated | Per-node/partition metrics |
| "Low replica lag guarantees consistency" | Routing/read policies vary | Consistency contract + validation |
| "Normal host CPU means pods aren't throttled" | Containers have separate CPU quotas | Cgroup throttling |
| "High memory RSS is always a leak" | Page cache/mmap/caches are normal | Working set, reclaim, OOM |
| "High GC count always causes bad p99" | Pause duration is what hurts | GC pause histogram |
| "Low disk throughput means disk isn't bottlenecked" | Latency/IOPS/queues can limit | Disk await and pending I/O |
| "A metric label per order helps debugging" | Explodes cardinality and leaks data | Template labels + trace IDs |
| "Sampled traces can replace aggregate metrics" | Rare errors get missed | Metrics for rates, traces for examples |
| "Managed databases always expose OS metrics" | Providers restrict host telemetry | Use SDK/provider metrics |
| "A dashboard full of charts is enough" | Lacks correlation and actionability | SLI → driver → server → OS |
| "Alert on every metric crossing a threshold" | Page storms, lack of priority | SLO/burn-rate + runbooks |
| "Raising timeouts fixes slowness" | Only holds resources longer | Find bottleneck and overload guard |
| "Post-deploy p99 change must be the deploy" | Traffic or background jobs may differ | Controls, scope, timeline |
| "Reading a replica is always as fresh as source" | Can be eventual/lagging | Watermarks/versions/consistency |
| "High cache hit rate means a healthy system" | Miss tail or stale data can break SLIs | End-to-end latency/correctness |

## 60. Self-Check Questions

1. Why measure from application to OS instead of watching only DB CPU?
2. What are the four observability layers in this lesson?
3. How does an SLI differ from an SLO?
4. What kinds of questions do RED and USE answer?
5. How do counters, gauges, and histograms differ?
6. Why shouldn't you take the mean of per-pod p99 values?
7. Distinguish server execution from driver round-trip.
8. Can a pool acquire timeout happen before the server ever receives the request?
9. What is retry amplification?
10. When a write times out after send, what might the business outcome be?
11. How can one logical operation create multiple physical attempts?
12. How does driver topology selection affect latency?
13. What is a hot partition?
14. Why can cluster average CPU hide a hot shard?
15. What should index scan amplification measure?
16. Why doesn't 20 returned rows prove a query was cheap?
17. How does replication lag relate to read-your-writes?
18. How can a compaction backlog drive up read p99?
19. Do OS page cache and heap mean the same thing?
20. How can JVM GC pauses explain API p99?
21. How do disk IOPS, throughput, and await differ?
22. Which metrics should TCP retransmissions be paired with?
23. Why can a container throttle when host CPU is low?
24. How can autoscaling app pods overload the DB?
25. What telemetry might a managed service omit?
26. How do the MongoDB profiler and driver pool metrics complement each other?
27. What kind of latency can Cassandra tombstone scans cause?
28. How does DynamoDB consumed capacity differ from logical request count?
29. How does Redis eviction differ from TTL expiration?
30. How do search indexing and refresh affect read model freshness?
31. What is metric label cardinality and why is it dangerous?
32. Should `orderId` and access tokens be put into metrics?
33. What information does distributed tracing provide that metrics do not?
34. Why shouldn't you rely solely on sampled traces to count error rates?
35. Which spans should a slow-request trace contain?
36. How do Prometheus histogram buckets serve p99 calculation?
37. What should you do when clocks between server and app are skewed?
38. How does an SLO alert differ from a CPU threshold alert?
39. Why annotate deploys, backups, and replays on dashboards?
40. What conditions prove a problem was fixed rather than just shifting the bottleneck?

## 61. Summary: Observing the Same Request Across Four Layers

**Effective NoSQL observability means connecting user-facing symptoms to application wait times, how the driver selects and sends commands, the actual work on the server, and underlying OS resources.** No single chart explains every incident.

Diagnostic workflow:

~~~text
1. Identify affected operation, region, and user-visible SLO.
2. Measure rate, errors, p50/p95/p99, and business outcomes.
3. Isolate app queues, cache hit/miss, and runtime pauses.
4. Isolate driver pool wait, topology wait, retries, and round-trip.
5. Inspect server query service time, scan/index cost, and hot shards.
6. Check replication, consistency, and background jobs.
7. Check per-core CPU/cgroup throttling, memory/GC, and disk/network.
8. Locate supporting traces/logs in the same time window.
9. Form testable hypotheses; avoid changing multiple things at once.
10. Mitigate safely for business correctness and source capacity.
11. Re-measure under equivalent workload and verify p99/outcomes.
12. Update dashboards, alerts, metric taxonomy, and runbooks.
~~~

The key takeaway is that **user latency is not identical to server command latency**, and **average CPU does not replace saturation, queue, I/O, or hot-partition distribution signals**. Measuring across the right boundaries lets operators pinpoint whether an issue lives in the application, driver, database, or OS—and choose evidence-based fixes instead of guesses.








