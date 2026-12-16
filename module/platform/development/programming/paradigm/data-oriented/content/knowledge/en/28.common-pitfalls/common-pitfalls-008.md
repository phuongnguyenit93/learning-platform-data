# Over-Splitting Work Into Tiny Tasks or Creating False Sharing

> **Chapter:** Common Pitfalls  
> **Module:** DATA_ORIENTED_PROGRAMMING — data-centric programming: explicit-contract data models, controlled mutable state, separating processing from data representation; considering memory layout, locality, ECS, batching, and SIMD based on real workloads.  
> **Focus:** Two parallel-optimization pitfalls that are easily confused: **creating too many tiny work units** and **having threads/workers write to different variables residing on the same cache line** (*false sharing*).

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish task scheduling/handoff overhead from memory coherence overhead caused by false sharing.
2. Explain why more workers or more tasks do not automatically mean faster execution.
3. Build a simple cost model estimating when chunking work pays off.
4. Choose among **contiguous ranges**, **dynamic small chunks**, and **work stealing** based on volume and data skew.
5. Distinguish concurrency, parallelism, tasks, threads, processes, and SIMD lanes.
6. Understand how cache lines/coherence cause two logically independent variables to interfere when written concurrently.
7. Identify **false sharing**, **true sharing**, **data races**, and **memory bandwidth bottlenecks**.
8. Apply mitigations such as per-worker state, padding/alignment, local reduction, and ownership partitioning.
9. Recognize false-sharing risks in SoA, ECS, counter arrays, job queues, and shared buffers.
10. Write C++ examples with atomic counters comparing adjacent slots against cache-line-separated slots.
11. Write Node.js `worker_threads` + `SharedArrayBuffer` + `Atomics` examples illustrating multi-worker writes.
12. Verify correctness when changing partitioning, including remainders/tails, totals, identities, aliasing, partial failures, and retries.
13. Measure throughput, p95/p99, CPU, allocations/GC, memory bandwidth, and scheduling time on representative workloads.
14. Know when raising granularity, reducing worker count, changing layout, or returning to sequential execution is better.
15. Explain the tradeoffs of chunking/padding on memory, locality, NUMA, and maintenance cost.
16. Design reproducible experiments and accept/reject criteria rather than drawing conclusions from a single microbenchmark.

## 2. Two Different Bugs Can Produce the Same Symptom: High CPU With Low Throughput

A service processes one million numbers in a batch. Wanting to utilize multiple CPU cores, the team creates one task per element. Each task performs a few additions and writes the result.

The outcome can be **slower than a sequential loop**, because:

- Every task must be allocated, enqueued, dequeued, tracked for completion, and return a result.
- Tasks contend over worker pools, allocators, queue locks, and scheduling.
- Coordination cost dwarfs the computation inside each task.
- Scattered accesses destroy locality and increase cache misses.
- Intermediate outputs may write to addresses sharing a cache line, triggering coherence traffic.

**Pitfall 1 — Too granular:** a task does far too little work compared to the cost of creating, scheduling, and handing it off.

**Pitfall 2 — False sharing:** workers write to **distinct logical memory locations** that share one cache coherence unit, forcing the cache line to bounce ownership repeatedly across cores.

Both pitfalls can happen together, yet their fixes differ. Coalescing tasks into chunks cuts scheduling overhead; separating write regions or using per-worker accumulators eliminates false sharing.

### 2.1. Mental Picture

```text
BAD DESIGN (illustrative)
Task 1 -> update result[0]  ┐
Task 2 -> update result[1]  ├─ huge number of tasks
Task 3 -> update result[2]  ┤
...                         ┘

Worker A writes result[0] ──┐
Worker B writes result[1] ──┴─ may share one cache line
                                      |
                                      v
                         coherence invalidation/ping-pong


DESIGN TO TEST
Worker A -> process range [0, 4096)       -> local sum A
Worker B -> process range [4096, 8192)    -> local sum B
Worker C -> process range [8192, 12288)   -> local sum C
...
Once all finish: reduce local sums per contract.
```

This is a mental model, not a guarantee that 4,096-element chunks are optimal everywhere. Chunk size, worker count, and data placement must be chosen by measurement.

## 3. Framing the Problem in Data-Oriented Programming

DOP is not merely "put data into contiguous arrays." With parallel execution, you must also design:

- **Data shape:** elements, columns, and buffer sizes.
- **Access pattern:** sequential reads, disjoint writes, overlapping reads/writes, or random access.
- **Ownership:** which worker may write which region, and for how long.
- **Mutation boundary:** when results transition from scratch state to committed state.
- **Workload:** total volume, work skew, read/write ratio, active worker count.
- **External contract:** inputs/outputs, counts, stable IDs, precision, error policies, and ordering if any.
- **Bottleneck:** CPU compute, memory bandwidth, cache coherence, queues, I/O, or GC.

A data layout great for single-core sequential scans may behave poorly when multiple cores write to it. Likewise, a design boosting throughput on huge arrays can worsen p99 latency on small requests.

### 3.1. Three Levels of Parallelism Commonly Conflated

| Level | Example | Critical Cost |
| --- | --- | --- |
| **SIMD** within one core | Vector unit processes 4–16 elements/step per type and ISA | Layout, alignment, tails, precision |
| **Task concurrency** | Promises/task queues, async jobs | Scheduling, I/O, backpressure |
| **CPU parallelism** | Multiple OS threads/workers across cores | Worker startup, synchronization, cache coherence, bandwidth |

A plain JavaScript `Promise` does not automatically turn a CPU-bound loop into multi-core parallel threads; you need worker threads/processes or equivalent parallel execution. Conversely, a single-threaded SIMD loop can be highly effective without spawning tasks.

## 4. Granularity: How Big Should a Unit of Work Be?

*Granularity* is the amount of work a task processes before needing further coordination or synchronization.

- **Fine-grained:** many tiny tasks; easy load balancing, high scheduling cost.
- **Coarse-grained:** few large tasks; amortizes overhead well, risks imbalance if tasks vary in cost.
- **Chunked:** batches consecutive elements into one task, sized large enough for compute to beat overhead.

### 4.1. A Simple Cost Model

Let:

- `N`: number of elements.
- `c`: average single-threaded processing time per element.
- `g`: elements per task.
- `h`: per-task overhead (creation, enqueue, bookkeeping).
- `P`: effective workers.

Approximate task count:

\[
K = \left\lceil \frac{N}{g} \right\rceil
\]

A directional model (not an exact predictor):

\[
T_{\text{parallel}} \approx
T_{\text{setup}} +
\frac{Nc}{P} +
Kh +
T_{\text{sync}} +
T_{\text{memory}} +
T_{\text{imbalance}}
\]

`T_sync` covers coordination/reduction, `T_memory` covers locality/coherence/traffic, and `T_imbalance` reflects workers waiting on the longest task. In practice these overlap; the formula helps organize cost sources.

### 4.2. When Tasks Are Too Small

If `g=1`, task count equals `N`. For one million elements, roughly one million tasks must be managed. Even if `h` is tiny, total coordination overhead can dominate.

A **hypothetical back-of-the-envelope** example (not real machine measurements):

- `h = 20 µs/task`.
- `c = 100 ns/element`.
- Task handles only 10 elements (~1 µs compute).
- Scheduling (20 µs) is 20× larger than compute.

Adding more workers cannot fix giving each task too little work.

### 4.3. Rough Condition to Amortize Overhead

To keep overhead/task within fraction `ε` of compute/task:

\[
\frac{h}{gc} \le \varepsilon
\quad\Rightarrow\quad
g \ge \frac{h}{\varepsilon c}
\]

With `h=20 µs`, `c=100 ns`, and max 10% overhead target:

\[
g \ge \frac{20\,000\,ns}{0.1\times100\,ns}=2000
\]

2,000 elements/task is only an initial estimate. It ignores core count, caches, memory speed, workload skew, and sample variance. Never hardcode 2,000 solely from this arithmetic.

### 4.4. When Tasks Are Too Large

Putting a million elements into a single task keeps execution sequential. With 8 cores and only 2 tasks, at most 2 workers stay busy most of the time. If the first task hits heavy elements while the second hits light ones, the second worker sits idle waiting.

The sweet spot depends on **per-task cost** and **cross-task work skew**, not element count alone.

## 5. Symptoms of Over-Granular Tasks in Profilers and Telemetry

Typical symptoms:

- High CPU usage while throughput fails to scale with added threads.
- Significant time inside schedulers, task queues, alloc/free, or completion callbacks.
- Many tasks execute faster than dispatch latency.
- Rising context switches, lock contention, or queue synchronization.
- Higher GC/allocations from creating Promises/closures/job objects.
- Rising p95/p99 as concurrent requests share the worker pool.
- Sequential execution runs faster on small batches.
- Increasing batch size improves performance with unchanged math.

However, some of these symptoms also arise from DB contention, memory bandwidth, or false sharing. Cross-check with profilers, hardware counters, and single-variable experiments.

### 5.1. Do Not Infer Bottlenecks From CPU % Alone

100% CPU does not distinguish useful compute from cache-coherence stalls. Low CPU utilization does not prove efficiency either: workers may be blocked on I/O or locks. Inspect latency, throughput, run queues, stall counters, or tracing.

### 5.2. Measure "Time Doing Real Work"

Break out stages:

```text
received job
    |
    v
enqueue
    |
    v
worker dequeues       (queue wait)
    |
    v
start compute
    |
    v
finish compute        (compute duration)
    |
    v
merge / commit        (coordination)
    |
    v
ACK / response        (end-to-end duration)
```

If compute per task takes 2 µs while enqueue/dequeue/merge takes 50 µs, revisit granularity. If worker compute dominates yet adding cores fails to scale, investigate coherence, cache, bandwidth, and load balance.

## 6. Partitioning Work into Contiguous Ranges

When elements have roughly uniform cost, contiguous range partitioning is simple and cache-friendly.

### 6.1. Coverage Rule

