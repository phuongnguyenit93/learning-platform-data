# YCSB or Other Tools and Limits of Representing Real Business Workloads

A Java engineering team wants to choose a NoSQL database for an order service. They run a benchmark with one million small documents, 95% `read` and 5% `update`, and observe System A achieving 80,000 operations/second while System B reaches 60,000 operations/second. The team concludes System A will handle checkout better. In production, however, checkout also checks inventory, creates an order, executes conditional updates, saves an idempotency key, emits an outbox event, and verifies payment state. Traffic also concentrates on a few "hot" SKUs, order documents grow over time, tenants vary widely in size, and the system must meet p99 latency during peak hours.

**Choosing System A from a single headline benchmark number is insufficient.** Measuring 95% GET over uniformly distributed data can be useful for evaluating a read path. Yet it does not represent multi-record transactions, write contention, secondary indexes, CDC lag, backpressure, intentional business rejections, or the API sequence of checkout.

Within the **Performance and Benchmarking** chapter of the **NoSQL Database** module, this lesson introduces **YCSB (Yahoo! Cloud Serving Benchmark)** and complementary tools; guides how to scope a benchmark, generate workloads, measure throughput/latency/tail/errors, design repeatable experiments, and bridge from synthetic operations to **meaningful business behavior**. The focus is understanding **what a measurement proves**, **what it does not prove**, and **what additional steps are needed before making architectural decisions**.

> **Principle:** A benchmark does not answer "which database is faster?" by itself. It answers a narrower question: **"With this dataset, these operations, ratios, concurrency, configuration, topology, fault model, and measurement methodology, how did the system perform?"**

## 1. Four Levels of Performance Measurement

No single tool captures every layer of a system:

| Level | What Does It Measure? | Examples | What It Does Not Prove Alone |
|---|---|---|---|
| **Microbenchmark** | Functions, serializers, algorithms, or data structures | JMH measuring JSON serialization | Network API latency |
| **Database operation benchmark** | Reads/updates/inserts/scans through a client binding | YCSB | Checkout or business transactions |
| **Service/API load test** | End-to-end requests over HTTP/gRPC | k6, Gatling, JMeter, Locust, ghz | Full user journeys and async downstream steps |
| **Business workflow test** | Multi-step flows and product invariants | Checkout, reservation, sync/replay | Any production condition outside the model |

### 1.1. A Database Benchmark Is Not an API Load Test

A YCSB client often calls the driver directly, bypassing authentication, authorization, service orchestration, caches, DTO mapping, HTTP, rate limiters, and downstream calls. Therefore, its numbers cannot be pasted directly onto an API endpoint.

### 1.2. An API Benchmark Can Still Miss Background Work

A `POST /orders` request may return `202 Accepted` very fast while an outbox worker falls behind for hours. Measuring only HTTP response time does not confirm business completion.

### 1.3. Verify Correctness Before Comparing Speed

A store that skips conditional updates or acknowledges writes before durable persistence can look faster. Results from **two systems enforcing different guarantees** cannot be compared side by side as identical work.

### 1.4. Benchmarks Inform Decisions—They Do Not Replace Them

Goals might include locating bottlenecks, estimating capacity, comparing features, catching regressions, or projecting cost. Test design must start from **the specific question to be decided**.

## 2. What Is YCSB?

YCSB is a framework and workload suite designed to benchmark common operations on record/key-value serving stores. Through **database bindings**, YCSB invokes a relatively uniform operation interface across different engines, enabling repeatable workloads and comparisons within a standardized scope.

~~~mermaid
flowchart LR
    CFG["Workload configuration"] --> CORE["YCSB workload/client"]
    CORE --> BIND["Database binding"]
    BIND --> DRIVER["Vendor driver"]
    DRIVER --> DB["NoSQL cluster"]
    CORE --> MET["Client measurements"]
    DB --> S["Server-side metrics"]
~~~

### 2.1. Separating Load Generation from Product Access Details

YCSB core generates requests according to operation mixes and key/value distributions. Bindings translate those requests into engine-specific APIs. Identical config files do not guarantee two bindings enforce **the exact same semantic contract** when engines differ in transactions, consistency, query models, or data types.

### 2.2. Common Core Operations

- `READ`: fetch a record/key.
- `UPDATE`: modify selected fields.
- `INSERT`: insert a new record.
- `SCAN`: read a key range or set of records.
- `READ_MODIFY_WRITE`: read, compute, and update according to workload logic.

Some bindings or versions omit certain features or map them differently. Inspect binding code/configs and error outcomes rather than trusting operation names blindly.

### 2.3. What Questions Does YCSB Fit Best?

For example: "Given 1 million records of roughly uniform size, 95% random reads and 5% updates, 64 clients, single region, how do throughput and p99 compare between two deployments?" That is a valid benchmark question provided topology, consistency, and error handling are documented.

### 2.4. YCSB Has No Built-In "Business Domain"

YCSB knows nothing about Orders, Carts, InventoryReservations, or Payments. It only knows the records and operations defined by its workload and driver. Complex business behavior must be modeled separately.

## 3. YCSB Load Phase and Run Phase

YCSB typically runs in two main phases:

~~~text
LOAD:
    Populate the initial dataset per recordcount.

RUN:
    Execute operations per operationcount / run duration,
    proportions, distributions, thread count, and target pacing.
~~~

### 3.1. Load Establishes the Starting State

If you need to measure a 20-million-record system, load near that scale before measuring. Testing on an empty database or a few thousand records may measure only a hot cache without hitting indexes, compaction, partition scatter, or production storage footprints.

### 3.2. Run Generates the Workload

During the run phase, YCSB executes reads/updates/inserts/scans per the configured mix and distribution. Loaded data changes over time; running sequential tests without resetting leaves later runs seeing a different dataset.

### 3.3. Load Time Is Not Run Latency

Ingestion speed for millions of records helps with capacity planning, yet it must not be blended into user-facing p99 request latency. Report load and steady-state run phases separately.

### 3.4. Post-Load State May Still Be Unsettled

Bulk loading can trigger compaction, index building, replication catch-up, background merging, or autoscaling. Starting the run phase immediately may measure ingest aftermath rather than steady state. Wait for predefined warm-up/steady-state criteria when needed.

### 3.5. Insert-Heavy Tests Mutate the Database Over Time

In insert-heavy workloads, record count, indexes, cache misses, and storage footprints continuously grow. Record start/end states and compare across equivalent progression windows.

## 4. Commonly Cited Workloads A–F

Standard YCSB sample workloads are commonly described as follows; **check the exact workload file being executed**, as parameters may be customized:

| Workload | Sample Operation Mix | Idea |
|---|---|---|
| **A — Update Heavy** | 50% `READ`, 50% `UPDATE` | Heavy updates |
| **B — Read Mostly** | 95% `READ`, 5% `UPDATE` | Mostly reads |
| **C — Read Only** | 100% `READ` | Pure read path |
| **D — Read Latest** | 95% `READ`, 5% `INSERT` | Favors recent records |
| **E — Short Ranges** | 95% `SCAN`, 5% `INSERT` | Short range scans |
| **F — Read-Modify-Write** | 50% `READ`, 50% `READ_MODIFY_WRITE` | Read then update |

### 4.1. Workload A Is Not a Transaction

50% updates measures raw write load, not checkout's atomic updates across Order, Inventory, and Outbox.

### 4.2. Workload B Does Not Represent a Catalog

Catalog search involves filtering, ranking, index traversal, facet counts, pagination, and diverse query shapes. 95% direct key lookups do not model those operations.

### 4.3. Workload C Is Useful Yet Easily Biased by Cache

Read-only steady state can reach huge throughput if all keys/values fit in RAM. Production combines reads and writes alongside compaction, cache invalidation, index updates, and CDC load.

### 4.4. Workload D Requires Understanding the `latest` Distribution

Reading newest records differs from uniform random key access across all history. For feeds, timelines, or recently created items receiving heavy traffic, `latest` can help—while still needing validation of actual ratios and locality.

### 4.5. Workload E Does Not Represent All Range Queries

A binding's `SCAN` may perform key-range iteration, quite distinct from secondary-index scans, sorted searches, aggregations, or cross-shard pagination. Know what the binding executes.

### 4.6. Workload F Does Not Guarantee Atomic Read–Modify–Write

The operation name alone does not prove read+update runs inside an isolated transaction. If business rules require CAS or serializability, write tests using conditional checks and verify against lost updates instead of measuring RMW ops/s blindly.

## 5. Example YCSB Configuration and Execution

Below is an illustrative CLI example matching classic YCSB distributions. **Binding names, script paths, flags, and database properties vary across versions and platforms; check the docs for your exact YCSB version and binding**:

~~~bash
# Load 1 million records with a selected binding.
bin/ycsb load <binding> \
  -P workloads/workloada \
  -p recordcount=1000000 \
  -threads 16 \
  -s

# Run 2 million mixed operations.
bin/ycsb run <binding> \
  -P workloads/workloada \
  -p recordcount=1000000 \
  -p operationcount=2000000 \
  -threads 32 \
  -s
~~~

