# Predicting Traffic Bursts, Data Skew, and Scaling Needs

A NoSQL system can run blazingly fast when tested with a few thousand documents, yet slow down dramatically during a product launch, bulk import, onboarding of a huge customer, or when a single record gets hammered continuously. The root cause is not necessarily that **the total record count grew too large**. The bottleneck may lie in **access timing**, **key distribution**, **query shape**, **a single partition’s throughput limit**, or **how the application handles demand exceeding current capacity**.

To predict scaling needs, answer three interconnected questions:

1. **How will workload change over time?** How do averages, brief spikes, sustained peaks, growth trends, and background loads differ?
2. **Where will workload and data concentrate?** Can one tenant, user, product, partition key, or time window absorb most accesses?
3. **When demand exceeds current capacity, what will the system do?** Which component scales, which work gets throttled or queued, and what latency or availability degradation is acceptable?

In this lesson, **data skew** encompasses both uneven storage distribution and **uneven access distribution (access skew)**. Examples use document and partition/shard models common in NoSQL. Specific mechanics vary across MongoDB, DynamoDB, Cassandra, Redis, and other engines; never copy partitioning, transaction, consistency, or autoscaling policies verbatim from one product to another.

## 1. Why Average Load Commonly Misleads Designers

Suppose a service logs **8,640,000 API requests per day**.

The daily average load is:

\[
\frac{8,640,000}{24 \times 60 \times 60} = 100\ \text{requests/second}
\]

If the design sizes solely for 100 requests/second, a peak hour with a 15× multiplier will overwhelm the system even though total daily traffic matches projections.

Multiple workload shapes can coexist within a single day:

| Workload Shape | Example | Design Consequence |
|---|---|---|
| **Steady** | Relatively uniform traffic | Easy to measure and provision resources |
| **Periodic** | Business hours, weekends, settlement cutoffs | Predictable or schedulable capacity prep |
| **Burst / spike** | Flash sales, push notifications, synchronized user logins | Short peaks can exceed instantaneous admission capacity |
| **Ramp** | Climbing from 100 to 1,000 req/s over 30 minutes | Gives scaling mechanisms time to react |
| **Sustained** | Promotional campaign lasting several hours | Queues cannot save you if arrival rate persistently exceeds processing rate |
| **Background** | Backfills, syncs, batches, index builds, backups | Competes for CPU, I/O, memory, and bandwidth with user traffic |
| **Skewed** | One tenant or SKU receives 40% of traffic | A few hot partitions/keys overload while other resources sit idle |

Good forecasting inspects at least **day, hour, minute, and second** windows depending on how fast the service must react. Hourly averages can hide a 5-second burst severe enough to exhaust connection pools or spike queue depths.

### Short Spikes Differ from Sustained Peaks

A burst of **2,000 requests/second for 10 seconds** generates 20,000 requests. If the system processes 1,000 requests/second, the temporary excess is roughly 10,000 requests; buffering or controlled load shedding may handle it.

Conversely, **2,000 requests/second for 30 minutes** equals 3.6 million requests. If processing capacity is only 1,000 requests/second, unserved requests pile up by another 1.8 million over that span. You cannot rely on a small queue to “wait out the peak” without sustainable processing capacity and sensible queue caps.

## 2. Measuring the Right Dimensions of NoSQL Workload

Knowing “1,000 requests/second” is not enough to size database capacity. One request might hit cache and skip the DB; another might issue multiple reads, writes, index updates, and aggregation queries.

| Dimension | What Must Be Known? | Why It Matters |
|---|---|---|
| **API RPS / TPS** | Incoming requests per second, broken down by endpoint | Captures pressure at the application layer |
| **DB operations/s** | Reads, writes, updates, queries per second | Closer to real load hitting storage |
| **Operation type** | Point lookup, range scan, aggregate, bulk write, transaction | Per-operation costs vary drastically |
| **Data size** | Average document, p95/p99, returned payload, indexes | Affects I/O, bandwidth, cache fit, and disk capacity |
| **Key distribution** | Requests per tenant, product, partition key | Exposes hot keys / hot partitions |
| **Freshness needs** | Are caching or lagging replica reads allowed? | Determines how read load can be offloaded |
| **Latency targets** | p95/p99 and error rate of critical operations | Defines “sufficient capacity” from the user’s view |
| **Data growth rate** | Documents/day, retention, TTL, updates, deletes | Forecasts storage, indexes, and operational tasks |
| **Auxiliary load** | Imports, replication, snapshots, restores, index builds | Prevents sizing solely around primary traffic |