For total `N` and chunk size `g>0`:

\[
C_i = [i\cdot g,\;\min((i+1)g,N))
\]

Chunks are index-disjoint, cover `[0,N)`, and the final chunk may be shorter.

### 6.2. TypeScript Planning Code

```ts
type Range = Readonly<{ begin: number; end: number }>;

function splitIntoRanges(
  length: number,
  chunkSize: number
): Range[] {
  if (
    !Number.isSafeInteger(length) || length < 0 ||
    !Number.isSafeInteger(chunkSize) || chunkSize <= 0
  ) {
    throw new RangeError("Invalid length or chunk size");
  }

  const ranges: Range[] = [];

  for (let begin = 0; begin < length; begin += chunkSize) {
    ranges.push({
      begin,
      end: Math.min(length, begin + chunkSize)
    });
  }

  return ranges;
}
```

`length=0` returns an empty array, matching zero work. If a system expects one empty task, define that contract explicitly.

### 6.3. Asserting No Dropped or Double-Processed Indices

```ts
function assertExactCoverage(
  length: number,
  ranges: readonly Range[]
): void {
  let cursor = 0;

  for (const range of ranges) {
    if (
      range.begin !== cursor ||
      !Number.isSafeInteger(range.end) ||
      range.end <= range.begin ||
      range.end > length
    ) {
      throw new Error("Missing, overlapping or invalid range");
    }
    cursor = range.end;
  }

  if (cursor !== length) {
    throw new Error("Tail was not processed");
  }
}
```

This assertion expects ranges sorted by `begin`. If a scheduler returns completions in arbitrary order, sort the **range metadata** or track occurrence counts rather than forcing completion order when the domain does not require it.

### 6.4. Boundary Size Tests

```ts
for (const n of [0, 1, 7, 8, 9, 63, 64, 65, 127]) {
  for (const g of [1, 2, 8, 32, 64, 1000]) {
    const ranges = splitIntoRanges(n, g);
    assertExactCoverage(n, ranges);
  }
}
```

When `N` is not divisible by `g`, the tail must be handled. This is a common bug site when combining chunking with SIMD.

## 7. Static Partitioning, Dynamic Scheduling, and Work Stealing

### 7.1. Static Partitioning

Each worker gets one large predetermined range.

**Fits:** near-uniform per-element cost, contiguous data, fixed worker count.

**Pros:** minimal scheduling, predictable memory locality, clear ownership.

**Cons:** a worker receiving a heavy chunk becomes the bottleneck while others sit idle.

### 7.2. Dynamic Queue

Work is split into moderate chunks; workers pull the next chunk when free.

**Fits:** varying per-element or per-partition cost.

**Pros:** better load balance when chunks outnumber workers.

**Cons:** higher queue contention and scheduling overhead; chunks too small reintroduce the original pitfall.

### 7.3. Work Stealing

Each worker keeps its own deque; idle workers steal work from busy ones. This can reduce imbalance and global queue contention in certain runtimes.

However, work stealing is not free: task bookkeeping, stealing, cache misses, and data migration all carry cost. It does not automatically beat static partitioning on uniform sequential scans.

### 7.4. Empirical Rules

| Workload | Start By Testing | Risk to Measure |
| --- | --- | --- |
| Identical operations per item | Static contiguous ranges | Underutilized cores |
| Uneven per-item cost | Sufficiently large dynamic chunks | Queue pressure |
| Many large independent tasks | Worker pool / work stealing | Task transfer / stealing cost |
| Very few ops per item | Sequential or single-worker SIMD | Overhead exceeds compute |
| Many concurrent users submitting jobs | Bounded pool + backpressure | Oversubscription, p99 |
| I/O-bound operations | Quota-bounded async I/O | Queues/memory, not core caches |

Do not pick a scheduling policy by appealing name; pick by work-cost distribution and real resources.

## 8. Worker Count, Oversubscription, and Load Limits

### 8.1. Worker Count Is Not Equal to Useful Cores

Having 16 logical CPUs does not mean 16 CPU-bound workers always beat 8. Hyperthreading/SMT, memory bandwidth, container CPU quotas, and co-located workloads all affect throughput.

A service handling 8 concurrent requests where each spawns 16 threads creates 128 workers fighting over a few cores. Context switching, cache thrashing, and p99 can degrade sharply.

### 8.2. Bounding Pools and Bytes in Flight

Specify:

- Maximum CPU workers in the pool.
- Maximum active and queued jobs.
- Scratch memory owned per job.
- Request deadlines and cancellation.
- Reject, queue, or backpressure policy when full.
- Whether jobs are independent or share counters/state.

An unbounded queue does not become safe just because jobs are small. If producers outpace consumers over time, memory backlog grows unchecked.

### 8.3. When Should You Stay Sequential?

- `N` is small and per-element compute is low.
- Latency is dominated by parsing, network, or DB.
- Worker coordination costs more than it saves.
- Updates hit one strongly transactional state source.
- Numeric determinism is sensitive to parallel reduction order.
- Tests show worse p95/p99 or peak memory.

A cache-friendly sequential loop is a serious baseline, not "unoptimized code."

## 9. False Sharing: Independent Variables Still Contend Over the Same Cache Line

CPUs transfer data between memory hierarchy levels and caches in **cache lines**, not single variables. On many common CPUs, cache lines are 64 bytes, though this **is not a universal hardware or runtime guarantee**.

Suppose there are two 8-byte counters:

```text
Hypothetical 64 B cache line:
+---------+---------+------------------------------------------+
| countA  | countB  |          other bytes                     |
| 8 B     | 8 B     |                                          |
+---------+---------+------------------------------------------+
   Core 0     Core 1
   writes     writes
```

Logically:

- Core 0 updates only `countA`.
- Core 1 updates only `countB`.
- Neither worker reads or writes the other's variable.
- There is no data race if each worker owns its slot or uses proper atomics.

Yet because both variables sit on the same cache line, one core's write invalidates or pulls ownership away from the other core's cached copy. Two cores "fight" over the same line without sharing any logical variable.

**False sharing** is cache/coherence-level contention over data **that does not logically need to be shared**.

### 9.1. Why "False" Does Not Mean Harmless

It is *false* at the program-semantics level: the variables are independent. Yet coherence traffic, stalls, and performance regressions are very real.

### 9.2. It Is Not Automatically a Correctness Bug

If each worker increments its own `std::atomic` or writes exclusively partitioned slots, the final answer remains right. The system just slows down from cache-line ping-pong. Do not confuse false sharing with data races or lost updates.

### 9.3. Not Every Pair of Adjacent Variables Causes False Sharing

Conditions required:

1. Locations reside in the same hardware coherence unit.
2. Multiple cores/threads repeatedly **write** to those locations in overlapping time windows.
3. Coherence traffic measurably impacts performance.

Read-only sharing of a cache line generally does not cause ping-pong the same way. Two adjacent variables where only one thread writes also do not cause cross-thread false sharing.

## 10. Cache Coherence From an Application Developer's View

Many CPU architectures use coherence protocols resembling MESI/MOESI states. You do not need to memorize every state transition to spot the pitfall.

### 10.1. Conceptual Progression

```text
Core A                         Core B
  |                               |
  | owns line L to write countA   |
  |------ invalidate L ---------->|
  |                               |
  |                               | wants to write countB
  |<------ ownership request -----|
  | loses write ownership of L    |
  |                               | writes countB
  | wants to update countA        |
  |------ ownership request ----->|
  |                               |
  |  ... repeats as both cores write continuously ...
```

Exact state names vary by architecture, cache policy, topology, and compiler. This diagram shows **the mechanism that produces ping-pong**, not a cycle-exact trace of every chip.

### 10.2. Coherence Granularity Differs From Object Boundaries

C++ struct fields, typed-array elements, or component columns can share a cache line even when they are distinct objects in source code. Physical memory knows nothing about "entity A" or "worker B's counter."

### 10.3. Cache Line Sizes Can Vary

Padding for 64 bytes is a common test, not a portability contract. In C++, `std::hardware_destructive_interference_size` (C++17, where supported) hints at separation to avoid destructive interference; it still does not guarantee every machine runs faster.

### 10.4. Coherence Is Not Language Memory Consistency

Padding avoids line contention; it **does not** fix data races or missing synchronization. Non-atomic writes to the same variable from two threads still fail even if padded. Fix correctness with ownership, atomics, or locks first, then optimize false sharing.

## 11. Distinguishing False Sharing, True Sharing, Data Races, and Other Bottlenecks

These terms are often conflated despite having distinct causes and fixes:

| Phenomenon | What Data Do Workers Actually Touch? | Core Problem | Mitigation |
| --- | --- | --- | --- |
| **False sharing** | Write separate variables on the same cache line | Unintended coherence traffic | Separate write regions, padding, local reduction |
| **True sharing** | Read/write **the exact same variable** intentionally | Genuine sharing / synchronization needed | Sharding, cut write frequency, change algorithm |
| **Data race** | Conflicting unsynchronized accesses | Wrong / undefined per memory model | Ownership, atomics, locks, transactions |
| **Lock contention** | Wait on the same mutex / critical section | Serialization and blocking | Shrink critical sections, shard |
| **Memory bandwidth** | Workers read/write distinct cache lines | DRAM/cache bandwidth limit | Cut bytes touched, locality, compression/layout |
| **Cache capacity misses** | Working set exceeds cache | Data constantly evicted | Tiling, batching, shrink working set |
| **Task overhead** | Too many tiny work units | Enqueue/dequeue/callback/alloc cost | Coalesce chunks, cut task count |
| **Load imbalance** | Uneven work across workers | Idle workers wait on busy one | Dynamic chunks / work stealing |

### 11.1. True Sharing Example

Every worker updates the same `globalCount` via `fetch_add`. This is true sharing: there is one logical counter and every worker writes to it.

Padding that counter cannot fix everyone writing **the exact same address**. Split counters per worker/partition, accumulate locally, and merge—or change the aggregation model.

