# Synchronization, Communication, and Task Creation Overhead

**Parallel algorithms** do not automatically run faster as core counts rise or when a loop is broken into multiple jobs. Actual execution time also pays for **creating and managing tasks**, **synchronization waits**, **data transfer/movement**, **memory contention**, and **load imbalance**. These overheads can easily exceed the compute savings, particularly when splitting too finely, spawning too many tasks, sending frequent small messages, or forcing threads to wait at repeated barriers.

This lesson belongs to **Parallel Algorithms**. Its goal is to model, analyze, and design ways to cut **overhead** while preserving **correctness in multithreaded or multiprocess programs**. We distinguish `work W`, `span S`, execution time `T_P`, data volume exchanged, message count, task count, and synchronization rounds; explain **Amdahl's law**, **work–span**, the `α+βn` communication model, contention sources, and **task granularity** selection.

The lesson includes a standalone **Java 17+ program** using `ExecutorService`, `Future`, `CountDownLatch`, and `CyclicBarrier` to sum arrays across chunks and phases. It also provides a **fully deterministic illustrative cost model**: instead of measuring real nanoseconds, it evaluates modeled parameters to show why both `grain=1` and `grain=N` are flawed. Sums are verified against a sequential oracle across deterministic and randomized inputs.

## 1. What Counts as Parallel Overhead?

Suppose we have `N` independent work items and `P` workers. Ideal computation might divide load evenly:

```text
useful computation ≈ total useful work / P.
```

In real execution, total time also includes:

```text
T_parallel ≈ useful computation on critical path
           + task creation / scheduling
           + synchronization / waiting
           + communication / data movement
           + contention / memory stalls
           + any remaining serial processing.
```

This is a **taxonomic breakdown**, not an exact additive equality for every program: terms can **overlap** (e.g., asynchronous communication overlapping computation), and some overheads increase the critical path itself, so careless addition risks **double-counting**.

For instance, when one worker lags:

- Other workers may sit *idle*.
- Barriers force every worker to wait for the slowest one.
- Creating too many tasks congests queues.
- Multiple workers updating one counter contend on locks.
- Data crosses NUMA nodes or the network.

**Adding workers improves runtime only when the parallelizable work is substantial enough and non-compute overheads are kept in check.**

### 1.1. Separate the Algorithm from the Execution System

An algorithm can have clean work/span bounds yet still run slowly due to runtime or data layout choices. Conversely, a fast measurement does not automatically prove superior asymptotic complexity: cache state, CPU turbo boost, JIT, JVM warm-up, OS scheduling, input size, and compiler optimizations all intervene.

To reason rigorously, track two layers:

1. **Algorithmic model:** operation counts, critical path, task counts, synchronization rounds, message counts, and bytes transferred.
2. **System measurements:** wall-clock time, CPU usage, throughput, queue wait, cache misses, network bandwidth, contention, and allocation/GC.

The Java program at the end verifies chunking correctness and **evaluates model counts**. It does **not** pretend a formula named `toyCostNs` is a real CPU benchmark.

## 2. Work `W`, Span `S`, and Time on `P` Workers

In the **computation DAG** (*directed acyclic graph* of task dependencies):

- `W` (*work*, or `T_1`) is the **total computation** across all DAG nodes when executed sequentially, typically measured in operation units.
- `S` (*span*, *critical-path length*, `T_∞`) is the **total cost along the longest dependency path**; even infinitely many processors cannot shorten this path.
- `P` is the number of processors/workers.
- `T_P` is execution time on P workers in the model or on a target system.

Two fundamental lower bounds for non-duplicated work schedules are:

```text
T_P >= W/P
T_P >= S

=> T_P >= max(W/P, S).
```

First, P workers in time T can execute at most `P*T` work units. Second, a dependency chain of length S must execute sequentially. These are **lower bounds**, not formulas guaranteed to equal real execution time.

### 2.1. Inherent Parallelism

The ratio:

```text
parallelism = W/S
```

is the ideal average parallelism. If `W/S=8`, using 64 workers cannot deliver a 64× speedup through scheduling alone, because the critical path caps speedup under this bound.

For example, summing 8 numbers in a tree takes 7 additions:

```text
level 1: 4 independent additions
level 2: 2 independent additions
level 3: 1 addition

work = 7 additions.
span = 3 addition rounds.
```

If each addition has equal cost and communication is ignored, the tree executes in 3 rounds with enough workers. Compared with 7 sequential additions, it cuts the critical path, at the cost of coordinating and synchronizing those dependent rounds.

### 2.2. Non-Parallelizable Work

If 10% of sequential time must run serially while the rest splits ideally across P workers with **zero overhead**, Amdahl's law gives:

```text
speedup_ideal(P)
   = 1 / (s + (1-s)/P),

s = non-parallelizable fraction.
```

With `s=0.10`, `P=4`:

```text
speedup = 1 / (0.10 + 0.90/4)
        = 1 / 0.325
        ≈ 3.076923.
```