`<binding>` is a placeholder to replace with an installed binding; the commands above omit connection/auth/TLS properties. Never type placeholders literally as product names.

### 5.1. Custom Workload Configuration

~~~properties
recordcount=1000000
operationcount=2000000

readproportion=0.80
updateproportion=0.15
insertproportion=0.05
scanproportion=0
readmodifywriteproportion=0

requestdistribution=zipfian
fieldcount=10
fieldlength=100
readallfields=true
writeallfields=false
~~~

These keys are common examples; verify each property and binding behavior in your version. Proportions must sum cleanly per the workload engine. `fieldcount * fieldlength` only approximates payload size, excluding keys, serialization framing, indexes, and storage metadata.

### 5.2. `recordcount` Is Not Operation Count

`recordcount` defines how many records exist or are seeded during setup. `operationcount` sets how many operations run in the benchmark. A huge `operationcount` over a tiny `recordcount` can fit the working set in cache and yield overly optimistic numbers.

### 5.3. `-threads` Differs from Target Throughput

Thread count sets concurrency, not an exact request rate. Tools may expose `-target` or pacing flags depending on version, yet you still must verify actual achieved traffic because clients can fall short of the target rate.

### 5.4. Loaded Dataset and Run Must Match Production Shape

If the load binding creates `field0`..`field9` while production stores nested Orders with arrays and large metadata, numbers will not reflect real document sizes or index behavior.

### 5.5. Never Leak Secrets Into Reports

Connection URIs, access keys, credentials, and TLS certificates must not appear in shared logs or artifacts. Use secret management and redacted configuration summaries.

## 6. Distributions: Which Choice Shapes Results?

Beyond read/write ratios, **which keys get accessed** often governs cache hit ratios, partition skew, and write contention.

| Distribution | Description | Reference Use Case |
|---|---|---|
| Uniform | Every key has roughly equal probability | Broad even access across the keyspace |
| Zipfian | A small group of keys is far hotter | Popular SKUs, viral content |
| Latest | Favors recently inserted records | Feeds, active sessions |
| Sequential | Keys accessed in order | Batch imports / range scans |
| Hotspot | Most requests hit a small fixed subset | Hot tenant / hot SKU |
| Custom trace-based | Replayed from anonymized production logs | Specific product workload |

### 6.1. Uniform Can Hide Hot Partitions

Across 100 million uniformly accessed keys, load looks balanced. In production, one tenant driving 40% of traffic or one SKU taking 10,000 writes/second can hit single-partition or lock limits.

### 6.2. Zipfian Is Not Automatically Production-Accurate

Zipfian introduces skew, yet its exponent/skew factor and correlations with document size, tenant, and operation type require calibration. Picking a default Zipf parameter and claiming "production-accurate" is insufficient.

### 6.3. Hot Sets Shift Over Time

Flash sales heat up one SKU group suddenly; viral content spikes for minutes and cools. Stationary distributions throughout a run miss turnover, cold misses, invalidations, and scaling lag.

### 6.4. Read/Write Correlation Matters

Users frequently create an Order and read it immediately, or update a profile and search right after. Independently randomizing reads and updates loses **read-your-writes** and causal locality.

### 6.5. Data Age Matters

Older records may be larger, carry version histories or tombstones, sit on colder storage tiers, or have different index footprints. Key distributions miss age effects unless datasets model lifecycle and age.

## 7. Data Size and Document Shape

A YCSB record holds simple flat fields. Real NoSQL documents look like:

~~~json
{
  "tenantId": "T1",
  "orderId": "O-100",
  "status": "PENDING",
  "totalMinor": 125000,
  "currency": "VND",
  "version": 41,
  "lines": [
    {"sku": "SKU-A", "quantity": 2, "unitPriceMinor": 45000},
    {"sku": "SKU-B", "quantity": 1, "unitPriceMinor": 35000}
  ],
  "shippingAddress": {
    "city": "Ha Noi",
    "country": "VN"
  }
}
~~~

### 7.1. Identical Byte Size Does Not Equal Identical Cost

A 1 KiB flat string, a 30-field JSON document, and a document with nested arrays can incur vastly different parsing CPU, indexing, serialization, and compression costs.

### 7.2. Record Growth

A brand-new `Order` might be 500 bytes, growing to 20 KiB after 50 events or notes. Fixed `fieldlength` benchmarks fail to capture document growth and write amplification.

### 7.3. Sparse Fields

In production, fields may be missing, null, or vary across schema versions. Uniform synthetic payloads make codecs faster and skip validation paths present in real code.

### 7.4. Index Entries Consume Resources Too

Secondary indexes, compound indexes, GSIs, text/vector indexes, and materialized views add write amplification. Benchmarking primary-key GET/PUT without production indexes understates write costs.

### 7.5. Compression Can Distort Comparisons

Synthetic values filled with repeated characters compress trivially unlike encrypted payloads, media blobs, or realistic high-entropy fields. Choose realistic field contents and measure actual wire/storage bytes rather than relying solely on `fieldlength`.

## 8. Access Patterns Matter More Than the NoSQL Brand Name

Document, key-value, wide-column, and graph stores optimize different access paths. Clarify:

- Do primary-key lookups provide the full partition key?
- Do queries hit a secondary index, scatter–gather, or full scan?
- Is time-based sorting with stable pagination required?
- How many records must an API read before returning?
- Do updates patch one field or replace the whole document?
- Are transactions single-partition, cross-partition, or tied to external side effects?
- Which strong, session, or eventual consistency guarantees do reads require?
- Are deletes, TTLs, and CDC subscribers active?

### 8.1. `READ` Does Not Represent a Complex Query

An API `searchOrders(status, createdAfter, sort, page)` may rely on a composite index or materialized view. Random key GETs never exercise that query plan.

### 8.2. `UPDATE` Is Not Equivalent to CAS

Blind updates can run faster than version-guarded conditional updates. On inventory, dropping version guards to boost throughput **breaks correctness** rather than optimizing performance.

### 8.3. `SCAN` Varies Widely by Binding

One binding maps `SCAN` to an ordered range query; another scans or merges across partitions. Comparing results without inspecting executed queries/plans compares **two different workloads**.

### 8.4. One Product Exposes Many APIs

MongoDB aggregation pipelines, DynamoDB Query/Scan, Cassandra partition ranges, Redis sorted sets, and Cosmos DB cross-partition queries have distinct semantics. A YCSB binding usually tests **just one thin slice** of a database's capabilities.

## 9. A 95/5 Workload Still Has Many Shapes

Two workloads can both be 95% reads and 5% updates:

~~~text
Workload X:
    Random read any of 10,000,000 keys.
    Update a uniformly random key.

Workload Y:
    60% reads target 1% hot keys.
    Updates concentrate on same hot keys.
    Every update increments entity version and index projection.
~~~

Their operation counts match, yet Workload Y introduces lock/CAS conflicts, hot partitions, cache invalidations, and deep queuing.

### 9.1. Concurrency Is Not Just Thread Count

32 workers hitting 32 separate keys behaves completely differently from 32 workers contending on one key. Lock conflicts, serial retries, and backoff can cap throughput long before CPU or I/O saturates.

### 9.2. Think Time Creates Burstiness

Users open pages, browse, pause, and check out; traffic arrives in sessions with correlated bursts. Continuous tight-loop synthetic clients represent a different traffic profile.

### 9.3. HTTP Request Mix Differs from DB Operation Mix

One checkout HTTP request may trigger multiple DB reads and writes. 5% HTTP `POST` traffic does not mean 5% database write operations.

### 9.4. Background Jobs Shift the Real Mix

CDC consumers, repairs, TTL expiration, compaction, reporting queries, and reindexing often run concurrently; foreground-only benchmarks miss those sources of load.

## 10. How Is Throughput Measured?

**Throughput** is usually the count of **completed operations** per unit time:

\[
X = \frac{N_{\text{completed}}}{T_{\text{seconds}}}.
\]

If 600,000 operations succeed in 60 seconds:

\[
X = 10{,}000\ \text{ops/s}.
\]

Still, always qualify the figure with operation type and success rate.

### 10.1. Offered Load vs. Achieved Throughput

Clients attempt to send 50,000 requests/second (**offered**), yet only 30,000/second complete (**achieved**), while the rest queue, error, or time out. Publishing "50,000 ops/s" without stating only 30,000 succeeded is misleading.

### 10.2. Throughput Is Not Sustainable Capacity

If a run uses only 10 client threads and fails to saturate the backend, observed throughput reflects client limits. Conversely, pushing threads until errors and p99 blow past SLO gives "max ops/s regardless of latency," not usable capacity.

### 10.3. At Which Boundary Is Success Defined?

A driver write ACK might mean local buffer acceptance, durable commit, quorum ACK, or async request acceptance. State consistency and durability explicitly so comparisons stay honest.

### 10.4. Logical Ops vs. Physical Driver Calls Can Diverge

YCSB `READ_MODIFY_WRITE` counts as one logical operation yet executes multiple driver calls. Track both `business operations/s` and actual DB calls/s when sizing capacity.

### 10.5. Do Not Average Over Failures

If 20% of requests time out while successful throughput looks high, the system is failing its business goal. Report success rates, errors, timeouts, and admitted vs. rejected counts.

