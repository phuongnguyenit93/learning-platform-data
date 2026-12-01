# Distinguishing Application, Network, CPU, Memory, and Storage Limits

A slow NoSQL query **does not necessarily mean a slow disk**, nor does “low CPU mean the database is not overloaded”. From the moment a Java application receives a request until it returns a response, work can wait in HTTP queues, wait for permits and connection pools, hit network latency, bottleneck on coordinator CPU, miss caches due to insufficient RAM, read excessively from storage, or hit a hot shard/partition. Often **multiple bottlenecks chain together or amplify one another**.

This lesson belongs to the **Performance and Benchmarking** chapter of the **NoSQL Databases** module. The goal is not memorizing a checklist of “add threads, add RAM, upgrade SSDs”, but building a **methodology to isolate real limits from measurements**, separate symptoms from root causes, design falsifiable experiments, and optimize the right layer.

> **Central principle:** Trace the **path of a logical request** while simultaneously observing **arrival rate, useful throughput, latency distribution, queueing, utilization, saturation, and errors** at every resource. A single metric—especially average CPU or p50—never suffices to diagnose a bottleneck.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **bottleneck**, **saturation**, **utilization**, **latency**, **throughput**, **service time**, **queue wait**, and **retry amplification**.
2. Decompose latency from a Java client to NoSQL and back into application time, connection/pool time, network, server CPU, memory/cache, and storage.
3. Apply **RED** (*Rate–Errors–Duration*) and **USE** (*Utilization–Saturation–Errors*) models to pinpoint bottlenecks.
4. Use **Little’s Law** to relate throughput, mean response time, and in-flight work within **a defined measurement boundary**.
5. Recognize symptoms of **application bottlenecks**: queues, blocked threads, pool exhaustion, serialization, connection leaks, GC, retries, and rate limiting.
6. Recognize **network bottlenecks**: RTT, bandwidth, packet loss/retransmissions, DNS/TLS, TCP congestion, and cross-region latency.
7. Distinguish CPU saturation, lock/contention, CPU quota throttling, skew/hot partitions, executor stalls, and low CPU caused by I/O waits.
8. Analyze memory pressure: heap allocation/GC, RSS, page cache, working set, cache hits/misses, swap, OOM, and compaction-memory pressure.
9. Analyze storage: IOPS, throughput, queue depth, p95/p99 device latency, fsync, WAL, compaction, SSD/NVMe, and cold reads.
10. Design load tests with representative workloads, controlled experiments, fault injection, dashboards, runbooks, and evidence-backed conclusions.

## 2. Running Case: Java Order API Querying NoSQL

An Order API service runs 16 Java pods connected to a 6-node NoSQL cluster. At low load, a keyed Order lookup takes 12–25 ms. During a sales campaign, charts show:

~~~text
Traffic:
  2,000 HTTP requests/s (steady)

Observed:
  GET /orders/{id} p50:  30 ms
  GET /orders/{id} p99: 780 ms
  HTTP error rate:       2.0%
  App CPU average:      42%
  Database CPU average: 38%
  Retry attempts:       rising sharply
  Search/cache misses:  rising
~~~

These are illustrative numbers. **Question:** Are we short on CPU? Should we raise the pool from 50 to 200? Add database RAM? Add nodes? Switch to faster SSDs?

You cannot answer from these numbers alone. For example:

- Only **one CPU core** on one node is at 100%, while node average CPU remains 38%.
- One **hot partition key** builds deep queues while other nodes sit nearly idle.
- The Java connection pool is held by unclosed cursors/transactions while the database server is mostly idle.
- JVM stop-the-world GC pauses push p99 up outside server processing time.
- 200 ms inter-region network RTT across multiple round trips drives p99 up.
- A new read pattern lowers cache hit rates, increasing storage read latency.
- SDK timeouts retrying 3x turn 2,000 logical requests/s into 5,000–6,000 DB attempts/s.

Accurate diagnosis must **identify which step increased in duration and why**.

### 2.1. Path of a Request

~~~mermaid
flowchart LR
    U["Caller / Load Generator"] --> LB["Load balancer"]
    LB --> A["Java HTTP server"]
    A --> Q["App queue / bulkhead"]
    Q --> P["NoSQL client pool"]
    P --> N["TCP/TLS / Network"]
    N --> C["NoSQL coordinator"]
    C --> R["Shard / Replica"]
    R --> M["RAM / cache"]
    M --> D["Storage / WAL / LSM"]
    R --> C
    C --> A
~~~

A query may hit multiple replicas, index segments, or partitions. The diagram shows a conceptual path; **not every engine organizes coordinator–replica–cache–disk identically**.

### 2.2. One Request Can Generate Many DB Operations

~~~text
HTTP request #R42
  -> read user session
  -> read Order
  -> read 8 OrderItems
  -> retry Order once on timeout
  -> write audit record
~~~

HTTP latency depends on fan-out, execution model (sequential vs parallel), backpressure, and retries. **HTTP RPS does not equal DB RPC/s.**

## 3. Core Concepts: Load, Capacity, and Limits

### 3.1. Useful Throughput Differs from Attempt Count

**Logical throughput** is the number of valid business requests completed per second.

**Attempt throughput** can be total DB RPCs sent, including retries, speculative attempts, and duplicate requests.

Example:

~~~text
Logical read operations/s: 1,000
Average attempts/op:      1.8
DB RPC attempts/s:        1,800
Useful read results/s:    930
~~~

If dashboards show only “1,800 DB requests/s”, you may overestimate productivity when 800 extra attempts are mere retries.

### 3.2. Utilization Differs from Saturation

**Utilization**: Fraction of time or capacity a resource is busy—e.g., one CPU core busy 95% or a disk device busy 90% (exact calculation depends on the metric source).

**Saturation**: Demand exceeds immediate serving capacity, producing **queueing, throttling, rejections, contention, or growing wait times**. A resource can be highly utilized with little queueing yet; conversely, a system can show **low global average utilization while one sub-component is saturated**.

### 3.3. Bottlenecks Shift When You Optimize

~~~text
Before:
  Query CPU cost high -> 500 ops/s

After reducing CPU cost:
  Storage becomes saturated -> 750 ops/s

After better cache:
  Network bandwidth becomes limiter -> 1,100 ops/s
~~~

Optimizing one layer routinely **exposes the next limit**. Never expect a single change to remove every scaling ceiling.

### 3.4. Latency and Service Time

**Response time** typically comprises **queue wait + service time + path overhead**.

Example:

~~~text
App queue wait:          180 ms
Pool acquire wait:       220 ms
Network round trips:      20 ms
NoSQL server execution:   35 ms
Serialization:             8 ms
Total approximate:       463 ms
~~~

If you measure only `server execution=35 ms`, the query looks “fast” in DB metrics while still **slow to users**.

### 3.5. p50, p95, and p99 Are Not the Mean

If p99=800 ms, roughly 1% of observations have latency **at or above that percentile region** per the calculation definition. It does not mean every request takes 800 ms, nor does it state the mean.

Tail latency matters because APIs fan out multiple queries:

~~~text
One HTTP request needs 20 independent DB reads in parallel.
Its response completes when the slowest required read completes.
~~~

In an idealized independent model, if each subrequest has a 1% chance of exceeding threshold \(t\), the probability at least one of 20 exceeds \(t\) is:

\[
1-(1-0.01)^{20}\approx18.2\%
\]

This is an illustrative probability example; in real systems, latencies can be **correlated** via shared shards, caches, networks, or GC, so the independence formula does not apply blindly.

## 4. RED and USE: Two Complementary Lenses

### 4.1. RED for Services and Endpoints

| Signal | Question | Example |
| --- | --- | --- |
| **Rate** | How many requests actually arrive/complete? | requests/s, DB operations/s |
| **Errors** | How many requests fail, throttle, or are rejected? | 5xx, timeouts, CAS conflicts |
| **Duration** | What is the latency distribution? | p50, p95, p99, histogram |

RED detects **user impact**, but does not directly tell you which resource is saturated.

### 4.2. USE for Resources

| Signal | Meaning | Example |
| --- | --- | --- |
| **Utilization** | How busy is the resource | Per-core CPU usage, NIC throughput |
| **Saturation** | Is work queueing or lacking capacity | Run queue, pending pool, disk queue |
| **Errors** | Which errors the resource emits | Disk I/O errors, TCP retrans, OOM |

USE identifies **bottlenecks** and tests hypotheses about specific resource types.

### 4.3. Combined Matrix

~~~text
RED tells you:
  GET Order p99 is now 800 ms and error rate rises.

USE tells you:
  App pool pending acquires rise to 500;
  Database CPU has no matching increase;
  Database service time remains 20 ms.

Hypothesis:
  App-side connection acquisition/pool lifecycle is bottleneck.
~~~

Do not stop at the hypothesis. Inspect active connection lifetimes, driver topology, cursor leaks, per-server pools, and run a controlled change.

### 4.4. Choose the Right Metric Scope

Every metric needs meaningful dimensions:

- Endpoint/operation class: point-read, scan, write, transaction.
- Service instance/pod and deployed version.
- Cluster, region, shard/node, or database namespace.
- Read/write consistency and request size.
- Success, timeout, throttle, connection failure.

Never push raw `userId`, `orderId`, or `tenantId` into **time-series metric labels** with unbounded cardinality. High-cardinality key details belong in controlled logs/traces.

## 5. Little’s Law: Throughput, Mean Latency, and In-Flight Work

In steady state over the same observation boundary:

\[
L = \lambda W
\]

Where:

- \(L\): Average number of work items in the system.
- \(\lambda\): Average completion throughput (items/second).
- \(W\): Average time a work item spends in the system (seconds).

If the database completes 1,500 logical operations/s with a mean system time of 40 ms:

\[
L=1500\times0.040=60
\]

Meaning roughly 60 operations are **inside the measurement boundary** on average, potentially including both waiting and executing work.

### 5.1. Do Not Plug p99 Instead of Mean and Call It Little’s Law

~~~text
Incorrect:
  L = QPS * p99 latency (as "Little's Law")
~~~

Little’s Law fundamentally uses the mean. You can use p99 for a **headroom heuristic** if you state the assumption explicitly, but never turn it into a mandatory connection count.

### 5.2. Scope Determines the Conclusion

If measuring from HTTP ingress to response, \(L\) is **average HTTP requests in the system**.

If measuring from DB client operation submit to completion, \(L\) is **average DB operations in client/driver scope**.

To estimate connections occupied, account for driver request multiplexing and actual connection hold times.

### 5.3. When the System Is Overloaded and Unstable

If arrival rate persistently exceeds capacity, queues grow continuously; steady-state averages cannot yield an **optimal capacity** from a few snapshots. Apply load shedding, bounded queues, or arrival-rate control before measuring steady state.

## 6. Form a Hypothesis Before Changing Configuration

A disciplined workflow:

1. **Pinpoint the symptom:** Which endpoint's p99, since when, and how many requests are affected?
2. **Decompose time:** Request queue, connection acquire, network, server, serialization.
3. **Identify the first saturated resource:** CPU core, pool, link, disk, shard, GC, or admission.
4. **State a falsifiable hypothesis:** “The pool is too small”, not “the database is slow”.
5. **Choose a measurement/experiment:** Increase the pool in one canary under constant load and watch server/queues.
6. **Check against SLOs and business throughput:** Did real latency and errors drop? Did backend overload worsen?
7. **Close the conclusion on evidence** and monitor the new limit.

### 6.1. Example of a Falsifiable Hypothesis

**Hypothesis:** Max pool 30 is too small for point reads; requests wait to acquire while the DB is idle.

**Prediction:** At constant load, increasing the pool 30→45 makes **pool wait drop**, DB throughput rise or hold steady, p99 improve, and **DB queues not degrade**.

**Falsification:** Pool wait drops, yet DB p99/timeouts climb, active server operations soar, or the hot shard remains the bottleneck. In that case, the pool was simply the **visible queue** throttling an already-saturated backend.

### 6.2. Controlled Experiment

Never change **pool size, query index, CPU request, disk type, and retry policy** simultaneously and attribute results to one cause. Change one factor at a time, hold workload comparable, and keep baseline/canary/rollback ready.

### 6.3. Measurement Environment

CPU frequency scaling, JIT warm-up, JVM GC, cache warm-up, network paths, and dataset sizes all alter outcomes. Querying 1,000 times over 100 fully cached rows does not represent production with hundreds of millions of records and hot partitions.

## 7. Overview of Limits and Symptoms