### 11.2. False Sharing Example

Each worker owns a separate atomic slot in `counters[workerId]` stored adjacently. Logically no synchronization is needed between workers incrementing separate slots, yet one cache line holding multiple counters bounces across cores.

### 11.3. Data Race Example

Two C++ threads execute `plainCounter++` on an unsynchronized `int`. This is not "just slow": under the C++ memory model, conflicting accesses without happens-before cause **undefined behavior**. Fix correctness first.

In JavaScript, a `SharedArrayBuffer` can be accessed by multiple workers. Use `Atomics` on matching integer typed arrays for shared read-modify-write, or exclusive partitioning and explicit sync protocols. Never infer "no data race" merely because tests ran without crashing.

### 11.4. How Diagnostics Differ

- Coalescing 1,000 tasks into 10 boosts throughput → dispatch overhead was likely involved.
- Keeping task counts and algorithm identical while padding per-worker counters boosts throughput → false sharing is a solid hypothesis.
- Replacing a shared global counter with local reduction boosts throughput → may be solving both true sharing **and** coherence contention.
- Streaming more data with extra workers yields zero gain → bandwidth or cache capacity may be saturated.
- Outputs fluctuate or break under multiple threads → suspect data races, lost updates, or visibility/lifecycle bugs.

Never rely on one timing comparison alone; run controlled experiments and inspect profilers/hardware counters where available.

## 12. C++ Example: Two Adjacent Atomic Counters

C++ illustrates this clearly because it exposes object layout and `std::atomic` explicitly. The demo uses relaxed atomic increments: each counter is updated solely by one thread; `join` provides the synchronization boundary before reading results.

### 12.1. Two Contiguous Counters

```cpp
#include <atomic>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <thread>

using Clock = std::chrono::steady_clock;

struct PackedCounters {
    std::atomic<std::uint64_t> a{0};
    std::atomic<std::uint64_t> b{0};
};

template <class A, class B>
double runCounters(
    A& a,
    B& b,
    std::uint64_t iterations
) {
    a.store(0, std::memory_order_relaxed);
    b.store(0, std::memory_order_relaxed);

    const auto start = Clock::now();

    std::thread workerA([&] {
        for (std::uint64_t i = 0; i < iterations; ++i) {
            a.fetch_add(1, std::memory_order_relaxed);
        }
    });

    std::thread workerB([&] {
        for (std::uint64_t i = 0; i < iterations; ++i) {
            b.fetch_add(1, std::memory_order_relaxed);
        }
    });

    workerA.join();
    workerB.join();

    const auto stop = Clock::now();

    if (a.load(std::memory_order_relaxed) != iterations ||
        b.load(std::memory_order_relaxed) != iterations) {
        throw std::runtime_error("Counter mismatch");
    }

    return std::chrono::duration<double, std::milli>(
        stop - start
    ).count();
}
```

Include `#include <stdexcept>` when compiling this snippet; Section 13 provides a complete `main`. The two atomics are logically distinct variables, so the result is exact and free of data races on increments. If `a` and `b` share a coherence line, repeated `fetch_add` calls can slow down from false sharing.

### 12.2. Why Can `memory_order_relaxed` Still Be Slow?

`std::memory_order_relaxed` still enforces atomicity on that variable without imposing cross-variable ordering like acquire/release. On coherent multicore hardware, atomic writes still interact with cache coherence. Relaxed ordering does not eliminate cache-line ping-pong.

### 12.3. Beware Single-Run Noise

If both threads execute on the same physical core, or the OS does not schedule them on separate cores, false sharing may not show clearly. If each thread runs only 100 iterations, thread startup dominates. Benchmarks need enough iterations, multiple trials, and a quiet machine.

## 13. Padding/Alignment: Separating Counters onto Different Lines

One mitigation is separating each counter so it does not share a destructive-interference region with another counter.

### 13.1. C++ Illustration With `alignas(64)`

```cpp
#include <atomic>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <thread>

using Clock = std::chrono::steady_clock;

struct PackedCounters {
    std::atomic<std::uint64_t> a{0};
    std::atomic<std::uint64_t> b{0};
};

struct alignas(64) PaddedCounter {
    std::atomic<std::uint64_t> value{0};
};

template <class A, class B>
double runCounters(
    A& a,
    B& b,
    std::uint64_t n
) {
    a.store(0, std::memory_order_relaxed);
    b.store(0, std::memory_order_relaxed);
    const auto start = Clock::now();

    std::thread left([&] {
        for (std::uint64_t i = 0; i < n; ++i) {
            a.fetch_add(1, std::memory_order_relaxed);
        }
    });

    std::thread right([&] {
        for (std::uint64_t i = 0; i < n; ++i) {
            b.fetch_add(1, std::memory_order_relaxed);
        }
    });

    left.join();
    right.join();

    const auto stop = Clock::now();

    if (a.load(std::memory_order_relaxed) != n ||
        b.load(std::memory_order_relaxed) != n) {
        throw std::runtime_error("Incorrect counter");
    }

    return std::chrono::duration<double, std::milli>(
        stop - start
    ).count();
}

int main() {
    constexpr std::uint64_t n = 5'000'000;

    PackedCounters packed;
    PaddedCounter padded[2];

    const double tPacked = runCounters(
        packed.a, packed.b, n
    );

    const double tPadded = runCounters(
        padded[0].value, padded[1].value, n
    );

    std::cout << "packed ms: " << tPacked << "\n";
    std::cout << "padded ms: " << tPadded << "\n";
    std::cout << "results: "
              << packed.a.load() << ", "
              << packed.b.load() << "; "
              << padded[0].value.load() << ", "
              << padded[1].value.load() << "\n";
}
```

This is a standalone illustrative program; performance outcomes depend on CPU, compiler, OS scheduling, and thread placement. `alignas(64)` aligns each `PaddedCounter` to 64 bytes and pads `sizeof(PaddedCounter)` to a multiple of 64, separating the two array elements by at least 64 bytes. Still, if actual hardware coherence units are larger or special implementations apply, 64-byte padding may not always suffice.

### 13.2. Responsible Evaluation

- Compile with optimizations enabled and record compiler, flags, and architecture.
- Run multiple rounds, alternating packed/padded order to reduce warm-up bias.
- Test read workloads, batching, and local accumulators too.
- Verify counter outputs are always exact.
- Inspect latency distributions, not just one cherry-picked number.
- Use CPU profiling / hardware counters for cache-line contention when possible.
- Never assert `tPadded < tPacked` on every machine without measuring.

### 13.3. `hardware_destructive_interference_size` in C++17

```cpp
#include <new>

constexpr std::size_t separation =
    std::hardware_destructive_interference_size;
```

Where supported by standard libraries/implementations, this constant suggests spacing for independently written objects. Do not treat it as a runtime measurement of every system's cache line. Build flags and target architecture also affect it. If portability matters, verify support and provide a measured fallback.

### 13.4. Padding Is Not Free

If an 8-byte counter is padded to 64 bytes, footprint grows ~8× for those objects. For 8 counters, cost is tiny; for 10 million counters, adding hundreds of MiB ruins locality and increases capacity misses and memory-bandwidth pressure.

**Pad only hot concurrently written state**, never every field of every record.

## 14. Per-Worker Accumulation: Better Than Incrementing Shared Counters Continuously

Before padding, ask: does every element really need to write to a shared counter?

### 14.1. Local Reduction Pattern

```text
Worker 0: localCount = 0; process chunk 0 -> localCount++
Worker 1: localCount = 0; process chunk 1 -> localCount++
Worker 2: localCount = 0; process chunk 2 -> localCount++
... after join/barrier ...
Main: total = sum(localCount of all workers)
```

Inside the loop, the counter stays in a worker's register/stack; once finished, it writes a single result. This cuts both atomic operations and cache-line contention.

### 14.2. C++ Example With Partials

```cpp
#include <cstddef>
#include <cstdint>
#include <thread>
#include <vector>

std::uint64_t countPositiveParallel(
    const std::vector<int>& data,
    std::size_t workers
) {
    if (workers == 0) {
        throw std::invalid_argument("workers must be > 0");
    }

    std::vector<std::uint64_t> partials(workers, 0);
    std::vector<std::thread> threads;
    threads.reserve(workers);

    for (std::size_t w = 0; w < workers; ++w) {
        threads.emplace_back([&, w] {
            const std::size_t begin =
                data.size() / workers * w +
                std::min(w, data.size() % workers);

            const std::size_t end =
                data.size() / workers * (w + 1) +
                std::min(w + 1, data.size() % workers);

            std::uint64_t local = 0;

            for (std::size_t i = begin; i < end; ++i) {
                if (data[i] > 0) {
                    ++local;
                }
            }

            partials[w] = local; // One write per worker.
        });
    }

    for (auto& thread : threads) {
        thread.join();
    }

    std::uint64_t total = 0;

    for (std::uint64_t value : partials) {
        total += value;
    }

    return total;
}
```

Include `<algorithm>` and `<stdexcept>` for `std::min`/`std::invalid_argument` when compiling standalone. This assumes bounded `workers`, immutable `data` during execution, and counts fitting in `uint64_t`. When partitions are tiny, thread creation overhead still dominates; production uses pools or sequential fallback.

### 14.3. Why Can `partials[w]` Share a Cache Line Without Harm?

Each worker writes **only once** at completion instead of incrementing `partials[w]` millions of times. Adjacent stores may share a line, yet coherence cost is negligible compared to per-iteration line writes.

You do not always need to pad `partials` once local reduction is in place. **Reducing shared write frequency** is usually simpler than padding everything.

### 14.4. True Sharing Is Also Solved

If workers previously updated one `globalCounter`, local reduction removes same-address contention. If they previously updated adjacent per-worker counters, local reduction removes false sharing too. This shows **changing the data algorithm** often beats changing layout alone.

## 15. False Sharing in AoS, SoA, and ECS

