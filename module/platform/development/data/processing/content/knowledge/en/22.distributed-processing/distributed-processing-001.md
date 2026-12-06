# When to Go Beyond a Single Process

> **Chapter:** Distributed Processing  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the **limits of a single process**, **a single JVM**, **a single machine (node)**, and **a multi-node cluster**, without confusing multithreading with distribution.
2. Distinguish the requirement to **process data larger than the heap** from the requirement for **processing capacity exceeding a single machine**; know when streaming I/O, external sort, or vertical scaling is sufficient.
3. Establish **quantitative criteria** for deciding when to go beyond a single process based on throughput, completion deadline, state cardinality, memory, latency, recoverability, and cost.
4. Explain **partitioning, shuffle, local combine, merge, data locality, hot keys, and skew** in group-by, join, sort, Top-K, and window aggregations.
5. Use **Java 17 Collections/Stream API** to build a sequential aggregation as an oracle and simulate **partial aggregation → merge**; explain which parts require a real distributed system.
6. Identify risks around **duplicate delivery, inconsistent sources, UPDATE/DELETE, checkpoints, rebalancing, and sink idempotency** when running across multiple processes.
7. Design **batch/micro-batch/streaming** pipelines with state and backpressure, distinguishing processing units, partitions, and event-time windows.
8. Plan phased benchmarking/rollout and verify **count, sum, keys, versions, sources, and output results** before concluding that scale-out is necessary.

## 2. The Core Problem: Is a Single Process Truly Insufficient?

Suppose a DATA_PROCESSING system processes a snapshot of payment event records. The job includes:

- Validating schemas, normalizing timestamps and currency codes.
- Filtering valid `CAPTURED` events.
- Deduplicating by `eventId` or by the business key/version defined in the contract.
- Computing `count`/`sum(amountVnd)` by account and event minute.
- Joining reference data at a deterministic version and writing reconcilable reports.
- Publishing results after processing completes or updating them by streaming window.

One day of data can reach **120 GiB** while the JVM has a **512 MiB** heap. From these two numbers alone, **you cannot conclude that a cluster must be built**.

If you only filter and write out each record:

~~~text
BufferedReader -> validate -> map/filter -> BufferedWriter
~~~

you can process a dataset **many times larger than the heap** with a single process, as long as record lengths, queues, buffers, and other state are bounded. If you need totals across 100 known keys, the accumulator map can still remain very small. If you need to sort a 120 GiB file, you can use **external merge sort** with on-disk chunks rather than loading everything into RAM.

Conversely, a source of only a few GiB may still require multiple workers when:

- Latency requirements are too low for a single node's capacity.
- A single machine's CPU/IOPS/network cannot sustain peak throughput.
- Service continuity must be maintained when a machine loses power or undergoes updates.
- The volume of keyed state, timers, and join buffers exceeds a single node's capacity.
- Data arrives across multiple regions or has resource-isolation / data-residency requirements.

**The right design question is not "Is the file large or small?", but rather: "Are the capacity and risk profile of a single process/machine sufficient for the contract and SLA under real load, including failures and recovery?"**

## 3. Distinguishing Single Process, Multithreading, Multiple Processes, and Multiple Machines

### 3.1. Execution Levels

| Deployment Model | Memory and State | Benefits | Key Limitations |
| --- | --- | --- | --- |
| **Single JVM, single thread** | One heap/state inside the process | Simple, clear ordering | One thread cannot utilize all CPU cores |
| **Single JVM, multiple threads** | Multiple threads sharing a heap | Utilizes multiple cores, overlaps I/O | Races, contention, GC, machine RAM |
| **Multiple JVMs on one machine** | Separate heaps, communicating via IPC/files/network | Process crash isolation, role separation | Share the same machine's CPU/RAM/disk/network |
| **Multiple machines / distributed cluster** | Separate memory per machine, exchanging over network | Scales total resources and fault domains | Shuffle, serialization, failures, consistency |
| **Managed distributed service** | State/compute managed by the platform | Reduces infrastructure operations | Engine/cost/SLA constraints; does not automatically guarantee semantics |

A **process** has its own address space. Threads within the same JVM can see shared objects, so synchronization is required when mutating state. Two JVMs cannot directly share an in-heap `HashMap` the way two threads can; they require IPC/network protocols or a shared store.

**Distributed** does not mean `parallelStream()`. The Java Stream API is an in-JVM processing API, even though it can use `ForkJoinPool` across multiple cores. It does not by itself provide **source partition ownership, network shuffle, durable checkpoints, watermarks, service discovery, rebalancing, or transactional sinks**.

### 3.2. Three Boundaries to Separate

1. **Compute boundary:** a transform/aggregate running inside a task, thread, or process.
2. **Data boundary:** a partition, shard, file chunk, or key set owned by a worker.
3. **Business commit boundary:** a snapshot/run, checkpoint/epoch, or transaction that downstream consumers are permitted to treat as complete.

These three boundaries **do not have to coincide**. An input file may be split into 100 partitions, processed across 8 workers, and the result published only after **all 100 partitions** complete and reconcile.

### 3.3. A Single Node Can Still Suffice for Many Large Problems

- Filter/map/projection only: sequential read and sequential write, memory bounded roughly by buffer/record size.
- Global count/sum: `O(1)` accumulator aside from I/O.
- Group-by with few keys: `Map<Key,Summary>` with memory growing by number of keys `K`, not number of rows `N`.
- Group-by with many keys when the source is already sorted: scan groups and flush when the key changes.
- Sort larger than heap: **external merge sort** with spill and run merging.
- Large distinct: sort/partition by ID or use an on-disk store when exact results are required.
- Relaxed batch SLA: accept longer runtime to avoid distributed complexity.

Just because an algorithm does not retain the entire input **does not mean all forms of its state are small**. Exact distinct over billions of IDs, large two-sided joins, or many unclosed session windows can still require substantial memory or disk.

## 4. Before Scaling Out: Optimize a Single Process with Evidence

### 4.1. Establish an Oracle and Data Contract

A sequential baseline should specify:

- **Grain:** is one record an event, a payment, or a revision?
- **Filters:** CAPTURED/FAILED, currency, quality policy, row errors.
- **Aggregation key:** `(tenantId, accountId, minuteStartUtc)` or `accountId`; the key determines **business results**, not just worker assignment.
- **Arithmetic:** integer VND and `Math.addExact`; multiple currencies must be separated by currency or normalized with a rate/version.
- **Dedup:** `eventId` or `paymentId+revision`, uniqueness scope/horizon.
- **Time:** event time/UTC, processing time, window/late policy.
- **Output:** delta, total upsert, or snapshot replacement; explicit version/cut.
- **Verification:** count/sum per key and overall, input/output checksums where appropriate.

If the baseline is wrong, adding workers makes bugs harder to reproduce and can multiply the impact of errors.

### 4.2. Find the Real Bottleneck First

| Signal | What to Check Before Scaling Out |
| --- | --- |
| Heap OOM when reading files | Are you calling `Files.readAllLines`, `toList`, or `groupingBy` retaining all records? |
| Heap growing over time | Do keys, dedup IDs, session state, queues, and caches have TTL or spill? |
| One CPU core at 100% | Can pure computation be pipelined or parallelized within the same JVM? |
| Slow disk reads | Physical throughput, compression, small-file overhead, read pattern, external sort |
| Slow DB/API | Throttling, batch I/O, connection pool, caching, lookup count, and sink SLA |
| Large GC pauses | Object churn, chunk size, queues, string parsing, heap sizing |
| One very hot key | Cardinality/skew; will adding workers help or just move the bottleneck? |
| Failures on retry | Input snapshot/offset, checkpoints, output staging/idempotency |
| Need machine fault tolerance | One node cannot survive host loss alone; consider HA/multi-node |
| Peak latency exceeds SLA | Queueing, event rate bursts, p95/p99 sink/network latency, backpressure |

Replacing a full-dataset `List` with **incremental reading**, or changing `groupingBy(key)` keeping `List<Event>` to `groupingBy(key, counting())`, can drastically cut RAM without adding machines. However, if cardinality `K` still exceeds memory capacity, you need **external sort, hash partitioning/spill, or a state store**.

### 4.3. Scale-Up vs. Scale-Out