Distinguish **API RPS**, **DB ops/sec**, and **size-weighted capacity units** metered by managed services. Reading a large document or reading at a stricter consistency level consumes different resources than a tiny point read. There is no universal conversion factor across all NoSQL engines.

## 3. Worked Example: Calculating Load from Business Requirements

Suppose an order service has these assumptions:

- 8,640,000 API requests/day, averaging **100 requests/second**.
- Projected peak is **15× average**, i.e., **1,500 requests/second**.
- During peak, **80% of requests are reads**, **20% are writes**.
- On average, each read request issues **1.4 DB read ops**; each write request issues **2 DB write ops**.
- Initially ignoring caches, retries, batches, transactions, and background jobs.

We get:

\[
R_{\text{read}}=1{,}500 \times 0.8 \times 1.4
=1{,}680\ \text{DB read ops/s}
\]

\[
R_{\text{write}}=1{,}500 \times 0.2 \times 2
=600\ \text{DB write ops/s}
\]

Thus **1,500 API RPS** can generate **2,280 DB ops/sec** under this hypothetical model. Those two numbers are not interchangeable capacity units: read vs. write cost, document size, indexes, and consistency levels must still be evaluated separately.

With retries added, failed requests may execute again. For write operations, retries lacking **idempotency** can cause duplicate orders or double charges. Therefore, never blindly multiply load estimates by a retry factor while ignoring **business correctness**.

### A Small Script to Explore Assumptions

The following Python script runs basic calculations; the numbers are illustrative lesson assumptions, not measurements of an actual NoSQL cluster.

~~~python
requests_per_day = 8_640_000
peak_multiplier = 15

read_fraction = 0.80
db_reads_per_read_request = 1.4
db_writes_per_write_request = 2.0

average_api_rps = requests_per_day / 86_400
peak_api_rps = average_api_rps * peak_multiplier

read_api_rps = peak_api_rps * read_fraction
write_api_rps = peak_api_rps * (1 - read_fraction)

db_read_ops = read_api_rps * db_reads_per_read_request
db_write_ops = write_api_rps * db_writes_per_write_request

print(f"Average API RPS: {average_api_rps:,.0f}")
print(f"Peak API RPS: {peak_api_rps:,.0f}")
print(f"DB read ops/s: {db_read_ops:,.0f}")
print(f"DB write ops/s: {db_write_ops:,.0f}")
~~~

When applying this model to a real system, measure actual operation counts per endpoint, query shape, and payload size. Cache hit ratios, read amplification, write amplification, and background jobs can shift results substantially.

## 4. Where Do Traffic Burst Forecasts Come From?

There are two groups of signals: **scheduled events** and **observable system history**.

### 4.1. Load from Business Events

Collaborate with product and operations teams on:

- Sale launch times, campaign kickoffs, voucher drops, or mass push notifications.
- Registration deadlines, reporting cutoffs, billing runs, hourly sync jobs.
- External triggers like livestreams, major partner integrations, or admissions windows.
- Number of accounts, stores, or devices expected to activate simultaneously.
- Internal jobs running post-deploy, during backfills, or initial data imports.

For example, if **60,000 devices** are scheduled to send a heartbeat **within a single minute**, heartbeat load averages nearly **1,000 events/second** before retries. If every device fires right at the top of the minute, real traffic can spike sharply into the first few seconds. Adding **jitter** to schedules flattens peaks when business semantics allow slight timing spread.

### 4.2. Load from Historical Telemetry

From historical time-series of API requests and DB operations, analyze:

1. Average load across sufficiently fine time windows.
2. Maximum peaks across 1-second, 10-second, 1-minute, and 15-minute windows relevant to your system.
3. `peak / average` ratio and how long peaks sustain.
4. Week-over-week / month-over-month growth and event-day patterns.
5. Correlations with business events: launches, batches, imports, deployments.
6. Latency, errors, and throttling before, during, and after peaks.

Historical data is foundational, yet **it cannot predict an unprecedented event on its own**. Add scenarios built from product roadmaps and growth assumptions.

### 4.3. Scenarios Instead of a Single Point Forecast

| Scenario | Simulation Assumptions | Questions to Answer |
|---|---|---|
| Baseline | Projected load with current read/write mix | Are SLOs and cost targets met? |
| Known peak | Peak hours or scheduled events | Is capacity provisioned early enough? |
| Unexpected burst | Rapid surge within seconds | How do admission control, caching, and queues respond? |
| Long-term growth | Customers/data growing over months | Are more partitions, indexes, storage, or model changes needed? |
| Skewed load | One key/tenant drives most requests | Does any individual partition overload? |
| Component loss | Node / availability zone / replica failure | Does remaining capacity still uphold service targets? |