As P approaches infinity, speedup is capped at `1/s=10`, even on thousands of cores. In reality, overhead lowers speedup further (though cache effects can occasionally alter empirical comparisons relative to Amdahl's assumptions).

### 2.3. Amdahl and Gustafson Do Not Contradict

**Amdahl** fixes **problem size** and the sequential fraction of baseline work. **Gustafson** scales parallelizable work alongside P to keep runtime near a useful target. One form of scaled speedup using the serial fraction measured within the parallel run is:

```text
S_scaled(P) = P - s*(P-1).
```

Never swap the two formulas without specifying how `s` was measured and whether input size stayed fixed. Both omit various hardware overheads when applied strictly in their ideal forms.

## 3. Task Creation, Submission, and Completion Overhead

A **task** is a schedulable unit of work, distinct from an **OS thread**.

In Java:

```text
Executors.newFixedThreadPool(4)
```

creates a pool of up to four worker threads; each call to:

```text
pool.submit(callable)
```

**submits a task** to the pool. Submitting 4,096 tasks does **not** create 4,096 threads. Yet every task still pays costs for object/closure allocation, queueing, dispatch, `Future`/result tracking, and bookkeeping.

### 3.1. Simple Task Cost Model

Let:

```text
K   = number of tasks.
tau = average overhead per task creation/submission.
C   = total useful computation cost.
P   = number of workers.
```

A rough model:

```text
T ≈ C/P + K*tau + overhead_other.
```

Here `K*tau` assumes a **substantial serial** component in task submission/dispatch. If task spawning is distributed or overlapped, do not treat all of `K*tau` as strictly sequential. Conversely, if a single coordinator submits every task into one contended queue, that term becomes a real bottleneck.

**Key takeaway:** A problem with `N` tiny additions that spawns `N` single-addition tasks can spend far more time scheduling than adding.

### 3.2. Task Granularity (*Grain Size*)

`grain` is the number of items processed per task. With N items and up to g items per chunk:

```text
K = ceil(N/g).
```

Two extremes:

- **g too small**: K explodes, driving up enqueues, dequeues, `Future`s, and result aggregation; overhead dominates.
- **g too large**: K is too small relative to P, leaving workers idle with poor load balance and underutilized resources.

A practical guideline: **each task must contain enough useful work to amortize task overhead**, while keeping enough tasks to balance load (typically more than P if task durations vary). No single g is optimal across all CPUs, JVMs, workloads, and data sizes.

### 3.3. Task Count, Thread Count, and Task Queue Differ

| Quantity | Role | Common misconception |
| --- | --- | --- |
| Thread pool size P | Workers able to run concurrently | Treating it as equal to task count |
| Task count K | Schedulable work units submitted | Treating tasks as free |
| Grain g | Work volume per task | Assuming g=1 always increases parallelism |
| Queue length | Tasks waiting to run | Assuming a long queue means high CPU efficiency |
| Pending `Future` | Uncollected task results | Assuming `get()` always returns immediately |
| Thread creation | Creating OS/JVM workers | Assuming `submit()` spawns a new thread |

Good practice: **reuse thread pools**, avoid overly tiny tasks, use bounded work queues when backpressure matters, and measure queue length and queue wait under realistic load.

## 4. Synchronization Overhead: Locks, Atomics, Barriers, Futures

**Synchronization** ensures threads observe memory updates and pass through execution phases in a valid order. It provides **correctness** and **memory visibility**, at a cost.

### 4.1. Lock Contention

Bad pattern:

```java
synchronized (lock) {
    globalSum += value;
}
```

when every worker acquires the lock **per element**. One million elements incur one million lock/unlock cycles, serializing threads through the critical section.

Better design for summation:

```text
Each worker accumulates localSum in a private variable.
Finally merge only the P partial sums.
```

Synchronization drops from N shared updates to roughly P merges. Still keep track of **overflow**, **floating-point evaluation order**, and operator associativity.

### 4.2. Atomics Are Not Free

`AtomicLong.incrementAndGet()` prevents lost-update data races, yet many workers hammering **the same atomic variable** still trigger cache-line contention and hardware serialization on atomic read-modify-write instructions. Under high frequency, **local aggregation**, `LongAdder` where appropriate, or sharded counters reduce contention.

**Never replace `AtomicLong` with a plain `long`** across concurrent writers hoping races are rare. That breaks correctness. Any synchronization change requires an explicit memory-safety and happens-before justification.

### 4.3. Barriers — Every Worker Waits for the Slowest

A **barrier** between phases requires all P workers to **reach the rendezvous point** before any worker advances. If worker j's work in phase t takes `C_{t,j}`, even with zero barrier overhead:

```text
duration of phase t >= max_j C_{t,j}.
```

Early-finishing workers sit idle waiting. Summing across phases:

```text
T >= SUM_t max_j C_{t,j}
```

in a phase-sequential model. With q actual barriers, runtime adds wake-up, synchronization, and scheduling costs:

```text
T_phase ≈ max_j(C_j) + T_barrier(P).
```

This is a descriptive model, not a constant guarantee. Skewed data and load imbalance push `max_j` well above the mean, inflating idle waiting.

### 4.4. Barriers in Java

`CyclicBarrier(P)` lets P workers call `await()` to step through phases together. Compare with:

- `CountDownLatch`: a **one-shot** gate; threads wait until count hits zero without auto-resetting.
- `Future.get()`: waits for **one specific task** to complete and fetches its result (or exception).
- `Phaser`: flexible multi-phase barrier supporting dynamic registration and deregistration.

In the sample code:

```text
4 workers
4 phases
=> 16 worker arrivals at the barrier
=> 4 barrier completions.
```

These are **logical** event counts tracked via `AtomicInteger`, not wait durations in nanoseconds.

### 4.5. Synchronization Enforces Ordering, Not Speed

Barriers ensure phase computations finish before their outputs are consumed. Removing a needed barrier without replacing it with proper dependency tracking causes stale/partial reads.

Conversely, inserting a barrier after every addition over-synchronizes. Place barriers strictly at **true dependency boundaries**, not as a blanket safety crutch.

## 5. Communication Overhead: The `alpha–beta` Model

In distributed or message-passing systems, a classic cost model for a message carrying b bytes is:

```text
T_message(b) ≈ alpha + beta*b.
```

Where:

- `alpha` is **message startup latency**.
- `beta` is **transfer time per byte**, inversely related to effective bandwidth.
- `b` is payload size in bytes.

For q non-overlapping messages totaling D bytes:

```text
T_comm ≈ q*alpha + D*beta.
```

**Many tiny messages** pay `alpha` repeatedly. **Batching messages** cuts startup penalties, traded against batching delay and reduced transmission parallelism.

### 5.1. Numerical Illustration

Suppose—**purely as an example**, not a real network measurement:

```text
q = 6 messages.
D = 4096 bytes total.
alpha = 1500 ns/message.
beta  = 2 ns/byte.
```

Then:

```text
startup = 6 * 1500 = 9000 ns.
payload = 4096 * 2 = 8192 ns.

T_comm_model = 17192 ns.
```

**Warning:** `alpha=1500 ns` and `beta=2 ns/byte` are illustrative parameters chosen by the modeler. No application JVM, Ethernet, InfiniBand, NVLink, or NUMA fabric guarantees those numbers. Predicting real latency requires empirical calibration across message sizes and topologies.

### 5.2. When Does Batching Messages Help?

Suppose 1,000 records must be sent to the same node. Sending one message per record incurs `alpha` 1,000 times. Grouping into 10 messages of 100 records cuts startup penalties to 10. However, waiting to fill large batches raises per-record latency, which can violate real-time latency targets.

**Message optimization** balances total bytes, message count, latency sensitivity, throughput, backpressure, and communication/computation overlap.

### 5.3. Shared Memory Differs from Distributed Memory

Inside an `ExecutorService` on **one JVM**, tasks can read the same `int[]` with no network messages and no full-array copying per task. Even so:

- Data still travels through the **cache hierarchy**.
- Workers on different NUMA nodes pay non-uniform memory access penalties.
- Multiple writers trigger **cache-coherence traffic**.
- Cache lines ping-pong when cores write nearby slots.
- Copying arrays or serializing data still consumes CPU and memory bandwidth.

Hence the message-based `alpha–beta` model **does not replace** cache/bandwidth analysis in shared-memory parallelism. Always state whether workers are threads in shared RAM, isolated processes, or cluster nodes.

## 6. False Sharing, Cache Coherence, and Locality

**False sharing** occurs when two threads update **distinct variables** residing on the **same cache line**. Even without a logical data race on a single variable, cache-coherence protocols bounce cache-line ownership between cores, slowing execution.

Example:

```text
Worker A writes counters[0].
Worker B writes counters[1].

If both slots sit on the same cache line,
false sharing can occur.
```

This is a **performance hazard**, not a correctness bug. By contrast, **true sharing** is when multiple threads access/modify the exact same variable, often needing locks or atomics.

Common mitigations:

- Accumulate in **thread-local partial counters** and reduce at the end.
- Separate hot writable fields across cache lines if profiling confirms false sharing.
- Minimize shared writes; keep inputs immutable and outputs partitioned per worker.
- Consider padding/alignment for hot arrays in high-contention kernels.
- Measure hardware performance counters and cache misses on the target machine.

**Never assert blindly** that Java objects or adjacent `long[]` slots always share or avoid a cache line; physical layout depends on JVM and hardware—measure to verify.

### 6.1. Data Transfer Can Exceed Arithmetic Work

Matrix multiplication and tensor transforms have high arithmetic intensity and exploit blocking/tiling for cache reuse, whereas simple array summation quickly saturates memory bandwidth after a few cores. Adding workers past **memory bandwidth saturation** stops scaling throughput even when operations are independent.

Work–span theorems operate on **modeled operation costs**; without incorporating bandwidth and cache effects, they remain structural bounds rather than full hardware predictors.

## 7. Reduction Trees and Synchronization Rounds

Summing P worker values requires at least P−1 binary additions to produce one total, yet the **critical path** can be shortened with a tree:

```text
P=8 partial sums:

Round 1:
  (0+1), (2+3), (4+5), (6+7)
  => 4 results.

Round 2:
  sum01 + sum23
  sum45 + sum67
  => 2 results.

Round 3:
  sum0123 + sum4567
  => 1 final sum.
```

A balanced binary tree over P=8 inputs has:

```text
combine operations = 7.
dependency rounds  = log2(8) = 3.
```

Across message-passing processes, a simple tree gather sends **P−1 messages** total while its **critical-path rounds** number only `ceil(log2 P)`. Total messages and critical-path rounds are **different quantities**; do not claim both equal P−1.

### 7.1. Transferred Payloads Can Be Small

If each worker keeps a `long` local sum, each merge step sends **a single 8-byte integer** instead of shipping the worker's entire input partition. Local aggregation slashes communication volume.

For high-cardinality `GROUP BY` keys, however, a partial result can be a huge hash table rather than one `long`. Serialization, hash-map merging, and network bytes must then be accounted for explicitly.

### 7.2. Trees Cut Span While Preserving Dependencies

Level 3 cannot add until level 2 finishes. In multithreaded execution, dependencies must be enforced via level barriers or dependent `Future`s. A **sequential** simulation of the tree in Java merely demonstrates the reduction DAG; "3 rounds" **does not mean** that simulation method spawned 8 threads.

## 8. Load Imbalance and Work Stealing

Given P workers with useful work `C_1,...,C_P`, if work cannot migrate between workers:

```text
T_compute ≈ max_j C_j
```

and utilization suffers badly when one worker receives almost all the work. Dividing into finer chunks for dynamic scheduling improves balance while increasing **`K*tau`**.

Some runtimes use **work stealing**: idle workers steal tasks from peers' deques. This mitigates load imbalance across many DAGs, yet:

- Stealing incurs queue and synchronization costs.
- Tiny tasks still suffer high scheduling overhead.
- Migrating tasks away from their data can lose cache locality.
- One long dependency chain still bounds span.

Never claim "work stealing always balances perfectly" or "just spawn millions of tiny tasks and the scheduler handles everything."

### 8.1. Static vs. Dynamic Scheduling

**Static scheduling** works well when per-item cost is uniform and data is evenly distributed, offering good locality and minimal overhead.

**Dynamic scheduling** works well when task durations fluctuate widely; workers pull tasks as they become free, improving balance at the cost of queue/scheduler overhead.

In the Java demo, each task sums an integer chunk with nearly uniform cost. Varying task count up to 4,096 demonstrates overhead behavior in the model, **not because this uniform workload needs dynamic balancing**.

## 9. Budget-Based Grain Selection and a Simple Model

Suppose:

```text
N = 4096 integers.
P = 4 worker threads.

c   = 10 ns / record (toy useful-work cost).
tau = 200 ns / submitted task (toy serialized overhead).
b   = 1000 ns / barrier (toy overhead).
q   = 2 barriers.
```

With chunk size g, task count K is:

```text
K = ceil(N/g).
```

A **pessimistic** illustrative model:

```text
T_toy(g) =
    ceil(K/P)*g*c
    + K*tau
    + q*b.
```

Model assumptions:

1. `ceil(K/P)*g*c` approximates a **coarse upper bound** on compute time assuming waves of P nearly full g-record tasks.
2. `K*tau` assumes all task submission overhead is **serialized** at one submitter.
3. `q*b` totals two theoretical barriers without adding separate load-imbalance wait.
4. Ignores cache, JIT, GC, CPU turbo, I/O, and other data movement.

Therefore never present its output as real execution time or a benchmark. It is an arithmetic illustration showing why an **interior grain sweet spot** exists.

| Grain g | Tasks K | Modeled critical-path compute | Task submission cost | Barriers | Total toy ns |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 4096 | 10,240 | 819,200 | 2,000 | 831,440 |
| 64 | 64 | 10,240 | 12,800 | 2,000 | 25,040 |
| 512 | 8 | 10,240 | 1,600 | 2,000 | 13,840 |
| 4096 | 1 | 40,960 | 200 | 2,000 | 43,160 |

**Reading the table:** `g=1` splits maximally but pays 4,096 submission overheads; `g=4096` creates only one task so **three workers cannot share the work**; `g=512` creates eight tasks (two waves for four workers) with low submission cost in **this toy model**.

Do not generalize "g=512 is always optimal" from this table. With cache misses, task skew, system load, `ForkJoinPool`, or GPUs, the best grain differs and must be measured via rigorous benchmarks.

### 9.1. Why Optimal Grain Depends on Per-Item Cost

If each record does heavy work (decompression, image filtering), `g*c` is large, amortizing `tau` even at relatively small grains. If each record is a single addition, spawning a task per record is almost always counterproductive on a JVM.

A starting heuristic:

```text
useful work per task >> typical scheduling cost
```

where the ">>" margin depends on latency targets, variance, and throughput goals. No universal closed-form formula works from N and P alone while ignoring c, tau, and locality.

## 10. Concrete Example: 4,096 Integers and Four Threads

Illustrative data:

```text
data[i] = (i mod 17) - 8
for i=0..4095.
```

Values span −8 through 8. Every 17 consecutive entries sum to 0; `4096 = 17×240 + 16`, so the remaining 16 entries sum to −8. Hence:

```text
sequentialSum(data) = -8.
```

This result is **verifiable by hand** and independent of thread scheduling.

### 10.1. Chunking with `Future`

With `grain=64`:

```text
Task 0: data[0..63]
Task 1: data[64..127]
...
Task 63: data[4032..4095]
```

Task count:

```text
K=ceil(4096/64)=64 tasks.
```

Each task computes `long localSum` over its slice, returning a `Future<Long>`. The submitter iterates the futures list in order and adds results into a local `sum` variable.

**No multiple workers ever write to a shared `globalSum`**, eliminating per-element locking. `Future.get()` waits for completion and provides the Java Concurrency *happens-before* guarantee for result visibility.

### 10.2. One `CountDownLatch` Is Not 64 Barriers

The demo uses:

```java
CountDownLatch start = new CountDownLatch(1);
```

Tasks wait on the latch before summing their chunk. Once all tasks are submitted, the main thread calls `start.countDown()` to open the gate. This is a **one-shot start gate**, not a barrier after each chunk. Tasks may complete in any order; the main thread collects results via `Future.get()`.

Note: this latch **does not force all tasks to start at the exact same nanosecond**; the pool has four workers, so remaining tasks start only as workers finish earlier ones. Nor does it make the demo a formal synchronization microbenchmark.

### 10.3. Barriers Across Multiple Phases

A second example has:

```text
4 workers.
4 phases.
Each worker processes an independent chunk per phase.
Each phase ends with barrier.await().
```

Across 4 phases there are 16 barrier arrivals and 4 barrier completions. Each worker adds into its own `partials[id]`; afterward the main thread reads the futures and sums the four partials. Two workers never write to the same partial slot.

**Critical requirement:** Creating a pool with only **2 threads** while the barrier expects **4 parties** across four long-lived tasks in that pool causes the two running tasks to wait forever for the two unscheduled tasks—a **starvation deadlock**. The demo creates a pool sized to match the `workers` long-lived tasks participating in the barrier.

## 11. Communication-Bound Problems: Reduce Before Sending

Across multiple machines, shipping raw records to a single coordinator to sum creates a **communication bottleneck**. A better design:

```text
Map / local process:
    read assigned records
    localSum = sum(records)
    send one localSum

Reduction:
    combine partial sums in a tree
```

If each worker holds N/P 8-byte integers, shipping raw data to the coordinator transfers roughly `8N` bytes. Sending one `long` per worker transfers just `8P` bytes, yielding huge savings when `N>>P`, assuming data is already placed near workers and the aggregation is valid.

### 11.1. A Reduction Tree Still Has Overhead

A reduction tree still incurs:

- Serialization/encoding of partial results.
- Message startup latency.
- Link payload transmission.
- Inter-round dependency synchronization.
- Possible **broadcast** of the final result back to all workers.
- Node balancing and network faults in real distributed runs.

In the simple model, `P=8` does 7 combines across a 3-round critical path. If each round sends one 8-byte `long` with fixed alpha/beta and no overlap, an illustrative **critical-path communication** bound is `3*(alpha + 8*beta)`. Total bytes across the whole tree differ from bytes along a critical path; keep the two metrics distinct.

### 11.2. Broadcast and All-Reduce

**Reduce:** gather and combine partials to one root or owner.

**Broadcast:** distribute one value from root to all other processes.

**All-reduce:** every process receives the final reduced result. It generally requires more communication than one-way reduce depending on tree/ring topology. Never plug numbers from a one-way reduction formula into an all-reduce claim.

In MPI, NCCL, or RPC runtimes, collectives use specialized internal algorithms; model or measure the exact primitive in use.

## 12. Data Movement and Cache Overhead

Even with ideal task splits, data may not live where a worker runs:

- Data previously cached on another core.
- Thread migration across CPUs losing warm caches.
- Remote NUMA node access adding latency and cutting bandwidth.
- Pointer-chasing data structures causing cache misses.
- Multiple workers saturating the memory controller.
- Tasks copying large inputs into private buffers.
- Outputs written to shared structures generating coherence traffic.

**Reducing task overhead alone does not fix everything**: overly large tasks underutilize P cores; fine tasks with good locality run well under batching; medium tasks that ship huge payloads over the network can lose to local processing where data already resides.

### 12.1. Compute Near the Data

A foundational data-locality principle:

```text
Move computation toward data
instead of moving huge data toward computation
```

In distributed clusters, compute partial aggregates on the shard holding the data and send compact results. In shared memory, assign contiguous slices so hardware prefetchers and caches work efficiently rather than striding randomly across scattered elements.

### 12.2. Async Does Not Make Network Transfer Free

Asynchronous send APIs allow **overlap** without eliminating finite bandwidth or startup latency. Calling `Future.get()` immediately after every send turns async messaging back into synchronous stalls. Real overlap requires **independent computation** running while messages are in flight.

## 13. Synchronization Correctness: Data Races, Visibility, Deadlock

Speed matters only when outputs are correct. Three key failure classes:

### 13.1. Data Race

If multiple workers execute:

```java
counter++;
```

on a plain shared variable, read–add–write is non-atomic, causing *lost updates* and visibility errors under the Java Memory Model. **Never "fix" this by running tests repeatedly until the number looks right.**

Solutions: proper locks/atomics, or best for summation, **worker-local partials followed by reduction**.

### 13.2. Missing Happens-Before

If one worker writes a shared array and another reads it without proper synchronization or safe publication, the reader can observe stale or torn state. `Future.get()`, latches, barriers, locks, and `volatile`/atomics enforce documented memory ordering; choose the right primitive for each dependency.

Do not claim a barrier "flushes every cache line to physical RAM." The Java Memory Model specifies **action visibility ordering**, not specific physical cache hardware operations.

### 13.3. Deadlock or Thread-Pool Starvation

If a task running on a size-1 pool submits a child task to **the same pool** and calls `get()` waiting for it, the child can never be scheduled because the lone thread is blocked—a **thread-pool starvation deadlock**.

Similarly, a barrier requiring more parties than can run concurrently in the pool stalls indefinitely. Keep pool sizing, dependency graphs, and barrier party counts consistent, or use fork/join frameworks designed for nested task dependencies.

### 13.4. Never Drop Task Exceptions

`ExecutorService.submit()` captures exceptions inside the returned `Future`. Ignoring `get()` can mask task failures, leaving incomplete totals looking valid. In the examples, every `Future` is awaited with `get()` so errors surface instead of silently dropping contributions.

## 14. Measuring Parallel Performance Properly

An illustrative cost model is not a benchmark. For accurate JVM benchmarking:

1. Use representative inputs large enough not to be dominated by startup/JIT.
2. Warm up before measuring, separating pool creation/setup from steady-state computation.
3. Use an appropriate harness such as **JMH** for microbenchmarks whenever possible.
4. Consume or verify outputs so the JIT cannot optimize away dead code.
5. Run multiple trials across multiple sizes and report distributions (medians/percentiles), not a single minimum.
6. Hold core counts, CPU governor/turbo/thermals, heap, GC, container limits, and background load constant.
7. Measure **T1**, **TP**, speedup, throughput, CPU usage, context switches, queue wait, and cache/memory traffic with proper tools.
8. For networking, measure real alpha/beta across message sizes, concurrency, topology, and serialization.
9. Report warm vs. cold cache state and data placement.
10. Compare against a **well-written sequential baseline**, never artificially crippling sequential code to inflate speedup.

### 14.1. Speedup and Efficiency

For the same input workload:

```text
speedup(P)    = T1 / TP
efficiency(P) = speedup(P) / P.
```

If `T1=100 ms` and `TP=40 ms` with P=4:

```text
speedup = 2.5
efficiency = 2.5/4 = 0.625 = 62.5%.
```

Efficiency below 100% does not pinpoint the **cause**: it could be serial fractions, synchronization, memory bandwidth, queueing, or load skew. Profile and measure directly to identify the bottleneck.

### 14.2. Can Superlinear Speedup Happen?

Occasionally `speedup(P)>P` appears because smaller partitions fit better in cache, paging changes, or memory behavior shifts between runs. This **does not violate** ideal `W/P` bounds—the effective per-operation cost changed due to memory effects. Audit fairness and measurement design before claiming an algorithmic breakthrough.

### 14.3. Do Not Measure Real Nanoseconds with `toyCostNs`

In the demo:

```text
toyCostNs = assumed c, tau, b
```

There are zero `System.nanoTime()` timing measurements. Outputs stay identical on every machine because they **compute an arithmetic formula**, not because Java runs at uniform speed everywhere. Use those values to **reason about trade-offs**, then benchmark separately on production targets.

## 15. Standalone Java 17+: Chunking, Barriers, and Cost Model

Filename: **`ParallelOverheadDemo.java`**. Uses only the Java standard library with no Maven or external dependencies.

### 15.1. Key Components

- `sequentialSum`: sequential oracle using `long` and `Math.addExact` to prevent silent overflow.
- `parallelChunkSum`: slices the array into contiguous chunks, submits to `Executors.newFixedThreadPool(workers)`, uses `CountDownLatch` as a start gate, aggregates `Future<Long>` results, and shuts down the pool.
- `parallelPhases`: runs `workers` long-lived tasks on matching pool threads; each task processes its slice per phase, hits `CyclicBarrier.await()`, and a barrier action counts completions in `AtomicInteger`.
- `modelNanoseconds`: **toy cost model**, not a profiler; distinguishes task counts, waves, submission costs, and barriers.
- `communicationNs`: computes `q*alpha + bytes*beta` with overflow-checked integers.
- `treeReduce`: sequential simulation of a **binary tree reduction DAG**; does not pretend to spawn 8 threads.
- `randomOracleTests`: 180 random arrays across varying workers and grains checked against the oracle, plus 200 power-of-two reduction trees checked against linear summation.

**Demo contracts:**

- `workers>=1`, `grain>=1`.
- Addition uses `long`; sample inputs avoid overflow, and `Math.addExact` catches any overflow explicitly.
- For `parallelPhases`, array length must be divisible by `workers*phases` for clean alignment in this simple example; production code handles ragged final chunks.
- Input data is shared read-only with no mutations by workers, avoiding per-task array copies.
- Printed outputs are deterministic. **No real wall-clock/CPU timings are printed**, as scheduling order and hardware speeds vary by environment.

### 15.2. Complete Runnable Java Code

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ParallelOverheadDemo {
    record SumResult(long sum, int tasks, int workers, int grain) {}

    static long sequentialSum(int[] data) {
        long sum = 0;
        for (int x : data) sum = Math.addExact(sum, x);
        return sum;
    }

    static SumResult parallelChunkSum(
            int[] data, int workers, int grain) throws Exception {
        if (workers < 1 || grain < 1) {
            throw new IllegalArgumentException("workers/grain must be positive");
        }
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Long>> results = new ArrayList<>();
        try {
            for (int from = 0; from < data.length; from += grain) {
                final int lo = from;
                final int hi = Math.min(data.length, from + grain);
                results.add(pool.submit(() -> {
                    start.await();
                    long local = 0;
                    for (int i = lo; i < hi; i++) {
                        local = Math.addExact(local, data[i]);
                    }
                    return local;
                }));
            }
            start.countDown();
            long sum = 0;
            for (Future<Long> f : results) {
                sum = Math.addExact(sum, f.get());
            }
            return new SumResult(sum, results.size(), workers, grain);
        } finally {
            start.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                throw new IllegalStateException("Tasks did not terminate");
            }
        }
    }

    record BarrierResult(long sum, int phases, int arrivals, int trips) {}

    static BarrierResult parallelPhases(
            int[] data, int workers, int phases) throws Exception {
        if (workers < 1 || phases < 1
                || data.length % (workers * phases) != 0) {
            throw new IllegalArgumentException("Need aligned worker phases");
        }
        AtomicInteger trips = new AtomicInteger();
        CyclicBarrier barrier = new CyclicBarrier(
                workers, trips::incrementAndGet);
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        long[] partials = new long[workers];
        List<Future<?>> jobs = new ArrayList<>();
        int chunk = data.length / (workers * phases);
        try {
            for (int worker = 0; worker < workers; worker++) {
                final int id = worker;
                jobs.add(pool.submit(() -> {
                    try {
                        for (int phase = 0; phase < phases; phase++) {
                            int lo = (phase * workers + id) * chunk;
                            long local = 0;
                            for (int i = lo; i < lo + chunk; i++) {
                                local = Math.addExact(local, data[i]);
                            }
                            partials[id] = Math.addExact(partials[id], local);
                            barrier.await();
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(ex);
                    } catch (BrokenBarrierException ex) {
                        throw new RuntimeException(ex);
                    }
                }));
            }
            for (Future<?> f : jobs) f.get();
            long sum = 0;
            for (long value : partials) sum = Math.addExact(sum, value);
            return new BarrierResult(
                    sum, phases, phases * workers, trips.get());
        } finally {
            pool.shutdownNow();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Phase tasks not terminated");
            }
        }
    }

    // Toy cost model, not a JVM timing benchmark.
    // ceil(tasks/workers) whole chunks lie on the critical worker;
    // all task submission overhead is pessimistically serialized.
    static long modelNanoseconds(int n, int workers, int grain,
            long computeNsPerItem, long taskSubmitNs,
            int barriers, long barrierNs) {
        if (n < 0 || workers <= 0 || grain <= 0
                || computeNsPerItem < 0 || taskSubmitNs < 0
                || barriers < 0 || barrierNs < 0) {
            throw new IllegalArgumentException("Invalid model input");
        }
        long tasks = ((long) n + grain - 1) / grain;
        long waves = (tasks + workers - 1) / workers;
        return Math.addExact(
                Math.addExact(
                        Math.multiplyExact(
                                Math.multiplyExact(waves, grain),
                                computeNsPerItem),
                        Math.multiplyExact(tasks, taskSubmitNs)),
                Math.multiplyExact((long) barriers, barrierNs));
    }

    static long communicationNs(long messages, long bytes,
            long startupNsPerMessage, long nsPerByte) {
        if (messages < 0 || bytes < 0
                || startupNsPerMessage < 0 || nsPerByte < 0) {
            throw new IllegalArgumentException("Negative model input");
        }
        return Math.addExact(
                Math.multiplyExact(messages, startupNsPerMessage),
                Math.multiplyExact(bytes, nsPerByte));
    }

    // Sequential SIMULATION of a binary parallel reduction tree.
    static long treeReduce(long[] input) {
        if (input.length == 0
                || Integer.bitCount(input.length) != 1) {
            throw new IllegalArgumentException("Need positive power of two");
        }
        long[] work = input.clone();
        for (int stride = 1; stride < work.length; stride *= 2) {
            for (int i = 0; i < work.length; i += 2 * stride) {
                work[i] = Math.addExact(work[i], work[i + stride]);
            }
        }
        return work[0];
    }

    static void check(boolean b, String reason) {
        if (!b) throw new AssertionError(reason);
    }

    static void example() throws Exception {
        int[] data = new int[4096];
        for (int i = 0; i < data.length; i++) data[i] = i % 17 - 8;
        long oracle = sequentialSum(data);
        check(oracle == -8L, "Sequential oracle was unexpected");
        System.out.println("Reference sum: " + oracle
                + ", records=" + data.length + ", workers=4");

        for (int grain : new int[] {1, 64, 512, 4096}) {
            SumResult got = parallelChunkSum(data, 4, grain);
            check(got.sum() == oracle, "Parallel sum mismatch");
            long predicted = modelNanoseconds(
                    data.length, 4, grain, 10, 200, 2, 1000);
            System.out.println("grain=" + grain
                    + ": tasks=" + got.tasks()
                    + ", sum=" + got.sum()
                    + ", toyCostNs=" + predicted);
        }

        BarrierResult phases = parallelPhases(data, 4, 4);
        check(phases.sum() == oracle
                && phases.arrivals() == 16
                && phases.trips() == 4,
                "Barrier phases or result mismatch");
        System.out.println("Four barrier phases: sum="
                + phases.sum() + ", arrivals="
                + phases.arrivals() + ", completedBarriers="
                + phases.trips());

        long[] eight = {1, 2, 3, 4, 5, 6, 7, 8};
        check(treeReduce(eight) == 36, "Tree sum wrong");
        System.out.println("Tree reduction: workers=8, rounds=3, "
                + "combineMessages=7, sum=" + treeReduce(eight));

        long communication = communicationNs(6, 4096, 1500, 2);
        check(communication == 17192, "Communication model wrong");
        System.out.println("Communication toy model: messages=6, "
                + "bytes=4096, startupNs=9000, byteNs=8192, "
                + "totalNs=" + communication);
        System.out.printf(Locale.ROOT,
                "Amdahl: serialFraction=0.10, workers=4, "
                + "idealSpeedup=%.6f%n", 1.0 / (0.1 + 0.9 / 4));
    }

    static void randomOracleTests() throws Exception {
        SplittableRandom random = new SplittableRandom(5292026L);
        for (int trial = 0; trial < 180; trial++) {
            int n = random.nextInt(0, 301);
            int[] data = new int[n];
            for (int i = 0; i < n; i++) {
                data[i] = random.nextInt(-10_000, 10_001);
            }
            int grain = random.nextInt(1, 65);
            int workers = random.nextInt(1, 5);
            SumResult r = parallelChunkSum(data, workers, grain);
            check(r.sum() == sequentialSum(data),
                    "Random parallel sum wrong");
            check(r.tasks() == (n + grain - 1) / grain,
                    "Wrong task count");
        }
        for (int trial = 0; trial < 200; trial++) {
            int k = random.nextInt(1, 9);
            int len = 1 << k;
            long[] data = new long[len];
            long sum = 0;
            for (int i = 0; i < len; i++) {
                data[i] = random.nextInt(-1000, 1001);
                sum = Math.addExact(sum, data[i]);
            }
            check(treeReduce(data) == sum,
                    "Random reduction tree wrong");
        }
        System.out.println(
                "Random oracle QA: PASS (180 parallel arrays, "
                + "200 reduction trees)");
    }

    public static void main(String[] args) throws Exception {
        example();
        randomOracleTests();
    }
}
```

### 15.3. Compile and Run

Save the source code as `ParallelOverheadDemo.java`. Use JDK 17 or later:

```bash
javac ParallelOverheadDemo.java
java ParallelOverheadDemo
```

**Exact stdout with the configured seed:**

```text
Reference sum: -8, records=4096, workers=4
grain=1: tasks=4096, sum=-8, toyCostNs=831440
grain=64: tasks=64, sum=-8, toyCostNs=25040
grain=512: tasks=8, sum=-8, toyCostNs=13840
grain=4096: tasks=1, sum=-8, toyCostNs=43160
Four barrier phases: sum=-8, arrivals=16, completedBarriers=4
Tree reduction: workers=8, rounds=3, combineMessages=7, sum=36
Communication toy model: messages=6, bytes=4096, startupNs=9000, byteNs=8192, totalNs=17192
Amdahl: serialFraction=0.10, workers=4, idealSpeedup=3.076923
Random oracle QA: PASS (180 parallel arrays, 200 reduction trees)
```

### 15.4. Interpreting the Output

**Reference sum:** The 4,096-element sequence sums deterministically to −8 via sequential addition, serving as an immutable baseline across task splits.

**Grain lines:** All four splits compute the exact same sum −8 across 4,096, 64, 8, and 1 tasks. `toyCostNs` evaluates the **assumed model (`c=10, tau=200`, two barriers of `1000` each)**—not actual JIT/JVM execution time. It is a **theoretical model experiment**, not a hardware speed measurement.

**Four barrier phases:** 4 workers × 4 phases equals 16 synchronization arrivals. `completedBarriers=4` is incremented and checked by `CyclicBarrier`'s barrier action. The sum remains −8.

**Tree reduction:** `treeReduce` **sequentially simulates a reduction tree** on 8 numbers, yielding 36. This line summarizes the **logical structure** of 3 rounds and 7 combine operations; the method neither creates 8 OS threads nor sends 7 real network messages.

**Communication:** 17,192 ns is a **toy formula** combining 6 assumed startups and 4,096 payload bytes, measuring no physical wire. The split `9000 + 8192` illustrates separating message startup overhead from payload transfer cost.

**Amdahl:** Ideal speedup is 3.076923 for `s=10%` and 4 workers, ignoring real overhead. Never claim this proves the Java program ran 3.076923× faster.

**Random oracle QA:** 180 random arrays of length 0..300 across varied grains and worker counts match the sequential oracle, plus 200 power-of-two tree reductions match linear summation. These tests confirm **correctness on tested cases**, not that every parallel call runs faster than sequential execution on all machines.

## 16. Complexity Analysis of the Java Code

Let N be element count, g grain size, `K = ceil(N/g)`, and P worker count.

### 16.1. `parallelChunkSum`

Useful computation:

```text
O(N) total useful reads/additions.
```

Tasks and `Future`s created:

```text
K = ceil(N/g).
```

Asymptotic model for task creation and result collection overhead:

```text
O(K) tasks and Future objects.
```

Auxiliary space beyond input array:

```text
O(K + P) for futures, task metadata, and worker state,
```

ignoring JVM thread stacks and GC internals. Because partials accumulate into one main-thread scalar, no length-N output array is needed unless K approaches N. When `g=1`, `K=N`, making task metadata substantial.

**Ideal time** when N additions divide evenly:

```text
O(N/P + K)
```

treating submitting/collecting K tasks as O(K) sequential overhead and omitting barrier constants. In reality, scheduler overhead, memory bandwidth, contention, and uneven runtimes alter actual time; **never present this big-O as exact wall-clock runtime**. The demo also creates a fresh pool per call for standalone clarity, incurring **pool startup/shutdown overhead** that production systems amortize by reusing pools.

### 16.2. `parallelPhases`

Creates `P` long-lived tasks, each running `phases` segments covering N records total, writing to private slots. Barrier arrivals:

```text
P * phases
```

and barrier completions:

```text
phases.
```

Total compute remains O(N); increasing phases incurs `O(phases)` synchronization overhead per worker, which dominates if per-phase work is tiny.

### 16.3. `treeReduce`

For power-of-two n:

```text
work: n-1 additions.
DAG span: log2(n) rounds.
```

The Java `treeReduce` implementation is a **sequential simulation** of that tree:

```text
time executed by this method: O(n),
space: O(n) due to cloning the array.
```

Never take the DAG's `O(log n)` span and claim this single-threaded Java simulation runs in `O(log n)` time.

### 16.4. `modelNanoseconds` and `communicationNs`

Both evaluate closed-form arithmetic formulas in O(1) operations (within 64-bit `long`). They use `Math.multiplyExact` and `Math.addExact` to catch overflow rather than silently returning negative costs. Their outputs are **modeled arithmetic**, not hardware measurements.

## 17. Proof of Correctness for Chunking and Reduction

### 17.1. Exact Once-Per-Element Coverage

For `grain=g>0`, chunks have the form:

```text
[0,g), [g,2g), [2g,3g), ...
```

with the final endpoint clamped at N:

```text
[lo, min(lo+g, N)).
```

Chunks are **non-overlapping**, and their union covers `[0,N)`. Every element is therefore processed **exactly once** by one task.

### 17.2. Sum Correctness

Each task sums its chunk in `long`. Summing chunk totals equals the overall sum by mathematical associativity of integer addition, provided no overflow occurs. `Math.addExact` **detects and rejects** overflow if intermediate sums exceed `long` bounds. In the test datasets, values are small enough that no overflow occurs.

Futures are summed in submission order for deterministic output, though tasks **may finish out of order**. Correctness never depends on completion order.

### 17.3. Synchronization Visibility

Tasks in `parallelChunkSum` only read immutable `data` and build private `local` sums, avoiding write conflicts. `Callable` results flow through `Future.get()` after task completion, providing documented visibility guarantees. In `parallelPhases`, each `partials[id]` is written solely by worker `id`; the main thread reads `partials` only after all futures complete.

**Exception condition:** If an external thread mutates `data` concurrently without synchronization, the "immutable input" premise fails. Use an immutable snapshot, publication protocol, or locking.

### 17.4. Reduction Tree Correctness

At `stride=s`, each group-head index `i` holds the sum of s elements merged in prior levels. Combining `work[i]` and `work[i+s]` yields the sum of a 2s-length segment. Induction over `s=1,2,4,...,n/2` proves `work[0]` finishes as the sum of all n elements, using `n−1` additions across `log2 n` levels when n is a power of two.

## 18. Overhead Reduction Strategies

### 18.1. Cut Task Count and Reuse Workers

Instead of one task per record:

```text
task per chunk.
```

Pick a grain large enough for substantial useful work per task. Reuse an appropriately sized thread pool or `ForkJoinPool` rather than creating and tearing down threads per call. When dynamic load balancing is required, keep K larger than P without exploding relative to useful work.

### 18.2. Reduce Synchronization Waits

Use worker-local partial results, shrink critical sections, and place barriers strictly at dependency boundaries. When dependencies can be expressed via futures or DAG tasks, avoid global barriers that stall unrelated workers.

### 18.3. Minimize Data Movement

Compute near where data lives, access contiguous chunks, reduce array copies, batch small messages, and aggregate locally before transmitting. For large transfers, batching and pipelining can overlap transfer with compute while controlling backpressure.

### 18.4. Mitigate Load Imbalance

Use dynamic scheduling or work stealing when task durations vary unpredictably. When per-item costs are uniform and memory is contiguous, static partitions are simpler and faster. Do not look only at completed task count; inspect worker idle time and slowest-worker phase duration.

### 18.5. Avoid Oversubscription

If a machine has 8 logical CPU cores and you launch hundreds of CPU-bound threads concurrently, context switching and cache thrashing slow throughput. Higher thread counts can fit I/O-bound workloads, whereas CPU-bound tasks should size P to real cores and resource limits rather than a magic constant.

## 19. Common Mistakes

1. Assuming splitting a loop into P tasks guarantees an exact P× speedup.
2. Confusing task count with OS thread count.
3. Treating `pool.submit()` as completely free.
4. Spawning one task per tiny addition while ignoring scheduling overhead.
5. Spawning one giant monolithic task and expecting multiple workers to split it automatically.
6. Forgetting `K = ceil(N/g)` and that the final chunk can be shorter than g.
7. Double-counting or dropping elements at chunk boundaries.
8. Forgetting `join()` or `Future.get()` before reading task outputs.
9. Swallowing task exceptions and returning an incomplete sum.
10. Running `globalCounter++` across threads without synchronization.
11. Replacing locks/atomics with plain variables lacking happens-before edges.
12. Locking per record when local aggregation followed by reduction works.
13. Assuming contended atomics scale linearly.
14. Treating barriers as free as P grows.
15. Placing barriers after every tiny operation, turning wait time into the dominant cost.
16. Estimating phase duration by average worker time instead of the slowest worker.
17. Creating a P-party barrier inside a pool unable to schedule P concurrent tasks.
18. Submitting child tasks into a saturated fixed pool and blocking on them (starvation deadlock).
19. Lacking handling for thread interruption or `BrokenBarrierException`.
20. Assuming cache-coherence traffic is zero because threads share a machine.
21. Confusing true sharing with false sharing.
22. Claiming false sharing corrupts data rather than hurting performance.
23. Asserting JVM array layouts share/avoid cache lines without empirical evidence.
24. Ignoring memory bandwidth saturation as worker counts climb.
25. Treating `alpha` and `beta` as universal hardware constants.
26. Equating message count with total bytes transferred.
27. Ignoring startup latency across thousands of small messages.
28. Batching everything into one huge message while violating latency SLAs.
29. Using serial communication formulas unchanged when network and compute genuinely overlap.
30. Treating shared-memory array reads like network RPCs.
31. Assuming all-reduce costs the exact same as one-way reduce.
32. Forgetting output serialization and result-return traffic.
33. Confusing `P−1` total combines with `log2 P` critical-path rounds.
34. Calling a sequential tree simulation a real P-thread program.
35. Presenting `T_P=W/P` as an equality while ignoring span.
36. Conflating Amdahl's fixed-size scaling with Gustafson's scaled-size model.
37. Omitting the serial fraction when projecting speedup at huge P.
38. Assuming work stealing fixes all imbalance at zero cost.
39. Ignoring cache/NUMA locality losses when migrating tasks.
40. Treating toy `modelNanoseconds` outputs as measured JVM nanoseconds.
41. Running a single tiny microbenchmark to pick an "optimal" grain.
42. Failing to control JIT warm-up, GC, CPU frequency scaling, and background load.
43. Comparing against an artificially slow sequential baseline to inflate speedup.
44. Ignoring pool creation/shutdown overhead across demo comparisons.
45. Claiming measured `speedup > P` refutes `W/P` in the same fixed-cost model.
46. Skipping tests for `N=0`, ragged final chunks, fewer tasks than workers, and varied worker/grain pairs.
47. Using `int` for large sums and overflowing silently.
48. Failing to validate parallel outputs against an independent sequential oracle.
49. Failing to test exception propagation or cancellation on timeouts.
50. Declaring a parallel program correct because one run printed the right answer.

## 20. Self-Practice Exercises with Answers

**Exercise 1.** What is work W?

**Answer:** Total computation (sum of DAG node costs), typically matching the cost of an equivalent sequential schedule.

**Exercise 2.** What is span S?

**Answer:** Cost of the longest dependency path in the DAG, also called the critical path.

**Exercise 3.** With W=120 units and P=4, what is the work-based time lower bound?

**Answer:** `W/P=30`.

**Exercise 4.** If W=120, S=50, P=4, what is the tightest lower bound?

**Answer:** `max(120/4,50)=50`.

**Exercise 5.** Work/span parallelism when W=1000, S=100?

**Answer:** `W/S=10`.

**Exercise 6.** If s=0.10 and P=4, what is ideal Amdahl speedup?

**Answer:** `1/(0.1+0.9/4)≈3.076923`.

**Exercise 7.** With s=0.10, what is Amdahl's limit as P→∞?

**Answer:** `1/s=10`.

**Exercise 8.** What changes in Gustafson's law compared with Amdahl's law?

**Answer:** Problem size scales up with P rather than holding total workload fixed.

**Exercise 9.** N=4096, grain=64: how many tasks?

**Answer:** `ceil(4096/64)=64`.

**Exercise 10.** N=4096, grain=1: how many tasks?

**Answer:** 4,096.

**Exercise 11.** N=4096, grain=4096: can 4 workers run this task simultaneously?

**Answer:** There is only one task, so in an indivisible-task model only one worker does useful work while the other three stay idle.

**Exercise 12.** Why can too small a grain slow execution down?

**Answer:** Too many tasks inflate queue, `Future`, and scheduling overhead beyond useful computation.

**Exercise 13.** What hazard does too large a grain pose?

**Answer:** Too few tasks cause load imbalance and fail to utilize available workers.

**Exercise 14.** Do `Executors.newFixedThreadPool(4)` and 1,000 `submit()` calls spawn 1,000 threads?

**Answer:** No; 1,000 tasks are queued onto a pool of at most four worker threads.

**Exercise 15.** If a lock is acquired per record in a 1-million-record sum loop, how can it be improved?

**Answer:** Accumulate locally per worker and merge partial sums at the end, slashing lock contention.

**Exercise 16.** Is `counter++` on a plain shared variable safe across workers?

**Answer:** No, because read-modify-write is non-atomic and suffers data races and visibility bugs.

**Exercise 17.** Do contended atomics always scale linearly?

**Answer:** No; multiple workers updating one cache line contend and serialize.

**Exercise 18.** If a phase has worker times `[3,5,12,4]`, excluding barrier overhead, what is its minimum duration?

**Answer:** 12 units, since everyone waits for the slowest worker.

**Exercise 19.** Four workers across four phases: total barrier arrivals?

**Answer:** 16 arrivals, and 4 barrier completions if every phase succeeds.

**Exercise 20.** How does `CountDownLatch` differ from `CyclicBarrier`?

**Answer:** A latch is a one-shot countdown gate; a barrier is a reusable multi-phase rendezvous for a fixed party count.

**Exercise 21.** Two tasks writing two distinct variables on the same cache line cause what?

**Answer:** Potential false sharing (coherence traffic overhead), without necessarily creating a logical data race.

**Exercise 22.** What is the alpha–beta cost of a 1,000-byte message?

**Answer:** `alpha + 1000*beta`.

**Exercise 23.** Non-overlapping communication toy time for q messages totaling D bytes?

**Answer:** `q*alpha + D*beta`.

**Exercise 24.** q=6, D=4096, alpha=1500 ns, beta=2 ns/byte: compute the total.

**Answer:** `9000+8192=17192 ns` in that model.

**Exercise 25.** Why can 1,000 8-byte messages cost far more than 10 800-byte messages?

**Answer:** Total payload bytes match, yet the 1,000-message plan pays startup latency `alpha` 100× more often.

**Exercise 26.** What downside can message batching introduce?

**Answer:** Higher delay waiting for batches to fill, extra buffering memory, and worse tail responsiveness.

**Exercise 27.** Must shared-memory threads send RPC messages to read the same array?

**Answer:** No; they share an address space, though they still incur cache, coherence, and memory-bandwidth costs.

**Exercise 28.** How many combines are in an eight-element reduction tree?

**Answer:** 7.

**Exercise 29.** Logical span of a balanced eight-element reduction tree?

**Answer:** `log2(8)=3` addition rounds.

**Exercise 30.** A reduction tree on P processes sends P−1 messages total yet has a log P path. Any contradiction?

**Answer:** No; total message/operation work differs from critical-path rounds.

**Exercise 31.** Why send one `long` per worker instead of all raw records?

**Answer:** Reduces payload from O(N) records to O(P) partial sums when the aggregation allows local reduction.

**Exercise 32.** How are speedup and efficiency defined?

**Answer:** `speedup=T1/TP`, `efficiency=speedup/P` on identical workload.

**Exercise 33.** T1=100 ms, T4=40 ms: what are speedup and efficiency?

**Answer:** 2.5 and 62.5%.

**Exercise 34.** Does toy `grain=1` giving 831,440 ns vs. `grain=512` giving 13,840 ns prove real Java wall-clock scales by that exact ratio?

**Answer:** No; those are modeled outputs from assumed constants, not real benchmarks.

**Exercise 35.** Why is `Future.get()` essential in parallel summation?

**Answer:** Waits for task completion, retrieves results/exceptions, and provides happens-before visibility.

**Exercise 36.** If input length is 0, what does `parallelChunkSum` return?

**Answer:** Sum 0 with 0 tasks (pool created and shut down with no tasks submitted).

**Exercise 37.** For N=10, g=4, what are the chunk boundaries?

**Answer:** `[0,4)`, `[4,8)`, `[8,10)`.

**Exercise 38.** Why is `CyclicBarrier(4)` inside a 2-thread pool dangerous when four tasks await the barrier?

**Answer:** Two running tasks block waiting for two unscheduled tasks that have no free threads, causing starvation deadlock.

**Exercise 39.** What cost can work stealing reduce, and what cost does it add?

**Answer:** Reduces load imbalance and idle time, while adding steal/deque overhead, contention, and potential locality loss.

**Exercise 40.** State three requirements for claiming a parallel configuration helps in production.

**Answer:** Verified correctness against an oracle, fair speedup measurements on representative workloads, and monitored overhead (queues, barriers, communication, bandwidth) confirming where gains come from.

## 21. Pre-Optimization Parallel Algorithm Checklist

- [ ] Is the dependency DAG accurate, distinguishing work W and span S?
- [ ] Are `T_P>=max(W/P,S)` and the serial fraction identified?
- [ ] Are N, P, grain g, and task count `ceil(N/g)` calculated properly?
- [ ] Does each task carry enough useful computation to amortize scheduling?
- [ ] Are there enough tasks for load balance without spawning millions of tiny tasks?
- [ ] Are thread pools reused cleanly without confusing tasks with threads?
- [ ] Is input partitioned without overlap and without dropping the tail chunk?
- [ ] Does shared writable state use proper locks/atomics or worker-local reduction?
- [ ] Are barriers placed strictly at necessary dependency boundaries?
- [ ] Do barrier party counts fit concurrent worker capacity, avoiding starvation?
- [ ] Are exceptions, cancellation, and interruption handled properly?
- [ ] Is load imbalance analyzed via the slowest worker per phase?
- [ ] Are queue wait, worker idle time, and lock contention measured when slow?
- [ ] Are shared-memory costs distinguished from message-passing costs?
- [ ] Does the alpha–beta model separate message count from total bytes?
- [ ] Are batch size, data locality, and overlap considered?
- [ ] Is data reduced locally before transmission where appropriate?
- [ ] Are cache-line sharing, NUMA, and memory bandwidth saturation evaluated?
- [ ] Is tree work (P−1) distinguished from span (log P)?
- [ ] Are parallel results checked against sequential oracles including edge cases?
- [ ] Are toy models explicitly labeled **illustrative**, never presented as benchmarks?
- [ ] Do real benchmarks control JIT, GC, caches, input size, and background load?
- [ ] Do all grain/scheduler tweaks preserve exact correctness?

## Conclusion

A parallel algorithm's real efficiency depends not only on `P`, but on **critical path S**, **task count K**, **granularity g**, **synchronization points**, **message count**, and **bytes transferred**.

Key formulas to remember:

```text
Work–span lower bound:
    T_P >= max(W/P, S).

Chunk count:
    K = ceil(N/g).

Amdahl ideal speedup:
    1 / (s + (1-s)/P).

Simple communication model:
    T_comm ≈ q*alpha + D*beta.

Simple balanced reduction tree:
    work = P-1 combines;
    span = ceil(log2 P) levels.
```

When **g is too small**, creating, submitting, and collecting tasks swamps computation. When **g is too large**, too few tasks starve workers. Barriers force everyone to wait for the slowest worker; contended locks and atomics serialize updates; tiny messages multiply startup latency; and copying, NUMA hops, and cache-coherence traffic stall memory-bound workloads.

The essential engineering discipline is to **measure and eliminate the real bottleneck** while preserving correctness: use local partials and reductions, maximize locality, size chunks deliberately, trim unneeded barriers, batch messages sensibly, and test against independent oracles. The Java program illustrates exact event counts and a **cost model** explaining these trade-offs; choosing production parameters requires measuring on real data and target hardware.