## 11. Latency: Mean, Percentiles, and Tail

Latency is measured from when a request begins until a result arrives. Even the start timestamp **varies by tool**: when scheduled, when a thread sends on the socket, or when the driver enters its call?

An illustrative distribution:

~~~text
50% operations < 5 ms
90% operations < 12 ms
99% operations < 80 ms
99.9% operations < 400 ms
~~~

### 11.1. Means Hide the Tail

99 requests at 5 ms and 1 request at 1,000 ms yield a mean around 14.95 ms, yet the unlucky user still waits a full second. p99 and p99.9 matter whenever tails trigger timeouts or poor UX.

### 11.2. Percentiles Only Make Sense Over a Defined Population

Read p99 ≠ update p99. Pooling both hides a slow update tail. Break down quantiles by operation, endpoint, tenant/tier, success vs. failure, and phase.

### 11.3. Do Not Sum Service p99s

Adding p99 across two separate stages does not equal end-to-end p99. Distributions, correlations, and parallel branches shape the sum. To know checkout p99, measure full checkout.

### 11.4. Account for Timed-Out Latency

If requests time out at 2 seconds and timeouts are dropped from histograms, p99 looks artificially great. Report timeout/error rates and censoring/histogram handling clearly.

### 11.5. Histogram Resolution

Do not bucket everything into 10 ms bins when your SLO is 5 ms, or mix up microseconds vs. milliseconds. Verify raw units and keep conversions consistent.

## 12. Throughput–Latency Curves and Saturation

A useful test steps across multiple load levels instead of plotting a single point:

| Offered requests/s | Achieved success/s | p99 latency | Error rate |
|---:|---:|---:|---:|
| 2,000 | 1,998 | 18 ms | 0.1% |
| 5,000 | 4,990 | 32 ms | 0.2% |
| 8,000 | 7,950 | 85 ms | 0.6% |
| 10,000 | 8,200 | 480 ms | 18% |

**Numbers are illustrative**, not measurements of a real product.

### 12.1. The "Knee Point"

Near saturation, adding offered load drives queuing up sharply while throughput barely moves. Usable capacity usually sits **before the saturation knee**, preserving headroom for spikes and failover.

### 12.2. SLO-Constrained Capacity

If SLO requires `p99 <= 100 ms` and error rate < 1%, 8,000 offered/s is near the limit in the table above. Although 10,000 offered/s achieves slightly more successes/s, it breaches the SLO.

### 12.3. Closed vs. Open Load Generators

Closed-loop clients wait for completion before sending again, throttling themselves when the backend slows down. Open-loop generators attempt to dispatch on a fixed schedule independent of completion. They produce very different load curves.

### 12.4. Steady State Differs from Bursts

Sustaining 8,000 req/s for 10 minutes does not guarantee surviving a 5-second burst of 30,000 req/s, especially with connection pools, autoscaling lag, cache stampedes, and queue limits.

### 12.5. Overload Error Behavior

One backend fails fast with HTTP 429 to protect itself; another stalls for minutes before timing out. Comparing raw throughput misses user impact—overload behavior is part of the contract.

## 13. Closed-Loop, Open-Loop, and Coordinated Omission

With **closed-loop**:

~~~text
send request
wait for response
optional think time
send next request
~~~

When the database stalls for 2 seconds, that client stops issuing requests while blocked. If the intent is modeling steady external arrivals, it **fails to record requests that should have arrived during the stall**.

### 13.1. What Is Coordinated Omission?

When instrumentation only logs latencies of requests dispatched after previous ones return, backend freezes get underweighted. That makes tail latency look far cleaner than real user arrivals would experience.

### 13.2. Open-Loop Is Not Automatically Accurate Either

An open-loop generator can still suffer scheduling delays, internal queues, dropped iterations, or worker starvation. Track **scheduled time, actual send time, completion time, and dropped load** as your tool supports.

### 13.3. YCSB Limitations on Arrival Modeling

Many YCSB setups rely on thread-based synchronous workers; `-target` pacing does not automatically turn them into full end-to-end open-loop models. Check implementation details and verify actual send rates.

### 13.4. Combine Both Modes

Closed-loop helps probe concurrency-bound behavior; open/arrival-rate testing evaluates behavior when traffic keeps coming despite slow responses. Use both when building capacity and SLO models.

### 13.5. Never Patch Numbers with Guesswork

If a tool offers coordinated-omission correction or backfill modes, understand its assumptions and report both raw and corrected series transparently—never use correction settings to mask client bugs.

## 14. Little's Law and Concurrency Limits

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where \(L\) is the average number of concurrent items in the system, \(\lambda\) is the steady arrival/completion rate, and \(W\) is the average time a request spends in the system.

Illustrative example: 2,000 requests/s with 0.05 s average end-to-end duration:

\[
L \approx 2{,}000 \times 0.05 = 100
\]

concurrent in-flight requests on average.

### 14.1. Why Does This Formula Matter?

With only 20 synchronous clients, 50 ms latency, and zero think time, reaching a steady 2,000 req/s is impossible. Generator threads or connections bottleneck long before the database saturates.

### 14.2. Unstable Queues

When offered arrival rate continuously exceeds service capacity, queues grow unboundedly and no steady state exists. Never apply Little's Law to measurements taken from an overflowing system without stating assumptions.

### 14.3. DB Operations Differ from HTTP Requests

One checkout HTTP request may trigger 5 DB calls plus a payment wait; apply Little's Law at matching scope and boundaries. Never multiply HTTP throughput by single-op DB latency to deduce checkout concurrency.

### 14.4. Thread Counts and Connection Pools

Cranking client threads to 500 over a 50-connection pool mostly measures pool wait time rather than database service time. That is realistic if production shares that pool limit, but keep the bottlenecks distinct.

## 15. The Client Load Generator Can Become the Bottleneck

The benchmark runner consumes CPU, RAM, and network too. An undersized client saturates before the backend, causing two different databases to hit the same artificial ops/s "ceiling."

### 15.1. Symptoms

- Client CPU hits 100% while server CPU sits low.
- Adding threads stops raising throughput while client GC/network spikes.
- Client NIC saturates while server NIC has spare capacity.
- Server metrics show lower request rates than configured offered load.

### 15.2. Distributing Load Generators

Run multiple well-provisioned generators, synchronize clocks, merge compatible histograms properly, and avoid treating individual clients as independent results when hitting the same cluster.

### 15.3. TLS/Auth Serialization Costs

If production requires TLS, authentication, compression, and tracing while the benchmark disables them all, measurements miss real connection overhead. Isolated driver tests are fine when clearly labeled as such.

### 15.4. Network Placement

Clients inside the same availability zone experience far different RTT from cross-region clients. Never use LAN numbers to promise cross-ocean p99.

### 15.5. JVM JIT and GC

Java load generators and services both need warm-up; client-side GC pauses can masquerade as database latency spikes unless timestamps separate layers.

## 16. Warm Cache, Cold Cache, and Working Set

A benchmark repeatedly querying 100,000 keys may fit entirely in cache. Production holds 100 million keys, a long tail, and an hourly shifting hot set.

### 16.1. Warm Cache Is a Valid Regime

Many production systems enjoy high cache hit rates. Still, understand RAM-to-data ratios, hit/miss breakdowns, warm-up duration, and eviction behavior as traffic shifts.

### 16.2. Cold-Start Testing

Test right after a restart or failover when caches are empty: origin databases can take a sudden burst of reads, latency jumps, and throttling triggers. This is a distinct experiment from warm-cache steady state.

### 16.3. Caching Is Part of the Application Architecture

Direct-DB YCSB misses L1 Caffeine, L2 Redis, invalidations, negative caching, and stale refreshes at the API layer. If production relies on those layers, benchmark that combined architecture.

### 16.4. Never Blend Hit Latency and Miss Latency Blindly

If 99% cache hits take 1 ms and 1% misses take 200 ms, p99 sits right on the cliff edge. Tweaking cache policy can dramatically move API p99 even when DB benchmarks stay unchanged.

### 16.5. TTL Waves and Cache Stampedes

One million cache entries expiring together can trigger an origin storm. Uniform warm-cache YCSB reads never expose event-driven invalidation or TTL herds.

## 17. Match Read Consistency and Write Durability

Two database bindings may default to very different guarantees:

~~~text
System A: eventually consistent read, low write acknowledgement.
System B: strongly consistent read, durable/quorum acknowledgement.
~~~

If System A finishes faster, that does **not** prove A handles the same correctness workload as B.

### 17.1. Set Baseline Semantics Explicitly

Before comparing, lock down read consistency (strong/session/eventual), write concern/commit visibility, atomic update scope, timeouts, and retry rules.

### 17.2. YCSB `READ` Does Not Measure Staleness by Default

Low read latency does not prove fresh data. To measure read-your-writes or visibility lag, write state versions, read under the required consistency, and compute mismatch rates.

### 17.3. High Throughput by Dropping Conditional Guards?

If business logic forbids negative inventory, blind increments cannot be compared against transactional conditional decrements. Enforce identical invariants across candidates.

### 17.4. Async Writes Return Fast Before Durability