False sharing does not occur only in counter arrays. Any hot cross-core writes to the same cache line can trigger it.

### 15.1. Array of Structures (AoS)

```cpp
struct Particle {
    float x, y, vx, vy; // Illustrative: 16 bytes on common systems.
};

Particle particles[1000];
```

If worker A repeatedly updates index 0 while worker B repeatedly updates index 1, both records can share a line. If each worker writes large contiguous chunks of entities, false sharing risks sit near **chunk boundaries** rather than every element, provided each entity has one owner in the pass.

This shows task partitioning can matter more than "AoS vs. SoA" alone.

### 15.2. Structure of Arrays (SoA)

```text
x:  [x0 x1 x2 x3 x4 x5 x6 x7 ...]
y:  [y0 y1 y2 y3 y4 y5 y6 y7 ...]
vx: [...]
vy: [...]
```

SoA keeps column scans contiguous, yet if worker A writes `x[0]` and worker B writes `x[1]` repeatedly, they can still share a line. With large contiguous ranges per worker, most lines belong to one worker; only boundaries risk sharing.

### 15.3. Chunk Boundaries and Cache-Line Size

With 64 B lines and 8 B `Float64Array` elements, roughly 8 elements fit per line when properly aligned. Aligning partitions to multiples of 8 elements can reduce boundary sharing.

However:

- Base addresses and cache-line sizes are not fixed by JavaScript APIs.
- A core may write multiple columns with differing alignments.
- If workers write sequentially once rather than hammering boundary elements repeatedly, impact may be negligible.
- Padding between chunks hurts scan locality and inflates memory.

Do not enforce "multiples of 8" as a cross-platform invariant. Where environments allow alignment control, test and measure.

### 15.4. ECS Archetype Chunks

ECS groups entities into archetype chunks. A system can assign each worker an **exclusive group of chunks**:

- Never alter membership/structural layout while systems write component views.
- Written chunks must not overlap.
- Avoid two systems writing the same component memory region simultaneously.
- Merge structural commands only at a barrier phase.
- Keep entity index/generation mappings consistent after moves/swap-removes.

ECS does not magically eliminate false sharing. Two systems writing different fields of an AoS component sharing a line can still trigger coherence traffic. Two systems writing the exact same field are facing true sharing / a data race requiring ownership/synchronization.

### 15.5. Padding and Compact Layouts Can Conflict

DOP tries to keep data compact to cut bytes read. False-sharing fixes sometimes pad counters. Both goals coexist cleanly when you **separate data tiers**:

- Bulk read-mostly fields: keep compact for locality.
- Hot per-worker writable counters: shard/pad where needed.
- Output results: reduce/merge after barriers.
- Never force one layout onto every hot path with conflicting tradeoffs.

## 16. Node.js Example: `SharedArrayBuffer` and `Atomics`

JavaScript runs multiple OS threads via `node:worker_threads`. `SharedArrayBuffer` lets workers share memory; `Atomics` on integer typed arrays provides atomic operations.

### 16.1. Two Adjacent vs. Separated Counters

Two workers each increment their own counter one million times:

- **Adjacent:** worker 0 uses index 0, worker 1 uses index 1 of `Int32Array` (4 bytes apart).
- **Separated:** worker 0 uses index 0, worker 1 uses index 16 (64 bytes apart).

On many 64 B cache-line machines, adjacent slots tend to share a line while separated slots tend not to. Node/JS makes no hardware line-placement guarantees, so this alone is not standalone proof.

### 16.2. Runnable Node ESM Program

Save below as `false-sharing-demo.mjs` to test on Node.js with `worker_threads`:

```js
import {
  isMainThread,
  Worker,
  workerData,
  parentPort
} from "node:worker_threads";

import { performance } from "node:perf_hooks";

const ITERATIONS = 1_000_000;

if (!isMainThread) {
  const slots = new Int32Array(workerData.buffer);

  for (let i = 0; i < workerData.iterations; i++) {
    Atomics.add(slots, workerData.slot, 1);
  }

  parentPort?.postMessage("done");
} else {
  async function trial(indices) {
    const buffer = new SharedArrayBuffer(64 * 4);
    const counters = new Int32Array(buffer);

    const start = performance.now();

    const workers = indices.map(
      (slot) => new Worker(new URL(import.meta.url), {
        workerData: {
          buffer,
          slot,
          iterations: ITERATIONS
        }
      })
    );

    await Promise.all(workers.map(
      (worker) => new Promise((resolve, reject) => {
        worker.once("message", resolve);
        worker.once("error", reject);
        worker.once("exit", (code) => {
          if (code !== 0) {
            reject(new Error("Worker exited " + code));
          }
        });
      })
    ));

    const elapsedMs = performance.now() - start;

    for (const slot of indices) {
      if (Atomics.load(counters, slot) !== ITERATIONS) {
        throw new Error("Incorrect counter result");
      }
    }

    return elapsedMs;
  }

  console.log(
    "adjacent ms:",
    await trial([0, 1])
  );

  console.log(
    "separated ms:",
    await trial([0, 16])
  );
}
```

### 16.3. Limitations of This Measurement

- Each trial spawns fresh workers: startup time is included and can dwarf coherence effects.
- One adjacent vs. separated run does not control bias; warm up, alternate order, and repeat samples.
- JS `Atomics.add` carries its own memory ordering and runtime cost, unlike every C++ relaxed atomic update.
- Worker placement, core topology, cache-line width, thermals, and runtime versions heavily influence results.
- `Int32Array` wraps at 32 bits; 1 million won't overflow, yet larger counters need wider representations.
- In browsers, `SharedArrayBuffer` requires cross-origin isolation security headers; this demo targets Node worker threads.

To measure production-like steady state, reuse a worker pool across many `SharedArrayBuffer` runs with clear lifecycles. Never "optimize" the demo by letting workers write to a plain shared array without `Atomics`—that breaks the correctness model.

### 16.4. A Better Algorithmic Fix

Instead of calling `Atomics.add` one million times per worker:

1. Increment a `localCount` inside each worker.
2. Return the count once via message, or store into a per-worker slot once finished.
3. Have the main thread sum the counts.

This dramatically reduces coordination and coherence work. If tasks are tiny, messaging/worker cost still dominates; coalesce elements into larger tasks first.

## 17. Shared-Buffer Ownership and Write Partitioning

Separating counters is not enough if workers also collide inside large output arrays.

### 17.1. Ownership by Range

A safe policy:

```text
worker 0 owns output[0 .. 4096)
worker 1 owns output[4096 .. 8192)
worker 2 owns output[8192 .. 12288)
...
workers report completion
main thread reads/reduces output after barrier
```

Each worker writes only to its assigned range. Disjoint ranges prevent element-level data races, while aligning partitions or minimizing boundary writes cuts false sharing.

### 17.2. Kernel Example With Explicit Boundaries

```ts
type ChunkJob = Readonly<{
  begin: number;
  end: number;
}>;

function processOwnedRange(
  source: Float64Array,
  destination: Float64Array,
  job: ChunkJob
): void {
  if (
    job.begin < 0 ||
    job.end < job.begin ||
    job.end > source.length ||
    job.end > destination.length
  ) {
    throw new RangeError("Invalid owned range");
  }

  for (let i = job.begin; i < job.end; i++) {
    destination[i] = source[i] * 2;
  }
}
```

If `source` and `destination` share a buffer or overlap via offset views, execution can become order-dependent. Parallel pipelines must state aliasing rules explicitly: immutable source during the pass, exclusively owned destination, no uncontracted overlap.

### 17.3. Barriers Are Part of Correctness

Only after workers finish may the main thread read/reduce outputs. In Node, wait for completion messages or proper synchronization. In C++, `join` ensures threads finish before reading non-atomic local results under the memory model.

Never use padding to skip barriers. Padding mitigates contention; it does not prove writes have completed.

### 17.4. Partial Failures and Retries

Suppose worker 1 crashes halfway through its range:

- If `destination` was already exposed, callers see half new, half old values.
- If a retry re-executes a range with side effects, effects can double.
- If the job must be atomic, write to private scratch buffers and commit/swap only after all chunks succeed, or use an equivalent transaction.
- If partial completion is permitted, emit per-chunk receipts and specify retry/idempotency rules.

Optimizing granularity must never silently change pipeline error/commit semantics.

## 18. Does False Sharing Always Hurt Adjacent Elements?

**No.** Impact depends on **concurrent write frequency** and access patterns.

### 18.1. One Write at the End of a Chunk

Worker A writes `output[4095]` once; worker B writes `output[4096]` once. Even though adjacent, a single line handoff is negligible across thousands of elements.

### 18.2. Tightly Incrementing Per-Worker Counters

Worker A increments `count[0]` millions of times; worker B increments `count[1]` millions of times. Sharing a line causes continuous ping-pong and heavy slowdowns.

### 18.3. Two Loops Sweeping the Same Column in Different Ranges

If each thread sweeps a large contiguous range, nearly all cache lines are touched by one worker only. False sharing is confined to boundaries; memory bandwidth or cache capacity likely dominates instead.

### 18.4. Never Pad Every Array Element

Padding 4-byte elements to 64 bytes inflates the working set ~16×. That blows up cache misses and bandwidth, wiping out any contention gain. Change **write frequency, ownership, and partition boundaries**, rather than padding bulk data indiscriminately.

## 19. Designing Experiments to Isolate Root Causes

When parallel code runs unexpectedly slow, change one variable at a time.

### 19.1. A 2×2 Experiment

Two dimensions:

- **Granularity:** many tiny tasks vs. few large chunks.
- **Counter layout:** adjacent vs. padded/local.

| Scenario | Task Granularity | Counter Layout | What Is Tested |
| --- | --- | --- | --- |
| A | Fine-grained | Adjacent | Baseline with both risks |
| B | Coarse-grained | Adjacent | Effect of cutting scheduling overhead |
| C | Fine-grained | Separated | Effect of cutting false sharing |
| D | Coarse-grained | Separated | Interaction of both changes |