Document the assumptions and source behind every scenario: measured telemetry, product release calendars, or engineering estimates. Never present a rough guess as a certainty.

## 5. What Is Data Skew?

A large dataset is not necessarily as dangerous as a dataset distributed poorly relative to how the system balances load.

**Storage skew** occurs when some partitions hold far more bytes or documents than the rest. **Access skew** occurs when some keys/partitions receive most queries or updates. Both types of skew can happen independently.

Examples:

- 100,000 products of similar size, yet one viral product gets 40% of views: **access skew**.
- One tenant stores 70% of cluster data even though its request rate is modest: **storage skew**.
- Events partitioned solely by current date: all of today’s events pile onto one key range: **write skew**.
- One cohort of users has profiles with multi-year history arrays: **document-size skew**.

### Many Tenants, One Massive Tenant

Suppose a service handles 1,500 requests/second across 100 active tenants. Split evenly, each tenant sends 15 requests/second. Yet if the largest tenant accounts for **40%**, that single tenant generates:

\[
1{,}500 \times 0.4 = 600\ \text{requests/second}
\]

The other 99 tenants split 900 requests/second. Reporting “100 tenants, averaging 15 requests/second/tenant” hides a tenant sending **40× the average**.

This explains why total cluster capacity can appear underutilized while one tenant’s requests suffer throttling or elevated latency.

### How Hot Key, Hot Document, and Hot Partition Differ

- **Hot key:** A logical key accessed disproportionately often.
- **Hot document / item:** A specific record receiving concentrated reads/writes.
- **Hot partition / shard:** A physical distribution unit carrying excessive work or data.

A hot document can bottleneck whatever node holds it. Yet not every hot key produces the exact same hot-partition behavior: it depends on the DBMS, caches, replication, request routers, and key mapping. Conversely, many distinct keys can still hash or map onto the same hot partition.

**Never look only at total cluster CPU.** 40% average cluster CPU can easily coincide with a single saturated node or partition.

## 6. Detecting Data Skew via Distributions and Concentration Metrics

When analyzing workload, inspect **percentiles and top contributors** rather than just counting keys.

A useful breakdown table:

| Group | Requests in 5 Minutes | Share |
|---|---:|---:|
| Tenant A | 180,000 | 40% |
| Tenant B | 90,000 | 20% |
| Tenant C | 45,000 | 10% |
| Remaining tenants | 135,000 | 30% |
| **Total** | **450,000** | **100%** |

Average traffic over 5 minutes is `450,000 / 300 = 1,500` requests/second. Yet the top three tenants account for **70%**.

Useful views include:

- **Top-K:** Which 10 keys, tenants, or query shapes consume the most resources?
- **Top-1 / Top-10 share:** What percentage of total reads/writes goes to the hottest group?
- **Per-key or per-partition p50/p95/p99:** Do a few partitions diverge far from the median?
- **Partition size:** Document count, bytes, and growth rate.
- **Key cardinality:** Are there enough distinct active values to spread load?
- **Hot-spot churn:** Does a hot key stay hot for hours or rotate rapidly across events?

Aggregate observability labels carefully. Emitting every raw `userId` or `productId` as a metric label causes **high metric cardinality** and overwhelms monitoring systems. For specific keys, use sampled logs, traces, top-K summaries, or bounded profiling tools.

## 7. Partition Keys Govern Load Distribution Capability

Distributed NoSQL engines typically rely on a **partition key / shard key** to decide data placement. This choice directly controls scalability.

Example event schema:

~~~json
{
  "eventId": "evt-00042",
  "tenantId": "tenant-A",
  "deviceId": "device-51",
  "createdAt": "2026-11-14T07:00:00Z",
  "kind": "heartbeat",
  "payload": { "batteryPercent": 86 }
}
~~~

Candidate partition keys carry trade-offs:

| Hypothetical Partition Key | Advantage | Risk to Evaluate |
|---|---|---|
| `tenantId` | Groups each tenant’s data; convenient per-tenant queries | A massive tenant creates a hot spot |
| `deviceId` | Spreads load when many devices are active | Tenant-wide queries must fan out across partitions; one hyper-active device still skews |
| `createdAt` alone | Time-range queries follow natural key order | Under range partitioning, fresh writes pile onto the newest time range |
| `tenantId + bucket` | Splits a large tenant across multiple units | Must define bucket selection, lookup, and result merging |
| Hash of an appropriate key | Spreads distinct key values evenly | Does **not** split concurrent operations targeting the exact same key |