An API may ACK `Accepted` prior to durable commit. Distinguish accepted/scheduled rates from finalized committed outcomes in reports.

### 17.5. Failover and Fault Models

Does an ACKed write survive node crashes or leader promotions? Happy-path benchmarks do not test durability. Validate under fault tests within product-supported semantics.

## 18. Data Modeling, Partitioning, and Indexing

YCSB primary-key reads may hit low p99 while real application queries depend on:

~~~text
partitionKey = tenantId
sortKey = createdAt
filter = status
orderBy = createdAt DESC
limit = 50
~~~

### 18.1. Partition Key Skew

One giant tenant can overheat a logical partition even when aggregate cluster CPU looks idle. Use trace-derived key distributions and per-partition telemetry.

### 18.2. Secondary Index Maintenance

An Order status update may synchronously or asynchronously update GSIs, materialized views, or search projections. If YCSB `UPDATE` modifies an unindexed field, it skips index maintenance costs completely.

### 18.3. Query Plans Differ

`getById` on a primary key is nothing like querying `status IN (...)` across tenants and partitions. Benchmark each real access path and verify query plans.

### 18.4. Compound Keys and Document Packing

Packing related items into one document or partition cuts round trips while increasing document size, lock contention, and write amplification. Benchmarks must reflect the proposed data model.

### 18.5. Scan Limitations

Stores lacking efficient ordered range scans may scatter–gather. If a binding emulates `SCAN` differently, you are not comparing equivalent APIs.

## 19. Benchmarking Multi-Record Transactions

A real checkout flow:

~~~text
1. Load Cart and Price.
2. Read authoritative Inventory.
3. Conditionally reserve quantities.
4. Create Order with commandId deduplication.
5. Commit outbox intent.
6. Trigger payment workflow.
7. Return committed or pending/rejected outcome.
~~~

### 19.1. One YCSB `UPDATE` Does Not Model Checkout

Updating one record ignores coordination, transaction commit overhead, whole-unit retries, external calls, and atomic outbox writes.

### 19.2. Match the Transaction Boundary

If a NoSQL store supports atomicity only within a single document or partition, model the domain accordingly. Do not compare strong transactions on System A against two uncoordinated writes on System B while calling both "checkout."

### 19.3. Measure Conflicts and Aborts

Two users grabbing the last unit of a hot SKU produce legitimate stock rejections or OCC retries. `success rate` must never lump **expected business rejections** into infrastructure errors.

### 19.4. Unknown Commit Outcomes

After a timeout, the server may already have committed. A naive harness that counts timeouts as failures and retries with a new `commandId` creates duplicate orders. Reconcile stable `commandId`s against final authoritative state.

### 19.5. End-to-End Latency Differs from DB Latency

A DB reservation may take 10 ms while downstream payment/outbox completion takes 500 ms. Define both immediate API acknowledgment SLOs and eventual business completion SLOs.

## 20. Business Workloads Are Graphs, Not Static Operation Ratios

A simple workflow graph:

~~~mermaid
flowchart TD
    USER["Checkout request"] --> CART["Read cart"]
    CART --> PRICE["Read price/version"]
    PRICE --> INV["Reserve inventory with CAS"]
    INV -->|"Committed"| ORDER["Create Order and outbox"]
    INV -->|"Business reject"| NO["Out of stock"]
    ORDER --> PUB["CDC/outbox publisher"]
    PUB --> PAY["Payment service"]
    PAY --> PROJ["Update read model"]
~~~

### 20.1. Branch Probabilities Matter

10% out-of-stock carts, 2% payment retries, 1% unknown commits, and 15% cache misses create a traffic pattern nothing like "95% reads, 5% writes."

### 20.2. Correlated Traffic

A customer who adds SKU-A to their cart tends to read SKU-A, update the cart, and check out SKU-A shortly after. Picking independent random keys per operation destroys session locality.

### 20.3. User Journeys

A shopper may view five product pages before checking out rather than firing six uncorrelated calls. Journeys shift load ratios across indexes and records dynamically.

### 20.4. Fan-Out / Fan-In

An endpoint fetching Order, Customer, Inventory, and Pricing in parallel waits on the slowest branch. Single-key YCSB `GET` latency never captures fan-out tail amplification.

### 20.5. Async Completion

When an endpoint returns `202` and finishes asynchronously via events, monitor backlog depth, age of oldest pending item, failures/retries, and time-to-final-state. Short HTTP p99 can mask an infinitely growing backlog.

## 21. Complementary Tools Beyond YCSB

| Tool / Approach | Good Fit For | Limitations to Remember |
|---|---|---|
| **YCSB** | Standardized key-value/document CRUD baselines | Does not model complex business flows by default |
| **k6** | HTTP/API traffic, scenarios, arrival rates | Scripts must maintain domain IDs and assertions |
| **Gatling** | HTTP journeys and concurrency/load profiles | Scenarios must faithfully reflect real behavior |
| **JMeter** | HTTP/protocol tests, broad samplers | Easily hits client bottleneck if tuned poorly |
| **Locust** | Python user journeys, distributed load | Task weights do not equal DB op ratios directly |
| **ghz** | gRPC load testing | Measures selected RPCs, not async side effects |
| **Custom Java harness** | Transactions, CDC, CAS, idempotency, domain logic | Easy to skew stats if generator lacks pacing rigor |
| **JMH** | JVM microbenchmarks (serializers, codecs, logic) | Does not measure end-to-end NoSQL I/O |
| **Production trace replay** | Proven keys, hot sets, and session journeys | Needs PII scrubbing, isolation, dependency guards |

### 21.1. No Tool Knows Business Correctness Automatically

A k6 script checking `status === 200` misses duplicate orders or stale read models. A JMeter assertion matching response text does not verify storage consistency.

### 21.2. Match the Tool to the Layer Question

Asking "Does Redis caching cut Product API p99?" → use API load testing. Asking "How much hot-key contention can DynamoDB conditional updates take?" → use a targeted Java harness. Asking "Which JSON codec is fastest?" → run JMH.

### 21.3. Combine Multiple Tools

Use YCSB for single-operation capacity curves, k6/Gatling for API SLOs, custom Java runners for multi-key transactions/CDC/recovery, and fault harnesses for failover.

### 21.4. Never Mix Numbers Across Boundaries

Comparing "direct-driver YCSB ops/s" with "HTTP checkout requests/s including auth, caching, and payment" compares incompatible units of work.

## 22. k6 Example: Measuring an HTTP API, Not Direct DB Calls

Illustrative JavaScript script exercising a Product read API:

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    product_reads: {
      executor: "constant-arrival-rate",
      rate: 100,
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 50,
      maxVUs: 200
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(99)<250"]
  }
};

export default function () {
  const sku = `SKU-${Math.floor(Math.random() * 1000)}`;
  const url = `${__ENV.BASE_URL}/api/products/${sku}`;
  const response = http.get(url, {
    headers: { Authorization: `Bearer ${__ENV.TOKEN}` }
  });
  check(response, {
    "response status expected": r => r.status === 200
  });
  sleep(0.1);
}
~~~

This sample script requires a target test endpoint, test credentials, seeded data fixtures, and load-test authorization. `100 req/s` and the thresholds are illustrative **and not production SLO recommendations**. `Math.random()` picks SKUs uniformly and ignores real popularity skew.

### 22.1. k6 Captures Network and Service Overhead

Results encompass HTTP, auth, caching, serialization, and DB calls when hitting a real endpoint—a different measurement boundary than direct-driver YCSB.

### 22.2. Input Data Must Be Valid

If 80% of random SKUs do not exist, the test mainly measures negative caching and 404 handling rather than real Product reads. Align ID ranges and distributions with seeded fixtures.

### 22.3. Tokens and Auth

Configure authentication, token expiry, rate limits, and permission scopes to match production—or explicitly note exclusions. Never commit live tokens into scripts or reports.

### 22.4. Avoid Measuring Rate Limiters by Mistake

If the API gateway returns HTTP 429 at 100 req/s, the benchmark is testing admission control rather than DB capacity. Separate rejected vs. accepted counts and ensure test exemptions or dedicated staging limits.

### 22.5. Understand What p99 Measures

`http_req_duration` captures client-side HTTP latency, not time-to-final-business-state for asynchronous checkout flows.

## 23. Custom Java Harness: Modeling a Business Flow

Example vendor-neutral interface for a reservation scenario:

~~~java
public record ReserveStockCommand(
    String tenantId,
    String sku,
    String orderId,
    String commandId,
    long quantity
) {}

public sealed interface ReservationResult
    permits ReservationResult.Committed,
            ReservationResult.Rejected,
            ReservationResult.Pending {
    record Committed(String reservationId)
        implements ReservationResult {}
    record Rejected(String businessCode)
        implements ReservationResult {}
    record Pending(String commandId)
        implements ReservationResult {}
}

public interface InventoryReservationPort {
    ReservationResult reserve(ReserveStockCommand command);
    ReservationResult resolve(String tenantId, String commandId);
}
~~~

A load runner built around this port can vary tenants, SKU popularity, duplicate command IDs, and concurrent requests to track:

~~~text
Business outcomes:
    COMMITTED
    REJECTED_OUT_OF_STOCK
    PENDING_UNKNOWN_OUTCOME

Infrastructure outcomes:
    TIMEOUT / THROTTLED / UNAVAILABLE / RETRYABLE_ABORT

Latency boundaries:
    attempted → source committed
    attempted → final resolved
~~~

### 23.1. Do Not Count Business Rejections as Infrastructure Errors

`OUT_OF_STOCK` can be the **correct** answer when 100 users compete for 10 items; count it separately. Treating every non-committed response as a "DB failure" distorts capacity results.

### 23.2. Preserve Stable `commandId` Across Retries

Retrying a reservation must reuse the exact `commandId`, never generate a new ID per attempt—otherwise the test itself causes overselling or double reservations.

### 23.3. Test Intentional Skew Under Concurrency

Send 80% of requests to 1% of SKUs to trigger contention/retries, and also run uniform distributions to measure upper bounds. Report both instead of cherry-picking the fastest curve.

### 23.4. Sandbox External Side Effects

Never hit real payment gateways or send real customer emails from load tests. Use sandboxed boundaries with documented latency semantics; if testing real downstream latency, isolate and obtain explicit approval.

### 23.5. Verify Harness Correctness Too

If the harness misclassifies timeouts as failures and issues fresh commands, it injects extra duplicate load itself. Always reconcile final authoritative state after every run.

## 24. Benchmark Beyond Healthy Steady State

Steady-state runs are necessary, yet production also sees:

- Node restarts and disk failures.
- Network partitions breaking quorums or leaders.
- Slow read replicas and cold cache flushes.
- Throttling, rate limits, and autoscaling events.
- Lagging CDC consumers and growing outbox queues.
- Active compaction, checkpoints, snapshots, or backups.
- Sudden traffic spikes from a single tenant.

### 24.1. Failover Latency

Measure recovery time from fault injection until SLO returns, failed/timed-out request counts, and whether any ACKed writes vanished—not just post-recovery throughput.

### 24.2. Consistency Under Failure

A multi-region system may preserve availability while serving stale reads or conflicting writes. State consistency/atomicity contracts and assert business invariants throughout faults.

### 24.3. Recovery Backlogs

After an incident, queues and outboxes may hold deep backlogs; foreground DB ops recover while replay/CDC workers keep catching up. Monitor drain time and any tail-latency drag.

### 24.4. Degraded Capacity Headroom

When one node drops leaving \(N-1\) nodes, remaining capacity may be insufficient; test load under degraded topology instead of dividing healthy peak capacity naively.

### 24.5. Only Run Fault Tests in Authorized Environments

Never cut networks, kill nodes, flush caches, wipe data, or flood traffic in production without formal approval, guardrails, and tested recovery plans.

## 25. Read/Write Amplification and Background Work

A small YCSB `UPDATE` can cascade through:

~~~text
Client UPDATE
    -> WAL/commit log
    -> memtable/index update
    -> replication
    -> compaction/merge later
    -> secondary index maintenance
    -> CDC/outbox reader
    -> downstream projection writes
~~~

### 25.1. Client Latency May Only Be the Tip of the Iceberg

Fast commit ACKs alongside rising compaction debt often degrade sharply hours later. A few-minute run fails to expose sustained write amplification.

### 25.2. Steady State Needs Sufficient Duration

In LSM engines, compaction lags foreground ingest. Run soak tests long enough to observe debt accumulation, I/O saturation, and disk growth.

### 25.3. TTLs and Tombstones

Production workloads delete and expire data via TTL; tombstones, cleanup, and compaction affect subsequent reads. Datasets without lifecycle churn look overly rosy.

### 25.4. CDC Consumer Load

Every write also emits events updating search indexes or reporting stores. Source-only benchmarks ignore CDC lag, log-retention limits, and downstream backpressure.

### 25.5. Backups and Index Builds

Snapshots, restores, reindexing, and anti-entropy repair compete for disk and network. Benchmarking an "otherwise idle cluster" misses real operational windows.

## 26. Multi-Tenant Workloads: Means Hide Noisy Neighbors

Suppose a SaaS platform has 1,000 small tenants and 3 whale tenants. Choosing tenants uniformly understates hot-partition pressure when whales generate 60% of traffic.

### 26.1. Tenant-Weighted vs. User-Weighted Sampling

Picking tenants uniformly differs from weighting by actual traffic share. Define whether distributions weight by request rate, active users, data size, or tier.

### 26.2. Tenant Size Correlates with Query Cost

Whale tenants own larger datasets, heavier queries, and higher concurrency. Uniform keyspaces hide that correlation completely.

### 26.3. Noisy-Neighbor Testing

Ramp traffic on Tenant A while tracking p99 and error rates for Tenant B. Cluster-wide averages can stay green while an entire tier starves.

### 26.4. Fairness and QoS

If the platform enforces per-tenant quotas or admission control, test them under resource contention. "Peak ops/s" does not measure isolation or fairness.

### 26.5. Routing and Isolation Tiers

Some tenants live on dedicated clusters or regions while others share pools. Comparisons must specify exact routing and pools rather than pretending every tenant hits one homogeneous cluster.

## 27. Multi-Region and Network Topology

Client → DB latency inside one AZ is tiny compared to cross-region hops. Replication topology changes write latency, consistency options, and failover paths.

### 27.1. Place Generators Near Real Users

If 70% of users live in Southeast Asia while benchmark clients sit inside the same US AZ as the database, low p99 numbers hide real user latency.

### 27.2. Cross-Region Writes

Some architectures run a single primary region; others use multi-writer conflict resolution. Never compare local async write ACK latency directly against cross-region quorum commit latency.

### 27.3. Read Replicas and Lag

Reads hitting the nearest replica may show tiny p99 yet return stale data. Track staleness/visibility lag whenever workflows need read-your-writes.

### 27.4. Egress and Cost

Cross-region traffic raises network egress costs; benchmarks should record bytes transferred and data-residency boundaries alongside ops/s.

### 27.5. Failover

Measure region-switch latency and also verify ACKed writes and conflict histories—availability never substitutes for correctness.

## 28. Calculating Cost at the Same SLO

A backend 20% faster that demands twice the instances, RAM, or network spend may lose economically. Conversely, a backend cheap in steady state that requires massive headroom for failover can end up pricier overall.

### 28.1. Cost per Successful Business Operation

\[
C_{\text{op}} =
\frac{C_{\text{compute}} + C_{\text{storage}} +
      C_{\text{network}} + C_{\text{operations}}}
     {N_{\text{successful business operations}}}.
\]

### 28.2. Never Divide by Attempted Ops

If 30% of requests throttle and retry, "cost per attempted request" severely understates true cost per completed business outcome.

### 28.3. Compare Capacity at Equivalent SLOs

Comparing "cost to sustain 8,000 checkouts/s at p99 < 250 ms and error < 0.5%" is far more trustworthy than comparing raw "max CRUD ops/s."

### 28.4. Include Background Costs in Budgets

Index storage, replicated writes, backups, CDC consumers, and outbox workers consume CPU, IOPS, and egress. Synthetic read-only tests ignore those bills.

### 28.5. Provisioning for N−1 Survival

If SLAs require surviving a node loss cleanly, standby capacity is a real system cost—not "waste" omitted by an optimistic benchmark.

## 29. Designing Repeatable Experiments

Meaningful benchmarks require **reproducible conditions**:

~~~text
Question -> Workload definition -> Dataset -> Deployment
         -> Warm-up -> Trial -> Telemetry
         -> Verify outcomes -> Compare under same SLO.
~~~

### 29.1. Vary One Factor at a Time for Root Cause

Changing backend, instance type, cache policy, and SDK simultaneously leaves no way to tell what shifted p99. Keep unrelated variables fixed when isolating effects.

### 29.2. Randomize Trial Order

Always running A before B can give B warmer caches or saddle B with A's leftover compaction debt. Reset datasets and alternate or randomize trial order where feasible.

### 29.3. Run Multiple Trials Instead of One

Execute multiple independent trials to measure variance. Never cherry-pick the fastest run; report medians, distributions, confidence intervals where valid, and any anomalies.

### 29.4. Record Initial and Final State

Log record counts, disk utilization, cache hit ratio, compaction backlog, CPU/memory, open connections, replication lag, active indexes, operation mix, and warm-up state.

### 29.5. Pin All Versions

Record YCSB version/commit, binding version, driver, JVM/runtime, OS/kernel, DB version/edition, configs, cluster topology, region, index schemas, and workload files. Claims like "A beats B" without versions are irreproducible.

## 30. Warm-Up, Measurement Window, and Cool-Down

### 30.1. Warm-Up

Let JVM JIT, connection pools, caches, and background threads settle. Do not skip cold-start measurements by hiding behind warm-up when cold-start SLOs matter—report cold runs separately.

### 30.2. Measurement Window

Collect metrics strictly inside the target steady window with synchronized client/server clocks. Too-short windows miss compaction or rate-limit effects just starting to trigger.

### 30.3. Cool-Down and Reset

Wait for compaction/CDC catch-up or reset the dataset between trials. If reusing a growing DB from prior runs, explicitly document dataset growth as a variable.