| Dominant Limit | Prominent Symptoms | Metrics to Cross-Check | Raising What **Unlikely Helps** |
| --- | --- | --- | --- |
| App / queue / pool | Queue wait, pending acquires, blocked threads | App in-flight, executor queue, pool wait | Adding DB RAM |
| Network / RTT | Latency varies by region, retrans, TCP timeouts | RTT, loss, bandwidth, per-hop trace | Adding DB CPU |
| CPU | High per-core, run queue, CPU throttling | CPU usage/quota, cycles, flame graph | Only adding connections |
| Memory / cache | GC pauses, page faults, cache misses, swapping | Heap/GC, RSS, cache hits, RSS vs limits | Only adding threads |
| Storage | Disk read/write queues, high fsync latency, compaction stalls | IOPS, MB/s, await, p99 device latency | Only raising connection pool |
| Hot partition | One shard saturated, others idle | Per-key/per-shard distribution | Uniform node scaling without repartitioning |
| Lock / tx contention | Aborts/conflicts/retries climb | Conflict counts, lock wait, CAS/LWT latency | Raising connections |
| Retry storm | Attempts/s outpace logical ops/s | Attempts per operation, timeout classes | Increasing retry count |

### 7.1. Limits Often Cascade in Chains

~~~text
Index miss -> more disk IO
   -> slower DB response
      -> more connections held
         -> pool wait grows
            -> HTTP timeout
               -> retry amplification
                  -> more disk IO
~~~

Looking only at **pool wait** treats the tail end of the chain. Track **onset timestamps** and cause-and-effect across every tier.

## 8. Java Application Limits: Do Not Mistake Client Bottlenecks for Database Limits

In Java, multiple queues can exist simultaneously:

~~~text
HTTP accept backlog
  -> framework request queue
  -> application business executor
  -> semaphore / bulkhead
  -> SDK asynchronous pending queue
  -> connection pool acquire
  -> network
  -> NoSQL server
~~~

If the **earliest queue wait** appears inside the JVM, the database may not be the culprit. Conversely, a slow DB server causes app resources to be **held longer**, creating JVM queues as a secondary effect.

### 8.1. Connection Pool Exhaustion

Symptoms:

- `activeConnections` pinned near max for extended periods.
- `pendingAcquires` and `acquireWaitP99` climb.
- Many threads in `WAITING`/`TIMED_WAITING` on the pool.
- Connection creation/close rate spikes during autoscaling/failover.

Possible causes:

1. Pool genuinely smaller than required concurrency.
2. Slow DB operations holding connections longer.
3. Unclosed cursors/sessions/transactions.
4. Async task fan-out generating excessive pending requests.
5. Driver uses **per-server pools**, and one server is saturated while total pool looks unfilled.

**Do not raise max pool size before distinguishing these five possibilities.**

### 8.2. Thread / Executor Saturation

Suppose an executor has 16 workers and a 5,000-task queue:

~~~text
activeThreads = 16 / 16
queuedTasks   = 4,500
DB server CPU = low
~~~

If workers are blocked on an external API or application lock, raising the DB connection pool will not help. Adding workers may drain the queue if the backend has headroom; if workers are waiting on an overloaded DB, adding workers just adds pressure.

### 8.3. Blocked Event Loops

In Netty/WebFlux, calling a blocking database driver or `Future.get()` directly on an event-loop thread can stall **many HTTP connections** even while the database replies fast. Symptoms:

- Rising event-loop lag.
- Low/moderate CPU.
- Thread dumps showing event-loop threads waiting on sockets/monitors/sync calls.
- Active request count climbs without matching DB operation counts.

Fix by using a **true async driver** or offloading blocking calls to a bounded executor—never an unbounded executor that masks the bug.

### 8.4. Serialization / JSON Mapping Consumes CPU and Heap

A query returning a 10 MB document may be fast on the DB while Java burns CPU to:

~~~text
decode BSON/JSON/protobuf
  -> build object graph
  -> mapping/validation
  -> filter fields
  -> encode HTTP JSON
~~~

Compare **DB response received → HTTP response ready** against **DB server time**. Use CPU/allocation profiling to check if Jackson/Gson/codecs dominate CPU or churn temporary objects.

### 8.5. N+1 Queries

An API reads 1 Order and then issues 100 queries for 100 OrderItems:

~~~text
1 HTTP request
  -> 1 Order lookup
  -> 100 item lookups
~~~

Even at 3 ms per query, 101 sequential round trips add up to hundreds of ms. Adjusting the data model, batching reads, or embedding documents where appropriate reduces load on **app, network, and DB alike**.

In NoSQL, designing access patterns around queries often beats throwing CPU or network hardware at the problem.

### 8.6. Application Lock Contention

Example code placing a global `synchronized` lock around every DB call:

~~~java
public synchronized Order findOrder(String orderId) {
    return repository.findById(orderId);
}
~~~

Only one request can enter the method per **service instance**, even with a 100-connection pool. Low CPU does not mean spare capacity; threads may be blocked on locks.

If removing synchronization, ensure repositories/clients and mutable state remain thread-safe. Never strip correctness locks for throughput without replacing synchronization properly.

### 8.7. Local Semaphores and Bulkheads

If capped at 20 in-flight DB operations per pod, exceeding the cap triggers **rejections or waits** by design. That can be **intentional protection** for the DB, not a “broken pool”.

Record separate metrics:

~~~text
admission_rejected
bulkhead_wait_time
bulkhead_inflight
driver_pool_wait_time
db_server_latency
~~~

If `bulkhead_rejected` rises while the server is idle, the limit may be too tight; if the server is already throttling, the bulkhead is doing its job.

### 8.8. One Long-Lived Client, Short-Lived Resources

Wrong:

~~~java
public Order handle(String id) {
    MongoClient client = MongoClients.create(uri);
    return readOrder(client, id);
}
~~~

Creating a client per request continuously churns pools, TLS handshakes, threads, and monitors. Create high-level driver clients **once per component lifecycle**, close on shutdown, and properly close cursors/explicit sessions.

### 8.9. Client-Side Throttling Is Not Server Throttling

An SDK or cloud client may enforce retry quotas, adaptive rate limiters, and HTTP max concurrency. When the client rejects via a local limiter, DB server metrics do not rise. When the server throttles, the client may retry. Distinguish **which side rejected** and count attempts.

## 9. Java Diagnostic Patterns for Application Limits

### 9.1. Timing Each Stage

Conceptual wrapper:

~~~java
long start = System.nanoTime();
Permit permit = admission.tryAcquire();
long afterAdmission = System.nanoTime();

ConnectionLease lease = pool.acquire();
long afterAcquire = System.nanoTime();

Order order = repository.findByIdUsing(lease, id);
long afterDb = System.nanoTime();

return serialize(order);
// Use finally/AutoCloseable for permit and lease
~~~

This is pseudocode explaining milestones, **not runnable JDBC/NoSQL SDK code**; most NoSQL drivers manage connection leases internally and do not expose `pool.acquire()` like this.

In production implementations, use **driver metrics/listeners, tracing spans, and monotonic stopwatches** via SDK-supported hooks.

### 9.2. Reading Thread Dumps in Context

Java thread states:

- `RUNNABLE`: May be executing on CPU or performing native/socket I/O depending on platform/JVM; never infer 100% CPU from `RUNNABLE` alone.
- `BLOCKED`: Waiting on a Java monitor.
- `WAITING`: Waiting indefinitely on a synchronization primitive.
- `TIMED_WAITING`: Waiting with a timeout.

Capture multiple thread dumps spaced apart to separate transient stacks from **persistent stalls**, then correlate with CPU profilers and pool metrics.

### 9.3. GC Pauses vs App Blocked

If all request latencies spike together in 200 ms bursts while Java GC logs report 200 ms pauses, that points to memory/GC—do not blame the network just because HTTP socket responses arrive late.

### 9.4. Avoid Non-Monotonic Timestamps for Duration

§System.nanoTime()§ suits elapsed time inside one JVM. Use §Instant.now()§/wall-clock for audit timestamps and cross-service traces, accounting for clock skew; never subtract timestamps across unsynchronized hosts to compute exact RTT.

## 10. Network Limits: RTT, Bandwidth, Packet Loss, and Connection Setup

A NoSQL request needs more than backend CPU. It must **traverse the network** across applications, load balancers, database coordinators, replicas, and potentially cloud storage services.

### 10.1. RTT Sets a Floor

A simple request-response needs at least one **network round trip** between caller and endpoint once connected. If the app sits in region A and the database in region B with 70 ms RTT, 5 sequential round trips contribute **at least ~350 ms of network RTT** before DB execution, TLS setup, and app work.

This is an approximation depending on topology and protocol; pipelining, multiplexing, and parallelism change critical-path round trips.

### 10.2. Latency vs Bandwidth

**Latency** dominates small, sequential requests.

**Bandwidth** dominates large payloads or high-volume streams.

For example, transferring 100 MiB over a 100 Mbit/s link, ignoring all overhead and at full link utilization:

\[
100\ \mathrm{MiB}\times8/(100\ \mathrm{Mbit/s})
\approx8.39\ \mathrm{s}
\]

Using \(100\ \mathrm{MiB}=104,857,600\) bytes and \(100\ \mathrm{Mbit/s}=100,000,000\) bits/s. Real transfer time is usually longer due to TCP, congestion, and source/destination limits.

### 10.3. High RTT with Spare Bandwidth

A 2 KiB point lookup remains slow across high inter-region RTT even at 3% NIC utilization. Faster SSDs will barely help if network RTT dominates.

### 10.4. Bandwidth Saturation

An 8 GiB scan or bulk CDC replication can max out NIC egress. Symptoms:

- Bytes/s approaching provisioned network cap.
- Drops/queues at NIC or vSwitch.
- Large document transfers/scans colliding with point reads.
- Latency scaling with payload size or concurrent transfers.

Distinguish cloud instance egress caps, load balancer/appliance limits, private links, NAT gateways, and DB node NICs.

### 10.5. Packet Loss and TCP Retransmissions

Even with spare nominal bandwidth, packet loss/retransmissions shrink TCP congestion windows and inflate tail latency. Symptoms:

- Rising TCP retransmission counts.
- Rising RTT variance/jitter.
- Timeouts, resets, and connection errors.
- Specific AZs, regions, or hosts hit harder.

Do not assume every retransmission means broken network hardware; host CPU, NIC buffers, retransmission policies, and app bursts can contribute.

### 10.6. DNS, TCP, and TLS Setup

When services open new clients per request or reconnect en masse, latency includes:

~~~text
DNS resolution
TCP handshake
TLS handshake / auth
server protocol negotiation
first query
~~~

Each step carries overhead; client reuse and connection pooling curb churn. However, do not hold idle connections forever if firewalls/LBs silently drop idle sockets.

### 10.7. Nagle, Buffering, and Message Framing

With many small writes, buffering, Nagle/delayed ACK, or app flush strategies can affect latency in some protocols. Tune socket flags only when traces prove that layer is the bottleneck; never toggle `TCP_NODELAY` blindly across all NoSQL drivers.

### 10.8. Cross-AZ / Cross-Region Replication

A write whose consistency level waits on multiple replicas can stall on the **network path to a slow replica**. Adding app CPU cannot shrink cross-region RTT. Relaxing consistency/quorums for better latency alters **durability/availability semantics**; never do so without verifying data requirements.

## 11. Diagnosing Network Issues with Bounded Measurements

### 11.1. Compare the Same Query from Different Locations

Example:

| Client Location | p50 | p99 | Hint |
| --- | ---: | ---: | --- |
| Same AZ as DB | 12 ms | 28 ms | Local path healthy |
| Different AZ | 15 ms | 45 ms | Added RTT/variance |
| Different Region | 110 ms | 260 ms | Suspect network path |

Values are **illustrative hypotheticals**, not real SLAs.

If DB server execution time stays constant while client p99 climbs by region, inspect network, TLS/setup, routing, proxies, and retries.

### 11.2. Ping Is Not a DB Request Measurement

ICMP ping may be filtered/deprioritized and does not exercise real paths, ports, TLS, or DB protocols. Use driver operation metrics, TCP RTT/network instrumentation, and synthetic probes **along the exact network path**.

### 11.3. Use Authorized Tools

In environments where you have observation permissions:

~~~text
ss -tin             # TCP socket state/RTT, Linux
sar -n DEV 1         # network interface throughput
sar -n TCP,ETCP 1    # TCP retransmission/errors
ip -s link           # interface counters
~~~

Availability and syntax vary by OS/kernel/container; managed cloud services rely on provider metrics. Never capture full customer-data packets in production without authorization and privacy controls.

### 11.4. Where Do Network Timeouts Happen?

Distinguish:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Connection reset / idle eviction.
- Socket read timeout.
- DB client operation deadline.
- Database query timeout.

A `SocketTimeoutException` does not prove packet loss; a slow DB server simply failing to reply before the deadline causes it too.