You cannot pick the “best” key from this table alone. Evaluate **query access patterns**, the database’s partitioning engine, per-partition limits, data sizes, and query constraints.

### Hashing Cannot Cure a Single Hot Key

Suppose every request updates one document:

~~~json
{ "_id": "stock:SKU-42", "available": 1250 }
~~~

Hashing `"stock:SKU-42"` always yields the exact same hash value. Even distribution across **many distinct keys** does not turn one single key into multiple keys. If 500 requests/second update that same document, contention on that single record becomes the bottleneck.

In MongoDB, an example conditional inventory update:

~~~javascript
db.stock.updateOne(
  { _id: "stock:SKU-42", available: { $gte: 1 } },
  { $inc: { available: -1 } }
);
~~~

This checks the precondition and updates **a single document** atomically. It prevents one race condition during stock deduction, yet does not solve single-document write throughput limits, client timeouts after execution, or multi-document consistency. Those require separate strategies such as idempotency and DBMS-appropriate transactions.

### When to Consider Bucketing?

A view counter can be split into multiple buckets, such as `views:SKU-42:0` through `views:SKU-42:15`. Increments spread across buckets; reads sum them to compute the total.

Trade-offs:

- Increments distribute more evenly when buckets are well-chosen and well-placed.
- Reading totals takes extra operations or requires a precomputed aggregate.
- More buckets increase storage, index, and operational overhead.
- Freshly written increments may lag behind summaries if aggregated asynchronously.

This works well for **counters or analytics with tolerable staleness**. For inventory, balances, or states enforcing strict invariants, you cannot arbitrarily split across buckets without redesigning reservation and reconciliation mechanics.

## 8. Read-Heavy vs. Write-Heavy Hot Spots Need Different Solutions

A “hot” system can run hot on either side.

### Heavy Read Load

Suppose an article goes viral and receives 10,000 views in one minute. If content changes infrequently and slight staleness is acceptable, caching drastically cuts DB read load.

Techniques:

- **Key-based caching** with appropriate TTLs to avoid querying the document on every view.
- **CDN or edge caching** for cacheable public content.
- **Precomputation / materialized views** for read-heavy reports or summaries.
- **Request coalescing / single-flight** so concurrent requests for the same missed key trigger only one origin fetch.
- **TTL jitter** to prevent many cached entries from expiring simultaneously.

Yet caching introduces new questions: how stale may data be, how is cache updated or invalidated, and what happens if the cache fails or flushes?

A **cache stampede** happens when thousands of concurrent requests suffer a cache miss and hit the DB simultaneously. Thus, a high normal cache hit ratio does not guarantee safety during cold starts or mass expirations.

### Heavy Write Load

Writes typically incur more overhead than a bare insert:

- Writing primary data, updating indexes, and writing WAL/journals per DB mechanics.
- Replicating data to replicas or remote regions depending on configuration.
- Evaluating conditional updates, write conflicts, and transactions.
- Syncing events, change streams, materialized views, or search indexes.

For events, telemetry, or bulk writes, options include **batch writes**, splitting write streams across suitable partitions, bounded queues, retention/TTL policies, and asynchronous processing where business permits.

For contended updates on a single business-critical item, evaluate **keyed coordination**, **optimistic concurrency**, **conditional writes**, or **transactions**, rather than scaling concurrent writers blindly.

## 9. Forecasting Storage Capacity and Growth Rate

Growth is not only requests/second. A cluster still serving fast queries can run out of disk space or see backup/restore times balloon as data accumulates.

Suppose an application stores **500,000 new documents per day**, averaging **2 KiB/document**, retained for 30 days.

Raw data estimate:

\[
500{,}000 \times 2\ \text{KiB/day}
\approx 0.95\ \text{GiB/day}
\]

\[
0.95 \times 30 \approx 28.6\ \text{GiB}
\]

Keeping **3 physical replicas** under a hypothetical replication model brings raw replicated volume close to **85.8 GiB** before counting indexes, metadata, logs, free-space headroom, compression, backups, and engine-specific overhead.

Factors to measure separately:

| Factor | Impact |
|---|---|
| **Indexes** | Increases storage size and write overhead, sometimes substantially |
| **Replication** | Requires extra storage and network bandwidth depending on config |
| **Compression** | Can shrink physical bytes stored depending on data entropy |
| **Updates & deletes** | Can generate log overhead, compaction work, or fragmentation before space reclaims |
| **TTL / retention** | Caps long-term growth, though deletion sweeps also consume resources |
| **Backups / snapshots** | Must account for duration, storage region, cost, and restore speed |
| **Outlier records** | A few huge documents can skew averages and spike memory/network load |