- **Scale-up:** add RAM/CPU/SSD or upgrade a single node's hardware. Simpler if the workload fits, though constrained by hardware limits and still a single fault domain.
- **Scale-out:** add nodes/workers to distribute input, state, and compute. Can scale total capacity, but introduces network shuffle, coordination, and new failure modes.

Compare **price/performance/complexity**, rather than assuming scale-out is always cheaper. Some workloads finish faster on a single machine with NVMe and sufficient RAM than on a cluster constantly shipping data over the network.

### 4.4. When Are Multiple Threads Enough?

One JVM can process multiple independent file chunks or partitions using `ExecutorService`, `ForkJoinPool`, or pipelines with bounded queues. When using multiple threads:

- Do not allow workers to concurrently mutate an unsynchronized mutable `HashMap`.
- Prefer **local accumulators followed by merge** when operations are associative.
- If shared state requires per-key atomicity, use `ConcurrentHashMap.merge/compute` or keyed ownership.
- Bound the number of in-flight tasks, chunks, and queues.
- Benchmark **heap/RSS/GC/lock contention** as parallelism increases.

Multiple threads still **share the heap and CPU/RAM/disk of a single node**; they do not provide HA when a host dies.

## 5. Real Signals That Justify Going Beyond a Single Process

### 5.1. Throughput Cannot Meet the Deadline

For a bounded batch job, quantify:

\[
R_\text{required}=
\frac{D_\text{input}}{T_\text{budget}},
\]

where \(D_\text{input}\) is the volume of data to scan/process and \(T_\text{budget}\) is the **maximum time budget**.

If an optimized single machine under full load sustains only \(R_\text{single}\), and:

\[
R_\text{single}<R_\text{required},
\]

then you must consider adding resources, changing algorithms, or distributing. Before adding workers, however, identify **which bottleneck is actually parallelizable**: CPU parsing, source I/O, shuffle, state backend, or sink.

### 5.2. Data and State Exceed Available Resources

There are at least three types of pressure:

1. **Large dataset** processed linearly record-by-record: often handled with streaming I/O.
2. **Large state** such as exact distinct, maps across tens of millions of keys, window/join/dedup horizons: requires spill/state stores or multiple nodes.
3. **Excessive in-flight volume** from queues, fan-out, or too many tasks/partitions: requires backpressure, concurrency limits, and memory optimization, not more nodes by default.

A **2 TiB** dataset can run as a batch job on one machine if the deadline is generous, I/O permits, and the algorithm/disk suffice. Conversely, state with **tens of GiB of random updates under a very strict SLA** may force state distribution even if a single hour's raw input is small.

### 5.3. Need Host Fault Tolerance, Not Just Task Retry

A process can restart on failure, re-read an immutable source, and write a new output version. But with only **one machine**, a host, disk, or network failure halts the service until the machine recovers.

A multi-node cluster can support HA/failover, yet **does not automatically mean zero data loss**. It requires a replicated source/log, durable checkpoints outside the node, coordinator/leader election, ownership fencing, and worker recovery.

Running multiple JVMs on the **same machine** isolates process crashes but does not protect against the physical machine going down.

### 5.4. Sources or Consumers Are Already Distributed

When data resides across multiple partitions/brokers/locations, computing near where the data lives can avoid pulling all bytes onto one machine. However, geographic distribution also increases **network latency/cost** and requires access-control policies, data-residency compliance, and version alignment.

A system with a **partitioned source** does not have to run one worker per partition; workers can handle multiple partitions. Plan around **throughput, state, skew, and failure domains**, not partition count alone.

### 5.5. Streaming Sources Must Handle Peaks and Backlog Recovery

If an event stream arrives **continuously** and the SLA demands low p99 latency, a single worker must simultaneously:

- Keep up with average traffic and **peak bursts**.
- Maintain keyed/window state.
- Commit source and sink progress.
- Catch up on backlog after an outage without unbounded lag.

When the sustained arrival rate exceeds the service rate, queues grow over time; if state/compute can be partitioned by key and the sink handles the load, multiple workers can increase capacity.

If the bottleneck is a **hot key**, a locked DB row, or a fixed-QPS endpoint, adding nodes may not help.

### 5.6. Resource Isolation and Operational Organization

A single process running many pipelines can suffer a **GC pause**, crash, or memory leak that affects everything. Splitting into multiple processes or services provides partial isolation even before needing a cluster. Scaling out to multiple nodes may be warranted when load and failure isolation demand it, at the cost of operations, observability, and coordination protocols.

## 6. Rough Sizing: How Many Machines Are Enough?

### 6.1. Illustrative Throughput Example

A **600 GiB** batch must complete within **30 minutes**, looking solely at source read/scan throughput to find a lower bound.

\[
R_\text{required}
=\frac{600\times1024\ \mathrm{MiB}}{1800\ \mathrm{s}}
\approx341.3\ \mathrm{MiB/s}.
\]

Suppose benchmarking shows **one worker** sustains **80 MiB/s** including parsing/filtering/aggregation, before adding shuffle overhead introduced by distribution. Running one worker takes:

\[
T_\text{single}
=\frac{600\times1024}{80}
=7680\ \mathrm{s}=128\ \mathrm{minutes}.
\]

In **raw capacity**, the estimated minimum number of workers is:

\[
P_\text{ideal}=
\left\lceil\frac{341.3}{80}\right\rceil=5.
\]

However, picking exactly **5 workers** is an ideal-condition number, **not a guarantee of finishing in 30 minutes**. Five workers have a theoretical aggregate capacity of 400 MiB/s, leaving too little margin for coordination, skew, shuffle, and sink overhead.

Six workers yield a theoretical \(6\times80=480\) MiB/s, with an ideal read/compute time of:

\[
T_\text{ideal,6}
=\frac{600\times1024}{480}
=1280\ \mathrm{s}\approx21.3\ \mathrm{minutes}.
\]

In practice, it can still exceed **30 minutes** if the network, shuffle, source, sink, or stragglers are slow. These numbers are **illustrative assumptions**, not benchmarks of any specific infrastructure.

### 6.2. Amdahl's Law and Sequential Fractions

If the parallelizable fraction of work is \(p\), the ideal speedup limit by Amdahl's law is:

\[
S(P)=\frac{1}{(1-p)+p/P}.
\]

With \(p=0.9\) and \(P=8\), the ideal speedup is only:

\[
S(8)=\frac{1}{0.1+0.9/8}\approx4.71,
\]

before accounting for network/shuffle and scheduling overhead. This formula is a **model** reminding us that adding nodes does not make sequential work, a single sink, or transaction commits run arbitrarily fast.

A bottleneck **held on the coordinator** or a hot key forced into sequential processing can cause actual throughput to scale far less.

### 6.3. When Source and Sink Share a Fixed Limit

If object storage, a DB, or an endpoint grants only a fixed total bandwidth, adding 20 workers will not bypass that **shared resource limit**. In fact, adding workers can:

- Generate more requests/throttling/429s/timeouts.
- Increase disk seeks and random I/O.
- Cause lock contention on result rows.
- Push data across network shuffle multiple times.
- Increase retries and checkpoint pressure.

Build a **bottleneck budget** covering source, compute, network, state backend, and sink. Overall pipeline throughput is bounded by the **slowest bottleneck** under stable queueing/backpressure.

### 6.4. Never Rely Solely on Average Rate

For streaming, beyond average `records/s`, you also need:

- Peak/burst rates and backlog catch-up time.
- p95/p99 **event-to-output latency**.
- Queue depth and in-flight request count.
- Watermark lag, late events, and state retention.
- Recovery time on node loss and whether SLAs still hold.
- Hot-key rate, partition skew, and sink speed.

A system that meets average throughput but suffers high p99 latency or loses results on restart **has not met** its data processing contract.

## 7. New Costs When Distributing: No More Shared Memory

### 7.1. From an In-JVM Loop to an Inter-Node Data Path

~~~mermaid
flowchart LR
    S["Source with snapshot/offset"] --> R["Read and normalize"]
    R --> P["Partition + local combine"]
    P --> X["Network shuffle / exchange"]
    X --> K["Keyed reduce / join / windows"]
    K --> V["Reconcile by key and source cut"]
    V --> O["Versioned sink / commit"]
    K -. "Checkpoint state" .-> C["Durable state store"]