## 12. CPU Limits: Low Average CPU Can Still Hide a Saturated Core or Shard

CPU handles:

- Parsing/serializing requests.
- Query planning/execution.
- Document decoding/encoding, compression/encryption.
- Index maintenance.
- Hashing, filtering/sorting/aggregation.
- Compaction orchestration.
- Replication/consensus.
- JVM GC/JIT and scheduler overhead.

### 12.1. Per-Core CPU Utilization

A 16-core host at 30% overall CPU may have one single-threaded task pinning **one core at 100%**:

~~~text
Core 0: 100%
Core 1–15: mostly idle
Average CPU: can still look low
~~~

If a critical single-threaded event loop or lock owner is saturated, adding connections will not parallelize it.

### 12.2. CPU Quotas and Throttling in Containers

A pod with a 1 vCPU limit on a 32-core node keeps node-average CPU tiny, yet the pod can suffer **CFS bandwidth throttling** upon exhausting its quota.

Symptoms:

- Container CPU near its limit.
- `container_cpu_cfs_throttled_*` metrics rising per cgroup mode.
- p99 spikes aligning with throttling periods.
- Plenty of idle cores on the host.

**40% host CPU never rules out CPU saturation inside a container.**

### 12.3. Runnable Queues

A long OS run queue alongside busy cores signals CPU demand exceeding capacity. However, Linux load average also counts tasks in uninterruptible I/O wait, not CPU alone. Pair it with per-core utilization and scheduler/cgroup metrics.

### 12.4. Is CPU High on the Java Client or the DB Server?

If app CPU is high and DB server CPU is low:

- JSON mapping/serialization.
- Regex/validation.
- DTO conversion.
- Compression.
- Client-side Java sorting/filtering of query results.
- Excessive retries/tracing/logging.

If DB CPU is high and app CPU is low:

- Unindexed scans/filters.
- Many small queries.
- Aggregations/sorts.
- Hot partitions/coordinators.
- Read/write amplification.
- Replication/consensus work.

Identify **which process and stack** burns CPU before resizing the cluster.

### 12.5. Flame Graphs and CPU Profilers

Java Flight Recorder (JFR) or `async-profiler` (where permitted) highlight hot methods. Linux `perf` or database profilers help server-side where accessible (restricted on managed services).

A flame graph visualizes **CPU samples**, not I/O wait time. If requests stall on blocked sockets, CPU flame graphs look sparse; use latency tracing and off-CPU profiling.

### 12.6. Adding CPU Does Not Fix a Bad Query Plan

An unindexed query returning 10 rows while scanning 20 million documents burns huge CPU; adding CPU raises throughput slightly while still wasting resources. Fixing indexes, access patterns, and partitioning yields far bigger gains than raw CPU scaling.

### 12.7. Garbage Collection Also Consumes CPU

GC has two effects:

- **Pause time:** Application threads stop or stall.
- **CPU time:** Collector threads consume cycles and memory bandwidth, shrinking business capacity.

Analyze with JFR/GC logs, allocation rates, heap occupancy, and collection frequency—not total CPU alone.

## 13. CPU Limits from Contention and Hot Partitions

High CPU does not always mean more cores are needed. A coordinator or hot partition can serialize writes by key:

~~~text
1,000 clients -> key "inventory:sku-1"
                     |
               one hot partition
                     |
               CAS/lock/commit bottleneck
~~~

Measure:

- Per-key/partition request distribution.
- LWT/CAS/transaction conflicts.
- Lock wait time.
- Server-side queue depth.
- p99 by partition/node.
- Retries after conflicts.

### 13.1. One Hot Shard Leaves Cluster Average Looking “Healthy”

With 8 shards, one shard at 100% CPU and seven at 20%:

\[
\text{Average}=\frac{100+7\times20}{8}=30\%
\]

Average CPU is 30%, yet keys on the hot shard time out in droves.

### 13.2. Optimization Options Depend on Invariants

- Hash/salt partition keys where single-key atomicity is not required.
- Sharded counters when eventual aggregates are acceptable.
- Batch updates or per-hot-key rate limits.
- Optimize indexes/sorts and avoid fan-out.
- Use a single authoritative queue/serializer when strict ordering is required.

If only one item remains in inventory, never shard a counter into 100 eventual counters and claim it guarantees **no overselling**.

### 13.3. Raising Concurrency Can Reduce Throughput

Requests may contend on locks, compaction, memory bandwidth, or storage. Raising concurrency from 100→1,000 can drop useful throughput due to context switching, retries, and aborts even while attempts/s climb.

### 13.4. Low CPU Does Not Rule Out Lock Contention

When threads block waiting on a lock, CPU stays low while latency skyrockets. Measure lock/monitor contention and transaction conflicts; never assume “add CPU” always helps.

## 14. Memory Limits: Heap, Cache, Page Cache, and Working Set

RAM plays multiple roles in a NoSQL pipeline:

- Java heap for objects, buffers, caches, and async tasks.
- Off-heap/direct memory for network buffers, compression, or native structures.
- OS page cache holding recently read index/data pages.
- Database-managed caches/buffer pools.
- Write buffers/memtables, compaction buffers, transaction metadata.
- Memory for background replication, query execution, and indexes.

**“The server has 64 GB RAM” does not tell you what the workload actually needs.** Access speed depends on the *working set* (actively touched data), cache policies, query shapes, and post-encoding footprint.

### 14.1. Resident Memory, Heap, and Page Cache Are Not the Same

| Concept | Meaning | Common Mistake |
| --- | --- | --- |
| JVM heap | GC-managed object region | Assuming heap equals total Java RSS |
| Off-heap/direct buffers | Memory outside Java heap | Omitting during OOM/container analysis |
| RSS | Physical resident pages of a process | Assuming high RSS definitely means a leak |
| OS page cache | File-backed cached pages | Assuming “used RAM” is always bad |
| Database buffer cache | Engine-managed cache | Assuming DB cache hit covers all index hits |
| Working set | Bytes accessed frequently in workload window | Sizing solely from total database size |
| Swap | Memory pages paged out to disk/backing | Believing swap never hurts tail latency |

A 12 GB RSS process with an 8 GB Java heap can be completely normal due to direct buffers, metaspace, thread stacks, and native memory—not necessarily a leak. Inspect a **memory breakdown**.

### 14.2. Working Set Determines Cache Effectiveness

Example:

~~~text
Database logical size: 2 TB
Frequently accessed hot set: 20 GB
Usable cache/page cache: 32 GB
~~~

In a point-read workload with strong locality, most requests serve from RAM despite 2 TB total data.

Yet if a campaign expands the hot set to 150 GB, cache misses soar and storage I/O becomes the bottleneck. **Adding CPU will not help** if CPU mostly stalls on disk/page faults.

### 14.3. Cache Hit Ratio Requires Knowing the Denominator

Given:

\[
\text{Cache hit ratio}=\frac{\text{cache hits}}{\text{hits + misses}}
\]

99% sounds great, yet at 100,000 lookups/s that leaves **1,000 cache misses/s**, enough to saturate random disk IOPS. Watch **misses/s, miss latency, read amplification, and working set**, not hit percentage alone.

### 14.4. Massive RAM Cannot Save a Bad Query Shape

A query scanning 20 million documents burns huge CPU and memory bandwidth even when all data fits in RAM. You may need proper indexes, partition pruning, pagination, or access-pattern redesign—not just larger caches.

### 14.5. Cache Thrashing

If two workloads have separate hot sets whose combined size exceeds cache:

~~~text
Interactive Order lookup hot set: 20 GB
Background full scan working set: 150 GB
Usable OS page cache:          32 GB
~~~

The background scan evicts hot interactive pages from cache. Interactive p99 spikes even though average backend CPU barely moves.

Throttling/scheduling scans, routing to dedicated read replicas, or using cache-bypassing scans beats raising connection pool sizes.

## 15. JVM Memory Pressure and Garbage Collection

A Java application can inflate latency even when the database executes quickly.

### 15.1. Heap Allocation Rate

Suppose a response returns 100,000 Orders and maps them into hundreds of thousands of temporary DTOs:

~~~text
Allocation rate: 2 GiB/s
Young GC: frequent
Old heap occupancy: rising
p99 pause spikes: 300 ms
~~~

When latency spikes align with GC logs, cut allocations/response fan-out, inspect object retention and heap sizing—do not just add DB threads.

### 15.2. Memory Leak vs Temporary High Load

Signs of a memory leak:

- Live set after GC climbs steadily over time.
- Heap usage fails to return to baseline after traffic drops.
- Retained objects grow across heap dumps/profiles.
- Off-heap/Netty buffer usage stays elevated when in-flight drops to 0.

A memory spike during a large batch may be **legitimate memory demand**, though still needing bounds. Never call every high-heap graph a leak.

### 15.3. Java Heap Must Not Consume All Container Memory

With a 4 GiB pod limit, setting `-Xmx4g` leaves no room for:

- Metaspace.
- Thread stacks.
- Direct buffers.
- JIT/code cache.
- Native libraries.
- Kernel/container accounting.

The cgroup OOM killer can terminate the pod before Java ever throws `OutOfMemoryError`.

### 15.4. Distinguish Java OOME from Container OOMKilled

| Symptom | Clue |
| --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | Heap too small / retained objects |
| `OutOfMemoryError: Direct buffer memory` | Direct memory pressure |
| Container terminated as `OOMKilled` | Total cgroup/host memory exceeded limit |
| High GC pause time while heap not full | Allocation / collector pressure |
| High page faults / swap activity | OS memory pressure / cold pages |

Confirm by correlating OS, Kubernetes, and JVM metrics and logs at the exact same timestamps.

### 15.5. Java Flight Recorder (JFR)

Where permitted, Java Flight Recorder captures allocations, GC pauses, thread contention, and socket I/O. Tune profiles and retention so observability itself adds minimal overhead and avoids capturing sensitive data.

### 15.6. Garbage Collector Tuning Comes After Profiling

Tuning G1/ZGC, heap sizes, or pause targets makes sense after measurement; however, if the app allocates 10 million objects due to N+1 queries and oversized mappings, **fixing query shapes and allocations** is far more durable than GC flags alone.

## 16. Memory on the NoSQL Server: Caches, Memtables, and Compaction

A NoSQL engine relies on RAM to:

- Cache index and data pages.
- Hold memtables before flushing.
- Buffer writes prior to commit/flush per durability contracts.
- Maintain Bloom filters and metadata.
- Hold aggregation/sort working sets.
- Execute compaction and compression.

### 16.1. Cache Misses Turn into Disk I/O

~~~text
Working set grows
  -> cache hit ratio declines
  -> more random reads
  -> disk read queue increases
  -> DB response latency rises
  -> app connections held longer
  -> pool wait increases
~~~

Here app pool wait is **not the root cause**. Raising the connection pool generates even more random reads and worsens disk saturation.

### 16.2. Memory Pressure Triggers Compaction / Write Stalls

In LSM-based databases, write buffers/memtables must flush to SSTables. When flushes/compaction fall behind write rates, the engine may throttle or stall writes. Symptoms can appear as memory pressure, disk I/O, or compaction CPU depending on stage.

### 16.3. Query Spills

Large aggregations/sorts can exceed memory quotas and spill to disk, spiking p99. Where disk spill is supported, adding RAM helps, yet you should also **reduce cardinality, add indexes, pre-aggregate, or bound queries**.

### 16.4. Do Not Sum Per-Instance Caches as One Shared Cache

Two Java pods with 2 GiB caches each do not equal one optimally utilized 4 GiB shared cache; fragmentation, coherence, and invalidations lower efficiency. Similarly, replica caches hold distinct hot keys.

### 16.5. Native Memory on the Database Side

Engines written in Java, C++, or Rust manage heap and native memory differently. Never treat a single `heap used` metric as total database memory. Cassandra uses JVM heap plus off-heap/OS page cache; MongoDB uses WiredTiger cache plus OS memory; Redis focuses on in-memory datasets and eviction; use each engine's native metrics.

## 17. Observing Memory and Paging

A useful metric set:

~~~text
JVM:
  heap used/committed/max
  allocation rate
  GC pause time/count
  old-generation occupancy
  direct buffer usage
  thread count / stacks

Host/container:
  cgroup memory current/limit
  RSS
  page cache
  swap in/out
  major page faults
  OOM events

Database:
  cache hits/misses per second
  eviction rate
  dirty pages / write buffer size
  memory stalls / flush backlog
  query spill count
~~~

### 17.1. Linux Investigation Commands

Illustrative commands on Linux hosts where permitted:

~~~bash
free -h
vmstat 1
cat /proc/meminfo
ps -eo pid,rss,vsz,comm --sort=-rss
~~~

Notes:

- `free` reports cache/buffers, not only strictly “free” RAM.
- `vmstat` reveals swap in/out, runnable, and blocked tasks.
- RSS does not account for shared memory or virtual address space in a single simple way.
- Container/cloud metrics can differ from host-level views.

### 17.2. Non-Zero Swap Alone Does Not Mean Unhealthy

Some historical swap usage does not prove current memory pressure. What matters is **active swap-in/out under high load**, major page faults, and latency impact. For latency-critical databases, active swap thrashing is severe.

### 17.3. OOM and Retry Storms

If one pod OOMs due to buffered futures, Kubernetes restarts it; failed requests get retried by gateways onto remaining pods, overloading them next. That is a **memory → app availability → retry → backend load** cascade, not an isolated heap bug.

## 18. Storage Limits: IOPS, MB/s, Queue Depth, and Latency

Storage persists data, indexes, WAL/commit logs, SSTables/segments, and snapshots. Storage performance is more than “SSD vs HDD”; it includes:

- **Random IOPS**: operations/s at the relevant request size.
- **Sequential throughput**: MB/s or GiB/s.
- **Per-operation latency**: p50/p95/p99 of reads, writes, and fsyncs.
- **Queue depth**: I/Os waiting/executing across layers.
- **Read/write amplification**: how many physical I/Os one logical operation triggers.
- **Tail latency**: variance from SSD GC, compaction, snapshots, and noisy neighbors.
- **Durability cost**: WAL appends/fsyncs, quorum acknowledgments.

### 18.1. IOPS and Throughput Are Two Distinct Ceilings

A device capped at 20,000 IOPS and 400 MiB/s:

With 4 KiB I/O:

\[
20,000\times4\ \mathrm{KiB}
=78.125\ \mathrm{MiB/s}
\]

It hits 20,000 IOPS at just ~78 MiB/s.

With 256 KiB I/O:

\[
20,000\times256\ \mathrm{KiB}
=5000\ \mathrm{MiB/s}
\]

yet the device caps at 400 MiB/s, so the throughput ceiling hits long before IOPS. **Advertised IOPS never guarantees unlimited throughput for large requests.**

### 18.2. Random Reads vs Sequential Scans

Uncached point lookups require random I/O to index/data pages. Full scans read sequentially and hit MB/s limits before IOPS limits.

Two workloads both “reading 100 GB” can show vastly different latency and capacity due to **I/O size, locality, queue depth, and cache hit rate**.

### 18.3. Queue Depth and Concurrency

Some queue depth helps storage devices exploit parallelism; too high a queue depth inflates tail latency as requests wait. Never conclude a disk is bottlenecked from queue depth alone without comparing latency and throughput.

### 18.4. Disk Utilization Is a Signal, Not Standalone Proof

`iostat %util≈100%` means something very different on a single-queue HDD than on a multi-queue NVMe device. Inspect together:

~~~text
read/write ops/s
MB/s
avg request size
await / read await / write await
queue depth
device saturation / throttling metrics
~~~

Never read `%util` alone and declare every disk type “at 100% capacity”.

### 18.5. Cloud Storage Has Provisioned Limits

Managed block storage may cap:

- Volume IOPS.
- Volume throughput.
- Instance-to-volume bandwidth.
- Burst credits.
- Per-volume queue depth.

A volume provisioned for 20,000 IOPS attached to a VM with lower storage bandwidth still cannot achieve provisioned IOPS. Use provider metrics to identify the active limit.

## 19. WAL, fsync, and Write Durability

A write may execute:

~~~text
Receive mutation
   -> validate/condition
   -> append WAL / commit log
   -> optional fsync / durable log confirmation
   -> update memory structures
   -> send ACK
   -> background flush/compaction
~~~

**Ordering and ACK contracts vary by engine and write concern/durability mode.** Never assume every write ACK means fsynced to local SSD and replicated to a quorum.

### 19.1. Fsync Latency Directly Impacts Write p99

When a durability mode requires synchronous fsync, storage tail latency flows straight into write response times. Slow writes still occur at low CPU and heap usage.

### 19.2. Group Commit Amortizes Cost

Some engines batch multiple log writes into one fsync/group commit. Throughput rises with batching, yet batch intervals and sync policies also affect latency. Never weaken durability settings just for faster benchmarks if data-loss guarantees are required.

### 19.3. RAID / Replication Is Not Free

Write amplification arises from replication/quorums, indexes, WAL, and compaction. Three replicas do not automatically mean exactly 3x local disk I/O across all schemas/engines, yet **a logical write typically performs far more physical work than a single simple write**.

### 19.4. Disk Latency vs Network Quorum

A slow write quorum can stem from one replica with slow disk fsync **or** a slow network path to that replica. Inspect every replica on the critical path; coordinator p99 alone cannot tell them apart.

## 20. LSM Trees and Compaction: Why Writes Start Fast and Suddenly Slow Down

Many NoSQL engines use LSM-like structures. Writes initially append quickly to memory/logs, then background flushes write sorted files; compaction merges files and purges stale data.

~~~mermaid
flowchart LR
    W["Writes"] --> WAL["WAL / commit log"]
    W --> MEM["Memtable / write buffer"]
    MEM --> FLUSH["Flush to SSTables"]
    FLUSH --> L0["L0 files"]
    L0 --> CMP["Compaction"]
    CMP --> L1["Lower levels"]
    CMP --> IO["Read + write IO / CPU"]
~~~

### 20.1. Write Amplification

A 1 KiB logical write can cause many bytes written over time across WAL, SSTable flushes, index maintenance, and compactions. Evaluate **write amplification factor** using engine-specific metrics rather than assuming a constant.

### 20.2. Read Amplification

When data spans many files/levels and caches are insufficient, point lookups may inspect multiple file/block/index structures. Bloom filters and index metadata reduce I/O in many engines without eliminating it entirely.

### 20.3. Compaction Backlog

Symptoms:

- Pending compaction tasks climb.
- SSTable/file/L0 counts climb.
- High disk read/write throughput.
- Write p99 climbs or writes get throttled.
- Compaction CPU threads stay busy.
- Free disk space shrinks temporarily during compaction.

### 20.4. Tombstones and TTL

Deletes/TTLs in LSM engines write tombstones rather than immediately erasing older disk records. Range queries scanning many tombstones burn CPU and I/O. Repair, compaction, and retention must coordinate with consistency to avoid resurrecting deleted data.

### 20.5. Never Disable Compaction Because “It Uses I/O”

Sustained compaction backlogs worsen read amplification and write stalls. Tune compaction rates/threads/schedules using measurements and vendor docs; disabling compaction for a short benchmark merely hides debt that erupts later.

## 21. Storage Capacity, Free Space, and Snapshots/Backups

Disks are not limited by speed alone. Scenarios include:

- Near-full volumes starving compaction/snapshots of working space.
- Backups/snapshots adding read/write pressure.
- WAL/CDC retention holding logs longer due to consumer lag.
- Disk fragmentation or filesystem housekeeping.
- Networked storage throttling.

### 21.1. Capacity and Performance Interact

An SSD or managed volume near full capacity or quota limits can degrade in performance depending on the product. LSM compaction can require **temporary free space** exceeding live logical data size. Never size solely by total record bytes.

### 21.2. Backups Running During Peak Hours

If p99 spikes during snapshots/backups, inspect:

- Shared read/write bandwidth.
- Page cache thrashing.
- Copy-on-write overhead.
- Compaction overlap.
- Network egress.

Never assume “backups only read so they cannot hurt write latency”.

### 21.3. Separating Storage by I/O Type

Some deployments place WAL/commit logs on separate volumes from SSTables/data to curb contention, depending on engine and operational complexity. Before splitting volumes, verify **which I/O type actually bottlenecks the hot path**.

## 22. Observing Storage in Linux and Cloud

Example tools on Linux hosts with observation access:

~~~bash
iostat -x 1
pidstat -d 1
vmstat 1
df -h
~~~

Metrics to inspect:

- `r/s`, `w/s` or equivalents.
- `rkB/s`, `wkB/s`.
- `await`, `r_await`, `w_await`.
- Queue depth and device stats.
- Per-process I/O where available.
- Disk space and inode capacity.
- Cloud volume IOPS/throughput/throttling metrics.

Columns and semantics vary by `sysstat` version, kernel, and storage driver; inside containers you may not see the host device backing a persistent volume. **Pair block-device stats with DB metrics**—never diagnose from `iostat` alone.

### 22.1. Distinguish Page-Cache Reads from Disk Reads

An application seeing 100,000 logical reads/s with only 100 disk IOPS reflects strong cache hits. If cache misses rise, disk IOPS can spike sharply while logical QPS stays flat.

### 22.2. Faster Storage Does Not Lower Every Latency

If a DB query is CPU-bound on parsing/filtering or waiting 400 ms in an app pool, upgrading SSDs to shave 2 ms off server disk I/O barely moves HTTP p99.

### 22.3. Managed NoSQL May Not Expose Direct Disk Metrics

When cloud databases abstract the storage tier, providers expose **consumed read/write units, throttled operations, service latency, partition hotness, and storage quotas**. Infer bottlenecks from supported counters rather than assuming `iostat` access on managed nodes.

## 23. NoSQL Diagnosis Must Follow Engine Architecture

The same symptom—“read p99 rose”—corresponds to **different data paths and metrics across engines**. Never mechanically apply MongoDB metrics to Redis or DynamoDB.

### 23.1. MongoDB: Query Plans, Cache, Pool, and Replication

Signals to inspect:

- Slow operations and profiler metrics by query shape.
- `explain()` / execution stats: keys/docs examined vs documents returned.
- Index usage, blocking sorts, aggregation/spill behavior.
- WiredTiger cache statistics and eviction pressure (where applicable).
- Server per-core CPU and disk I/O.
- Active connections / `currentOp` on the server.
- Java driver connection pool wait/checkout timing.
- Replica read preference, majority/read/write concerns.

For example, `keysExamined=1,000,000`, `docsExamined=1,000,000`, `nReturned=10` signals a query shape or index issue; inspect pipeline semantics, sort/filter, and indexes to pick the fix.

**Never conclude** that a high `docsExamined/nReturned` ratio always mandates adding an index: aggregations, fan-outs, or analytics scans may be intentional.

If only one collection/shard is hot, increasing cluster-wide connection pools simply pushes more work onto that same shard.

### 23.2. Cassandra/ScyllaDB: Partition Distribution, Tombstones, and Compaction

Signals:

- Read/write latency by node/coordinator.
- Pending compactions, flush backlogs, SSTable counts.
- Tombstone scans/counters.
- Read repair/consistency overhead per version.
- Hot partition/key distribution and token ownership.
- Pending requests, request timeouts/retries/speculative execution.
- JVM heap/GC and off-heap/memory pressure (for JVM engines).
- Disk I/O and cross-node networking.

A CQL query omitting part of the partition key can trigger fan-outs/range scans misaligned with the access pattern; an oversized partition drives read amplification and load imbalance.

Weakening consistency levels or enabling speculative execution to “cut p99” can **increase RPC attempts, network traffic, and replica work**. Check exact policy and driver docs before tuning.

### 23.3. Redis: In-Memory Does Not Mean Every Operation Is O(1)

Redis keeps active datasets in memory, yet:

- A command on a large collection/key can consume CPU long enough to delay other commands depending on execution model/version.
- Network bandwidth bottlenecks on large payloads.
- Eviction or expiration work adds CPU/memory overhead.
- AOF/RDB persistence consumes I/O, CPU, and copy-on-write memory.
- Slow clients, output buffers, and Pub/Sub/blocking commands exhaust memory/connections.
- A cluster hot key can saturate one shard while cluster totals look light.

Never assume “Redis is fast so DB latency can never be its fault”. Monitor command latency, `slowlog`, key sizes, memory fragmentation, evictions, connected clients, networking, persistence stats, and per-shard load.

### 23.4. DynamoDB: Hot Partitions and Capacity Throttling

In managed DynamoDB, limits surface via **throttling**, consumed read/write capacity, partition-key distribution, and SDK client transport:

- Table/index capacity mode and provisioned/on-demand contracts.
- Hot partition keys.
- `Query` vs `Scan`: `Scan` can read far more data than needed.
- Strong vs eventually consistent reads per API.
- Transactional write costs.
- Item sizes and request counts.
- SDK retry attempts / HTTP pending acquisitions.
- Per-operation p99 / server-side latency metrics.

Raising HTTP client `maxConcurrency` while a table/index is throttling only increases retry attempts and tail latency. Isolate the **throttling reason, hot key, query shape, and capacity/quota**.

### 23.5. Elasticsearch/OpenSearch as a NoSQL Search Engine

For read-model / search workloads:

- Search/query thread-pool rejections and queues.
- Lucene segments, merges, and refresh work.
- JVM heap, shard/query caches, fielddata/aggregation memory.
- Disk watermarks and free space.
- Hot shards or excessive small shards.
- Search vs indexing workload contention.

Adding shards does not always increase throughput; too many shards inflate coordination and heap overhead. Fix mappings, shard sizing, refresh intervals, or query designs as needed.

### 23.6. Cosmos DB / Managed Document Stores

Managed services often surface request units (RUs), throttling, partition hotness, and latency instead of raw disk IOPS:

- RU consumption vs allocated budget.
- 429 throttles and SDK retry delays.
- Logical partition-key skew.
- Cross-partition queries.
- Indexing policies and payload sizes.
- Client network region placement.

When hitting 429s or quota pressure, inspect **which operations burn RU budget** and client retry semantics rather than applying self-hosted CPU/disk assumptions.

## 24. Isolating Saturation Location with Latency Decomposition

A trace might record:

~~~text
Trace R100:
  request_received                    t=0ms
  admission_granted                   t=5ms
  driver_call_submitted               t=7ms
  connection_acquired                 t=287ms
  request_sent                        t=289ms
  first_response_byte                 t=306ms
  entire_response_received            t=318ms
  http_response_serialized            t=322ms
~~~

The standout interval is **driver submitted → connection acquired = 280 ms**. Still, identify whether pool wait comes from:

- Undersized pool configuration.
- Connection leaks.
- An unhealthy replica/per-server pool.
- Network connect or auth stalls.
- DB operations holding connections too long.

A trace identifies **where time was spent waiting**, not yet the deeper root cause.

### 24.1. Sample Trace Breakdown

~~~mermaid
flowchart LR
    HTTP["HTTP span: 322ms"] --> AD["Admission: 5ms"]
    HTTP --> SDK["DB client span: 311ms"]
    SDK --> POOL["Pool wait: 280ms"]
    SDK --> RPC["RPC/network+server: 29ms"]
    HTTP --> SER["Serialize: 4ms"]
~~~

Numbers are illustrative; spans can **overlap in time**, so child span durations do not always sum strictly to HTTP duration. Async tasks, retries, or fan-outs create parallel branches inside a trace.

### 24.2. Analyzing Latency Under Parallel Operations

If a request executes:

~~~text
DB call A: 100ms
DB call B: 300ms
DB call C: 200ms
~~~

concurrently, the critical path contributes roughly **300 ms**, not 600 ms, assuming all start and end within the same window with no blocking dependencies.

If sequential, the sum approaches 600 ms. Always inspect the **dependency graph**, never blindly sum every span.

### 24.3. Histogram and Percentile Aggregations

Never average p99 across 10 pods and call it the service p99. Percentiles cannot be simply summed or averaged. Compute quantiles from **properly merged weighted distributions/histograms** or a metrics backend supporting proper aggregation.

### 24.4. Cross-Host Metrics Require Clock Sync

When app and DB sit on separate hosts, `timestamp_end - timestamp_start` can be skewed by clock drift. Prefer elapsed durations measured within one process, trace spans with clock-skew calibration/bounds, and correlate against source progress.

## 25. Proper Benchmarking: Workloads Must Be Representative

A benchmark reporting “100,000 operations/s” means little to your app if:

- The dataset has only 10,000 documents, all fitting in cache.
- Requests hit one fixed key while production has complex skew.
- Only point GETs are measured—no writes, transactions, or scans.
- Retries, errors, and timed-out latencies are excluded.
- The load generator hits CPU saturation and fails to emit target arrivals.
- Clients use a different `maxPoolSize` than production.
- Benchmarks run single-AZ while production runs cross-region.
- Data lacks realistic TTLs/tombstones, indexes, and compaction debt.

### 25.1. Dimensions to Specify

| Dimension | Example |
| --- | --- |
| Workload mix | 70% point read, 20% write, 10% range read |
| Key distribution | Uniform, Zipf-like, hot tenants |
| Record sizes | 1 KiB median, p99 100 KiB |
| Dataset footprint | 1 TB logical, 50 GB hot set |
| Concurrency/arrival | 100→5,000 requests/s |
| Consistency | Quorum/majority/eventual per operation |
| Read/write ratios | Distinct peak-hour profile |
| Retry behavior | SDK retry modes and max attempts |
| Client pod count | Including rollout overlap |
| Topology | Single AZ, multi-AZ, cross-region |
| Target SLO | Useful throughput, p99, error budget |
| Durability | WAL/fsync/ack contract |

### 25.2. Synthetic Workloads vs Production Traces

Synthetic workloads cleanly control variables, yet production traffic has cache locality, key skew, and bursts that are hard to guess. Analyze **anonymized/redacted traces** to build realistic distributions.

### 25.3. Never Put Personal Data into Load Tests

Run synthetic or properly anonymized data in authorized environments. Production replay requires strict privacy, side-effect, and access controls—never let a load generator accidentally replay live payment or order mutations.

## 26. Open-Loop vs Closed-Loop Load Generation

Two fundamentally different load drivers:

### 26.1. Closed-Loop

Client runs N workers; each worker sends a request, waits for the reply, then sends the next:

~~~text
send -> wait -> receive -> send -> wait ...
~~~

When the server slows down, each worker sends **fewer requests**. Arrival rate drops automatically, masking saturation and producing a “not-too-bad p99” chart simply because incoming load shrank.

### 26.2. Open-Loop

The load generator emits requests on an **arrival schedule largely independent of completion**, up to a safe test cap:

~~~text
Every 1ms schedule request
regardless of previous requests' completion
~~~

When the server slows down, queues, saturation, and rejections surface clearly. Bound generator resources, max in-flight, and stop triggers so tests never cause uncontrolled outages.

### 26.3. Coordinated Omission

If a generator records a request only after the previous request finishes, it **skips arrivals that should have occurred during slowdowns**. This is **coordinated omission**, making histograms look cleaner than real arrival experience.

When using any load generator, verify how it:

- Schedules arrivals.
- Measures latency from scheduled time vs actual send time.
- Handles timeouts and incomplete requests.
- Implements correction or explicit queue-wait recording.

### 26.4. Never Turn a Benchmark into an Internal DDoS

Open-loop tests require approvals, quotas, bounded in-flight caps, and rollback plans—especially on managed cloud services. The goal is measuring **capacity and failure modes**, not breaking production.

## 27. Warm-Up, Cold Caches, and Proper Timing

A newly started system can be slow due to:

- JVM JIT compilation.
- Driver topology discovery / TLS connections.
- Empty application caches.
- Cold DB buffer caches / OS page caches.
- Cold remote storage caches.
- Background index/cache population.

A long-running system can slow down due to:

- Compaction backlogs.
- Heap leaks / GC.
- Data growth.
- Shifting hot partitions.
- Network congestion.

### 27.1. Two Complementary Measurements

**Cold benchmark:** Newly started or cold-cache state following a reproducible procedure.

**Warm steady-state benchmark:** After warm-up finishes and throughput/latency stabilize.

Clearly state which state results represent; never treat warm-cache p99 as a post-failover recovery commitment.

### 27.2. Soak Tests

Run sustained load long enough to expose:

- LSM compaction debt.
- Log accumulation / TTL effects.
- Memory leaks.
- Connection leaks.
- Long-period GC.
- Storage burst-credit depletion.

A 30-second benchmark may look great thanks to caches and burst credits, only for p99 to collapse after 30 minutes.

### 27.3. Concurrency Sweep

Hold dataset, query mix, and consistency fixed while stepping in-flight limits:

~~~text
8, 16, 32, 64, 128, 256 operations
~~~

Record:

- Useful throughput.
- p50/p95/p99.
- Error/retry rates.
- Pool wait.
- Per-core DB CPU.
- Disk read/write queues.
- Network usage.

Locate the “knee” where throughput stops scaling while latency and errors surge.

### 27.4. Illustrative Experiment Table

| In-Flight Limit | Useful ops/s | p99 | Errors |
| ---: | ---: | ---: | ---: |
| 8 | 500 | 32 ms | 0% |
| 16 | 850 | 45 ms | 0% |
| 32 | 1,120 | 65 ms | 0% |
| 64 | 1,180 | 180 ms | 0.5% |
| 128 | 1,160 | 630 ms | 3% |
| 256 | 1,010 | 2,100 ms | 9% |

Assuming these illustrative numbers share the same workload, limit 32 fits better than 64–256 if the SLO requires p99 under 100 ms. **Optimize useful throughput within SLO**, not maximum attempts or in-flight counts.

## 28. Multiple Bottlenecks: Isolate with Single-Variable Experiments

Suppose:

~~~text
Normal:
  DB p99 = 60ms
  App pool wait p99 = 10ms

Peak:
  DB p99 = 300ms
  App pool wait p99 = 500ms
~~~

You must determine whether a slow DB inflated pool wait, or an undersized pool queued requests and shifted DB behavior.

### 28.1. Experiment A — Cut Application Load by 30%

If DB p99 drops 300→70 ms, disk queues shrink, and pool wait drops 500→20 ms, that is strong evidence of **backend saturation** driving the slowdown chain.

### 28.2. Experiment B — Safely Raise Pool Size

If pool wait drops while DB p99 climbs 300→700 ms and useful throughput stays flat, the old pool was unintentionally providing backpressure; enlarging the pool overloaded the backend further.

### 28.3. Experiment C — Reduce Query Fan-Out

If replacing 100 per-item lookups with one batch/query cuts RTT trips 10x and lowers CPU/IO, the **application access pattern** was pressuring both network and backend.

### 28.4. Experiment D — Verify Cache Behavior

If point reads are slow when cold yet dramatically faster when warm—at constant CPU/RTT—while storage queues spike when cold, suspect **memory/cache–storage interaction**.

### 28.5. Never Equate Correlation with Causation

CPU climbing alongside latency can result from a **network-induced retry storm** (CPU is just a consequence); disk I/O climbing with latency can result from **cache misses caused by a background scan**. Trace onset order, run controlled tests, and inspect critical-path throughput.

## 29. Baseline and Reporting Format

A report should capture:

~~~yaml
experiment:
  purpose: "Find useful throughput under p99 SLO"
  environment: "staging-like topology"
  applicationPods: 8
  clientDriverVersion: "recorded in run metadata"
  databaseVersion: "recorded in run metadata"
  consistencyMode: "documented"
  requestMix:
    pointReadPercent: 75
    writePercent: 20
    rangeReadPercent: 5
  dataset:
    logicalSizeGiB: 500
    hotSetGiB: 40
    keyDistribution: "zipf-like"
  load:
    mode: "open-loop bounded"
    targetArrivalRatePerSecond: 2000
  durationMinutes: 30
  metrics:
    - usefulThroughput
    - p50
    - p95
    - p99
    - timeouts
    - retries
    - poolWait
    - cpuPerCore
    - memoryGc
    - diskIoLatency
    - networkRetrans
~~~

This is a **metadata template**, not a runnable config for a specific tool.

### 29.1. Do Not Exclude Errors from Histograms

A benchmark with 10% requests timing out after 3 seconds yet reporting latency only on the 90% successes makes p99 look artificially clean. Report success latency and timeout distributions **alongside error rates**, documenting how incomplete requests are treated.

### 29.2. Sample Count

p99 over few observations is noisy. With only 100 requests, p99 sits near the extreme and poorly represents the tail. Run long enough, repeat trials, and report variance/confidence—never declare a 2 ms p99 gap significant amidst heavy noise.

### 29.3. Does Instrumentation Affect the Benchmark?

Metrics collection, debug logging, heavy profilers, and verbose tracing carry overhead. For deep profiling, use canaries/sampling and document active settings; never measure production throughput while logging every document without accounting for its cost.

## 30. Runbook: p99 Suddenly Spikes—Where to Start?

Suppose at 14:20, Order API p99 jumps from 120 ms to 1,400 ms and errors rise from 0.1% to 4%.

### Step 1 — Confirm Blast Radius

Ask:

- One endpoint or all routes?
- Writes only or reads too; one tenant or all?
- One region/AZ or global?
- Did an app version just deploy or did the database change?
- Did p50 rise or only p99? Are timeouts, 429s, or 503s occurring?
- Did logical QPS actually rise, or only **DB attempts/s**?

Hold off on blindly raising pools or timeouts until you see the blast pattern.

### Step 2 — Decompose Time in the Application

Measure:

~~~text
HTTP ingress -> admission
admission -> executor start
executor start -> DB call submit
DB call submit -> connection acquired
connection acquired -> DB response
DB response -> serialized HTTP response
~~~

If HTTP latency is high while DB server execution stays low, suspect app queues, pools, serialization, or networking first—do not blame the DB server prematurely.