When sizing for growth, never compare only raw data size against disk capacity. Size the **working set**: do frequently accessed documents and indexes fit in RAM/cache, and how dramatically does I/O shift once the working set spills out of cache?

## 10. Estimating Processing Capacity and Latency

Having “enough capacity” means more than matching request counts; the system must uphold latency and reliability targets.

Example service objectives:

- Read API p95 under 200 ms.
- Write operation p99 under 500 ms.
- Error rate below an agreed threshold within the measurement window.
- Zero loss of acknowledged events.
- Under overload, fail explicitly rather than hanging requests indefinitely.

These figures **merely illustrate how to phrase SLOs**; concrete targets must come from business requirements and measurements.

### Relationship Between Throughput, Time, and Active Concurrency

Little’s Law for steady-state systems meeting its assumptions:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of items in the system.
- `\lambda` is the average arrival/completion rate in steady state.
- `W` is the average time a task spends in the system.

With 1,500 requests/second and 80 ms average processing time:

\[
L = 1{,}500 \times 0.08 = 120
\]

Roughly **120 average concurrent requests** are in progress if steady-state assumptions hold. This is neither a fixed connection-pool size nor a p99 bound. Queue waits, multiple DB round-trips, pool contention, and tail latency can push concurrency far higher.

When arrival rate exceeds sustainable processing rate, queues grow over time. At that point, plugging past average latency into a steady-state formula fails to capture the growing backlog.

## 11. How Much Burst Can Queues Absorb?

A queue is a **tool for decoupling request intake from request processing**—it creates zero extra database throughput.

Suppose:

- Producers emit **800 events/second**.
- Consumers plus DB sustainably process **500 events/second**.
- The burst lasts **60 seconds**.

Backlog grows by roughly:

\[
(800 - 500) \times 60 = 18{,}000\ \text{events}
\]

After the burst, if arrival rate drops to **300 events/second** while consumers keep processing 500 events/second, backlog drains at 200 events/second. Draining takes roughly:

\[
18{,}000 / 200 = 90\ \text{seconds}
\]

to clear the backlog **in a simplified model**, ignoring retries, poison messages, and extra delays.

Therefore, design:

- **Caps on queue depth, message age, and processing deadlines**.
- **Backpressure** when producers outpace intake capacity.
- **Bounded retries with exponential backoff and jitter**.
- **Idempotency** for consumers that may receive duplicate deliveries.
- **Dead-letter queues or quarantine zones** for messages failing past retry policies.
- **Priority policies** so critical flows are not blocked behind low-priority batch work.

Never offload an operation needing immediate confirmation onto an async queue while replying to callers as if processing already completed. Distinguish **accepted** from **completed** in APIs and UX.

## 12. Scaling the System: Where to Add Resources?

Distributed NoSQL offers multiple scaling levers, each addressing a different bottleneck.

| Scaling Approach | Helps When | Does Not Automatically Solve |
|---|---|---|
| **Vertical scaling** (more CPU/RAM/I/O) | Nodes lack compute, memory, or I/O headroom | Software locks and logical hotspots remain |
| **Horizontal scaling** (more nodes/partitions) | Data, keys, and work distribute evenly | A single hot key, poor queries, or serialized writes on one document |
| **Read replicas / caches** | Read load is cacheable or safe to serve from replicas | Primary write load; strict consistency constraints |
| **Shard / partition redesign** | Skew comes from poor key distribution | Business invariants requiring atomic updates on one logical resource |
| **Query & index tuning** | Each request consumes excessive I/O/CPU | Unbounded traffic growth or inherently mandatory business work |
| **Batching & async processing** | Work tolerates delay, grouping, or scheduling | Sustainable throughput staying below sustained arrival rate |
| **Load shedding / prioritization** | Service needs protection from overload | Adds zero capacity; requires accepting slowed/rejected low-priority work |

**Replication is not write sharding.** Replicas improve availability and serve eligible reads depending on consistency settings, yet writes typically pass through coordination mechanisms; adding replicas can even raise synchronization cost.

**Adding shards does not automatically fix bad queries.** A broad scan can turn into scatter-gather queries across many shards, increasing fan-out and merge overhead. Evaluate p95/p99, scatter-gather counts, documents scanned vs. returned, and per-node load together.

### Autoscaling Has Lag and Limits

Autoscaling takes time to sample metrics, provision nodes, warm caches, rebalance partitions, and shift traffic. Consequently, a jump from 100 to 5,000 requests/second within two seconds will rarely be saved in time by reactive autoscaling.

A solid plan usually combines:

- **Headroom** for expected short-term fluctuations.
- **Pre-scaling** ahead of scheduled events where supported.
- **Autoscaling** for gradual growth trends and sustained peaks.
- **Rate limiting / backpressure** to protect components that cannot scale instantaneously.
- **Hot-spot management**, because aggregate cluster capacity says nothing about individual partitions.

When managed services impose limits, identify **caps per account, table/collection, node, partition, and operation**; exact names and limits vary by service, tier, and time.

## 13. Preserving Correctness Under Overload

Load-shedding tactics can achieve impressive throughput yet corrupt business data if misapplied.

### Ordering and Inventory

For a fast-selling SKU, you cannot simply cache stock counts and decrement locally in each app instance. Instances would simultaneously believe stock remains and over-create orders.

Options depending on DB and requirements:

- **Conditional atomic updates** on a single document for eligible operations.
- **Optimistic concurrency** with version numbers and bounded retries.
- **Reservations / holds** with explicit TTLs and states.
- **Transactions** when invariants span documents and the DB meets guarantees.
- **Keyed queues / serialization** when operations on one logical entity must serialize.

Every choice trades off throughput, latency, operational complexity, and consistency models. Never trade inventory accuracy for extra throughput without explicit business approval.

### Events and Telemetry Ingestion

For telemetry suited to async intake, returning `202 Accepted` once durably enqueued is valid if the API contract defines that meaning. Final processing happens asynchronously. If zero event loss after acknowledgment is required, define **durable intake points**, retries, and recovery policies.

### Fair Per-Tenant Rate Limiting

When one tenant drives most load, global rate limits punish smaller tenants unfairly. **Per-tenant rate limiting** or weighted quotas allocate capacity more fairly. Policies should still account for service tiers, business criticality, burst allowances, and non-deferrable actions.

HTTP APIs can return `429 Too Many Requests` or `503 Service Unavailable` depending on semantics; clients need backoff/jitter retry policies with strict caps. For write requests, idempotency keys or equivalent mechanisms mitigate duplicate-execution risk.

## 14. Load Testing Must Reproduce Both Skew and Bursts

A load test at 1,000 requests/second with uniformly random keys may report “PASS.” Yet production might send 60% of requests to one tenant, hammer the trailing time shard with writes, or suffer cold caches right after a deploy.

To validate scaling needs properly, run a **scenario matrix**:

| Scenario | Traffic Pattern | What to Observe |
|---|---|---|
| Baseline | Steady rate, realistic read/write mix | Latency, errors, resource use, cost |
| Ramp | Stepwise load increases held long enough | Exact point where SLOs first break |
| Spike | Sudden surge followed by drop-off | Throttling, queuing, recovery |
| Soak | Sustained high load for many hours | Memory leaks, compaction, latency drift |
| Skew | 40–70% of requests hitting a small key set | Hottest partition, contention, retries |
| Cold cache | Mass cache misses | Surge hitting DB, recovery duration |
| Background overlap | Concurrent batch/backup/index jobs plus traffic | I/O and CPU contention |
| Failure under load | Controlled node/replica loss or network degradation | Continuity and failover latency |

The 40–70% skew figure is a **stress assumption**; real tests should reflect observed skew or projected risk. Run heavy load tests only in authorized environments and windows, using synthetic or properly sanitized data.

### What Must Be Simulated?

- Realistic document sizes, including rare large outliers.
- Read/write mix and key query shapes, including fan-out and aggregations.
- Active key counts; uniform, skewed, and time-clustered distributions.
- Client think times, concurrency, deadlines, and retries.
- Warm/cold caches, evictions, and cache flushes.
- Indexes, replicas, consistency levels, retention, and background batches matching target production.

**Never judge solely by successful request count.** Inspect p95/p99, timeout rates, queue depths, message ages, per-partition throttling, and post-peak recovery.

## 15. Dashboards and Alerts to Know When to Scale

A useful dashboard tracks more than “CPU” and “disk.” Combine user-experience signals, real workload metrics, and internal distribution.

| Signal Group | Metrics to Track | Interpretation |
|---|---|---|
| Experience | Endpoint p50/p95/p99 latency, timeouts, errors | Are users currently impacted? |
| Traffic | API RPS, DB reads/writes, payload size, growth rate | Which dimension is driving pressure? |
| Capacity | CPU, memory, disk IOPS, network, connection pools | Which resource nears saturation? |
| Partitions | Throughput per partition, hottest keys, throttles, bytes/partition | Is skew hidden behind cluster averages? |
| Queries | Query latency, scanned/returned ratio, index hits, slow queries | Are expensive queries or missing indexes present? |
| Cache | Hit/miss rates, evictions, origin fallback load, stampedes | Is the cache truly absorbing load? |
| Async | Queue depth, oldest message age, consumer lag, retries, DLQ | Is backlog growing or draining? |
| Replication | Replication lag, node health, failovers | Are availability or read freshness impacted? |
| Cost | Storage, capacity, network, backup, and index costs | Is scaling financially sustainable? |