Keep inputs, algorithms, thread counts, observation windows, and outputs identical. Measure kernel-only and end-to-end separately; correctness assertions must pass across all four.

### 19.2. Minimum Measurements

- Total end-to-end duration.
- Throughput in items/s or ops/s.
- Median/p95/p99 when samples allow.
- Created task count and duration distribution.
- Queue wait / dispatch overhead.
- CPU utilization and context switches where measurable.
- Cache miss / coherence / c2c counters if profiler/hardware supports them.
- Peak RSS, allocation rate / GC on managed runtimes.
- Count, ID, and value correctness.

### 19.3. Vary `N` and Worker Count

Test tiny, medium, and large `N`. For each `N`, sweep `P=1,2,4,8...` within core budgets, and vary chunk sizes by powers of 2 or log steps. Plot speedup vs. `P` and throughput vs. chunk size.

If speedup rises to `P=4` then drops at `P=8`, suspects include bandwidth, scheduling, memory topology, or contention. Profile rather than guessing "false sharing."

### 19.4. Profile With Matching Permissions and Hardware

Tools like system profilers, CPU counters, and cache-to-cache analyses help diagnose, depending on OS, CPU, and privileges. Without hardware counters, controlled A/B experiments varying padding/chunking alongside correctness gates still yield value—report them as **evidence-backed hypotheses**, not "absolute proof."

### 19.5. Standardize Reporting

Record CPU/ISA, logical/physical cores, runtime/compiler versions, build flags, RAM capacity, workload seed, `N`, `P`, chunk size, layout, warm-up, sample count, and noise level. Keep sensitive data out of benchmark reports.

## 20. Load Balance and Locality Can Conflict

### 20.1. Static Contiguous vs. Work Stealing

Static partitioning keeps each worker on nearby data with good locality and minimal queue traffic. Yet when items vary wildly in cost, one worker lags and becomes the critical path.

Dynamic chunking/stealing balances load better while migrating data across cores/caches and raising overhead.

### 20.2. Skew Example

```text
Chunk 0: 1000 light items      → 2 ms
Chunk 1: 1000 light items      → 2 ms
Chunk 2: 1000 heavy items      → 50 ms
Chunk 3: 1000 light items      → 2 ms

Static with 4 workers: ~50 ms + overhead.
Dynamic small-enough chunks: opportunity to split the heavy work.
```

If one heavy item is an indivisible unit, finer chunking cannot break that critical path. You need an algorithmic change or finer unit decomposition.

### 20.3. Finding the Balance

- Start with a few chunks per worker when item costs vary.
- Grow chunk size until scheduling overhead drops without causing major imbalance.
- When tasks touch lots of memory, monitor cache locality and NUMA.
- With hot keys, partition by key to cut true sharing.
- When output requires stable ordering, tag `sourceIndex` and merge in order instead of forcing workers to commit sequentially.

**An "optimal chunk size" holds only for the measured workload, hardware, runtime, and data distribution.**

## 21. Memory Bandwidth, NUMA, and Limits Beyond False Sharing

Not every multi-worker slowdown comes from cache-line ping-pong.

### 21.1. Memory Bandwidth Saturation

A kernel streaming a huge input array into an output array can saturate the memory subsystem's byte-transfer rate. Adding cores cannot exceed physical memory bandwidth. Then:

- CPU instructions per item drop while throughput plateaus.
- `P=8` does not beat `P=4` even with zero shared writes.
- Padding data adds extra bytes to read/write.
- Improving representation, tiling, or cutting passes beats adding workers.

If padding per-worker counters does not change throughput, false sharing may simply not be the dominant bottleneck.

### 21.2. NUMA

On Non-Uniform Memory Access systems, memory latency depends on where RAM pages were allocated relative to the running core. Workers accessing "remote" memory run slower than those accessing "local" memory.

Decisions:

- First-touch placement or explicit allocation policies where supported.
- Partition data by NUMA node.
- Limit cross-node task migration when locality matters.
- Design work stealing balancing load against locality.
- Avoid duplicating data across nodes if memory budgets prohibit it.

NUMA differs from false sharing: a worker reading only its own private region still suffers latency if allocated on a remote node. Profile topology and memory access in the target environment.

### 21.3. CPU Caches and False Sharing Interact

Padding counters cuts invalidations while growing cache footprint. Similarly, tiny chunks hurt locality and spike scheduling traffic. Good optimization considers **the whole system**: coherence, cache capacity, bandwidth, task granularity, SLOs, and peak memory.

### 21.4. Amdahl's Law and the Serial Fraction

If parallelizable work is fraction `p` of sequential runtime and scales ideally by `P`:

\[
S_{\mathrm{max}}\approx\frac{1}{(1-p)+p/P}
\]

With 80% parallelizable (`p=0.8`) and 8 workers:

\[
S\approx \frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33
\]

Theoretical speedup is not 8×. Worker setup, scheduling, coherence, and merging pull real speedups even lower. Conversely, when scaling problem size with core count (scaled workload), analysis differs; do not treat Amdahl as a rigid law for all scenarios.

## 22. Parallel Reduction and Arithmetic Correctness

Optimizing granularity often leads to:

```text
chunk 0 → subtotal 0
chunk 1 → subtotal 1
chunk 2 → subtotal 2
...
reduce(subtotals)
```

This avoids shared-counter writes, yet alters addition order.

### 22.1. Integers and Overflow

If items are `int32` and totals can grow large, do not use `Int32Array` for the final accumulator. In JavaScript, `number` loses precision above `Number.MAX_SAFE_INTEGER`. Use `bigint` or wide enough domain integers, checking overflow at boundaries.

In C++, `signed integer overflow` is undefined behavior. Choose wide/big integers and check value bounds. Padding never fixes arithmetic overflow.

### 22.2. Floating-Point Is Not Associative Like Infinite-Precision Algebra

With floats:

\[
(a+b)+c \neq a+(b+c)
\]

in some cases due to rounding. Splitting into chunks and summing subtotals in different orders can shift trailing bits even when every item is processed accurately.

Therefore:

- For bitwise-deterministic replay, enforce a fixed reduction tree or deterministic math.
- When tolerances are permitted, test justified absolute/relative bounds.
- For cancellation-sensitive sums, consider compensated summation and error-bound analysis.
- Never apply float tolerances to excuse missing records or wrong IDs.

### 22.3. A Reduction Can Match Totals While Corrupting Identity

Suppose two distinct events share the same amount; dropping one ID and duplicating another keeps the sum identical. For record-processing pipelines, tests must verify ID counts/multisets and per-ID values alongside aggregate totals.

### 22.4. Deterministic Merging

When outputs require original order, each chunk can return `{begin, end, data}` and the main thread merges by `begin`. For exact integer sums, merges are order-independent modulo overflow; never assume the same for floats or side effects.

## 23. Cancellation, Partial Failures, and Side Effects When Splitting Work

Small tasks are easy to retry, yet if each task writes directly to a database or emits events, more tasks multiply failure points.

### 23.1. Two Contract Styles

**Atomic batch:** all chunks produce isolated outputs and commit only if all succeed; if one fails, no partial output is published.

**Partial batch:** each chunk yields a success/failure receipt so callers know exactly which ranges/IDs committed or need retries.

Replacing a side-effecting sequential loop with parallel tasks changes side-effect ordering and partial-commit counts on failure. That is a contract change, not merely a scheduling tweak.

### 23.2. Per-Chunk Receipt Example

```ts
type ChunkReceipt = Readonly<{
  begin: number;
  end: number;
  status: "SUCCESS" | "FAILED_RETRYABLE" | "REJECTED";
  processedCount: number;
}>;

function assertReceiptsCoverInput(
  n: number,
  receipts: readonly ChunkReceipt[]
): void {
  const ranges = receipts.map(({ begin, end }) => ({
    begin,
    end
  })).sort((a, b) => a.begin - b.begin);

  assertExactCoverage(n, ranges);

  for (const receipt of receipts) {
    const size = receipt.end - receipt.begin;

    if (
      !Number.isSafeInteger(receipt.processedCount) ||
      receipt.processedCount < 0 ||
      receipt.processedCount > size
    ) {
      throw new Error("Invalid processed count");
    }

    if (
      receipt.status === "SUCCESS" &&
      receipt.processedCount !== size
    ) {
      throw new Error("Incomplete successful chunk");
    }
  }
}
```

`assertReceiptsCoverInput` verifies every input range has **exactly one receipt** after sorting by `begin`; it does not prove every record committed once to storage. Persistence boundaries still need per-ID receipts, unique constraints, or idempotency keys.

### 23.3. Timeouts and Retries

If a task times out while its worker keeps writing in the background, retrying that task risks two writers hitting the same memory or firing duplicate side effects. Use cancellation/leases/epochs to control ownership, idempotent commits, and receipts distinguishing:

- Attempt started.
- Attempt incomplete.
- Attempt committed.
- Attempt cancelled or superseded.
- Whether a new retry holds write/commit authority.

Never assume "tasks are small so retries are harmless."

### 23.4. Backpressure Limits Concurrency

A producer can emit 100,000 chunks in milliseconds for an 8-thread pool. If each task retains input/output buffers or large closures, queues cause memory pressure. Enforce bounds on **queued tasks, bytes in flight, and deadlines**; slow or reject producers at the limit.

### 23.5. Workers Process Batches Without Directly Publishing Every Record

When atomic event+data updates are required, let workers run pure chunk computations while the application layer merges and executes transactions/outboxes. If partial commits are required, attach idempotency keys per event/chunk/revision and maintain audit trails. Memory partitioning never replaces transaction boundaries.

## 24. Case Study: Accelerating Event Category Counters

Suppose a system processes millions of validated events daily:

```ts
type Event = Readonly<{
  eventId: string;
  category: "READ" | "WRITE" | "ERROR";
}>;
```

Contract:

- Each logical event counts exactly once by `eventId`.
- The sum of all three categories equals unique accepted events.
- Each event belongs to exactly one declared category.
- Queue retries must not double-count.
- If persisted to a DB, reported counts include only events committed up to the checkpoint.
- Event ordering does not affect totals absent conflicting same-ID payloads.
- Unknown categories must be rejected/routed per version policy at decode time—never silently counted as `READ`.

### 24.1. Design A: Global Atomic Counters

```text
Workers all update:
    global[READ]++
    global[WRITE]++
    global[ERROR]++
```

This is primarily **true sharing** as workers hammer the most frequent category. If counters sit on the same cache line, different categories false-share too. One task per event adds catastrophic overhead on top.

### 24.2. Design B: Per-Worker Counter Array

```text
worker 0: local [read0,write0,error0]
worker 1: local [read1,write1,error1]
...
merge after each chunk/batch
```

Keep variables local (registers/stack) inside the loop instead of hammering a shared array. Each worker publishes one subtotal tuple per completed chunk. Data shape stays small and testable.

### 24.3. Design C: Dedup by Source ID in a Shared Map

If workers update a shared ID-keyed `Map`, synchronize or partition ownership. If `eventId` is already guaranteed unique upstream, partition cleanly; otherwise, hash-partition by `eventId` to a single owner with conflict/retry rules, because duplicates crossing partitions would otherwise double-count. Never mistake per-chunk `Set`s for global idempotency.

### 24.4. TypeScript Sequential Oracle

```ts
type EventCounts = Readonly<{
  READ: number;
  WRITE: number;
  ERROR: number;
  accepted: number;
  replayed: number;
}>;

function countEventsReference(
  events: readonly Event[]
): EventCounts {
  const seen = new Map<string, Event["category"]>();
  let READ = 0;
  let WRITE = 0;
  let ERROR = 0;
  let replayed = 0;

  for (const event of events) {
    if (!event.eventId || ![
      "READ", "WRITE", "ERROR"
    ].includes(event.category)) {
      throw new Error("Invalid event");
    }

    const previous = seen.get(event.eventId);

    if (previous !== undefined) {
      if (previous !== event.category) {
        throw new Error("Conflicting eventId");
      }
      replayed++;
      continue;
    }

    seen.set(event.eventId, event.category);

    switch (event.category) {
      case "READ": READ++; break;
      case "WRITE": WRITE++; break;
      case "ERROR": ERROR++; break;
    }
  }

  if (READ + WRITE + ERROR !== seen.size) {
    throw new Error("Conservation failed");
  }

  return {
    READ, WRITE, ERROR,
    accepted: seen.size, replayed
  };
}
```

### 24.5. Do Not Dedup per Chunk and Blindly Sum

If `E-1` appears in chunk 0 and chunk 7, each worker's local `Set` treats it as new. Summing subtotals double-counts it.

Solutions depending on problem needs:

- Pre-dedup at an authoritative boundary.
- Partition by `eventId` so all deliveries for an ID hit one owner with conflict/retry policies.
- Unique constraints/transactions in storage when counts carry business effects.
- Merge sets/receipts cleanly before publishing totals.

This is a critical correctness gate: boosting throughput by dropping global dedup changes the specification, not valid optimization.

### 24.6. Illustrative Experiment Setup (No Measured Numbers)

Suppose `N=1,000,000`, tiny per-event compute, `P=8`:

| Design | Task Count | Hot Shared Writes | What to Expect and Measure |
| --- | ---: | --- | --- |
| 1 task/event, global atomics | ~1,000,000 | Every event | High scheduling + true/false sharing |
| 1 task/event, adjacent per-worker counters | ~1,000,000 | Every event | Task overhead and false sharing remain |
| 250 chunks × 4,000 events | 250 | Once per chunk | Low dispatch; minimizes hot shared writes |
| 8 static chunks | 8 | Once per worker | Minimal overhead, potential imbalance |
| Sequential oracle | 1 loop | Zero cross-core writes | Exact baseline; often surprisingly fast |

No latencies are filled in since none were measured on a specific machine. Factor in category skew, duplicate rates, batch size, and persistence overhead when deciding.

### 24.7. Appropriate Decision

If per-event work is tiny, a single sequential scan may win outright. If datasets are large and per-item compute substantial, use a bounded worker pool with sufficiently large chunks. If categories skew heavily, dynamic chunks help balance; if ID dedup is complex, design ownership/uniqueness before tuning counter layout.

## 25. Verifying Correctness Before and After Granularity/Layout Changes

A fast benchmark that drops elements or double-counts is useless.

### 25.1. Key Invariants

For a 1-to-1 index partition:

\[
N_{\mathrm{input}} =
\sum_{\mathrm{chunks}} (end-begin)
\]

Each input index appears exactly once across assigned ranges. With valid filtering/dedup, output counts may differ, yet receipt/accepted/rejected/replay counts must reconcile fully.

For a same-unit integer sum:

\[
\sum_{\mathrm{workers}} localTotal_w
= \sum_{\mathrm{accepted}} value_i
\]

For entity IDs:

- No uncontracted missing or duplicate IDs.
- Each ID retains its corresponding value.
- Never read stale slots after ECS compaction.
- Reordering preserves `sourceIndex` if stable output order is required.

### 25.2. Oracle Test Across Multiple Chunk Sizes

```ts
function countPositiveSequential(
  source: readonly number[]
): number {
  let count = 0;

  for (const value of source) {
    if (!Number.isFinite(value)) {
      throw new RangeError("Non-finite input");
    }
    if (value > 0) {
      count++;
    }
  }
  return count;
}

function countPositiveByRanges(
  source: readonly number[],
  chunkSize: number
): number {
  const ranges = splitIntoRanges(source.length, chunkSize);
  assertExactCoverage(source.length, ranges);

  let total = 0;

  for (const range of ranges) {
    let local = 0;

    for (let i = range.begin; i < range.end; i++) {
      const value = source[i];

      if (!Number.isFinite(value)) {
        throw new RangeError("Non-finite input");
      }
      if (value > 0) {
        local++;
      }
    }

    total += local;
  }
  return total;
}

const sample = [-2, 3, 0, 10, -5, 1, 8];

for (const size of [1, 2, 3, 4, 8, 64]) {
  if (
    countPositiveByRanges(sample, size) !==
    countPositiveSequential(sample)
  ) {
    throw new Error("Chunking changed result");
  }
}
```

This tests sequential partitioning/reduction; it does not prove thread safety. Worker implementations need separate tests for ownership, synchronization, failure handling, and end-to-end behavior.

### 25.3. Boundary Test Data

- `N=0,1,2`.
- `N=g-1,g,g+1`.
- `N=w-1,w,w+1` for SIMD width `w`.
- Millions of items with very few unique IDs.
- Duplicate events with identical ID/payload across multiple chunks.
- Duplicate IDs with conflicting payloads across chunks.
- Skewed work: a few items 100× slower.
- High-frequency shared-counter updates.
- Snapshots/structural changes while workers run.
- Worker crashes, cancellations, and timeouts.
- Buffer capacity exceeding `activeCount`.
- Memory pressure and worker oversubscription.

### 25.4. Comparing Baseline and Candidate

Use a sequential oracle for business logic and compare:

- Exact counts/totals where required.
- ID sets/multisets and per-ID values.
- Error categories and commit timing.
- Promised output order.
- Replay/idempotency semantics.
- No out-of-bounds reads or writes.
- Schedule-independent results if deterministic output is contracted.

If a float test needs tolerances, document the threshold and rationale; never loosen tolerances to hide lost events or monetary errors.

### 25.5. Mutation Tests

Intentionally inject bugs and require tests to fail:

1. Drop the last chunk.
2. Treat `end` as inclusive instead of exclusive.
3. Overlap two ranges at the end index.
4. Increment a shared counter non-atomically without sync.
5. Mispartition IDs causing cross-chunk duplicates.
6. Swap two SoA columns.
7. Reuse an ECS slot without bumping generation.
8. Use `Float32Array` for large monetary amounts.
9. ACK before results commit.
10. Have a retried chunk apply side effects twice.

False sharing **does not necessarily break outputs**, so correctness tests can pass both before and after padding. In that case, only performance evidence decides whether padding earns its keep.

## 26. Step-by-Step Diagnosis When Parallel Code Is Slow

A workflow to avoid fixing the wrong cause:

### Step 1 — Lock Down Contract and Baseline

Write a clear sequential version. Define valid inputs, output order guarantees, integer/float tolerances, idempotency, and side effects. Verify on small hand-calculated fixtures.

### Step 2 — Measure End-to-End and Kernel-Only

Separate:

- Parse/validate.
- Task creation, enqueueing, worker startup.
- Compute on prepared data.
- Sync/merge.
- Serialize/commit.
- Queue wait and tail latency.

If the kernel is only 5% of total time, multi-threading the kernel has limited overall payoff.

### Step 3 — Try Large-Batch Sequential Execution

If the same data runs fast sequentially, that is an important benchmark anchor. Adding workers is not the default answer.

### Step 4 — Fix Worker Count, Increase Granularity

Sweep from 1 task/element → chunk 64 → chunk 512 → chunk 4096 → larger; measure coordination time, throughput, and latency. Big gains point strongly to scheduling overhead.

### Step 5 — Fix Granularity, Vary Shared-State Writes

Compare:

- Global counter.
- Adjacent per-worker counters.
- Padded per-worker counters.
- Local registers + single merge.

If per-worker local reduction wins, reducing shared writes is the right direction. Padding helps distinctly only when line contention is severe.

### Step 6 — Sweep Worker Counts

Test `1, 2, 4, 8` or available cores within container quotas. If speedup suddenly drops, check bandwidth, core topology, coherence, and imbalance.

### Step 7 — Test Sensitivity Across Data Distributions

- Sorted vs. shuffled inputs.
- Working sets fitting inside vs. exceeding caches.
- Hot keys / sparse groups.
- Light vs. heavy per-element compute.
- `N` just below/above chunk/lane boundaries.