### Step 3 — Inspect RED and USE Together

Build a before/after table:

| Metric | Before | After | Hypothesis |
| --- | ---: | ---: | --- |
| Useful requests/s | 2,000 | 1,650 | Useful capacity dropped |
| DB RPC attempts/s | 2,100 | 4,700 | Retry amplification |
| HTTP p99 | 120 ms | 1,400 ms | Tail spiked sharply |
| App pool pending | 5 | 300 | Client-side queueing |
| DB disk read p99 | 6 ms | 90 ms | Storage/cache pressure |
| Server CPU average | 40% | 45% | Does not rule out hot shard |

Illustrative values indicate checking **cache misses/storage first**, not simply enlarging the pool.

### Step 4 — Find the First Resource to Saturate

Check the timeline:

~~~text
14:18 Cache miss rate rises.
14:19 Disk read queue rises.
14:20 DB p99 rises.
14:20 App pool wait rises.
14:21 SDK retries rise.
14:22 HTTP errors rise.
~~~

This ordering **supports** the hypothesis that cold data/cache thrashing triggered storage saturation and cascaded up to the app. Still verify which workload drove misses up rather than treating correlation as absolute proof.

### Step 5 — Shed Load Safely

Depending on business policy:

- Pause or throttle background scans and reindexing.
- Trim SDK retries or enforce circuit breakers with budgets.
- Cap concurrency at the app to protect the backend.
- Enable bounded admission/load shedding, avoiding unbounded queues.
- Never blindly retry writes with unknown outcomes.
- Preserve critical operations via published priority/tenant quotas.

### Step 6 — Verify Recovery

After intervention:

- Useful throughput recovers.
- DB p99, disk queues, and app pool wait drop.
- Error/retry rates return to baseline.
- No new bottleneck emerges (e.g., network egress).
- Timed-out writes are reconciled via idempotency/ledgers.

### Step 7 — Actionable Postmortem

Document the **evidence-backed root cause**, trigger, contributing factors, short-term mitigations, long-term fixes, missing dashboards/tests, and rollback plan.

## 31. Rapid Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["HTTP p99 / timeouts increase"] --> B{"DB client submitted? "}
    B -->|No| C["App queue, lock, executor, GC, serialization"]
    B -->|Yes| D{"Pool acquire wait high?"}
    D -->|Yes| E["Check pool sizing, leaked cursors, DB slow-held connections"]
    D -->|No| F{"Server execution time high?"}
    F -->|No| G["Network RTT, TLS, response size, tracing gaps"]
    F -->|Yes| H{"CPU hot per-core / quota?"}
    H -->|Yes| I["Query plan, CPU profiler, hot partition, contention"]
    H -->|No| J{"Cache miss / memory pressure?"}
    J -->|Yes| K["Working set, GC, page cache, eviction"]
    J -->|No| L["Disk IO queue, fsync, compaction, replica/network quorum"]
~~~

**Limitation:** This chart **guides the next measurement**, rather than acting as a deterministic root-cause algorithm. Low DB server CPU plus low disk queues can still hide lock contention, quotas, network replication, or managed-service throttling.

### 31.1. Never Decide from One Metric Snapshot

A 15-second scrape interval can average away 100 ms spikes driving p99. Histograms and trace samples at appropriate resolution expose the tail; verify metric aggregation windows and sampling.

### 31.2. Multiple Simultaneous Causes

A service can hit pod CPU quota throttling at the exact same time the DB hits storage compaction. Fixing only one may not bring p99 back under SLO. Find the **critical path** and useful throughput rather than forcing a single label.

## 32. Case Study A — High Pool Wait While DB Is Idle

**Context:** 10 Java pods, max pool 20 per pod. Each HTTP request executes a 1 KiB point query; DB server median execution is 4 ms.

~~~text
HTTP p99:                   600 ms
Driver pool acquire p99:   520 ms
DB server p99:              12 ms
DB CPU and disk:            low
Active client connections:  at configured max
Open cursors:               continuously increasing
~~~

### 32.1. Hypothesis

Resource leaks or long-held cursors/sessions prevent connections from returning to the pool. Undersized pool is an alternative hypothesis to rule out.

### 32.2. Verification

- Inspect open cursor/session counts and ages.
- Cross-check thread dumps and driver checkout timings.
- Search for code paths failing to close iterators/transactions on exceptions.
- Canary a fix closing resources while holding `maxPoolSize` constant.

### 32.3. Expected Outcome if Confirmed

Open cursors stabilize, pending pool acquires drop, HTTP p99 falls, while DB server metrics remain nearly unchanged.

### 32.4. What Not to Do

Raising `maxPoolSize` from 20→200 without fixing resource lifecycle merely delays failure while multiplying sockets hitting the database.

## 33. Case Study B — Cross-Region Network Latency

**Context:** Java clients moved to another region; point reads use the same query and index.

~~~text
Before:
  Client-DB RTT:   3 ms
  DB execution:    8 ms
  HTTP p99:       38 ms

After:
  Client-DB RTT:  85 ms
  DB execution:    9 ms
  HTTP p99:      280 ms
~~~

### 33.1. Hypothesis

Sequential round trips on the critical path or added proxy/TLS setup across the new region inflated client latency.

### 33.2. Experiment

- Run the identical query from a DB-local canary and a remote canary.
- Count DB RPCs per HTTP request, separating sequential vs parallel.
- Hold query mix, dataset, server health, and driver pool config equivalent.
- Check retransmissions, TCP RTT, and connection reuse.

### 33.3. Appropriate Fix

Co-locate latency-sensitive services near the source or design appropriate read models/replicas, eliminate sequential N+1 calls, and batch where domain semantics permit. Changing replication/read consistency requires correctness evaluation.

### 33.4. What Not to Do

Upgrading disk IOPS when server disk latency did not change and an 85 ms RTT dominates.

## 34. Case Study C — 30% Average CPU, One Shard Timing Out

**Context:** 8 shards, 95% of writes target one tenant/key range.

~~~text
Cluster CPU average: 30%
Hot shard CPU:       100% per constrained core
Hot shard p99:       1,200 ms
Other shards p99:    15 ms
~~~

**Hypothesis:** Hot partition or single-core/lock serialization.

Inspect partition-key distribution, query CPU/locks, per-core utilization, coordinator routing, and retries.

**Conditional mitigations:** Partition redesign/salting/sharded counters where business permits, per-key rate limits, batching, ownership aggregation, or isolating hot tenants. **Never blindly add cluster nodes** if hot keys are not redistributed and still funnel through one serialization point.

## 35. Case Study D — Cold Cache Causes Storage Bottleneck

**Context:** After importing new data and running a full scan, cache hit rate drops.

~~~text
Before:
  Cache miss/s:       200
  Disk read IOPS:     400
  Disk await p99:      8 ms
  HTTP p99:           80 ms

After:
  Cache miss/s:     4,500
  Disk read IOPS:   8,000
  Disk await p99:     90 ms
  HTTP p99:        1,100 ms
~~~

**Hypothesis:** Working set exceeded cache or scan thrashing created random disk queues.

Inspect recent workload mix, cache evictions, scan duration, per-shard read I/O, page faults, and disk throughput/IOPS caps.

**Mitigations:** Throttle or bypass cache for scans where supported, isolate analytics reads, expand useful cache after measuring, optimize indexes/access patterns, and raise IOPS only if truly needed.

**Do not be fooled:** Caches may warm back up and temporarily hide the issue; identify the trigger to prevent recurrence.

## 36. Case Study E — p99 Rises Due to Java GC

~~~text
DB server p99: 20ms -> 22ms
App Java GC pause p99: 10ms -> 350ms
App allocation rate: 0.4GiB/s -> 2.5GiB/s
HTTP p99: 80ms -> 480ms
~~~

The shift sits almost entirely inside the Java app. Check:

- New endpoint returning too many rows.
- DTO object graph / JSON serializer.
- Heap live-set vs allocation rate.
- JVM GC logs / JFR.
- Async queues holding large payloads.

Reduce response bytes/pagination, use bounded streaming, cut pointless object allocations, and only then tune heap/collector settings.

## 37. Case Study F — Write p99 from WAL fsync and Compaction

**Context:** Bulk imports overlapping peak hours.

~~~text
Write p99:                1,500 ms
WAL fsync latency p99:      280 ms
Pending compactions:        rising
Disk write throughput:      near provisioned cap
CPU average:                45%
~~~

**Hypothesis:** Storage write throughput / fsync tail or compaction debt.

Check disk queues/await, dirty memtables, pending compactions, free disk, I/O caps, batch sizes, and write concern.

**Mitigations:** Throttle imports, scale write capacity appropriately, separate compaction/backup windows, optimize indexes/write amplification or data models. Never weaken write durability ACKs to “fix latency” without evaluating data loss.

## 38. Case Study G — Retry Storm Triggers Self-Inflicted Overload

~~~text
Normal:
  logical operations/s:    2,000
  attempts per operation:  1.02
  DB attempts/s:          ~2,040

Failure:
  logical operations/s:    2,000
  attempts per operation:  2.8
  DB attempts/s:          ~5,600
~~~

Some requests initially timed out over the network; SDK retries, service retries, and gateway retries amplified load. Soon CPU, network, and storage saturated, causing even more timeouts.

**Symptoms:** Attempts/s outpace logical QPS, errors/latencies climb, retry budget tokens drain, upstream 5xx/503s spike.

**Mitigations:** Shared deadlines, bounded attempts, backoff + jitter, circuit breakers/load shedding, separating transient vs business errors, and write idempotency.

### 38.1. A Write Timeout Is an Unknown Outcome

A client timeout never proves the DB failed to commit. If the write is `increment`, `decrement inventory`, or `capture payment`, blind retries duplicate side effects. Performance cannot be separated from **data correctness** when configuring retries.

## 39. Case Study H — Network Bandwidth Saturated by Scans/CDC

~~~text
NIC egress capacity:       2 Gbit/s
Observed egress:           near 2 Gbit/s
CDC transfer:              1.4 Gbit/s
Bulk export:               0.7 Gbit/s attempted
Point-read p99:            increases
DB CPU:                    moderate
~~~

This points to an **egress/network bottleneck**, not CPU. Inspect link/provider metrics, queues/drops, TCP retransmissions, and traffic classes.

**Mitigations:** Throttle bulk exports, enable engine-supported CDC compression/batching, traffic shaping, or upgrade provisioned network bandwidth; confirm compression CPU overhead does not create a new bottleneck.

## 40. Controlled Fault Injection

A suite of experiments using synthetic data and authorized staging/test clusters:

| Experiment | Intentional Change | Observation | Expected Conclusion |
| --- | --- | --- | --- |
| Pool pressure | Lower canary max pool | Pending acquires, HTTP p99 | Separate client queue from DB |
| App CPU quota | Lower canary CPU limit | CPU throttling, event-loop lag | Detect container CPU limits |
| GC stress | Raise temporary allocations in test | GC pauses, allocation, p99 | Isolate JVM memory |
| Network RTT | Lab network emulator | RTT, client p99, server execution | Isolate round trips |
| Packet loss | Controlled lab packet loss | Retransmissions, timeouts | Verify network resilience |
| Disk read throttle | Lower lab storage IOPS | Disk queue, cache misses | Identify storage limits |
| Compaction pressure | Bounded bulk writes | Compaction queue / write stalls | Expose sustained-load debt |
| Hot partition | Focus requests on one key | Per-shard metrics | Identify skew |
| Retry storm | Inject transient errors | Attempts / logical ops | Validate retry budgets |
| Pod autoscale | Scale pods in lab | Pool sockets, DB throughput | Validate global budget allocation |
| Long-running scan | Bounded backup/reindex | Cache misses, bandwidth | Quantify background interference |
| DB replica failover | Per test topology | Reconnects, quorum p99 | Validate high-availability behavior |

### 40.1. Never Experiment Arbitrarily on Production

Disk/network/node fault injection can impact multiple tenants and cause outages. Run in staging, dedicated test environments, or approved canaries with explicit scope, time bounds, and rollback.

### 40.2. Capture Recovery Time Too

Fault tolerance is not just p99 during the fault; what matters is whether **retry backlogs, compaction debt, and pending queues fully drain afterward**, no resource leaks remain, and data stays correct.

### 40.3. Data Correctness in Write Benchmarks

A write benchmark reporting 10,000/s where 5% conditional conflicts are counted as successes misstates capacity. Track explicitly:

~~~text
accepted commands
successful committed mutations
conditional business conflicts
unknown outcomes
timeouts
retries
duplicates
~~~

Reconcile against the database/ledger, especially after failovers or lost ACKs.

## 41. Dashboard and Tracing Template for Java–NoSQL

A useful dashboard includes at least four rows:

### 41.1. Row A — User Impact (RED)

~~~text
HTTP logical RPS
Successful business ops/s
HTTP p50/p95/p99 by endpoint and status
5xx, 429, 503, timeouts, canceled requests
~~~

### 41.2. Row B — Application and Connections (USE)

~~~text
App CPU per pod + CPU quota throttling
JVM heap/direct memory + GC pause time
HTTP/executor queue depth, queue wait
Bulkhead in-flight / rejected
Driver pool active/idle/pending, acquire wait
DB attempts per logical operation
~~~

### 41.3. Row C — Network

~~~text
Client-DB RTT / connection setup latency
TCP retransmissions/reset/timeout
NIC bytes/s and drops
Cross-AZ/region traffic
Network egress credits or quotas if applicable
~~~

### 41.4. Row D — NoSQL Backend

~~~text
Server throughput/latency by node/shard/partition
CPU per core / quota
Cache hits + misses/s
Heap / RSS / page cache pressure
Disk read/write IOPS, MB/s, queue and p99 latency
Compaction/flush backlog
Replication lag/quorum timeouts
Hot keys, read/write throttling and conflicts
~~~

### 41.5. Correlation Between Panels

Panels must share identical time ranges, deployment markers, and source/region dimensions. A rising `DB p99` panel paired with a rising `GC pause` panel **from two different applications** proves no causal link.

### 41.6. Minimum Trace Spans

Example trace:

~~~text
HTTP GET /orders/{id}
 ├─ auth/session validation
 ├─ application queue/bulkhead
 ├─ DB client operation
 │   ├─ pool acquisition
 │   ├─ request attempt #1
 │   └─ optional retry attempt #2
 ├─ DTO mapping
 └─ HTTP serialization
~~~

Attach `db.system`, operation type, source region, request attempt, retry reason, pool wait, and result status per OpenTelemetry/driver conventions. Never put raw SQL/CQL containing PII or full documents into default traces.

## 42. Capacity Planning Formulas: Never Multiply Pool Numbers Mechanically

Suppose:

~~~text
NoSQL backend useful connection budget = 1,200
Reserved for batch/admin/monitoring     =   240
Application budget                     =   960
Maximum pods during rolling deploy     =    24
~~~

Initial budget guideline:

\[
\text{Per-pod budget}\le\left\lfloor\frac{960}{24}\right\rfloor=40
\]

This does **not** prove `maxPoolSize=40` works for every driver, because:

- Drivers may maintain pools **per server**, using multiple socket/connection categories.
- HTTP/2 or CQL multiplexing runs multiple operations over one connection.
- Workload fan-out may hit multiple queries/shards.
- A single pod may instantiate multiple client SDK instances.
- Deployment rollouts can temporarily exceed 24 pods.
- Connection caps do not equal IOPS, CPU, or partition capacity.

### 42.1. Sizing In-Flight via Little’s Law

If you need 3,000 useful DB operations/s at 20 ms mean duration:

\[
L=3000\times0.020=60
\]

Roughly 60 average in-flight operations across the **entire measurement scope**. Evenly distributed across 24 pods without skew, that averages ~2.5 per pod, though peaks, tails, and fan-out run much higher.

### 42.2. Sizing Bandwidth by Payload

2,000 reads/s averaging 64 KiB response each:

\[
2000\times65536=131,072,000\text{ bytes/s}
\]

Roughly **1.05 Gbit/s** raw decimal payload before protocol overhead, retries, and replication. A 1 Gbit/s NIC/link becomes a bottleneck even while CPU and disks are idle.

### 42.3. Sizing IOPS from Cache Misses

50,000 logical point reads/s with 2% triggering a 4 KiB random disk I/O:

\[
50,000\times0.02=1000\ \mathrm{IOPS}
\]

This is simplified; index/data layouts often require multiple physical reads per miss. At 5 physical I/Os per miss:

\[
50,000\times0.02\times5=5000\ \mathrm{IOPS}
\]

IOPS derived from miss rates and read amplification is far more informative than logical database QPS alone.

### 42.4. Sizing CPU from Service Demand

An operation consuming 0.5 ms average CPU **on an equivalent CPU/core type**, at 10,000 operations/s:

\[
10,000\times0.0005=5\text{ CPU-seconds/second}
\]

Meaning roughly **5 continuously busy cores** on average, assuming perfect parallelization, zero contention, zero overhead, and consistent CPU timing. Real systems require headroom, per-core hotspot checks, and CPU quota allowances.

### 42.5. Sizing Retry Traffic

2,000 logical DB operations/s averaging 1.5 attempts per operation:

\[
2000\times1.5=3000\text{ attempts/s}
\]

As retries rise, network, CPU, and I/O demand climbs even when logical user traffic stays flat.

## 43. Practice Exercises

### Exercise 1 — First Clues

You observe:

~~~text
HTTP p99:                 900ms
Pool acquire p99:        700ms
DB server p99:            20ms
DB CPU:                  15%
Open cursors:          rising
~~~

1. Where is the observed bottleneck?
2. At least three causes to inspect?
3. Why is raising storage IOPS unjustified yet?
4. Which experiment separates an undersized pool from a resource leak?

### Exercise 2 — Little’s Law Math

A source completes 3,500 operations/s with a mean in-system operation time of 24 ms.

1. Average operations inside that scope?
2. If p99=180 ms, can you swap 24 ms for 180 ms and call it Little’s Law?
3. If 40% of duration is queue wait, roughly how many items are actively being served under simple assumptions?
4. When queues grow continuously, how must analysis change?

### Exercise 3 — Logical Throughput and Retries

An API generates 1,200 logical DB reads/s averaging 2.4 attempts/read:

1. Compute DB attempts/s.
2. If only 900 reads/s succeed, what is useful throughput?
3. Should you raise the retry limit from 3 to 10?
4. Which metrics prove retries are amplifying saturation?

### Exercise 4 — Average CPU Hiding a Hot Core

A 16-core node has 1 core at 100% and 15 cores at 10%:

1. Average CPU?
2. What could saturate just one core?
3. What limits does a CPU flame graph have if the bottleneck is off-CPU wait?
4. Why does enlarging the connection pool fail to fix a serialized critical path?

### Exercise 5 — Container Quota

A Java pod has a 1 vCPU limit on a 32-core host. Host average CPU is 20%, yet the pod is heavily throttled.

1. Can the pod be CPU-saturated?
2. Which metrics should be inspected?
3. Why might adding host cores not help?
4. Why correlate p99 against throttling periods?

### Exercise 6 — Round Trips

An endpoint makes 5 sequential DB calls, each with ~60 ms RTT and 5 ms DB execution:

1. Estimate minimum network RTT contribution?
2. Total time excluding serialization/queues?
3. If all 5 run in parallel, how does critical-path latency change assuming no contention?
4. Under strong consistency requirements, can you arbitrarily skip a replica hop?

### Exercise 7 — Bandwidth

A CDC pipeline transfers 20,000 events/s averaging 8 KiB per event:

1. Compute raw bytes/s.
2. Convert to Gbit/s.
3. Is a 1 Gbit/s NIC sufficient for raw payload before overhead?
4. If compression cuts bytes 50% yet raises CPU 30%, what must you measure?

### Exercise 8 — RTT vs Bandwidth

A 1 KiB point GET takes 200 ms cross-region while link utilization is only 5%.

- Why is bandwidth clearly not the bottleneck?
- Propose a local vs remote synthetic test.
- Which paths can add network hops?
- Should you upgrade SSDs when server execution remains 6 ms?

### Exercise 9 — Packet Loss

Network retransmissions jump 10x, client timeouts climb, while DB CPU and disks stay steady.

1. Which network hypothesis makes sense?
2. Why is ICMP ping insufficient?
3. How should RTT, TCP retransmissions, NIC drops, and app spans be collected?
4. If a socket times out, is a network fault guaranteed?

### Exercise 10 — Working Set and Cache

Database logical size is 2 TB. Hot set grows 30 GB→180 GB; usable cache is 64 GB.

1. Why can cache misses jump even while DB size stays constant?
2. Why might CPU drop or stay flat while p99 climbs?
3. Which metrics prove storage pressure?
4. What solutions exist besides adding RAM?

### Exercise 11 — Cache Hit Ratio

100,000 logical reads/s, 99.5% cache hit. Each miss triggers an average of 4 physical random reads.

1. Compute cache misses/s.
2. Compute physical IOPS caused by misses.
3. If cache hit drops to 95%, what is the new IOPS?
4. Why does cache hit ratio alone hide severity?

### Exercise 12 — JVM Memory

Pod memory limit is 4 GiB, Java `-Xmx4g`, app uses direct buffers and many threads:

1. Why can it get `OOMKilled` before heap fills?
2. Differences among RSS, heap, and off-heap?
3. Which metrics/logs are needed?
4. Why can enlarging the connection pool worsen memory pressure?

### Exercise 13 — Disk IOPS vs Throughput

A volume provides 20,000 IOPS and 300 MiB/s:

1. Which limit hits first for 4 KiB random reads at 20,000 IOPS?
2. Which limit hits first for 256 KiB reads?
3. Can you compute max operations/s from the throughput cap for 256 KiB requests?
4. Why is disk `%util` insufficient to conclude on NVMe?

### Exercise 14 — WAL fsync

Write p99 climbs alongside volume write latency p99; server CPU is 40% and memory is steady.

1. Which paths traverse WAL/fsync?
2. Why does low CPU not rule out a storage bottleneck?
3. How does `writeConcern`/durability affect ACKs?
4. Should you weaken durability just for faster benchmarks?

### Exercise 15 — Compaction

An LSM store takes 100,000 bulk inserts/s for 10 minutes:

~~~text
Pending compactions: grows steadily
L0 SSTable count:      increases
Write p99:             rises after 5 minutes
~~~

1. Why can a 30-second benchmark miss the issue?
2. Which resources does compaction consume?
3. Why can disabling compaction long-term worsen both reads and writes?
4. How can imports be throttled?

### Exercise 16 — Hot Shard

A 10-shard cluster sends 70% of traffic to one shard; cluster average CPU is 25%.

1. Why does p99 stay high for a subset of keys?
2. Which per-partition metrics are needed?
3. How can changing partition keys/hashing help?
4. When can writes not be scattered due to business invariants?

### Exercise 17 — Open-Loop and Coordinated Omission

A benchmark uses 100 workers, each sending a new request immediately after the previous response returns.

1. Is this open-loop or closed-loop?
2. When the DB slows down 10x, how does arrival rate change?
3. Why can histograms underestimate downtime?
4. Design an open-loop benchmark with stop conditions.

### Exercise 18 — Concurrency Sweep

Given:

| Concurrency | Useful ops/s | p99 |
| ---: | ---: | ---: |
| 16 | 700 | 40 ms |
| 32 | 1,050 | 65 ms |
| 64 | 1,100 | 180 ms |
| 128 | 1,020 | 600 ms |

SLO: p99 < 100 ms.

1. Which measured level fits best?
2. Why reject 128?
3. Why inspect errors/retries alongside throughput?
4. If the workload mix changes, must you re-measure?

### Exercise 19 — Critical Path Analysis

An HTTP request runs three DB calls in parallel: A=80 ms, B=200 ms, C=140 ms.

1. Starting simultaneously, roughly what is the critical-path latency?
2. If run sequentially, what is the sum?
3. Why is summing all tracing spans wrong?
4. If call B has 150 ms pool wait, what should you hypothesize?

### Exercise 20 — Single-Variable Experiment

A team simultaneously changes:

~~~text
maxPoolSize: 30 -> 200
DB volume: 3,000 -> 10,000 IOPS
JVM Xmx: 4GiB -> 8GiB
Retry count: 2 -> 5
~~~

Post-deploy p99 drops 10%. Can you conclude which change helped?

Redesign a controlled canary experiment covering:

- Workload.
- Deployed version.
- Dataset/cache state.
- Duration and trials.
- p99/errors/retries/useful throughput.
- Rollback threshold.

### Exercise 21 — Managed NoSQL

A DynamoDB/Cosmos-like service sees rising throttled requests without host disk visibility.

1. Which service metrics should you use?
2. Why can raising HTTP max concurrency make things worse?
3. How does a hot partition differ from insufficient global capacity?
4. Which retry-mode / SDK client metrics must be measured?

### Exercise 22 — Comprehensive Case Study

Across 8 Java pods and 4 DB nodes:

~~~text
HTTP RPS stable:            1500
HTTP p99:                 1300ms
App CPU:                    35%
DB CPU avg:                 28%
One DB node CPU:           100%
Driver pool pending:       high
DB disk latency:           low
Retry amplification:       2.3
Top key accounts:          78% of writes
~~~

Tasks:

1. State 3 hypotheses in priority order.
2. Identify which metric rules out disk as the primary bottleneck.
3. Sketch the cause/effect chain from hot key to retries.
4. Propose two short-term and two long-term mitigations.
5. Describe how to protect business invariants when repartitioning.

### Exercise 23 — Separating GC from Network

Before deploy:

~~~text
HTTP p99 = 120ms, GC pause p99 = 10ms, RTT=8ms
~~~

After deploy:

~~~text
HTTP p99 = 500ms, GC pause p99 = 380ms, RTT=9ms
~~~

1. Primary hypothesis?
2. Which allocation/heap metrics to check next?
3. Why not upgrade bandwidth first?
4. If GC pauses drop yet HTTP p99 stays high, next step?

### Exercise 24 — Storage Write Amplification

A 2 KiB logical write incurs 8× average physical write amplification in an LSM workload:

1. Estimate average physical write bytes per logical write within the stated scope.
2. At 10,000 writes/s, approximate physical write bytes/s?
3. Why can amplification shift with compaction, indexes, and retention?
4. Which test checks backlog after 60 minutes?

### Exercise 25 — On-Call Runbook

You are on-call at 02:00; p99 spikes and timeout rate hits 5%:

1. Which dashboards do you open first?
2. How do you separate network vs DB CPU vs storage vs app queue?
3. When should you trim retries / cap concurrent operations?
4. Which actions require approval because they alter durability/consistency?
5. Once recovered, what do you verify before closing the incident?

## 44. Worked Solutions and Reasoning Methods

The following solutions illustrate **calculation and symptom isolation**, not a substitute for live system analysis. In production, measurements must share the same workload, topology, and time window.

### 44.1. Exercise 2 — Little’s Law

\[
L=3500\times0.024=84
\]

Roughly **84 operations inside the measurement boundary** on average. Never swap 24 ms mean for 180 ms p99 and call it Little’s Law.

If 40% of mean duration is queue wait under uniform throughput proportionality, mean service portion is roughly 60% × 24 ms = 14.4 ms. Average items actively in service are approximately:

\[
3500\times0.0144=50.4
\]

The remaining ~33.6 operations correspond to queueing in this simple split. This decomposition is valid only when stages/scopes are consistently measured without double-counting parallel work.

### 44.2. Exercise 3 — Retry Amplification

\[
1200\times2.4=2880\text{ attempts/s}
\]

If only 900 logical reads succeed usefully per second, useful throughput is **900 reads/s**, not 2,880. Blindly raising retries can worsen backend overload; inspect retry causes, response times, and attempt budgets.

### 44.3. Exercise 4 — Average CPU

\[
\frac{100+15\times10}{16}=15.625\%
\]

Low overall CPU never rules out a hot critical core or event loop. Inspect per-core usage, single-thread flame graphs, lock contention, and scheduling. If 15 cores sit idle while one serialized bottleneck cannot scale across threads, adding connections will not help.

### 44.4. Exercise 6 — Sequential RTTs

Five sequential requests at 60 ms RTT each:

\[
5\times60=300\text{ ms RTT contribution}
\]

Adding 5 ms DB execution per call:

\[
5\times(60+5)=325\text{ ms}
\]

Excluding queues, TLS/setup, and serialization. If all five can execute independently in parallel, the ideal critical path nears **65 ms**, though backend contention, pool caps, and data dependencies can push actual time higher.

### 44.5. Exercise 7 — Network Bandwidth

\[
20,000\times8192
=163,840,000\text{ bytes/s}
\]

Converted to decimal Gbit/s:

\[
163,840,000\times8/10^9
\approx1.31\ \mathrm{Gbit/s}
\]

This exceeds 1 Gbit/s even before protocol overhead, so a 1 Gbit/s NIC/link is **insufficient** for this uncompressed payload stream without batching, compression, or higher network capacity.

### 44.6. Exercise 11 — IOPS from Misses

100,000 reads/s × 0.5% cache miss = **500 misses/s**.

If each miss triggers 4 physical reads:

\[
500\times4=2000\text{ physical read IOPS}
\]

When hit rate drops to 95%, misses/s = 5,000, so:

\[
5000\times4=20,000\text{ physical read IOPS}
\]

A mere 4.5-percentage-point drop in cache hit ratio multiplies IOPS **10x**, explaining why watching hit rate alone understates risk.

### 44.7. Exercise 13 — IOPS vs Throughput

20,000 × 4 KiB = roughly **78.1 MiB/s**, below 300 MiB/s, so the **IOPS limit** hits first at 4 KiB.

For 256 KiB requests:

\[
300\ \mathrm{MiB/s}\div0.25\ \mathrm{MiB}
=1200\text{ operations/s}
\]

In this simple model, the throughput cap hits long before 20,000 IOPS. Real outcomes also depend on latency, queue depth, and storage service constraints.

### 44.8. Exercise 18 — Choosing Concurrency

Among measured levels, concurrency **32** yields ~1,050 useful ops/s at 65 ms p99, satisfying the p99 < 100 ms SLO. Concurrency 64 adds ~50 useful ops/s yet breaks SLO at 180 ms p99. Concurrency 128 is both slower and yields less useful throughput.

Still report error rates, retries, and load profiles and repeat benchmarks before adopting 32 in production.

### 44.9. Exercise 19 — Parallel Critical Path

Three calls of 80, 200, and 140 ms running fully in parallel from the same start have a critical path of roughly **200 ms**; sequentially they sum to **420 ms**. Overlapping spans cannot be blindly summed. If B shows 150 ms pool wait, inspect per-server pools, held connections, and downstream slowness.

### 44.10. Exercise 24 — Write Amplification

A 2 KiB logical write with 8× amplification:

\[
2\times8=16\text{ KiB physical write-equivalent/logical write}
\]

At 10,000 writes/s:

\[
16\times10,000=160,000\text{ KiB/s}
\approx156.25\text{ MiB/s}
\]

This approximates the **workload's defined amplification**; do not add WAL/indexes a second time if measured amplification already includes them.

## 45. Practical Checklist: Isolating App, Network, CPU, RAM, and Disk Limits

### 45.1. Define Workload and Impact

1. Which specific endpoint or query shape is slow?
2. Are **logical requests/s** distinguished from **DB attempts/s**?
3. Are p50/p95/p99 and error rates measured over identical windows?
4. Are timeouts, canceled requests, and rejections included in reports?
5. Do dataset, key distribution, record sizes, and consistency mode represent production?
6. Are you inspecting useful throughput alongside p99 rather than sent requests alone?
7. Are cold-cache, warm-cache, and soak benchmarks separated?

### 45.2. Application / Java

8. Are HTTP admission queues and executor queue depths growing?
9. Are bulkhead permits or driver pool pending acquires saturated?
10. Are driver pool sizes scoped per server/endpoint?
11. Do connection/session/cursor leaks persist after traffic drops?
12. Do thread dumps show blocked locks, socket waits, or CPU work?
13. Are event-loop threads calling blocking APIs?
14. Are `async`/virtual threads generating unbounded in-flight work?
15. Do JSON/DTO serialization, compression, or logging dominate CPU/heap?
16. Are SDK or gateway retries hidden inside timings?
17. Do timeouts/deadlines and cancellations share one budget?

### 45.3. Network

18. Have network RTT and jitter risen along the same route?
19. Have packet loss, retransmissions, or resets changed?
20. Is NIC/egress throughput approaching its ceiling?
21. Are there differences by AZ, region, route, or proxy?
22. Is DNS/TCP/TLS connection setup firing excessively?
23. Are client drivers reusing connections properly?
24. Does the query critical path contain excessive sequential round trips / N+1 calls?
25. Are socket timeouts distinguished from DB server execution timeouts?

### 45.4. CPU and Contention

26. Is CPU inspected **per core, per pod, and per node**, not just averaged?
27. Is container CPU quota throttling occurring?
28. What hot threads/methods do OS run queues and CPU profilers reveal?
29. Is a hot partition/key pinning one shard at 100%?
30. Are query planners/indexes scanning excessive data?
31. Are lock/transaction/CAS conflicts climbing?
32. Are retries or speculative requests inflating CPU demand?
33. Is high CPU the root cause or a symptom of network retries/compaction?

### 45.5. Memory and Cache

34. Are JVM heap, RSS/off-heap, and cgroup memory tracked separately?
35. Do GC pauses and allocation rates coincide with latency spikes?
36. Has the working set outgrown cache/page cache?
37. Are cache misses/s (not just cache hit %) climbing?
38. Are swap activity, major page faults, or OOM events occurring?
39. Are background scans evicting hot pages from cache?
40. Are queries/aggregations spilling to disk?
41. Are memtable/write buffer/flush backlogs growing?

### 45.6. Storage and NoSQL Topology

42. Are storage IOPS, MB/s, queue depth, and p99 latencies fully instrumented?
43. Are cloud volume/instance quotas or burst credits exhausted?
44. Are WAL/fsync or compaction stalling writes?
45. Is read/write amplification climbing due to indexes, tombstones, or LSM levels?
46. Are backup, CDC, or snapshot jobs contending for I/O or network?
47. Is there sufficient free disk space for compaction and recovery?
48. Are per-shard/node latencies and hot-key distributions tracked?
49. Do quorums, read preferences, or replication put a slow replica on the critical path?
50. Is total cluster capacity distinguished from single-partition capacity?

### 45.7. Experiments and Operations

51. Did you state a **falsifiable hypothesis** before changing configs?
52. Did you test one variable at a time under steady workload?
53. Are canary and rollback thresholds in place?
54. Did you verify the load generator is not saturated or suffering coordinated omission?
55. Did you run spike, step, soak, and fault/reconnect tests?
56. Did you verify business correctness of writes after timeouts/retries?
57. Do dashboards align time ranges and deployment markers?
58. Did you flag cases where p99 improved while error rates or consistency degraded?
59. Did you document the new bottleneck exposed after fixing the old one?
60. Were runbooks and alerts updated for the verified root cause?

## 46. Summary by Decision Question

| If the question is… | Start investigating… |
| --- | --- |
| “DB CPU is idle yet HTTP p99 is high?” | App queues/pools/GC, network RTT, hot shards |
| “One node is very slow while others are idle?” | Hot partitions, per-node CPU, storage/replica paths |
| “DB service time is low yet client p99 is high?” | Pool acquisition, network setup, serialization |
| “Traffic is flat yet disk IOPS jumped?” | Cache misses, query plans, compaction, background scans |
| “Plenty of RAM yet write p99 is high?” | WAL/fsync, transaction locks, network quorums |
| “Adding connections worsened p99?” | Backend saturation, admission/backpressure |
| “p50 looks great yet p99 is terrible?” | Tail events: GC, disk stalls, retries, hot keys |
| “Adding pods slowed down the database?” | Total in-flight, connection budgets, retry amplification |
| “CPU is low yet latency is high?” | I/O waits, locks, network, pod/core throttling |
| “Benchmark was blazing fast yet production is slow?” | Dataset/hot set, workload mix, warm cache, error accounting |
| “Snapshots/CDC slowed point reads?” | Shared disk/network/CPU/cache budgets |
| “Managed NoSQL returns 429/limit errors?” | Capacity/quotas/hot partitions, SDK retry behavior |

## Conclusion

In NoSQL systems, **application, network, CPU, memory, and storage limits must be separated using measurable signals**, never guesswork or a single average CPU number. The same symptom—“requests are slow”—can arise from completely different places:

- **Application:** Queues, threads/executors, connection pools, serialization, GC, resource leaks, or retry amplification.
- **Network:** RTT, sequential round trips, packet loss/retransmissions, TLS/setup, bandwidth, and cross-region paths.
- **CPU:** Hot cores, CPU quota throttling, poor query plans, serialization, index maintenance, locks, or hot partitions.
- **Memory:** JVM heap/off-heap pressure, GC pauses, working sets exceeding cache, page faults, evictions, swap, or memory-bound queries.
- **Storage:** Random IOPS, MB/s, queue/device latency, WAL/fsync, compaction, tombstones, backups, and volume quotas.

A reliable diagnostic method:

1. Define the **logical workload and SLOs**.
2. Measure **RED** to quantify user impact.
3. Measure **USE** per resource and per-shard/per-pod scope.
4. Decompose **queue wait, pool wait, network, server execution, and serialization** along the critical path.
5. Form a falsifiable hypothesis and run a controlled experiment.
6. Choose limits and designs maximizing **useful throughput within SLO**, not maximum connections or retries.
7. Verify correctness and post-fault recovery after every optimization.

The guiding question for every investigation is: **“Where is this request waiting, which resource is genuinely saturated, and what evidence proves optimizing that resource will cut completion time without raising errors or breaking data invariants?”**