Example SLO-oriented alert:

> Over 5 minutes, write API p99 breaches target **while** DB throttling rate rises; immediately inspect per-partition write distribution and backlog depth.

Thresholds, evaluation windows, and urgency levels should be calibrated against historical telemetry and SLOs; a single metric like 70% CPU does not prove overload on its own. Likewise, a p99 spike can stem from GC pauses, networking, or downstream services rather than storage.

A dashboard combining **time series** and **hot keys** answers the vital question: “Is the system slow right now because overall traffic grew, because one tenant is overheating, or because an unusually expensive query appeared?”

## 16. Scenario-Based Capacity Planning Workflow

Suppose the product team announces a promotional sale this Friday. Walk through this decision chain:

~~~mermaid
flowchart TD
    A["Events, growth, and SLOs"] --> B["Estimate peak RPS, read/write mix, sizes"]
    B --> C["Key/tenant/partition distribution, peak hours"]
    C --> D["Reproduce with burst + skew load tests"]
    D --> E{"Observed bottleneck?"}
    E -->|"Query / index"| F["Optimize queries and data layout"]
    E -->|"Hot key / partition"| G["Redesign distribution or per-key coordination"]
    E -->|"Total capacity"| H["Scale nodes/partitions, provision capacity"]
    E -->|"Fast incoming bursts"| I["Cache, bounded queues, admission control"]
    F --> J["Re-measure SLOs, risks, cost"]
    G --> J
    H --> J
    I --> J
~~~

### Step 1 — Capture a Demand Profile, Not Just Peak RPS

Sample projected profile:

~~~yaml
scenario: friday-promotion
traffic:
  apiAverageRps: 100
  apiPeakRps: 1500
  peakDurationMinutes: 20
  readFraction: 0.80
  writeFraction: 0.20
skew:
  topTenantShare: 0.40
  hottestSkuShareOfWrites: 0.30
data:
  averageDocumentKiB: 2
  newDocumentsPerDay: 500000
  retentionDays: 30
serviceObjectives:
  readP95Milliseconds: 200
  writeP99Milliseconds: 500
assumptions:
  - "These are hypothetical figures for planning"
  - "Must re-measure operation cost, cache hits, and per-partition limits"
~~~

Here `hottestSkuShareOfWrites: 0.30` means **30% of write requests target one SKU**, not 30% of all traffic. At 1,500 API RPS with 20% writes, write rate is 300/sec; roughly **90 write requests/sec** could hit that SKU if that ratio holds at the API layer. That is an indicator to inspect per-key bottlenecks—not a guarantee that one partition handles exactly 90 DB operations/sec.

### Step 2 — Measure Real Request Paths

Trace which endpoints touch which collections, how many DB operations occur, which indexes are used, and how long each step takes. Include cart updates, promo-code checks, stock deductions, order creation, event publishing, and post-processing.

### Step 3 — Check Real Key Distribution

Measure requests by SKU/tenant/query shape, active key counts, and per-partition load. Know whether **one single item** gets hammered repeatedly or **many items** merely co-locate on one partition.

### Step 4 — Pick Mitigations Matched to the Bottleneck

If product reads spike, use caching plus stampede protection. If stock deductions concentrate on one SKU, assess atomic-update throughput limits and design reservations/idempotency. If total storage or partition counts fall short, plan physical scaling. If background imports contend for resources, reschedule or throttle batch jobs.

### Step 5 — Define Overload Behavior Beyond Forecasts

Even after scaling, specify:

- Which low-priority requests can be degraded or rejected?
- May clients retry, and for how long?
- Which requests count as completed vs. merely accepted?
- When the DB slows down, does the system stop stuffing unlimited work into queues?
- Are core checkout operations prioritized over reporting or analytics?

### Step 6 — Rehearse and Monitor Post-Event

Run spike and skew tests in staging and watch recovery. During the live event, track metrics with runbooks ready to adjust capacity, throttle batches, disable non-essential features, or slow producers per service goals.

## 17. Common Misconceptions That Cause Bad Designs

**“Average load is 100 RPS, so provisioning 200 RPS is plenty.”** Forecasts must account for short spikes, sustained peaks, shifting traffic mixes, and scheduled events. Headroom multipliers must reflect real data and scaling reaction times.