~~~

When summing by account in a single JVM, updating a `Map` is usually an in-heap operation. When data lives across different workers, contributions for the same key must either:

1. Be **routed** to the same place to be aggregated; or
2. Be computed into **partial summaries** and sent over the network to a final merge step.

This is **data exchange/shuffle**. It incurs encoding/serialization, network transfer, spill writes/reads, sorting, buffer management, retries, and checkpoints.

### 7.2. Key Partitioning

A simple conceptual rule:

\[
partition(key)=\operatorname{floorMod}(hash(key),P).
\]

The benefit of **hash partitioning** is that events with the same key land in the same partition, facilitating keyed state. However:

- You must use a **consistent hash/serialization/partitioner version**, so workers do not compute different destinations.
- Changing \(P\) can change the partition owner of many keys; a **state rescaling** mechanism is needed.
- Hash partitioning does not guarantee **uniform event counts**, especially when one key is very hot.
- For joins, both sides must share **compatible join keys**, or require planned shuffle/broadcast/lookup.

If the key is `(tenantId,accountId,minuteStartUtc)`, partitioning by **`accountId` alone** still keeps all minutes of an account together, though it increases hot-key risk. Conversely, partitioning by **window** while omitting tenant can break semantics during joins or stateful processing.

### 7.3. Key Skew and Hot Keys

Suppose there are 100 workers, yet 80% of events belong to account A. If all of A's events must go to **a single owner**, at most one worker bears most of the work while the other 99 may sit idle.

Conditional mitigations:

- **Local combine** for `count/sum` before shuffle, reducing the number of messages for A.
- **Two-stage aggregation:** temporarily split A into subkeys/shards, then perform a final merge.
- **Batch I/O** when the sink is the bottleneck.
- Measure `recordsPerPartition`, max/median load, latency, and state size.
- For joins/dedup/UPDATEs, verify correctness when splitting a key across branches.

Avoid arbitrary "salting" if it causes an `eventId` to appear in two branches and get double-counted, or causes business revisions to lose ordering.

### 7.4. Local Combine Is Not Final Output

Suppose three source partitions contain:

~~~text
Partition 0: A (count=2, sum=140000)
Partition 1: A (count=1, sum=50000)
Partition 2: B (count=3, sum=100000)
~~~

If A is the same account, the final output must **merge A=(3,190000)**. You must not emit the two partial A entries as two separate "account total" rows and let a consumer add both under a replacement total.

A partial summary is **partial state**; it only becomes a **final result** after merging by key and reconciling against the source, matching the output mode.

### 7.5. The Network Is Not Free; Data Locality Matters

Questions to quantify:

- How many bytes must each event transfer over the network after compression/serialization?
- Can you **filter, project, and pre-aggregate** at the source partition before shuffling?
- Do you have to broadcast a large dimension to every worker?
- Can joining two large datasets be co-partitioned on the same key?
- Must you re-shuffle after every join/sort/group-by?
- What are the disk spill and network bandwidth limits?

Placing **compute near data** and using local combine often yields greater gains than adding CPU cores. A poorly designed join can turn a distributed job into an unnecessary transfer of hundreds of GiB across the network.

## 8. Which Operations Are Easy or Hard to Distribute?

| Stage | Independently Splittable? | Conditions / Trade-offs |
| --- | --- | --- |
| Parse, validate, normalize | Usually yes | Consistent schema/rule version across all workers |
| Filter/map/projection | Usually yes | Watch side effects, clock/timezone, error policy |
| Global sum/count | Yes | Local combine then merge with an appropriate operator |
| Keyed sum/count | Yes | Shuffle/co-partition, handle hot keys |
| Average | Yes | Merge **(sum,count)**; never average the averages |
| Append-only min/max | Yes | Combine min/max; define tie policy if metadata exists |
| Exact distinct | Possible | Partition/sort by ID or durable state; cross-partition duplicates |
| Global sort | Not just per-worker sort | Range partition, external sort, k-way merge, and global order |
| Top-K | Local shortlist possible | Needs global merge; tie boundaries may exceed K |
| Large fact / small dimension join | Yes | Broadcast dimension if it fits memory and versions align |
| Two large datasets join | Possible | Shuffle/sort-merge/hash join, skew, key cardinality |
| Stream–stream join | Stateful | Retain state on both sides, event time/window/TTL, checkpoint |
| Session window | Stateful | Sessions may merge due to late events; retract/upsert output |
| UPDATE/DELETE aggregate | Stateful | Before/after images, retractions, key moves, revision ordering |
| Exact dedup | Stateful | ID uniqueness, retention, and source replay horizon |
| Result file writing | Can output multiple parts | Atomic manifest/publish per run; never expose partial parts |

**Distributability depends on the algebra of the computation and the state required**, not merely on whether a pipeline has many `map` steps or uses a `Stream`.

### 8.1. Associative Combiners and Averages

For `Summary(count,sum)`:

\[
(c_1,s_1)\oplus(c_2,s_2)=(c_1+c_2,s_1+s_2).
\]

This is a valid merge for partitions with **disjoint** contributions, identical currency/rule versions, and no overflow.

For average, for example:

~~~text
Worker 1: (sum=300, count=2) -> avg=150
Worker 2: (sum=100, count=1) -> avg=100

Wrong: (150+100)/2=125
Right: (300+100)/(2+1)=133.333...
~~~

You must merge `(sum,count)` first and divide afterward. With floating-point numbers, merge order can change rounding error; if **bit-for-bit** reproducibility is required, use an appropriate arithmetic contract and merge ordering/protocol.

### 8.2. Global Sort Differs from Local Sort

If one worker sorts `[9,1]` into `[1,9]` and another sorts `[8,2]` into `[2,8]`, concatenating the two outputs into `[1,9,2,8]` **is not globally sorted**. You need a k-way merge after local sorting, or range partitioning ensuring non-overlapping ordered partitions concatenated by range.

If paginated output requires stable ordering, the comparator must have a **deterministic tie-breaker**; otherwise, the same record can shift positions when workers or retries change.

## 9. Java 17: Sequential Oracle and Partition–Merge Simulation

### 9.1. Program Scope

This is a **Java 17 example running in a single JVM** to teach result decomposition:

1. Validate input.
2. Drop `FAILED` events.
3. Deduplicate CAPTURED events by **globally unique `eventId`**.
4. Compute `count/sum` sequentially as an oracle.
5. Split canonical CAPTURED events into **three simulated source partitions** by position; compute local summaries and merge into the final result.
6. Partition by **`accountId` owner** using a stable hash within the same program; each owner keeps its own summary.
7. Compare all results against the oracle and expected table.

**This is not a distributed framework:** there is no network, no remote hosts, no broker offsets, no checkpoints, and no fault tolerance. Finite lists and in-memory dedup are for demonstration only; production must handle source snapshots, dedup state, partition ownership, and output commits using appropriate infrastructure.

### 9.2. Input and Expected Output

A set of 11 deliveries:

~~~text
E01 A CAPTURED 100000
E02 B CAPTURED  60000
E03 A CAPTURED  40000
E04 C CAPTURED  90000
E05 B CAPTURED  30000
E06 C CAPTURED  20000
E07 A CAPTURED  50000
E08 B CAPTURED  10000
E09 C CAPTURED  10000
E03 A CAPTURED  40000  <- duplicate delivery
E10 A FAILED    20000  <- excluded from KPI
~~~

Correct aggregation:

| Account | count | totalVnd |
| --- | ---: | ---: |
| A | 3 | 190000 |
| B | 3 | 100000 |
| C | 3 | 120000 |
| **Total** | **9** | **410000** |

Out of `11` deliveries, there is `1` FAILED, `1` duplicate, and `9` distinct CAPTURED events. If the same `eventId` arrives with a different payload, the example **fails** rather than automatically treating it as a valid UPDATE.