### 30.4. Soak Tests

Run for hours to expose memory leaks, disk bloat, tombstones, throttling, TTL sweeps, compaction debt, queue lag, and autoscaling stability.

### 30.5. Step, Ramp, and Spike Tests

Step tests locate the knee point; ramp tests probe autoscaling; spike tests verify burst resilience; soak tests check endurance. Each serves a distinct role and cannot replace the others.

## 31. Classifying Outcomes When Reading Results

| Outcome | Example | Where Should It Count? |
|---|---|---|
| `SUCCESS` | Read/update committed per contract | Successful throughput |
| `BUSINESS_REJECTED` | Out of stock, invalid state transition | Valid business outcome; separate bucket |
| `CONFLICT_RETRYABLE` | OCC write conflict / known retryable abort | Retry per whole-unit protocol |
| `THROTTLED` | Server rate limiting | Capacity / admission-control signal |
| `UNAVAILABLE` | Lost quorum / connection failure | Infrastructure error |
| `TIMEOUT_UNKNOWN` | Write may have committed, ACK lost | Reconcile; never double-count |
| `NOT_FOUND` | Authoritative absence | Normal outcome depending on API |
| `VALIDATION_ERROR` | Malformed payload / schema error | Workload bug or client failure |
| `UNSUPPORTED_OPERATION` | Binding lacks real scan support | Never count as a successful `SCAN` |

### 31.1. Never Drop Errors from Latency Reporting

Dropping timeouts from histograms leaves successful subsets looking fast while 20% of users saw errors.

### 31.2. Business Rejections Can Be Correct Behavior

An out-of-stock SKU rejecting 90% of requests is defending an invariant. Track business success criteria alongside inventory state to interpret throughput accurately.

### 31.3. Unknown Commits Are Not Rollbacks

Always reconcile stable command IDs after timeouts in mutating workloads. Treating every timeout as "unwritten" and retrying with fresh IDs corrupts datasets.

### 31.4. SDK Retries Hide Extra Load

One logical YCSB `UPDATE` can generate multiple physical DB attempts. Capture retry counts and server-side request totals to spot failure-induced amplification.

### 31.5. Throttling Is Vital Telemetry

Early HTTP 429 shedding can prevent total queue collapse. Report accepted rate, rejection rate, and success p99 together—never crown a system "winner" solely for low latency under heavy shedding.

## 32. Regression Benchmarks in CI/CD

A compact benchmark suite can run regularly to catch regressions in read/write paths.

### 32.1. Avoid Flaky Thresholds

Shared CI runners exhibit CPU and network noise. Tight hardcoded p99 gates without variance bands cause spurious failures. Use dedicated runners or historical baselines with well-tuned tolerances.

### 32.2. Functional Correctness Remains Independent

Performance regression gates never replace unit/integration suites covering CAS, transactions, idempotency, CDC ordering, or schema compatibility.

### 32.3. Environment Drift

Driver upgrades, container limits, DB autoscaling, or newly added indexes shift baselines without code edits. Track environment versions/configs and analyze shifts before accepting new baselines.

### 32.4. Combine Synthetic Gates with Production Canaries

CI catches gross regressions early. Canaries under real-shaped traffic and rich telemetry validate real SLOs—while ensuring sensitive production data never leaks into unauthorized test beds.

### 32.5. Do Not "Optimize the Test" Instead of the Product

If tuning speeds up YCSB random reads while worsening checkout write conflicts, business SLOs take priority. Benchmarks are decision aids, not the end goal.

## 33. Case Study 1 — Choosing NoSQL for a Product Catalog

Profile:

~~~text
70% GET product detail by ID
20% search by category + price range
8% related-products query
2% price/stock updates
Hot SKUs concentrated during campaigns
Product size: 1–20 KiB
Read model/cache has eventual invalidation
~~~

### 33.1. What Should Use YCSB?

The 70% direct GET path can be explored via a read-heavy YCSB workload with realistic key skew and document size distributions. Updates can customize fields touching indexed attributes.

### 33.2. What Needs Other Tools?

Category/price filters, pagination, sorting, and recommendation lookups require domain-level query benchmarks or HTTP API load tests—YCSB key lookups cannot measure them.

### 33.3. Cache Invalidation

Price updates invalidate or lag caches; test version propagation lag, hit/miss shifts, origin p99 spikes, and stale refill risks—not only DB GET latency.

### 33.4. Flash Sales

Hot SKUs shift abruptly; static Zipfian distributions miss sudden transitions. Include hotspot-shift phases and traffic bursts.

### 33.5. Decision Criteria

Compare cost/SLO across Product Detail p99, Search p99, update freshness lag, cold-Redis origin fallback, and throughput during background jobs.

## 34. Case Study 2 — InventoryReservation

Profile:

~~~text
90% reservation commands target 5% popular SKUs.
Each command has a stable idempotency key.
Update must prevent available < 0.
Concurrency causes CAS conflicts and business rejections.
Unknown commit requires outcome reconciliation.
~~~

### 34.1. What Do YCSB A/F Measure?

Partial read/update I/O, yet by default neither verifies compare-and-set/conditional decrements, stable deduplication records, nor proper conflict classification.

### 34.2. Custom Harness Enforcing Invariants Is Mandatory

Fire parallel reservations against shared SKUs, inspect authoritative final state, assert `available >= 0`, check total reserved units, and verify zero double effects on retried command IDs.

### 34.3. Do Not Let Success Throughput Hide Rejections

If 1,000 requests chase 100 units, 900 rejections may be completely valid. Report committed units, business rejections, transient conflicts, and end-to-end outcome latency.

### 34.4. Hot-Partition Stress

Switch from uniform SKUs to concentrated popular SKUs to locate the contention knee point. Add bursts and retries to expose retry amplification.

### 34.5. Fair Product Comparisons

One engine may use atomic conditional item updates while another uses serializable transactions. Only compare performance once both pass identical invariants and durability; otherwise acknowledge semantic differences.

## 35. Case Study 3 — Building a Read Model from CDC

An application writes Orders to a source database and streams changes over CDC into a search projection:

~~~mermaid
flowchart LR
    APP["Order API"] --> SRC["NoSQL Source"]
    SRC --> CDC["Change Feed / Outbox"]
    CDC --> CON["Consumer"]
    CON --> IDX["Search Projection"]
    UI["Search API"] --> IDX
~~~

### 35.1. YCSB Measures Source Writes While Missing Downstream

At 50,000 updates/s, the source database may ACK cleanly while the CDC consumer maxes out at 30,000/s and builds a growing backlog. Source-only benchmarks completely miss this system failure.

### 35.2. Measure Three Latency Spans

Track `commit-to-CDC`, `CDC-to-index`, and `commit-to-query-visible`. Monitor replays, duplicates, dead-lettered events, and retention lag simultaneously.

### 35.3. Per-Aggregate Ordering

Parallel consumers can deliver updates out of order unless version/idempotency guards enforce order. Read-model benchmarks should check for stale regressions, false-negative searches, and tombstone/delete propagation.

### 35.4. Failure Recovery

Kill and restart a consumer mid-stream; measure time to catch up, any impact on source throughput, and verify zero lost or duplicated side effects.

### 35.5. Pair Correctness SLOs with Performance SLOs

"99% of Orders become searchable within 3 seconds of commit with zero resurrected deletes" is far more meaningful than "CDC scanner reads 50k records/s."

## 36. Case Study 4 — Selecting Between Two NoSQL Systems

A team evaluates two candidates:

~~~text
System A:
    Single-key reads very fast.
    Cross-partition transactions constrained.
    Background index projection eventual.

System B:
    Single-key reads slower.
    Stronger transaction path for intended aggregate layout.
    Better fit for required query model.
~~~

These descriptions are hypothetical examples, not tied to specific vendor products.

### 36.1. Frame the Decision Question Properly

If 70% of traffic reads cached Product Details and 25% runs checkout requiring atomic invariants, System A might win YCSB while System B fits the business better—or the application must redesign its data model for System A to comply.

### 36.2. Compare Across a Workload Matrix

Benchmark direct CRUD, transactional workflows, indexed queries, tenant skew, cold cache, CDC lag, failover, and soak endurance—labeling the source and scope of every metric.

### 36.3. Enforce Quality Gates

Exclude any candidate from the final performance comparison if it breaks mandatory business invariants. "Faster by dropping data correctness" is not a valid win.

### 36.4. Compare Cost Under Equal Conditions

Compute dollars per 1,000 successful checkouts within p99 SLO, including replication, backups, and network egress. Never compare ops/s across unnormalized deployment footprints.

### 36.5. Scoped Conclusions

For example: "Under a 95% primary-key GET workload, 2 KiB payloads, 10M records, and 3-AZ deployment, System A achieved lower p99; on the transactional checkout workflow, System B passed all invariants and SLOs while System A lacked a passing implementation." That beats saying "A is faster than B."

## 37. Minimum Realistic Benchmark Matrix for NoSQL