A result true for "a million increments on one counter" may not hold for read-only scan queries.

### Step 8 — Check Memory, GC, and NUMA

If padding blows RSS budgets or local shards grow huge, other options win. On managed runtimes, watch allocation rates, retained buffers, and GC spikes.

### Step 9 — Canary With Guardrails

Roll out only when correctness gates pass and gains clearly exceed noise. Keep a fallback to sequential or coarser-grained execution if regressions appear.

### Step 10 — Record Decisions and Re-Evaluation Triggers

Document **workload, hardware, code version, chunk size, worker count, layout, metrics, noise, memory tradeoffs, and assumptions**. When workloads or runtimes change, re-measure rather than trusting stale numbers forever.

## 27. Decision Table: Which Bottleneck to Fix First?

| Verified Observation | Priority Hypothesis | Experiment / Action | Guardrail |
| --- | --- | --- | --- |
| Task compute < dispatch cost | Over-granular | Coalesce contiguous chunks | Tail/coverage and p99 |
| Queue wait rises with request concurrency | Oversubscription | Cap pool / bytes in flight | Deadlines / backpressure |
| Adjacent per-worker counters slower than padded | False sharing | Local reduce, pad hot counters | Peak memory, exact totals |
| All workers hit the same key/counter | True sharing | Shard / local aggregate | Merge correctness |
| `P=4 ≈ P=8` on large read-heavy scans | Bandwidth/cache limit | Cut bytes/pass, tiling | Value equality |
| Static chunks leave some workers idle long | Load imbalance | Dynamic chunks / work stealing | Scheduling cost |
| Non-atomic C++ shared increment fails when `P>1` | Data race | Atomics / locks / ownership | Exact final count |
| SoA scan fast, request slow | Packing overhead | Keep layout longer or drop conversion | E2E latency |
| Pool cuts allocations, RSS climbs | Retention | Bounded pool / shorter lifetimes | Peak RSS |
| ECS entity misread after destroy/spawn | Stale handle | Generations and ownership | Identity correctness |
| Outputs vary with worker count | Reduction order / race | Deterministic merge, debug races | Numeric contract |
| Slow only under multi-process load | Cache/NUMA/quota/noisy neighbors | Check topology and shared load | Service SLO |

### 27.1. Hard-Constraint Rejections

Reject a candidate regardless of high throughput if it:

- Drops or duplicates business events.
- Corrupts `ID→value` mappings.
- Overflows or breaks contracted numeric precision.
- Violates p99 SLOs.
- Exceeds peak memory limits.
- Lacks safe lifecycles/transactions.
- Adds complexity far outweighing gains on the target workload.

Only after correctness and SLOs hold should you compare speed, CPU, memory, and maintenance cost.

### 27.2. Prefer Simpler Solutions First

A practical testing order:

1. Keep a sequential baseline as the oracle.
2. Raise granularity and bound concurrency.
3. Replace hot shared updates with local accumulation.
4. Pad only specific hot independent counters when needed.
5. Optimize layout/NUMA after profiling.
6. Adopt custom schedulers or lock-free queues only when cost is proven.

You do not have to follow this rigidly if profilers already point elsewhere; the goal is avoiding needless complexity.

## 28. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| One task per tiny addition | Huge dispatch overhead | Batch many elements per task |
| One OS worker per record | Heavy startup/context switching | Reusable bounded pool |
| "`N` cores ⇒ `N×` speedup" | Serial fractions, bandwidth, coherence | Amdahl + benchmarks |
| Private pool per request | Oversubscription | Shared quota-bounded pool |
| Unbounded queue | Backlog and OOM | Backpressure |
| Adding threads when bandwidth-bound | Raises contention without raising bytes/s | Cut memory traffic |
| Global atomic counter per item | True sharing | Per-worker local reduction |
| Adjacent atomic counters written tightly | False sharing | Pad/shard/local state |
| Padding every row/array | Bloats working set | Selectively pad hot write metadata |
| Believing `memory_order_relaxed` stops false sharing | Atomics still trigger coherence traffic | Cut shared writes |
| Using padding to fix data races | Padding creates no happens-before | Atomics / locks / ownership |
| Watching only CPU utilization | Misses cache stalls and queue waits | CPU counters + tracing |
| Ignoring actual cache-line size | Fixed padding can miss hardware | Target-aware layout / measurement |
| Dynamic chunks too small | Queue contention | Size grain by measurement |
| Static partitioning under heavy skew | Workers sit idle on heavy tail | Dynamic scheduling |
| Work stealing on hot mutable data | Data migration / poor locality | Locality-aware scheduling |
| Two workers writing one SoA column slice | Races / false sharing | Disjoint owned ranges |
| Sorting one SoA column independently | Breaks ID/value mapping | Shared permutation |
| Forgetting tails when `N` isn't divisible | Dropped rows | Range coverage tests |
| Assuming per-chunk dedup suffices | Cross-chunk duplicates double-count | Global idempotency |
| Retrying side-effecting tasks without keys | Doubles business effects | Transactions / receipts |
| Using `Float32` for large monetary sums | Loses precision | `BigInt` / decimal |
| Comparing sums without IDs | Drops/duplicates can mask each other | Multiset / per-ID equality |
| Single benchmark run including startup | Noisy/wrong conclusions | Repeated trials + warmed workers |
| Timing kernel only without merge/copy | Illusionary speedup | End-to-end benchmarks |
| Keeping padding despite memory budget breach | OOM or other regressions | Memory guardrails |
| Shadow runs executing side effects twice | Duplicate writes/events | Compute-only shadow runs |
| Letting old workers keep views past buffer reuse | Aliasing and corruption | Lease/lifetime protocols |

## 29. Practice Exercises

### Exercise 1 — Choosing Granularities

One million items; compute is hypothetically 100 ns/item and task overhead is 20 µs/task. With 1 task/item, what is total cumulative scheduling overhead ideally? With 4,000 items/task, how many tasks and cumulative overhead remain? Why is this still not an exact runtime prediction?

### Exercise 2 — Calculating Chunk Size Thresholds

With `h=10 µs/task` and `c=200 ns/item`, keep overhead/task at most 5% of compute/task. Use `g≥h/(εc)` to estimate `g`. Give two reasons further benchmarking is required.

### Exercise 3 — Static vs. Dynamic

8 workers and 8 chunks; one chunk takes 100 ms, seven take 2 ms each. Why does static assignment suffer imbalance? Will splitting the heavy chunk into smaller subchunks always help?

### Exercise 4 — True Sharing or False Sharing?

Two threads atomically update `globalCount`. Which type of sharing is this? Switching to adjacent `counts[0]` and `counts[1]`, what contention can still remain?

### Exercise 5 — Fixing Per-Worker Counters

Each worker processes 10 million records and increments `counts[workerId]` per record. Propose two solutions avoiding shared-line writes per iteration and compare memory/merge costs.

### Exercise 6 — 64-Byte Cache Lines

Assume `std::atomic<uint64_t>` takes 8 B with no padding across 8 counters. How many 64 B lines can they span if properly aligned? How does `alignas(64)` per counter change footprint? Why not pad every item?

### Exercise 7 — Atomics Don't Fix Everything

Two C++ threads write the same non-atomic `int`. Someone proposes adding `alignas(64)` to the variable. Does that fix the data race? What must be done first?

### Exercise 8 — Node.js Demo

In the `SharedArrayBuffer` example, why is `Atomics.add` used on `Int32Array`? Why is a single `adjacent vs separated` run including worker startup insufficient to prove false sharing?

### Exercise 9 — Splitting Ranges Without Dropping Tails

For `N=103`, `g=16`, list all `[begin,end)` ranges and total element count. Write an assertion catching a dropped final chunk.

### Exercise 10 — SIMD Widths

A SIMD kernel processes 8 elements/step and skips the remainder. For `N=17`, how many elements are processed and how many skipped? Which `N` values around lane width must be tested?

### Exercise 11 — Two-Column SoA

IDs `[A,B]`, amounts `[30,70]`; a thread misaligns offsets and outputs amounts `[70,30]`. Counts and sums still match. Which invariant is missing?

### Exercise 12 — Local Dedup Across Chunks

Event `E-1` appears twice in two different chunks. Each worker uses a local `Set`. Is summing local `Set` sizes accurate for unique accepted events? Name two fixes.

### Exercise 13 — Memory Tradeoff

One million counters use 8 B each. If each is padded to 64 B, from how many MiB to how many MiB does footprint grow (excluding allocator overhead)? Explain possible cache impacts.

### Exercise 14 — Profiler Question

Increasing workers from 4 to 8 leaves throughput flat, raises CPU, and spikes p99. List at least four possible causes and one isolating experiment per cause.

### Exercise 15 — Backpressure

A producer generates 100,000 tasks holding 8 KiB each for an 8-worker pool. Estimate direct payload memory if all queue simultaneously; what overheads are excluded? Propose bounds.

### Exercise 16 — Atomic Batch

A parallel transform writes to a shared destination. Worker 3 fails halfway through its range. If the API promises atomic output, what commit architecture avoids exposing partial state?

### Exercise 17 — Numeric Reduction

Parallel float summation differs in the last few bits from sequential. Is that definitely a data race? When is bit-exactness needed vs. tolerances?

### Exercise 18 — DOP Choice

A system scans 2 million entities with one addition each, and memory bandwidth already saturates at 4 cores. A team proposes 16 workers + padding every entity. Evaluate this and state what to try first.

### Exercise 19 — EPC/Metrics

8 workers process 1 million events with 2% duplicate deliveries and some invalid events. Why is `received.length===sum(localAccepted)` not a valid invariant? Propose a partitioning equation and business correctness checks.

### Exercise 20 — Decision Record

Draft a short ADR for a "dynamic chunks + per-worker local reduction" candidate: workload, correctness invariants, measurements, memory budget, maintenance cost, rollout, fallback, and re-measurement triggers.

<details>
<summary>Answer Hints</summary>