### 9.3. Complete Java 17 Program

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DistributedDecisionExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || kind == null || occurredAt == null
                    || amountVnd < 0
                    || (kind == Kind.CAPTURED && amountVnd == 0)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record Summary(long count, long sumVnd) {
        static Summary one(Event event) {
            return new Summary(1L, event.amountVnd());
        }

        static Summary merge(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.sumVnd(), b.sumVnd())
            );
        }
    }

    static List<Event> canonicalCaptured(
        List<Event> deliveries
    ) {
        // Finite oracle: all ID state resides in one JVM.
        Map<String, Event> unique = new LinkedHashMap<>();

        for (Event event : deliveries) {
            if (event.kind() == Kind.FAILED) {
                continue;
            }

            Event before = unique.putIfAbsent(
                event.eventId(), event
            );
            if (before != null && !before.equals(event)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + event.eventId()
                );
            }
        }

        return new ArrayList<>(unique.values());
    }

    static Map<String, Summary> sequential(
        List<Event> canonical
    ) {
        Map<String, Summary> result = new HashMap<>();
        for (Event event : canonical) {
            result.merge(
                event.accountId(),
                Summary.one(event),
                Summary::merge
            );
        }
        return Map.copyOf(result);
    }

    // Source partitions: each worker has a local map.
    // The same account can appear in MULTIPLE partitions.
    static Map<String, Summary> localCombineThenMerge(
        List<Event> canonical, int partitionCount
    ) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException(
                "partitionCount must be positive"
            );
        }

        List<Map<String, Summary>> localMaps =
            new ArrayList<>();

        for (int p = 0; p < partitionCount; p++) {
            localMaps.add(new HashMap<>());
        }

        for (int i = 0; i < canonical.size(); i++) {
            Event event = canonical.get(i);

            // Illustrates source partitioning by position.
            int sourcePartition = i % partitionCount;
            localMaps.get(sourcePartition).merge(
                event.accountId(),
                Summary.one(event),
                Summary::merge
            );
        }

        // In a real cluster, this step requires shuffle/exchange.
        Map<String, Summary> finalTotals = new HashMap<>();
        for (Map<String, Summary> local : localMaps) {
            for (var entry : local.entrySet()) {
                finalTotals.merge(
                    entry.getKey(),
                    entry.getValue(),
                    Summary::merge
                );
            }
        }
        return Map.copyOf(finalTotals);
    }

    // Simulates keyed owners: all events for the same account
    // go to the same owner (still within a single demo JVM).
    static Map<String, Summary> keyedOwners(
        List<Event> canonical, int ownerCount
    ) {
        if (ownerCount <= 0) {
            throw new IllegalArgumentException(
                "ownerCount must be positive"
            );
        }

        List<Map<String, Summary>> owners =
            new ArrayList<>();
        for (int p = 0; p < ownerCount; p++) {
            owners.add(new HashMap<>());
        }

        for (Event event : canonical) {
            int owner = Math.floorMod(
                event.accountId().hashCode(), ownerCount
            );
            owners.get(owner).merge(
                event.accountId(),
                Summary.one(event),
                Summary::merge
            );
        }

        Map<String, Summary> result = new HashMap<>();
        for (Map<String, Summary> oneOwner : owners) {
            for (var entry : oneOwner.entrySet()) {
                // Owners do not overlap on logical accounts.
                if (result.putIfAbsent(
                        entry.getKey(), entry.getValue()
                    ) != null) {
                    throw new IllegalStateException(
                        "Key has multiple owners"
                    );
                }
            }
        }
        return Map.copyOf(result);
    }

    static List<Event> sample() {
        return List.of(
            new Event("E01", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:00Z"), 100_000),
            new Event("E02", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"), 60_000),
            new Event("E03", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:00Z"), 40_000),
            new Event("E04", "C", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:10Z"), 90_000),
            new Event("E05", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:02:00Z"), 30_000),
            new Event("E06", "C", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:02:10Z"), 20_000),
            new Event("E07", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:03:00Z"), 50_000),
            new Event("E08", "B", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:03:05Z"), 10_000),
            new Event("E09", "C", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:03:10Z"), 10_000),
            // Duplicate delivery: same eventId and payload.
            new Event("E03", "A", Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:00Z"), 40_000),
            new Event("E10", "A", Kind.FAILED,
                Instant.parse("2026-11-29T10:04:00Z"), 20_000)
        );
    }

    public static void main(String[] args) {
        List<Event> deliveries = sample();
        List<Event> accepted = canonicalCaptured(deliveries);

        long filtered = deliveries.stream()
            .filter(e -> e.kind() == Kind.FAILED)
            .count();

        long duplicateDeliveries = deliveries.size()
            - filtered - accepted.size();

        Map<String, Summary> expected = Map.of(
            "A", new Summary(3L, 190_000L),
            "B", new Summary(3L, 100_000L),
            "C", new Summary(3L, 120_000L)
        );

        Map<String, Summary> oracle = sequential(accepted);
        Map<String, Summary> partial =
            localCombineThenMerge(accepted, 3);
        Map<String, Summary> byOwner =
            keyedOwners(accepted, 3);

        if (!expected.equals(oracle)
                || !expected.equals(partial)
                || !expected.equals(byOwner)) {
            throw new AssertionError(
                "Sequential/partitioned results differ"
            );
        }

        System.out.printf(
            "deliveries=%d filtered=%d duplicate=%d accepted=%d%n",
            deliveries.size(), filtered,
            duplicateDeliveries, accepted.size()
        );

        for (var entry : oracle.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .toList()) {
            System.out.printf(
                "%s count=%d totalVnd=%d%n",
                entry.getKey(),
                entry.getValue().count(),
                entry.getValue().sumVnd()
            );
        }

        Summary grand = oracle.values().stream()
            .reduce(
                new Summary(0L, 0L),
                Summary::merge
            );
        System.out.printf(
            "count=%d totalVnd=%d%n",
            grand.count(), grand.sumVnd()
        );
        System.out.println(
            "ORACLE=PASS PARTIAL_MERGE=PASS KEY_OWNER=PASS"
        );
    }
}
~~~

Run after saving as `DistributedDecisionExample.java`:

~~~text
javac DistributedDecisionExample.java
java DistributedDecisionExample
~~~

Expected output:

~~~text
deliveries=11 filtered=1 duplicate=1 accepted=9
A count=3 totalVnd=190000
B count=3 totalVnd=100000
C count=3 totalVnd=120000
count=9 totalVnd=410000
ORACLE=PASS PARTIAL_MERGE=PASS KEY_OWNER=PASS
~~~

### 9.4. What Do the Three Computations Prove?

- `sequential`: oracle using a `Map` in a single JVM, computed over the same canonical events.
- `localCombineThenMerge`: source split into three simulated processing regions; because the same account can appear in **multiple regions**, partial summaries must be merged by key. In a real cluster this is **shuffle/network exchange**.
- `keyedOwners`: routes every event to exactly one owner for that account; the owner updates state for that key. In a real cluster this requires routing, checkpoints, rescaling, fencing, and failure handling.
- `Summary.merge`: count/sum add accurately over **non-duplicate** contributions under the **same contract**.
- All three approaches produce A/B/C and the grand total because the data was normalized and deduplicated **before simulating distribution**.

`List<Event>` and `LinkedHashMap` hold the entire input in the example because it is a **small learning dataset**. Do not pull them into an unbounded consumer and call it a memory-bounded or distributed solution.

### 9.5. Simulation Does Not Prove Speed or Fault Tolerance

The example does not actually run in parallel, does not create additional machines, does not transfer bytes over a network, and does not recover from process crashes. Thus it proves only **logical decomposition and merging**. Evaluating a real distributed system requires measuring source/sink/network, state size, failure recovery, partition skew, and throughput as worker count changes.

In particular, global dedup via `LinkedHashMap<eventId,Event>` in the example is **unbounded in memory** as the number of IDs grows indefinitely. Production systems can deduplicate at the source/state store or partition by an appropriate identifier while also handling business revisions and the replay horizon.


## 10. From Simulation to an Operable Distributed System

### 10.1. Components Beyond Java Collections

~~~mermaid
flowchart LR
    I["Source / broker / snapshot"] --> D["Source partitions"]
    D --> M["Workers: parse/filter/map + local combine"]
    M --> S["Shuffle / keyed ownership"]
    S --> A["Workers: aggregate/join/window"]
    A --> V["Reconciliation + versioned sink"]
    A -. "Checkpoint" .-> C["Durable state store"]
    D -. "Source progress" .-> C
~~~

A distributed processing system typically requires:

- **Source snapshot/offset:** exact identification of the dataset and read progress.
- **Partition plan:** splitting rules by offset/file or key, hash version, and skew policy.
- **Scheduler/coordinator:** assigns tasks, monitors workers, retries, and selects committed attempts.
- **Compute workers:** execute parse/filter/map/aggregation over data partitions.
- **Exchange/shuffle:** routes partial data for the same key to the merge point, with network buffers and spill.
- **Durable state/checkpoint:** needed for dedup/windows/joins, event time, and rescaling.
- **Sink protocol:** publishes only completed output or upserts/retracts at the right version.
- **Monitoring:** measures throughput, resources, lag, errors, and reconciliation.

Not every job needs every component. A stateless map-only batch job can use independent tasks writing partition files and a final manifest. Stateful streaming joins/windows require keyed state, timers, and checkpoints far more heavily.

### 10.2. Shared-Nothing Does Not Mean No Consistency Needed

Workers have separate heaps, yet must agree on:

1. The same **source cut** and verified full coverage of source partitions.
2. The same schema, normalization/filter policy, currency, event-time, and rule version.
3. The same dedup/business revision semantics.
4. Merging only partial summaries that **contain no duplicate contributions** and belong to the same contract.
5. Accepting **only one committed attempt** for a retried source partition.
6. Explicit output version/manifest so consumers do not read partially committed data.

Do not turn a shared `HashMap` into a shared database row incremented by every worker without transactions; that merely moves the race condition from the JVM to the DB.

### 10.3. Map-Only Batch and Commit Markers

~~~text
snapshot S100:
  part 000 -> worker A -> staging/R42/part-000.tmp
  part 001 -> worker B -> staging/R42/part-001.tmp
  part 002 -> worker C -> staging/R42/part-002.tmp

Coordinator:
  verify source partitions, row counts, rule version, checksums
  choose one committed attempt per partition
  publish manifest R42 referencing all 3 parts
~~~

If worker B fails after writing its file but before receiving the ACK, a retry must not cause the manifest to reference **both the old and new outputs** for the same source partition. An attempt/epoch key, content checks, and conditional publishing are needed.

Atomically renaming **a single file** does not make three files—or a file and a database—transactional together. A manifest/commit marker is a common pattern so consumers see only **one complete set of files**; specifics depend on the storage system.

### 10.4. With Reduce, Partial State Is Not Final Output

~~~text
Worker 0: A=(count=2, sum=140000), C=(1,90000)
Worker 1: A=(1,50000), B=(1,60000)
Worker 2: B=(2,40000), C=(2,30000)

Merge by account:
  A=(3,190000)
  B=(3,100000)
  C=(3,120000)
~~~

Each partial result must be tagged with its source partition, attempt, and snapshot/rule version. If a worker resends a partial from the same source, merging both will **double the money**. The reduce stage must know which records are partial and which are final.

### 10.5. Output Protocol Affects Correctness

| Output Type | Meaning | Protections Needed |
| --- | --- | --- |
| Partition files | Immutable result files | Manifest with all parts, checksums, attempts |
| Snapshot replacement | Entire report at a new version | Expose only one complete version at a time |
| Keyed upsert | `key → (count,sum,revision)` | Never overwrite with a stale revision |
| Delta/changelog | `changeId → +amount` | Never apply the same delta twice |
| DB transaction | Multiple writes committed together | Isolation/atomicity at the right scope |
| HTTP/API sink | External side effect | Idempotency key and timeout policy |

For revenue reports, consumers **must not add two replacement totals together** as though they were two separate revenues. When using deltas, every change needs a durable ID.

## 11. Which Operations Are Truly Easy to Split Across Machines?

### 11.1. Stateless Map/Filter: Usually Easy to Partition

Per-record parsing, validation, normalization, filtering, and projection can run across independent source partitions. Even so, you must:

- Pin the same **schema/rule/timezone**.
- Never rely on `System.currentTimeMillis()` instead of event time when computing historical KPIs.
- Bound record size, invalid record counts, and quarantine policies.
- Avoid non-idempotent side effects at APIs/sinks.
- When looking up reference data, pin a snapshot version or use temporal/as-of joins.

A Java function named `map` can still be **stateful** if it mutates a shared cache or calls a constantly changing latest lookup.

### 11.2. Group-By: Partitionable, but State Depends on Cardinality

To compute `(count,sum)` per `GroupKey`:

- **Local combine** rows with the same key before shuffling.
- A **keyed owner** receives all contributions for that key to merge them.
- For large datasets, a worker's memory depends on the number of open keys/windows on that worker, not just input row count.
- If one key accounts for 80% of records, hash partitioning alone will not balance load.
- If the source is already sorted by key, a single-pass scan and flush can use far less state than a hash map; sorting itself may require external memory.

A distributed system can split state across nodes, yet total metadata, replication, checkpoints, and network exchange can exceed those of an optimized single JVM.

### 11.3. Large Joins: Broadcast or Shuffle?

For **large fact, small dimension**, you can broadcast the version-pinned dimension to all workers and stream the fact table. However, broadcasting carries a memory cost of roughly `P × size(dimension)` across P workers.

For **two large datasets**, consider hash partitioning by join key or sort-merge join. Conditions:

1. Both sides use the same canonical key and normalization.
2. Do not multiply fact rows due to unexpected multiple matching dimension rows.
3. For temporal joins, use `effectiveFrom/effectiveTo` or the as-of version at event time.
4. Every partition retains sufficient waiting data within the join window/TTL when streaming.
5. Define policies for unmatched/late events and result emission latency.

A completely thread-safe join can still **double total revenue** if the dimension does not guarantee a 1:1 relationship at the lookup time.

### 11.4. Exact Distinct Cannot Sum Local Distinct Counts

~~~text
Partition 0 IDs: {E1,E2} -> countDistinct=2
Partition 1 IDs: {E2,E3} -> countDistinct=2

Wrong: 2+2=4
Right: global distinct {E1,E2,E3}=3
~~~

This requires global dedup/aggregation by `eventId`, external sort, partitioning by ID, or a durable state store. Approximate distinct algorithms like HyperLogLog are suitable only when the business **accepts error bounds**. Bloom filters have false positives and must never be used to drop valid revenue items requiring exactness.

If an `eventId` repeats with a different payload, it may be a conflict or revision. Do not treat every repeated ID as an identical duplicate.

### 11.5. Sort and Top-K Require a Global Step

If worker 1 sorts `[9,1]` to `[1,9]` and worker 2 sorts `[8,2]` to `[2,8]`, simply concatenating the two lists gives `[1,9,2,8]`—**not globally sorted**. A k-way merge or properly ordered range partitioning is required.

For exact Top-K with a total comparator, local Top-K followed by a global merge can be correct for append-only inputs. However, if **all tied rows at the Kth threshold** are required, output count may exceed K; if UPDATE/DELETE occurs, keeping only a heap of size K may fail to recover replacement candidates.

Merging must also preserve tie-breakers, source revisions, and ranking scope. Never treat a local sort/Top-K as final without merging across the entire source.

## 12. Distributed Streaming: Event Time and Keyed State

### 12.1. Bounded Batch Differs from Unbounded Streams

A batch snapshot has a well-defined source identity and end boundary. Continuous event streams require:

- Offsets per source partition.
- Dedup IDs and event/business revisions.
- Keyed aggregate/join/window state.
- Watermarks, timers, and late-event policies.
- Checkpointing state together with source progress.
- Sinks with appropriate idempotent output or transactions.
- Rebalancing when workers/nodes change.

`parallelStream` provides none of these, even though it can process a source inside one JVM using multiple cores.

### 12.2. Event Time Is Not Task Execution Time

A payment occurring at `10:00:55Z` but arriving at a worker at 10:03 still belongs to minute **10:00 UTC** if KPIs are measured by business occurrence time. Rebalancing, retries, or network lag **must not** move it to minute 10:03.

If a KPI measures "how many records the consumer processed in this minute," processing time may be appropriate. Every contract must explicitly state which clock is used and never switch silently.

### 12.3. Watermarks and State Retention

A watermark represents event-time progress according to engine policy; it triggers timers/windows and cleans up state. Yet a watermark **does not strictly prove** no older events can arrive.

Specify clearly:

- Lateness horizon and keyed/window state retention.
- Dedup retention relative to replay horizon.
- Whether window output is **early**, **on-time**, **late correction**, or final-only.
- When state is already evicted, whether later events trigger correction/backfill/quarantine or are rejected by contract.
- Whether idle source partitions hold back the global watermark.
- How timers and state are restored after a worker crash.

Ending a **micro-batch** does not mean an event-time window has closed. One micro-batch can contain events from many minutes; one window can receive data across many micro-batches.

### 12.4. Session Windows Can Merge Two Old Sessions

With a 5-minute session inactivity gap and a rule splitting sessions when the gap is **greater than or equal to** 5 minutes:

~~~text
A: 10:00 -> 10:03       (session A1)
A: 10:08 -> 10:11       (session A2)
~~~

If a late event `A/10:06` arrives later:

~~~text
A: 10:00 -> 10:03 -> 10:06 -> 10:08 -> 10:11
                => one merged session
~~~

A streaming engine needs mergeable session state. If A1/A2 were already provisionally published, the two old sessions must be **retracted/superseded** and the new session upserted. An independent local `SUM` on each worker cannot manage session IDs, timers, and output revisions by itself.

Exact-boundary gap rules (**strictly greater** vs. **greater than or equal**) can vary across systems; lock this down with contracts and tests for the engine in use.

### 12.5. Rescaling Must Migrate State Along with Ownership

When scaling from 4 to 12 workers, hash ownership can change. You must:

1. Align source/state at a valid checkpoint/epoch.
2. Transfer/restore keyed state, timers, and dedup metadata.
3. Attach an ownership epoch/fencing token so old writers can no longer publish.
4. Resume from source progress consistent with the state.
5. Reconcile outputs by key and revision after rebalancing.

If a router simply sends new events to a new worker starting with empty state, a key can **split into two accumulators**, causing missing or multiplied results.

## 13. Fault Tolerance: Adding Nodes Does Not Guarantee HA

### 13.1. Failure Modes

| Incident | Scenario | Risk |
| --- | --- | --- |
| Worker crash | Dies mid-chunk | Lost partial or duplicate retry |
| Host failure | Entire node/disk disappears | Local state is gone |
| Network partition | Loses contact with coordinator | Split-brain, two owners writing |
| Straggler | One partition is unusually slow | Entire run is delayed |
| Duplicate attempt | Both old and new retries write output | Double-count |
| State/offset mismatch | Old state, new offset | Lost events |
| Sink timeout after commit | Client assumes failure | Replay creates double effect |
| Reference drift | Workers use different dimension versions | Non-reproducible reports |
| Partial publish | Only 9/10 partitions finish | Consumers see an incomplete snapshot |

A multi-worker cluster does not automatically protect data. You need a replicated source/log, checkpoints on durable off-node storage, coordinator/ownership recovery, and a sink with a commit protocol.

### 13.2. Three Scopes Requiring Consistent Recovery

~~~text
SOURCE:
  topic/partition/offset or snapshot/position

PROCESSING STATE:
  dedup marker, payment revision, keyed count/sum,
  join/window state, timers, rule/reference version

SINK:
  outputKey, revision/epoch, transaction/manifest
~~~

If a worker adds E01 and writes output, then crashes before committing the offset, the broker may redeliver E01. If the sink only accepts an "add more" command without idempotency, it will add twice.

Conversely, if the "seen E01" marker is recorded before adding, crashing and replaying can skip E01 and **lose its contribution**. Checkpointing a total variable in the heap alone is insufficient to prevent both failure directions.

### 13.3. Exactly-Once Must State Its Scope

| Term | Design Meaning |
| --- | --- |
| At-most-once | Events may be lost on failure |
| At-least-once | Events may be redelivered/reapplied; requires dedup/idempotency |
| Exactly-once state processing | State and source progress recover consistently per engine mechanism |
| Exactly-once effect at sink | Consumers observe permitted effects only once per output protocol |

Do not infer **end-to-end exactly-once** merely because an engine has checkpoints, a database supports `UPSERT`, or Java has `ConcurrentHashMap.merge`.

### 13.4. Retries and Commit Winner

~~~text
runId=R42, sourceSnapshot=S100, ruleVersion=v7

attempt-1 of part-002:
  writes staging/R42/part-002-attempt1
  loses connection before commit

attempt-2 of part-002:
  reprocesses the same source partition
  writes staging/R42/part-002-attempt2

coordinator:
  accepts only one committed attempt for part-002
  verifies row count, digest, version
  publishes manifest R42 once all parts are present
~~~

If an old attempt finishes late, **fencing/commit winner** selection is needed so it cannot replace a newly finalized output. A log saying "worker finished" is not proof that the sink durably committed.

### 13.5. UPDATE/DELETE Is a Multi-State Problem

A payment P1 originally at **A/10:00, 100000 VND**, after correction moves to **B/10:01, 80000 VND**:

~~~text
Retract A/10:00:
    count -= 1
    sum   -= 100000

Apply B/10:01:
    count += 1
    sum   += 80000
~~~

If two different keyed owners execute the two commands, they are not automatically **a single transaction**. You need before/after images, revision ordering, state/changelog/transactions, and output publishing that protects against half-updated states.

Distribution makes consistency **more explicit and harder**; it does not solve business corrections on its own.

## 14. Backpressure and Cluster-Wide Resource Limits

### 14.1. Adding Workers Does Not Remove a Sink Bottleneck

The source sustainably produces **12000 events/second**, while the sink handles only **9000 events/second**. Backlog grows at:

\[
12000-9000=3000\ \text{events/second}.
\]

After one minute, the backlog grows by **180000 events** without throttling. Adding workers helps only if the bottleneck **is parallelizable**; a QPS-limited sink remains the bottleneck.

### 14.2. Memory Budget per Worker

A worker can hold:

- Input/shuffle queues and network buffers.
- Chunks being parsed/transformed and output fan-out.
- Local partial maps or keyed/window state.
- Dedup IDs, join buffers, and timers.
- Sink client retries, serialization, and checkpoints.

Model:

\[
M_\text{worker}\approx M_\text{runtime}
+M_\text{inflight}+M_\text{keyed state}
+M_\text{network buffers}+M_\text{checkpoint}.
\]

Measure **heap, RSS, off-heap, and disk spill** on every worker. Total cluster state can exceed that of a single process because of replication, metadata, and multiple output buffers.

A queue bounded by **record count** does not bound bytes if payloads have no size limit. Add byte quotas, per-record limits, and in-flight policies.

### 14.3. Throttling Techniques

- Use **bounded queues** and pull/pause the source when downstream slows down.
- Bound **in-flight chunks/micro-batches**, network requests, and DB connections.
- Offload backlog to a **durable broker/spool** when producers cannot stop.
- Retry with backoff and dead-letter/quarantine per contract, never indefinitely.
- Use local combine to reduce shuffle when the computation allows.
- Monitor input/output rates, source lag, p99, queue/state bytes, checkpoint latency, and hot keys.
- Never silently drop valid CAPTURED events just to keep RAM under a threshold.

### 14.4. Stragglers and Skew

A job has 20 partitions; 19 finish in one minute while the last partition takes 30 minutes. The whole job can be **stuck for 30 minutes**, even while many workers sit idle.

Measure:

- Rows/bytes per partition and max/median ratio.
- Key skew / hot-key load.
- Stage duration, retry attempts, spill, and GC.
- Network shuffle, disk read/write, sink throttling.

If the last partition is bottlenecked by a sequential key or a slow sink lookup, merely adding compute nodes may not help.


## 15. Cost and Operations: A Faster Cluster Is Not Always Better

### 15.1. The Cost of Going Beyond a Single Node

A cluster may meet the SLA while incurring additional costs:

- CPU, RAM, disk, and worker/node count.
- Network shuffle, cross-zone/cross-region transfer, and egress.
- Disk spill, checkpoints, replicated state, and retention.
- Scheduler/coordinator, service discovery, and monitoring.
- Retries, backfills, and reruns on failure.
- Engineering, maintenance, on-call, version upgrades, and incident investigation effort.

Compare **cost per GiB or million correctly processed events**, **cost per reconciled report**, and **the SLA actually achieved**. Do not compare only node counts or peak throughput of a single stage.

If a single JVM on a machine with NVMe and ample RAM finishes a batch job in 40 minutes while the SLA is 3 hours, a 20-node cluster finishing in 8 minutes may **cost more in money and complexity without delivering needed value**.

### 15.2. Security When Data Traverses Multiple Workers

DATA_PROCESSING may handle financial data and user identifiers. When distributed:

- Grant each worker **least-privilege** access to source/sink/state.
- **Shuffle and spill** may contain payloads, before-images, or IDs; enforce access control, encryption, and retention.
- Logs/metrics must not by default store raw payloads or sensitive identifiers.
- Partition keys and source routing must preserve **tenant/namespace** isolation.
- State/checkpoints may contain dedup IDs and history; protect them like business data.
- Cross-region data transfer must obey **data residency** policies and cost limits.
- A worker whose permissions are revoked or that loses ownership must not continue publishing stale outputs.

Scaling out a cluster typically expands the **access surface and number of intermediate copies**. Bring data-protection requirements into capacity/architecture reviews rather than waiting until deployment.

### 15.3. Metrics to Have Before Scaling Out

| Category | Metrics | Question Answered |
| --- | --- | --- |
| Input | Snapshot/offset, bytes, records | Was the entire source processed? |
| Throughput | Records/s, MiB/s per stage | Which stage is bottlenecked? |
| Compute | CPU %, task duration, GC | Has one node properly utilized its resources? |
| Memory | Peak heap, RSS, state bytes | What grows with N, K, and window? |
| Shuffle | Bytes read/write, spill, retries | Is distribution overhead large? |
| Skew | Max/median partition load, hot keys | Is the load balanced? |
| Sink | Commit latency, QPS, throttling, errors | Is the sink the shared bottleneck? |
| Latency | p50/p95/p99 event-to-output | Is the tail SLA met? |
| Stream | Watermark lag, late/too-late rate | How is event-time completeness? |
| Backpressure | Queue depth, in-flight bytes, source lag | Is backlog growing indefinitely? |
| Recovery | Checkpoint duration/size, RTO, failed attempts | Can it recover if a node is lost? |
| Correctness | Count/sum by key, dedup, mismatches | Did speedup break KPIs? |
| Version | Source cut, rule/schema/ref, output revision | Is it reproducible? |

If scaling from 2 to 8 workers increases `sinkThrottle`, degrades `p99Latency`, and leaves `reconciliationMismatch` nonzero, it cannot be called a successful scale-out.

## 16. Evidence-Based Architectural Decisions

### 16.1. Decision Tree

~~~mermaid
flowchart TB
    A["Lock contract + measure workload/SLA"] --> B{"Does one process give right result?"}
    B -->|No| C["Fix contract/dedup/oracle"]
    B -->|Yes| D{"Meets throughput, latency, RTO/HA?"}
    D -->|Yes| E["Keep single process; monitoring + headroom"]
    D -->|No| F{"Can one node be improved?"}
    F -->|Yes| G["Streaming I/O, external sort, tune/scale-up"]
    F -->|No| H{"Can state/compute partition cleanly?"}
    H -->|No| I["Change algorithm, sink, or SLA"]
    H -->|Yes| J["Distributed POC + fault tests"]
    G --> D
    J --> K{"Correctness + SLA + cost met?"}
    K -->|No| I
    K -->|Yes| L["Phased rollout with reconciliation"]
~~~

This tree is a **review framework**, not a substitute for platform selection. If HA across host failures is mandatory, even a fast single process may fail RTO; you need multiple fault domains and durable source/state.

### 16.2. Selection Matrix

| Scenario | Evaluate First | When to Scale Out |
| --- | --- | --- |
| File larger than heap, stateless transform | Single-process streaming I/O | CPU/I/O/SLA not met |
| Count/sum with few group keys | In-JVM accumulator | State/throughput exceeds budget |
| Sort larger than RAM, generous batch SLA | External merge sort | Disk/I/O/completion time excessive |
| One core maxed, other cores idle | Multi-thread/local combine | Needs more resources than one host |
| One service crash affects other services | Separate processes/services | Also required if host failure must be tolerated |
| Mandatory HA against host failure | Multiple nodes + replicated source/state | Requires failover and fencing tests |
| Large streaming keyed state | Distributed keyed-state engine | State, source lag, and latency must be split |
| Joining two large datasets | Co-partition/sort-merge/hash join | Network shuffle/metadata must be budgeted |
| Low/sequential sink QPS | Optimize sink and backpressure | Adding compute does not fix bottleneck |
| One account is 80% of events | Local combine, conditional two-stage merge | Shard only if semantics remain intact |
| Multiple data regions | Data locality + residency | Cross-region scale-out must be approved |

### 16.3. Phased Experimentation Process

1. **Lock input and expected results.** Use a fixed source snapshot/manifest, define dedup, event time, join/reference versions, and output mode.
2. **Write a single-process oracle.** Reconcile `count/sum` per key and overall; check overflow and invalid records.
3. **Benchmark sequentially.** Measure records/s, MiB/s, CPU, heap/RSS, GC, source/sink I/O, and completion time.
4. **Optimize local algorithms.** Use streaming I/O, bounded buffers, external sort, pre-aggregation, bounded queues, and batch writers.
5. **Test multithreading on one host.** Local maps/collectors with valid combiners; benchmark 1/2/4/8 threads and peak memory.
6. **Compute the capacity gap.** Compare actual capacity against deadlines, streaming peaks, RTO, HA, and headroom.
7. **POC multiple workers** on stages cleanly splittable by input/key; measure network shuffle, spill, skew, and sink throttling.
8. **Inject faults:** crashes, host loss, duplicate tasks, network partitions, sink timeouts, rebalancing, and late/correction events.
9. **Compare results against the oracle** on the same source cut and rule version, verifying full partition/revision coverage.
10. **Roll out with rollback capability**, alerting metrics, and a backfill/recompute plan.

**Go/no-go should not rely solely on runtime:** correctness, SLA, recoverability, and operational cost must all be satisfied together.

## 17. Testing and Reconciliation

### 17.1. Key Invariants

**Invariant 1 — No lost or duplicated inputs.** Every valid input after dedup must contribute exactly once to the final result set, per the event/business contract.

**Invariant 2 — Sample dataset counts.**

\[
11\ \text{deliveries}
=1\ \text{FAILED}
+1\ \text{duplicate}
+9\ \text{distinct CAPTURED}.
\]

**Invariant 3 — Sample dataset sum.**

\[
\sum_{\text{accepted}}amountVnd
=\sum_{\text{final groups}}totalVnd
=410000.
\]

**Invariant 4 — Per-account accuracy.** A=(3,190000), B=(3,100000), C=(3,120000). Comparing only the grand total 410000 **fails to catch** misattributed contributions between A and B.

**Invariant 5 — Invariance to worker/partition count.** Given the same source cut and valid combiners, `P=1,2,3,7` must produce the same logical map. If any processing step depends on order, it must have an explicit comparator/serialization/ordering contract.

**Invariant 6 — Partial and final never mixed.** A local account sum must not be published as final if the same account also appears in other source partitions.

**Invariant 7 — Only one committed attempt per input partition.** Task retries must not duplicate contributions during merge.

**Invariant 8 — Consistent schema/rule/reference versions.** One report must not mix different normalization and reference versions outside an agreed temporal policy.

**Invariant 9 — Consistent source/state/sink recovery.** Crashing and replaying must not lose or double-add events.

**Invariant 10 — Correct event time/window.** Which worker processes an event or which micro-batch receives it must never shift the event into a different window.

**Invariant 11 — Single valid owner after rebalancing.** Two writers must never concurrently publish final state for the same key/epoch unless the protocol resolves it safely.

**Invariant 12 — Resource/SLA preservation.** Peak memory, shuffle/spill, queue/state bytes, lag, and recovery time remain within the agreed operational budget.

### 17.2. Test Matrix

| Scenario | Expected Outcome | Bug to Catch |
| --- | --- | --- |
| 11 sample deliveries | 9 accepted, 1 duplicate, 1 FAILED | Miscounting |
| A/B/C in example | A=190000, B=100000, C=120000 | Wrong group key |
| Partition counts 1,2,3,7 | Matches oracle | Broken merge/partitioning |
| Same account across source partitions | One final total per key | Two partials both treated as final |
| Same `eventId` across partitions | Deduped at proper scope | Local-only dedup |
| Repeated `eventId` with different payload | Conflict/revision policy | Silently dropped or mis-added |
| Worker crash before commit | Clean retry of one partition | Missing output |
| Two attempts finish for same task | Only one attempt wins | Double-count |
| Sink timeout after commit | Idempotent retry | Double-apply |
| One very slow worker | Detect straggler/skew | Stalling without explanation |
| Hot account with 80% of events | Bounded state/latency | Assuming hash balances evenly |
| Rebalance with active keyed state | Proper restore/migration | Resetting state |
| Network split causing two owners | Fencing or commit protocol | Two final writers |
| Input snapshot changes mid-run | Pin source / fail explicitly | Mixing two source cuts |
| Dimension has two rows per key | Validate or temporal join properly | Fan-out multiplying money |
| UPDATE changes account/window | Retract old, apply new, and track revision | Half-updated state |
| Late event after window published | Correction/backfill per policy | Assigned to processing minute |
| Producer faster than sink | Backpressure and monitored lag | Unbounded queue growth |
| Multiple output files | Manifest with all parts/checksums | Publishing incomplete files |
| `long` sum overflows range | Fail / use proper numeric type | Wrapping money |
| POC faster but wrong sum | No go-live | Invalid optimization |

### 17.3. Illustrative Reconciliation

~~~text
INPUT:
    11 deliveries
     1 FAILED (E10)
     1 duplicate CAPTURED (E03)
     9 accepted CAPTURED

REFERENCE:
    A: count=3, total=190000
    B: count=3, total=100000
    C: count=3, total=120000

GRAND TOTAL:
    count=9
    totalVnd=410000

PARTIAL_MERGE:
    same per-account map as reference

KEY_OWNER:
    same per-account map as reference
~~~

**Per-group reconciliation** matters more than checking only the grand total. If the system undercounts A by 10000 and overcounts B by 10000, the overall total still matches while customer reports are wrong.

### 17.4. Concrete Fault-Tolerance Testing Sequence

An end-to-end test to evaluate a cluster POC:

1. Use an immutable **source snapshot S1** and a single rule version v1.
2. Generate a sequential baseline with per-key `count/sum`.
3. Run the P-worker cluster, writing output to run/epoch staging.
4. Kill a worker **after it writes its partial** but before the coordinator receives the commit; let it retry and verify only one attempt is accepted.
5. Simulate a sink timeout **after commit**; verify replay does not duplicate the effect.
6. Rebalance keyed state while windows/sessions remain open; verify timers and watermark/late policies.
7. Send an UPDATE changing an account and a late event; verify retract/upsert revisions.
8. Compare the entire final map against the baseline on the same source cut.
9. Publish the manifest only when all partitions are present and checksums/counts pass.
10. Measure completion time, restore time, shuffle bytes, peak RSS, and cost; repeat with different P.

Testing only on a few clean rows and checking "job finished" **is insufficient** to conclude a cluster processes financial data safely.

## 18. Practice Exercises

**Exercise 1 — File larger than heap.** A 120 GiB file needs CAPTURED records filtered and written to a new file with a 512 MiB heap. Is distribution mandatory?

**Answer:** No. If processing is stateless, you can read/write record-by-record or in memory-bounded chunks. Distribute only when throughput, latency, fault tolerance, or other requirements genuinely cannot be met.

**Exercise 2 — Ideal read time.** A 600 GiB batch where one worker sustainably benchmarks at 80 MiB/s. Roughly how many minutes does one worker take, holding other factors constant?

**Answer:** \(600\times1024/80=7680\) seconds, or **128 minutes**.

**Exercise 3 — Deadline.** That batch must finish in 30 minutes. What is the minimum input throughput required?

**Answer:** \(\frac{600\times1024}{1800}\approx341.3\) MiB/s. This does not yet include shuffle/network/sink overhead.

**Exercise 4 — Adding workers.** Source produces 12000 events/s while the sink maxes out at 9000 events/s. Is adding 20 compute workers enough to avoid building a backlog?

**Answer:** No, if the sink capacity does not increase. Backlog still grows by roughly **3000 events/s**; throttling and addressing the sink bottleneck are needed.

**Exercise 5 — Partial A.** P0 produces A=(2,140000), P1 produces A=(1,50000). What is the final result?

**Answer:** A=(3,190000), assuming disjoint contributions and the same source cut/contract.

**Exercise 6 — Distributed distinct.** P0 has IDs {E1,E2}, P1 has {E2,E3}. Why is 2+2 not the global distinct count?

**Answer:** E2 appears in both partitions. Global distinct is **3**; you must dedup/merge by ID.

**Exercise 7 — Four JVMs on one host.** Can this survive total host failure?

**Answer:** No. Multiple processes on one machine isolate process crashes, yet still share the same host failure domain.

**Exercise 8 — Parallel Stream.** Does `payments.parallelStream().collect(...)` mean the job runs across multiple machines?

**Answer:** No. The Java Stream API runs inside the current JVM; it does not provide network shuffle, checkpoints, or distributed state.

**Exercise 9 — Hot key.** 80% of events share one account, hash-partitioned by account across 100 workers. Why can it still be slow?

**Answer:** The same account routes to a single worker, creating a hotspot. Local combine/two-stage aggregation can help when the operation allows, provided dedup and final results are protected.

**Exercise 10 — Global sort.** Two workers return [1,9] and [2,8]. Does concatenating them produce global order?

**Answer:** No. [1,9,2,8] is not globally sorted; k-way merge or order-preserving range partitioning is needed.

**Exercise 11 — Average.** Worker 1 has sum=300, count=2; worker 2 has sum=100, count=1. What is the true average?

**Answer:** \(400/3\approx133.33\); never average the two local averages.

**Exercise 12 — Retry.** A worker writes partial output successfully but crashes before commit. What must retry avoid?

**Answer:** Avoid accepting **both attempts** for the same partition. Attempt/epoch ownership, idempotency, and commit winner selection are required.

**Exercise 13 — Late event.** A payment occurred at 10:00 but reaches a worker at 10:03. Which group does a KPI by occurrence minute assign it to?

**Answer:** **10:00 UTC** by event time, if the event is valid and permitted by the late policy.

**Exercise 14 — CDC key change.** P1 moves from A/10:00 100000 to B/10:01 80000. Is merely adding 80000 to B correct?

**Answer:** No. You must retract 100000/count from A and add 80000/count to B with consistent revisions/commits.

**Exercise 15 — Expensive shuffle.** Worker CPU is idle while network and disk spill are high. Should you scale out CPU nodes indefinitely?

**Answer:** No. Examine local combine, reducing payload before shuffle, co-partitioned joins, skew, and network/disk bandwidth.

**Exercise 16 — When is a cluster unnecessary?** A single JVM finishes the job in 10 minutes, the SLA allows 60 minutes, an immutable snapshot allows reruns, and RTO is met. Is there evidence forcing scale-out?

**Answer:** Not yet. Keep a single JVM if fault model, RTO, resources, and cost are all satisfied; monitor growth to revisit later.

**Exercise 17 — Oracle.** The sample dataset has 11 deliveries, one FAILED, one duplicate CAPTURED. State the correct counts and sums.

**Answer:** **9** distinct CAPTURED events, A=(3,190000), B=(3,100000), C=(3,120000), grand total **410000 VND**.

---

**Key Takeaway:** **Going beyond a single process** is a decision driven by **SLA compliance, resources, fault tolerance, and cost**, not a knee-jerk reaction when a file exceeds the heap. Get the processing **right in a single JVM** first; try streaming I/O, external sort, local combine, bounded state/queues, or vertical scaling if sufficient. Scale out only with evidence that compute/state must be distributed or multiple fault domains are needed, and that the computation can be partitioned and merged **without losing, duplicating, or altering data semantics**. Across multiple nodes, manage **source cuts, partition ownership, shuffle, hot keys, watermarks/state, checkpoints, replay, sink idempotency, reconciliation, and publication** end-to-end across the pipeline.