| Scenario | Typically Appropriate Tool | Metrics Beyond Raw ops/s |
|---|---|---|
| Random key GET | YCSB | Cache hit rate, p99, read consistency |
| Hot-key update | Custom YCSB binding/harness | CAS conflicts, retries, invariants |
| Scan/range query | Query harness / compatible YCSB E | Rows/pages scanned, fan-out, query plan |
| Search/filter/sort | API harness | p99, index lag, result correctness |
| Create Order | API/workflow harness | Transaction outcomes, idempotency |
| Checkout saga | Workflow runner | Time-to-final-state, compensations |
| CDC updates | Source + consumer harness | Lag, replay, dropped/duplicate events |
| TTL/deletes | Long-running lifecycle test | Tombstones, cleanup/visibility lag |
| Cold cache | API load + cache metrics | Origin QPS, stampedes, recovery |
| Failover | Fault injection | Recovery time, durability, errors |
| Noisy neighbor | Multi-tenant harness | Per-tier p99 and fairness |
| Write-heavy soak | Long-running YCSB/custom | Compaction debt, disk growth, p99 drift |
| Backup/restore | Recovery drill | RPO/RTO, checksums, consistency |

### 37.1. Pass the Correctness Gate First

Every candidate must pass required transaction, authorization/tenant isolation, idempotency, schema, TTL/delete, and replay tests; throughput only ranks **valid candidates**.

### 37.2. Single-Operation Testing Is Never Enough

Whenever an application exercises diverse access patterns, replace a single "YCSB score" with a workload matrix.

### 37.3. Relative vs. Absolute Performance

Relative speedups guide tuning comparisons; absolute p99, throughput, and error rates drive capacity planning. Report both.

### 37.4. Variance and Confidence Intervals

Report medians, trial counts, range/IQR, or valid confidence intervals—never present one best run as representative.

## 38. Benchmark Execution Runbook

### Step 1 — State the Question and SLO

For example: "Can the database sustain 5,000 successful reservations/s with final-outcome p99 < 300 ms and zero oversells during a single-node failure?" Numbers are illustrative—substitute real product goals.

### Step 2 — List Semantics

Primary-key reads, CAS, transaction boundaries, durability/ACK rules, consistency levels, retries, idempotency, and source vs. projections.

### Step 3 — Gather or Model Workload Characteristics

Request mix, sessions, key popularity, hot tenants, payload size histogram, query patterns, think time, bursts, and data lifecycle. When production traces are unavailable, state assumptions and run sensitivity checks.

### Step 4 — Pick Tools by Layer

YCSB for core DB operations; API tools for HTTP/gRPC; custom harnesses for domain transactions, CDC, and invariants.

### Step 5 — Prepare a Realistic Dataset

Seed realistic record counts, sizes, indexes, schema versions, and hot keys. Never copy real PII into test beds without explicit authorization and anonymization.

### Step 6 — Standardize Environment

Lock DB version, instance size, region/AZ layout, replica counts, read/write concerns, disk/IO limits, caches, networking, SDK version, and client placement.

### Step 7 — Verify Generator Headroom

Ensure client CPU/network do not saturate before the DB. Verify offered vs. achieved rates and scale out generators if needed.

### Step 8 — Warm-Up and Steady State

Separate cold-start, warm-up, and measurement phases. Wait until compaction and replica lag satisfy entry criteria.

### Step 9 — Sweep Load Profiles

Run step, ramp, spike, and soak tests; collect throughput, histograms, error categories, retries, server metrics, source/projection lag, and resource costs.

### Step 10 — Verify Invariants

Reconcile final state: zero lost updates, zero duplicate orders, non-negative stock, monotonic versions, complete CDC delivery, and strict tenant isolation.

### Step 11 — Repeat and Compare

Run multiple trials with dataset resets/cool-downs; report variance and confidence. Never change configs mid-series silently.

### Step 12 — Publish Scoped Conclusions

Document measured results, assumptions, excluded paths, bottlenecks, pass/fail against SLOs, and concrete next architectural steps.

## 39. Reproducible Benchmark Report Template

~~~yaml
experiment:
  name: "nosql-reservation-capacity"
  purpose: "estimate SLO-constrained business throughput"
  date: "2026-11-14"

versions:
  loadTool: "<name and commit/version>"
  clientRuntime: "<Java/JVM or tool runtime>"
  database: "<product/version>"
  driver: "<SDK version>"

deployment:
  region: "<region>"
  nodes: "<count/size>"
  replication: "<topology>"
  readConsistency: "<mode>"
  writeDurability: "<ACK semantics>"
  indexes: "<schema version>"

dataset:
  recordCount: "<count>"
  keyDistribution: "<uniform/zipfian/trace>"
  payloadSizeP50: "<bytes>"
  payloadSizeP99: "<bytes>"
  hotKeyShare: "<ratio>"
  tenants: "<distribution>"

traffic:
  operationMix: "<by business outcome/operation>"
  offeredArrivalRate: "<req/s>"
  concurrency: "<clients/threads>"
  warmup: "<duration>"
  measurement: "<duration>"
  trials: "<count>"

observed:
  successfulBusinessOpsPerSecond: "<value>"
  p50Latency: "<ms>"
  p95Latency: "<ms>"
  p99Latency: "<ms>"
  p999Latency: "<ms>"
  timeoutRate: "<ratio>"
  throttledRate: "<ratio>"
  conflictRate: "<ratio>"
  retryAmplification: "<attempts/command>"
  originCpu: "<percent>"
  indexOrCdcLag: "<time>"
  invariantViolations: "<count>"

interpretation:
  validFor: "<precise workload/topology>"
  notCovered: "<excluded paths>"
  capacityAtSlo: "<value>"
  costAtSlo: "<currency/operation>"
  evidence: "<logs/dashboards/fixtures>"
~~~

Replace all placeholders with real observed values. A template alone does not prove any benchmark has been executed.

## 40. Common Misconceptions

### "YCSB Workload B represents every read-heavy application"

No. 95/5 is just a sample operation ratio; it omits query shapes, hot-key distributions, user journeys, cache behavior, and real payload structures.

### "Higher YCSB A throughput means faster checkout"

Not when checkout performs conditional multi-step writes, deduplication, outbox commits, and payment orchestration.

### "`READ_MODIFY_WRITE` is a serializable transaction"

Never infer isolation from an operation name; inspect the binding and transaction semantics.

### "YCSB comparisons between two databases are always apples-to-apples"

Not when consistency, durability, indexes, queries, SDK bindings, or data models differ.

### "Higher ops/s is always better"

Not if p99, error rates, throttling, or correctness break SLOs.

### "Mean latency is enough to pick a database"

No. p95/p99/p99.9 and timeout distributions govern real user experience.

### "Users experience database p99 directly"

No. HTTP, caching, auth, multiple round trips, downstream calls, and queuing reshape end-to-end latency.

### "64 threads means exactly 64 requests per second"

No. Thread count controls concurrency; request rate depends on latency, pacing, and think time.

### "Setting a target rate guarantees the backend receives it"

No. Generators can fall short, and requests can be dropped or throttled in flight.

### "Closed-loop tests capture full outage impact"

No; coordinated omission underweights stalls when real user arrivals keep pouring in.

### "Uniform random keys represent real traffic"

Not when whale tenants, trending products, and correlated sessions dominate.

### "One million 1 KiB records behave like one million nested Order documents"

Not across parsing overhead, secondary indexes, updates, size distributions, and record growth.

### "Read-only benchmarks reflect production with compaction"

Not when production executes writes, TTL deletes, CDC, and background maintenance.

### "Turning off consistency to speed up benchmarks still tests the same operation"

No; that changes the correctness contract itself.

### "Dropping timeouts from histograms leaves representative p99"

No; that yields dangerously optimistic figures. Report timeouts separately and document latency definitions.

### "Business rejections count as DB errors"

No; out-of-stock or invalid transitions are often valid business outcomes.

### "A mutation timeout means the source didn't commit"

No; the outcome may be ambiguous, requiring stable `commandId` reconciliation.

### "A high cache hit ratio proves the DB has enough capacity"

Not when cold caches or invalidation storms hit the origin database beyond capacity.

### "A 30-second benchmark predicts long-term write performance"

Not when compaction debt, disk growth, TTL tombstones, or autoscaling take much longer to surface.

### "Keeping server CPU below 50% means we can double throughput"

Not when hot partitions, I/O, locks, quotas, network bandwidth, or latency budgets cap scaling first.

### "A 2% difference in one trial settles the choice"

Not without controlling variance and noise; run repeated trials and apply appropriate statistics.

### "Any tool's ops/s number can be compared directly"

Not when one counts single DB ops, another counts HTTP requests, another counts commits, and another counts completed sagas.

### "Pick the right tool and the workload becomes realistic automatically"

No. Data shapes, distributions, semantics, workflow branches, and environment parity determine realism.

### "Once benchmarks win, skip failover testing"

No. Availability, durability, recovery backlogs, and degraded-mode SLOs are core architectural criteria.

## 41. Review Checklist Before Trusting a Benchmark Chart