**Exercise 1.** One million tasks × 20 µs ≈ 20 seconds of cumulative overhead (real overheads may overlap). At `g=4,000` there are 250 tasks; `250 × 20 µs = 5 ms` hypothetical cumulative overhead. The formula omits concurrency, queue/worker scheduling, coherence, memory, and load imbalance.

**Exercise 2.** `g ≥ 10,000 ns / (0.05 × 200 ns) = 1,000` items/task. Must benchmark because per-item cost varies with cache/data distribution and overhead `h` is not constant across pools/hardware.

**Exercise 3.** One worker holds the 100 ms task while others finish early. If the heavy chunk is splittable, smaller subchunks spread the work; if one item is indivisible or lock-bound, splitting cannot speed up that critical section.

**Exercise 4.** Writing the exact same variable is true sharing. Switching to adjacent per-worker counters eliminates same-address sharing yet can still suffer false sharing if on the same cache line.

**Exercise 5.** Use a local variable and write one subtotal per worker; or pad hot counters onto separate lines if continuous writes are unavoidable. Local reduction cuts writes; padding inflates footprint and keeps atomic cost.

**Exercise 6.** With proper alignment and 8 B size, 8 counters fit on one 64 B line. Padding each to at least 64 B expands 8 counters to at least 512 B (~8×); across millions of records, footprint and cache misses can jump sharply.

**Exercise 7.** No. `alignas` affects placement only, creating no synchronization. Use atomics, mutexes, or exclusive ownership/happens-before per the memory model.

**Exercise 8.** `Atomics.add` provides atomic read-modify-write on a shared integer typed array. The demo includes worker startup and lacks placement control, warm-up, and sufficient samples, so re-measure with a pooled worker setup and repeated trials.

**Exercise 9.** Ranges: `[0,16),[16,32),[32,48),[48,64),[64,80),[80,96),[96,103)`. Total 103. `assertExactCoverage(103,ranges)` fails if the tail is dropped.

**Exercise 10.** Processes 16, skips 1. Test `N=0,1,7,8,9,15,16,17`; if also chunked, test chunk and lane boundaries together.

**Exercise 11.** Compare amounts by stable ID and `sourceIndex`; count, ID set, and sum are insufficient. Apply identical permutations across columns and update `ID→index` mappings.

**Exercise 12.** No. Each chunk may count `E-1` once, duplicating it in the total. Globally pre-dedup, partition by `eventId` to a single owner, or enforce durable uniqueness/idempotency in persistence.

**Exercise 13.** `8,000,000 B ≈ 7.63 MiB`; `64,000,000 B ≈ 61.04 MiB`. Roughly 8×; effective cache capacity drops and memory traffic climbs, potentially slowing the entire system.

**Exercise 14.** Hypotheses: bandwidth saturation (cut bytes / test streaming), oversubscription (shrink pool), false sharing (A/B pad/local counters), true sharing/locks (shard hot keys), imbalance (dynamic chunks), NUMA (pin/data locality), queue contention (grow chunks). Never conclude from CPU % alone.

**Exercise 15.** `100,000 × 8 KiB ≈ 800,000 KiB ≈ 781.25 MiB` payload alone, excluding Promises/closures, queue metadata, parsed objects, duplicates, and GC/native buffers. Cap max queued tasks/bytes-in-flight with producer backpressure.

**Exercise 16.** Workers write to unpublished scratch/output buffers, barrier until all succeed, then atomically swap/commit per contract; on failure, discard scratch or roll back transaction. Never return references to partial destinations.

**Exercise 17.** Not necessarily a data race; floating-point addition shifts rounding order. Require bit-exactness for deterministic replay or integer/monetary math; use tolerances when domain permits within an error budget while keeping IDs/counts exact.

**Exercise 18.** Adding workers rarely helps once bandwidth saturates. Padding every entity bloats the working set and likely worsens throughput. Cut passes/bytes, keep read-heavy data compact in SoA, try tiling, and benchmark at 4 cores first.

**Exercise 19.** Received includes replays and invalids, which do not equal unique accepted. Enforce mutually exclusive accounting `N(raw) = N(acceptedCandidates) + N(replay) + N(invalid) + N(conflict)`; post-commit reconcile unique IDs and totals per business contract without double-counting attempts.

**Exercise 20.** ADR covers baseline and workload, size/worker sweeps, count+ID+value oracle, p95/p99/throughput/CPU/peak RSS, scheduler/local-reduction design, skew and queue risks, owner/runbook, canary/sequential fallback, and triggers to re-benchmark on CPU/workload shifts.

</details>

## 30. Checklist Against Over-Splitting Tasks and False Sharing

### 30.1. Design Before Parallelizing

- [ ] Correct sequential baseline established and already fast enough on small workloads.
- [ ] Per-element work, average cost, and skew characterized.
- [ ] Granularity chosen by compute/task, not core count alone.
- [ ] Bounded worker pool and limits on queued jobs/bytes in flight.
- [ ] Worker count matches CPU quotas and shared service load.
- [ ] Never spawn new OS workers for every small item.
- [ ] Weighed static contiguous vs. dynamic scheduling by work distribution.
- [ ] Clear inputs/outputs, ownership, and mutation boundaries.

### 30.2. Layout and Cache Coherence

- [ ] Distinguished true sharing, false sharing, lock contention, and data races.
- [ ] Zero unsynchronized writes to shared regions.
- [ ] Identified hot adjacent per-worker counters/flags.
- [ ] Preferred local accumulation over shared per-item atomics.
- [ ] Padded/aligned hot writable fields only with supporting evidence.
- [ ] Verified cache-line assumptions and portability on target hardware.
- [ ] Never padded bulk arrays needlessly.
- [ ] Exclusive write regions and clear boundaries on SoA/ECS chunks.
- [ ] Buffers/views never reused while another worker still reads them.

### 30.3. Correctness

- [ ] Range partitions cover `[0,N)` without overlap and process tails.
- [ ] Counts, stable IDs, and per-ID values verified.
- [ ] Batch/dedup never double-counts across chunks.
- [ ] Reductions use contracted numeric types and order/tolerances.
- [ ] Barriers/transactions precede output publication.
- [ ] Errors/retries/cancellations use receipts or atomic rollback.
- [ ] Side-effect ordering never altered outside contract.
- [ ] Tested `N=0,1,g-1,g,g+1` and SIMD `w-1,w,w+1`.
- [ ] Included multi-worker stress tests, negative tests, and seeded fixtures.

### 30.4. Measurement and Maintenance

- [ ] Measured dispatch/queue wait separately from compute duration.
- [ ] Measured throughput, p50/p95/p99, and end-to-end latency.
- [ ] Tested across worker counts, chunk sizes, layouts, and distributions.
- [ ] Measured peak RSS, GC, and memory bandwidth where relevant.
- [ ] Compared adjacent/padded/local counters under identical workloads.
- [ ] Included warm-ups, repeated samples, and hardware/runtime metadata.
- [ ] Never inferred "false sharing" from high CPU or a single chart alone.
- [ ] Enforced correctness gates before performance comparisons.
- [ ] Documented owner, runbook, fallback, and re-benchmark triggers.
- [ ] Verified gains justify added code complexity, memory, and maintenance.

## 31. Glossary and Conclusion

- **Task granularity:** size of the work unit assigned per scheduler dispatch.
- **Fine-grained task:** task so small that overhead approaches or exceeds compute.
- **Coarse-grained task:** large task amortizing overhead well, risking load imbalance.
- **Chunk:** a range/group of items processed as one work unit.
- **Scheduler overhead:** cost of creating, queueing, dispatching, and collecting tasks.
- **Oversubscription:** creating more runnable workers than effective cores/quotas support.
- **Work stealing:** idle workers pulling tasks from busy workers' queues.
- **Load imbalance:** uneven work distribution leaving workers waiting.
- **False sharing:** cores writing logically independent data sitting on the same coherence line.
- **True sharing:** multiple workers genuinely accessing the same data/variable.
- **Data race:** conflicting memory accesses lacking valid memory-model synchronization.
- **Cache line:** block transferred/synchronized across the cache hierarchy, platform-dependent in size.
- **Cache coherence:** hardware mechanism keeping cache-line copies consistent across cores.
- **Cache-line ping-pong:** write ownership of a line bouncing between cores.
- **Padding:** inserting space between fields to alter placement; not a synchronization primitive.
- **Alignment:** constraining an object/buffer address to a byte multiple.
- **Atomic operation:** operation with memory-model atomicity, still incurring coherence traffic.
- **Per-worker accumulation:** computing locally then merging to cut hot shared writes.
- **Barrier/join:** synchronization point ensuring workers complete before reading/committing outputs.
- **Memory bandwidth:** finite data-transfer rate of the memory subsystem.
- **NUMA:** memory access latency varying by RAM bank/core proximity.
- **Backpressure:** throttling producers so queues/buffers cannot grow unboundedly.
- **SoA/AoS:** Structure of Arrays / Array of Structures, two memory layouts.
- **ECS:** Entity–Component–System, separating entities, components, and systems.
- **SIMD:** single instruction operating on multiple data lanes; not the same as OS threads.
- **Correctness gate:** required verification checks before accepting an optimization.
- **End-to-end benchmark:** timing the entire path including scheduling and merge/commit.
- **Amdahl's law:** model bounding speedup when only part of the work parallelizes.

**Conclusion:** Over-splitting work into tiny tasks and false sharing frequently appear in multi-worker data-oriented optimizations, yet must be diagnosed separately. If tasks are too small, coalesce elements into chunks with enough compute and bound pools/queues. If cores hammer distinct variables on the same cache line, prioritize **per-worker local reduction, partitioned ownership, and padding only when backed by evidence**. Whichever bottleneck you fix, never drop or duplicate data, corrupt identity, alter contracted arithmetic, or break transactions/lifetimes. Real performance is a measurable gain **past** the correctness gate, on realistic workloads, within memory, latency, and maintenance budgets.