**“Cluster CPU is at 50%, so it cannot be overloaded.”** A single partition, node, logical lock, connection pool, or hot-document update can saturate long before cluster-wide CPU.

**“Hashing the shard key eliminates skew.”** Hashing distributes **distinct key values**; it cannot split a continuously updated single logical key if all writes target that same key.

**“Just add replicas to make writes faster.”** Replication serves availability and eligible read scaling; write throughput depends on the database’s write/consensus architecture.

**“Queues absorb any amount of traffic.”** Queues only defer work. If arrival rate exceeds processing capacity for too long, backlogs and wait times grow unboundedly without load shedding.

**“We have autoscaling, so we need no reserved headroom.”** Autoscaling takes time, faces quota caps, and cannot cure hot keys. Instant bursts need admission control, caching, and rate limits.

**“Longer cache TTLs are always better.”** Longer caching cuts reads yet exposes stale data. Correctness for inventory, quotas, and transaction states requires separate care.

**“Uniform-key load tests match production.”** Production traffic usually exhibits heavy tails, large top tenants, viral items, and temporal spikes. Skew-free tests overestimate scaling headroom.

**“Scaling is just bumping one config number.”** Adding nodes while keeping full scans, bad partition keys, or unthrottled batches may simply raise your bill.

## 18. Thought Exercises and Reasoning

### Scenario A — Event Burst Builds a Queue Backlog

An event stream receives 1,200 messages/second for 3 minutes. Consumers sustainably process 900 messages/second. After 3 minutes, arrival drops to 600 messages/second while consumers keep processing 900 messages/second.

**Question:** How big does the backlog grow during the burst, and how long does draining take afterward (ignoring failed messages and retries)?

**Reasoning Hint:**

\[
(1{,}200-900)\times(3\times60)=54{,}000\ \text{messages}
\]

After the burst, net drain rate is `900 - 600 = 300` messages/second, so ideal drain time is:

\[
54{,}000 / 300 = 180\ \text{seconds}
\]

That is an extra **3 minutes**. In practice, leave margin for retries, DB limits, oversized messages, and throughput variance.

### Scenario B — Aggregate Throughput Is Ample, Yet One SKU Crawls

A cluster benchmarks at thousands of updates/second across **independent keys**. During a flash sale, 60% of stock deductions target a single SKU and latency spikes sharply.

**Question:** Should you add nodes first or re-examine how inventory is modeled?

**Reasoning Hint:** First measure operations on the hot item/partition, update contention, and retry behavior. If most traffic contends over one strongly invariant state, adding nodes will not split that item automatically. Choose per-SKU write coordination, reservation mechanics, or sensible rate limits before concluding topology must change.

### Scenario C — Data Grows Steadily, Yet Latency Spikes Only at Month-End

Document count grows 2% weekly, while report-query p99 shoots up on the last day of every month.

**Question:** Is this definitely a missing-shard problem?

**Reasoning Hint:** Not enough evidence yet. Reporting queries might scan huge ranges, billing jobs might contend for I/O, a few tenants might hold massive data, or the working set might spill out of cache. Measure query shapes, indexes, scanned/returned ratios, partition skew, and background load during the exact incident window before deciding how to scale.

## 19. Practical Decision Framework for Real NoSQL Systems

Whenever you receive a mandate like “must handle 10× load,” convert it into a measurable contract:

1. **10× of what?** API requests, DB operations, concurrent active keys, or data volume?
2. **Sustained for how long?** Seconds, 15 minutes, a day, or long-term growth?
3. **Where does load land?** Uniformly spread, top tenants, top SKUs, hot documents, or newest time ranges?
4. **What are read/write constraints?** Can requests use caches, wait in queues, or tolerate stale reads?
5. **Which quality targets must hold?** p95/p99, error rates, consistency, zero data loss, recovery times?
6. **What is the real bottleneck?** Queries, indexes, partitions, raw capacity, connections, network, background jobs, or business locks?
7. **Which fix addresses the root cause?** Query tuning, partition-key redesign, rate limiting, work splitting, caching, pre-scaling, or adding nodes?
8. **How is it proven?** Load tests reproducing bursts, skew, cold caches, and overload behavior.

The central lesson is that **NoSQL capacity forecasting must examine both volume and work distribution**. Evenly spread 1,500 requests/second is a completely different engineering problem from 1,500 requests/second hammering one tenant or one document. Burst forecasting tells you *when and how much*; skew analysis tells you *where*; and scaling design makes sense only once you know *which bottleneck must change and which invariants must remain intact*.