1. **Is the exact decision question stated clearly?**
2. **Is the unit of work** a DB op, API call, or business command?
3. **Do operations share identical semantics** for consistency, durability, and atomicity?
4. **Do workload proportions** reflect the real operation mix?
5. **Does key distribution** capture hot tenants and hot records?
6. **Do payload sizes, types, and index shapes** mirror production?
7. **Are dataset cardinality and working set** realistically large?
8. **Are transactions, conditional updates, and idempotency** modeled?
9. **Are indexed queries, scans, and aggregations** benchmarked too?
10. **Are cache hits/misses, cold starts, and invalidations** in scope?
11. **Do foreground and background loads** include CDC, compaction, TTL, and backups?
12. **Do client placement, network RTT, TLS, and auth** match requirements?
13. **Are offered load and achieved load** clearly separated?
14. **Has generator saturation** been ruled out or explicitly reported?
15. **Have closed-loop, open-loop, and coordinated omission** been addressed?
16. **Are p50/p95/p99/p99.9** and histogram units clearly labeled?
17. **Are errors, timeouts, retries, and throttling** reported rather than dropped?
18. **Are the knee point and SLO-constrained capacity** identified?
19. **Are warm-up, measurement, and reset phases** controlled and documented?
20. **Do soak, peak, spike, and failover tests** match production risks?
21. **Are results repeatable** with variance and confidence noted?
22. **Were business invariants reconciled** at the end of runs?
23. **Was cost per successful business operation** calculated?
24. **Are versions, configs, and topology** complete enough to reproduce?
25. **Are conclusions properly scoped** without overclaiming?

## 42. Practice Exercises

### Exercise 1 — Reading Headline Benchmarks

An article claims System A hits 100,000 ops/s while System B hits 80,000 ops/s. List at least ten missing facts needed before concluding A fits your application better.

### Exercise 2 — YCSB Workloads

Describe standard Workloads A–F, their operation mixes, meanings, and real product examples that each workload **fails** to model fully.

### Exercise 3 — Crafting a Read-Heavy Workload

Design a YCSB config with 80% READ, 15% UPDATE, and 5% INSERT; pick `recordcount`, `operationcount`, field sizes, and a Zipfian distribution, explaining your assumptions.

### Exercise 4 — Dataset Size Bias

A test seeds 10,000 records fitting completely in RAM cache, whereas production holds 100 million records. Analyze the bias and design an experiment across two working-set sizes.

### Exercise 5 — Uniform vs. Skewed

Compare two workloads at 10,000 ops/s: uniform keys vs. 80% traffic hitting 1% of keys. Predict differences in partition contention, cache hit ratio, and p99.

### Exercise 6 — Hot Tenant

One tenant drives 60% of traffic on a shared cluster. Design a noisy-neighbor test, measure other tenants' p99, and propose quota/partitioning strategies.

### Exercise 7 — Record Growth

An Order starts at 1 KiB and grows to 12 KiB over 30 updates. How do you construct a dataset reflecting size histograms and update amplification?

### Exercise 8 — Query Shape

YCSB primary-key `READ` takes 2 ms while `GET /orders?status=PENDING&sort=createdAt` takes 500 ms. Explain why and choose appropriate tools to test the query.

### Exercise 9 — Workload F

A binding implements RMW as `GET` followed by a blind `UPDATE`. Does it prevent lost updates? Design a custom CAS test if business rules require it.

### Exercise 10 — Throughput

A client attempts 20,000 ops/s, with 15,000 succeeding, 3,000 timing out, and 2,000 throttled. Report offered, achieved, and error rates, and explain why 20,000 cannot be called successful throughput.

### Exercise 11 — Latency

Given 99 requests at 5 ms and one request at 1,000 ms, compute the mean, describe the tail, and explain why averages fail to reflect slow user experiences.

### Exercise 12 — SLO-Constrained Capacity

Given a table of offered load, success rate, and p99 across load steps, determine the highest sustainable level meeting `p99 < 200 ms` and `errors < 1%` instead of chasing peak raw throughput.

### Exercise 13 — Little's Law

An application sustains 4,000 req/s with 100 ms average end-to-end latency in steady state. Estimate average concurrency and state the assumptions required.

### Exercise 14 — Coordinated Omission

A closed-loop client blocks for 5 seconds waiting on a stalled database before sending its next request. Explain why missed arrivals during the stall go unrecorded and how open-loop tests help.

### Exercise 15 — Client Bottleneck

Server CPU is 30%, client CPU is 100%, and adding threads stops raising throughput. Plan how to confirm generator saturation and scale out load generators.

### Exercise 16 — Caching

Direct-DB YCSB yields 20 ms p99, while the Product API caches 95% of reads. Explain why API p99 cannot be deduced from YCSB directly and design a cold-cache test.

### Exercise 17 — Durability

System A uses local async ACKs; System B requires durable majority commits. Why can't you declare A faster for the same write contract? Design a test matching durability scopes.

### Exercise 18 — Multi-Record Transaction

Checkout updates Inventory, Order, and Outbox. Design a command-driven benchmark classifying `COMMITTED`/`REJECTED`/`PENDING` and measuring time-to-final-outcome.

### Exercise 19 — OCC Contention

Two clients reserve the same hot SKU using version guards. Design a concurrent-writer test with whole-unit retries, invariant checks (`available >= 0`), and conflict accounting.

### Exercise 20 — Unknown Commit

The server commits an Order, yet the response drops. What goes wrong if a benchmark retries using a fresh `commandId`? Design stable keys and authoritative reconciliation.

### Exercise 21 — k6 HTTP

Write a `constant-arrival-rate` k6 scenario for a Product API, choosing arrival rate, VUs, thresholds, key pools, and `dropped_iterations` reporting.

### Exercise 22 — Gatling/Locust Journey

Build a browse → cart → checkout user journey with think time, out-of-stock branches, and repeat user behavior. Compare its DB operation mix against YCSB A/B.

### Exercise 23 — JMH

Pick a Java JSON codec and benchmark serialization throughput with JMH; explain why that result is not end-to-end database throughput.

### Exercise 24 — CDC

The source DB processes 50,000 writes/s while the consumer processes 30,000 events/s. Calculate backlog growth per second, identify retention risks, and list metrics to track.

### Exercise 25 — Soak Testing

A system runs smoothly for 5 minutes before p99 jumps after an hour due to compaction backlog. Design a soak test tracking CPU/IO/disk/compaction metrics to expose debt.

### Exercise 26 — TTL and Deletes

Production sees 10% deletes/expirations while YCSB never deletes anything. Propose a custom workload capturing tombstones and cleanup impact.

### Exercise 27 — Failover

Design a node-loss load test measuring time-to-recover, ACK durability, error rates, p99, retry storms, and source CDC lag.

### Exercise 28 — Cost

System A serves 8,000 successful ops/s at cost X; System B serves 7,000/s at cost Y. Compute cost per 1,000 business operations under identical SLOs and explain why raw ops/s falls short.

### Exercise 29 — Variance

Three trials show p99 of 50, 51, and 180 ms. Propose how to investigate the anomaly, run more trials, audit setup, and avoid reporting the lowest single run as headline performance.

### Exercise 30 — Experiment Design

You want to measure the impact of adding a new GSI. Hold topology, dataset, key distribution, operation mix, and load fixed; run before/after trials with resets and measure index write amplification.

### Exercise 31 — Multi-Region

70% of users reside in Southeast Asia while databases span two regions. Design geographically placed load generators, consistency modes, cross-region write tests, and regional p99 SLOs.

### Exercise 32 — Anti-Pattern Report

A benchmark report states: "YCSB B reached 100k ops/s, so our system handles 100k checkouts/s with zero errors because timeouts were excluded from histograms." Critique the logic and rewrite a properly scoped conclusion.

### Exercise 33 — Trace Replay

Design a pipeline extracting anonymized production access patterns—retaining key popularity, tenant tiers, and think time while stripping PII—to build trace-based workloads, noting how historical timestamps affect test environments.

### Exercise 34 — Correctness Gate

One database updates in 4 ms p99 yet drops updates under contention; another takes 9 ms while enforcing CAS cleanly. Define the correctness gate required before ranking speed and design the verification test.

### Exercise 35 — End-to-End Plan

Given Product + Checkout + CDC + Redis, design a three-layer benchmark plan spanning YCSB, API load, and business workflow/fault tests; define dataset, concurrency, distributions, SLOs, invariants, retention, cost, and decision criteria.

---

**Conclusion:** **YCSB is a valuable tool for benchmarking standardized database operations**, especially for comparing read/write load curves, data-size effects, key distributions, and saturation within a well-defined topology. Yet YCSB **does not inherently model business workflows**: out of the box it ignores multi-step checkouts, authorization, conditional transactions, outbox/CDC pipelines, caching layers, multi-tenant skew, retries/unknown commits, and asynchronous completion. To evaluate real-world NoSQL systems, start from **business invariants and SLOs**, craft workloads matching actual product access patterns, data shapes, and traffic; combine k6/Gatling/JMeter/Locust or custom Java harnesses as needed; measure **offered vs. achieved load, p99/tail latency, errors, retries, durability, consistency, cost, and recovery**; reconcile final authoritative state, repeat experiments, and publish clearly bounded conclusions. **An ops/s figure only means something when you know exactly what work was done, under what conditions, and with what data guarantees.**
