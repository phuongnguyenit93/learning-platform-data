# Limits of Performance Measurement When Ignoring Contention or Allocation

## 1. A Fast Benchmark Does Not Necessarily Reflect a Real System

A data structure can run very fast with a single thread, operating on data already hot in cache without allocating new objects. Yet when multiple threads access it concurrently, they may contend on locks, write to the same cache line, or wait on the allocator. When a workload creates many short-lived objects, the garbage collector can also cause sudden latency spikes.

If benchmarks ignore these factors, results easily lead to wrong decisions:

- Choosing a structure with high single-threaded throughput that collapses as worker count grows.
- Concluding that a lock-free algorithm is always faster than a lock-based one.
- Underestimating allocation costs because the benchmark reuses objects.
- Missing p99 latency spikes caused by lock convoys or garbage collection.
- Mispredicting scalability because only total runtime was measured instead of per-operation latency.

Concurrent performance measurement must accurately model thread count, data distribution, object lifecycles, and sharing patterns of the real workload.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on invariants, operations, and time/space complexity to choose the right structure. This lesson in the **Concurrent Access** chapter explains the limits of performance measurement when ignoring contention or allocation.

After this lesson, you will be able to:

1. Distinguish throughput, latency, and scalability.
2. Identify lock contention, lock convoys, and false sharing.
3. Explain how allocators, object lifetimes, and garbage collection affect results.
4. Understand queueing, Amdahl's Law, and Little's Law in benchmarks.
5. Design benchmarks that vary concurrency, contention, and allocation rates.
6. Analyze why single-threaded results fail to predict multi-threaded performance.
7. Report results alongside p50/p95/p99, CPU, memory, and allocation metrics.

## 2. Metrics to Measure

No single number describes performance completely.

### 2.1. Throughput

Throughput is the number of operations completed per unit of time:

\[
Throughput=\frac{\text{completed operations}}{\text{elapsed time}}.
\]

For example, a system completing 12 million operations in 4 seconds has an average throughput of 3 million operations/second.

Throughput shows overall processing capacity, but does not tell how long an individual request had to wait.

### 2.2. Latency

Latency is the time from when an operation is submitted until it completes. Measure its distribution, not just the mean:

- `p50`: half of the operations finish faster than or equal to this value.
- `p95`: 95% of operations finish faster than or equal to this value.
- `p99`: 99% of operations finish faster than or equal to this value.
- Maximum: the largest latency observed during the measurement window.

A benchmark with high throughput yet a massive p99 may be unsuitable for interactive services.

### 2.3. Scalability

Scalability describes how throughput and latency change as resources, such as worker counts or CPU cores, increase.

Speedup at `p` workers:

\[
Speedup(p)=\frac{Throughput(p)}{Throughput(1)}.
\]

Efficiency:

\[
Efficiency(p)=\frac{Speedup(p)}{p}.
\]

If scaling from 1 to 8 workers only doubles throughput, speedup is 2 and efficiency is 25%. Parallel work is failing to utilize resources fully due to contention, sequential portions, or other bottlenecks.

## 3. Why Are Single-Threaded Benchmarks Misleading?

Single-threaded benchmarks typically lack:

- Two workers contending for one lock.
- Multiple cores writing nearby data concurrently.
- Wait queues for critical sections.
- Memory contention and cache coherence traffic.
- Allocator contention when multiple workers create objects.
- Stop-the-world or concurrent GC running under load.

A hash table may run very fast with one writer. Yet if every worker updates the same bucket or counter, locks and cache lines can become bottlenecks.

Similarly, a linked list has `O(1)` node allocation complexity algorithmically, yet allocator overhead, cache misses, and node reclamation can outweigh pointer manipulation.

### 3.1. Complexity Is Not a Benchmark

Big-O describes growth with input size, not fully capturing:

- Cache miss counts.
- Lock wait counts.
- Bytes allocated.
- Synchronization overhead.
- Garbage collection cost.
- Spatial dispersion of memory accesses.

Two structures can both have `O(1)` operations yet behave dramatically differently under concurrency.

## 4. Lock Contention

Locks protect invariants when multiple workers access mutable state concurrently. Yet if many workers need the same lock, only one worker can enter the critical section at a time.

~~~text
Worker A ----\
Worker B -----+----> [ shared lock ] ----> critical section
Worker C -----+          |
Worker D ----/           +-- only one worker passes at a time
~~~

### 4.1. How Does Contention Grow?

As worker count increases:

1. Multiple workers request the lock simultaneously.
2. One worker enters the critical section.
3. Remaining workers wait or spin.
4. When the lock is released, other workers compete for ownership.
5. Wait time can exceed the time spent executing the operation itself.

If critical sections are long or a lock covers many operations, wait queues grow rapidly.

### 4.2. A Single Global Lock

For example, a hash table uses one mutex protecting the entire map. Operations on different keys still queue through the same lock. Throughput may barely increase as workers are added.

### 4.3. Fine-Grained Locking

Locks can be split by bucket, shard, or node so workers in independent regions do not block one another. However, more locks complicate:

- Multi-lock acquisition ordering.
- Deadlock avoidance.
- Memory overhead.
- Rebalancing or resizing.
- Whole-structure snapshots.

Fine-grained locking helps only when the workload genuinely spreads across independent regions.

## 5. Lock Convoys and Wait Time

A lock convoy occurs when multiple workers queue behind the same lock. If the lock holder is preempted, hits a page fault, or performs a slow operation, waiting workers behind it are also delayed.

~~~text
Time ---->

Lock owner:  [---------- long critical section ----------]
Worker B:    [wait................................][run]
Worker C:    [wait....................................][run]
Worker D:    [wait........................................][run]
~~~

A single long lock hold can produce numerous latency outliers even when normal code paths are fast.

### 5.1. Common Causes

- Critical sections doing I/O or calling callbacks.
- The lock owner being preempted by the scheduler.
- A resize/rebalance operation doing heavier work than normal.
- A worker holding multiple locks while waiting on another.
- Priority inversion: a high-priority worker waits on a low-priority worker holding a lock.

### 5.2. How to Detect

Measure:

- Lock wait time.
- Lock hold time.
- Lock contention counts.
- Context switch counts.
- Operation p95/p99 latencies.

Do not measure only total benchmark runtime. A lock may have a low average hold time while a few long holds spike p99 sharply.

## 6. False Sharing and Cache Coherence

CPU caches generally transfer data in cache lines, usually larger than a single variable. Two workers can update two distinct variables that happen to reside on the same cache line.

When one core writes to a cache line, the coherence protocol must invalidate copies on other cores or transfer ownership. Cores repeatedly competing to write to the same line can tank throughput even with zero logical data races.

~~~text
One cache line:
+----------------------+----------------------+
| Worker A's counter   | Worker B's counter   |
+----------------------+----------------------+
       Core A                  Core B
          \                    /
           +-- both write to same cache line --+
~~~

This is **false sharing**: two logically independent variables sharing a physical cache line.

### 6.1. Difference from Lock Contention

- Lock contention: workers wait for permission to enter a locked region.
- False sharing: workers run in parallel, yet cache lines bounce ownership back and forth.

Both phenomena can occur together, though diagnosis and remedies differ.

### 6.2. How to Reduce False Sharing

- Pad or align counters to separate cache lines.
- Use per-thread counters and merge after the benchmark.
- Avoid multiple workers writing adjacent fields in an array of structs.
- Use layouts such as struct-of-arrays when workloads access per-field.

Padding increases memory usage and may be unnecessary if a cache line is not contended. Confirm with profilers or cache-coherence counters before altering layouts.

## 7. Contention Does Not Come Only from Locks

Even lock-free or wait-free structures can experience resource contention:

- Atomic compare-and-swap on the same variable.
- Continuously written cache lines.
- Shared memory bandwidth.
- Allocator locks or central free lists.
- Hot queues or hot buckets.
- NUMA remote memory accesses.

Lock-free describes algorithmic progress under certain assumptions; it does not mean zero contention or that every thread finishes within bounded wall-clock time.

## 8. Memory Allocation Costs

An operation may have `O(1)` algorithmic complexity yet allocate a new object on every call. Total cost depends on bytes allocated and object lifetimes.

Example:

~~~python
def allocate_per_operation(count):
    total = 0
    for i in range(count):
        node = {"key": i, "value": i * 2}
        total += node["value"]
    return total


def reuse_one_buffer(count):
    record = {"key": 0, "value": 0}
    total = 0
    for i in range(count):
        record["key"] = i
        record["value"] = i * 2
        total += record["value"]
    return total
~~~

Both functions compute the same sum yet have different allocation patterns. The first creates `count` dictionaries; the second reuses one dictionary. Benchmarks using only the second fail to reflect workloads that allocate new nodes.

## 9. Allocator Contention

An allocator assigns and reclaims memory regions. Many runtimes use thread-local allocation buffers or arenas to minimize synchronization, yet when local buffers fill or shared free lists are touched, workers can contend on allocator metadata.

Contributing factors:

- Object size.
- Number of objects created per second.
- Short-lived vs. long-lived lifetimes.
- Size distribution.
- Number of threads/arenas.
- Free and reuse frequency.
- Fragmentation and peak live set.

A benchmark reusing objects can hide allocator overhead. Conversely, a benchmark allocating millions of objects without ever freeing them creates unrealistic memory pressure unlike production.

### 9.1. Allocation Rate vs. Live Set

- **Allocation rate:** new bytes allocated per unit of time.
- **Live set:** volume of objects still referenced at a point in time.
- **Peak memory:** highest memory footprint observed during the measurement window.
- **Retained memory:** memory kept alive because objects remain referenced.

High allocation rate does not always mean a large live set. A workload producing many short-lived objects has a high allocation rate yet a small live set; a workload holding a large cache may have a low allocation rate yet a huge live set.

## 10. Garbage Collection and Tail Latency

In garbage-collected runtimes, unreachable objects are reclaimed later. Collection consumes CPU and can pause part or all of the application depending on the runtime/collector.

Observable effects:

- Throughput drops while the collector runs.
- p99 latency rises due to pauses or CPU competition.
- Allocation bursts trigger frequent collections.
- Long-lived objects get promoted to older generations/regions.
- Fragmentation increases memory pressure.

Not all runtimes use stop-the-world collectors; concurrent/parallel collectors still consume CPU and memory bandwidth. Understand the specific collector rather than assuming every GC behaves identically.

### 10.1. Why Measuring Averages Is Insufficient

Suppose 99 operations take 1 ms and one operation takes 100 ms. The mean is nearly 1.99 ms, while p99 can reach 100 ms depending on percentile rules and sample size. A handful of long pauses barely dent average throughput yet severely hurt request experience.

### 10.2. Measuring GC

Collect:

- Collection durations and counts.
- Pause durations and concurrent GC CPU.
- Bytes allocated per operation.
- Object counts by type/size if supported by the runtime.
- Heap size before and after collection.
- p95/p99 latencies correlated with GC timestamps.

## 11. Object Pooling: A Conditional Optimization

An object pool retains pre-allocated objects for reuse instead of allocating a fresh object each time. It can lower allocator work and GC pressure in workloads that frequently create and destroy objects.

However, pooling also carries costs:

- Pools require synchronization when multiple workers borrow/return objects.
- Pools can hold objects longer than needed, inflating the live set.
- Objects must be reset cleanly; stale state can leak into subsequent uses.
- Pools can retain objects no longer suited to current workload sizes.
- A global pool can become a new contention hot spot.

### 11.1. When Does Pooling Help?

- Objects have significant initialization cost.
- Object sizes are relatively stable.
- Reuse frequency is high.
- Pools can be sharded per worker or shard.
- Resetting objects is simple and tested.

### 11.2. When Should You Avoid Pooling?

- Small objects where the allocator is already fast.
- Long-lived objects rarely reused.
- Pools retain excessive memory.
- Object reset is complex or error-prone with missed fields.
- Pool contention exceeds original allocation cost.

Benchmarks should compare at least three cases: fresh allocation, a shared pool, and per-worker pools. Measure throughput, allocation rate, live set, and p99 latency.

## 12. Queueing: Why Wait Times Spike Rapidly

When request rates approach or exceed a resource's service capacity, queues can grow quickly. That resource might be a lock, allocator, queue, disk, or processing core.

Little's Law:

\[
L=\lambda W
\]

Where:

- `L`: average number of requests in the system (being processed or waiting).
- \(\lambda\): average throughput, requests/second.
- `W`: average time a request spends in the system.

For example, a system handling 2,000 requests/second where each request stays in the system 10 ms on average:

\[
L=2000\times0.010=20
\]

On average, 20 requests are either processing or waiting.

Little's Law is a steady-state average relationship; it does not predict p99 or latency distributions on its own.

### 12.1. Utilization and Wait Time

When a server/resource nears saturation, even a minor burst can build a long queue. With a lock, the critical section is the server; waiting workers are queued customers. As utilization approaches 100%, wait times typically soar.

### 12.2. Open-Loop vs. Closed-Loop Benchmarks

- **Closed-loop:** a worker sends the next request only after the previous request finishes. When the system slows, the send rate drops automatically.
- **Open-loop:** a generator sends on a fixed schedule, independent of response latency. When the system slows, requests accumulate.

Closed-loop tests can mask overload because as latency rises, the load generator inadvertently reduces offered load. Open-loop exposes queue buildup clearly, though queues must be bounded and late/dropped requests measured.

### 12.3. Coordinated Omission

If a benchmark sends a new request only after the prior request completes, a long pause stops the benchmark from generating requests that would have arrived during the pause. The latency histogram thus misses part of the delay real clients would suffer. This is **coordinated omission**.

To avoid it:

- Use scheduled send times in open-loop tests.
- Record both intended send time and completion time.
- Report queueing delay and dropped/late requests.
- Do not rely solely on closed-loop latency histograms.

## 13. Amdahl's Law and Scaling Limits

If a fraction `s` of a workload must execute sequentially, the remaining part can parallelize ideally. Maximum speedup with `p` workers:

\[
Speedup(p)=\frac{1}{s+\frac{1-s}{p}}.
\]

As `p` approaches infinity:

\[
Speedup_{max}=\frac{1}{s}.
\]

For example, if 10% of the runtime is sequential due to updating a global counter or acquiring a shared lock, ideal maximum speedup is capped at 10x even with infinite workers.

In practice, contention, scheduling, cache coherence, allocators, and GC push real speedup below the ideal Amdahl model.

### 13.1. Locks as Hidden Sequential Portions

If every worker must pass through a critical section protecting a queue head, overall system throughput is bounded by how fast that critical section executes. Adding workers merely grows the waiting line.

### 13.2. Sharding

Partitioning data into `S` shards with separate locks can shrink the sequential portion if keys distribute evenly. Yet if one hot key draws most traffic, that shard still saturates. Benchmarks must preserve realistic key distribution skew.

## 14. Designing Controlled Concurrency Benchmarks

A good benchmark varies one factor at a time to pinpoint performance causes.

### 14.1. Test Matrix

| Axis | Levels to test |
| --- | --- |
| Worker count | 1, 2, 4, 8, 16, 32 or per core count |
| Contention | Unshared, sharded, single global lock |
| Key distribution | Uniform, Zipf/skewed, single hot key |
| Allocation | Zero allocation, short-lived allocations, long-lived retention |
| Data size | Fits in L1/L2/L3, fits in RAM, exceeds RAM if I/O involved |
| Operation mix | 100% read, 100% write, mixed |
| Critical section | Short, medium, with auxiliary operations |
| Runtime | Warm-up, steady state, GC/cleanup phase |

You do not need to run every combination if the space is huge. Pick a deliberate matrix and record the hypothesis for each test.

### 14.2. Baselines

Measure incrementally:

1. Single worker, no locks.
2. Single worker, with locks.
3. Multiple workers, per-worker private data.
4. Multiple workers, sharded data.
5. Multiple workers, single shared region.
6. The cases above with allocation enabled/disabled or varied.

Baselines isolate the costs of locking, sharing, and allocation.

### 14.3. Keeping the Workload Stable

- Use identical operation counts or measurement durations.
- Keep key distributions and read/write ratios consistent.
- Warm up the runtime/JIT before sampling.
- Exclude setup, thread creation, and teardown from the steady-state measurement window.
- Use barriers so workers start at roughly the same time.
- Measure elapsed time with a monotonic clock.
- Run multiple trials and report medians alongside percentiles.
- Keep logging and console output off the critical path.

## 15. Benchmark Example and Python GIL Caveat

Python can demonstrate lock and allocation effects, yet standard CPython has a Global Interpreter Lock (GIL): multiple Python threads executing CPU-bound bytecode do not run simultaneously across multiple cores. Thus, the example below illustrates thread/lock overhead and I/O waiting, not multi-core CPU-bound scalability.

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Lock, Barrier
from time import perf_counter


def run_shared_counter(workers, operations_per_worker):
    counter = 0
    lock = Lock()
    barrier = Barrier(workers + 1)

    def worker():
        nonlocal counter
        barrier.wait()
        for _ in range(operations_per_worker):
            with lock:
                counter += 1

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker) for _ in range(workers)]
        # Main thread releases workers only after all tasks are submitted.
        start = perf_counter()
        barrier.wait()
        for future in futures:
            future.result()
    elapsed = perf_counter() - start

    expected = workers * operations_per_worker
    assert counter == expected
    return expected / elapsed
~~~

### 15.1. Usage

~~~python
for workers in (1, 2, 4, 8):
    throughput = run_shared_counter(
        workers=workers,
        operations_per_worker=100_000,
    )
    print(workers, throughput)
~~~

Results depend on CPU, Python build, scheduler, and runtime. Do not generalize a single run into a universal rule. For genuinely CPU-bound benchmarks, use multiprocessing or native extensions releasing the GIL; when doing so, account for IPC, process startup, and data-sharing costs.

This example returns only throughput and uses a barrier to exclude most executor/task creation time from the measurement window. It does not measure per-increment latency, does not pin CPU affinity, and remains affected by the GIL/scheduler. Comparing production structures requires a dedicated benchmark harness and multiple runs.

### 15.2. Allocation Benchmark

~~~python
def allocate_objects(count):
    result = 0
    for i in range(count):
        item = [i, i + 1, i + 2]
        result += item[1]
    return result


def reuse_object(count):
    item = [0, 0, 0]
    result = 0
    for i in range(count):
        item[0] = i
        item[1] = i + 1
        item[2] = i + 2
        result += item[1]
    return result
~~~

These two functions illustrate allocation differences. They do not replace specialized allocator benchmarks: compilers/runtimes may optimize differently, object lifetimes must match real workloads, and allocation bytes plus GC events should be measured.

## 16. Measuring Latency Properly

Measuring per-operation latency introduces overhead itself. Calling clocks, capturing timestamps, and appending to a list on every operation consumes CPU and causes allocations.

### 16.1. Using Histograms

Instead of storing a timestamp object per request, benchmarks can:

- Use histograms with latency buckets.
- Sample a fraction of operations if measurement overhead is too high.
- Keep per-worker histograms and merge afterward.
- Record completed requests and dropped requests.

When sampling, report the sampling rate and percentile calculation method. Never record only latencies of successful requests while discarding timed-out requests.

### 16.2. Monotonic Clocks

Measure elapsed time with a monotonic clock, never a wall clock that can jump due to NTP or system time changes. In Python, `perf_counter()` is appropriate for short intervals.

### 16.3. Keep Instrumentation Outside Critical Sections

Logging, allocating measurement objects, or updating a global histogram inside a lock worsens lock contention. Use per-thread counters/histograms and aggregate outside the measurement window.

### 16.4. Percentiles Need Sufficient Samples

A p99 from 100 samples depends on a single tail sample and is unstable. Collect enough samples to characterize tail latency; the required sample count depends on stability and SLA goals. Report sample counts, measurement duration, and percentile methodology.

## 17. Cache Locality and NUMA

Contiguous arrays exploit spatial locality well: a single cache line holds multiple consecutive elements. Linked lists must pointer-chase across scattered nodes, causing cache misses and TLB misses.

In NUMA environments, RAM is divided into nodes close to different CPU sockets. Workers accessing memory on a remote node can experience different latency and bandwidth than local memory.

### 17.1. First-Touch Placement

Some systems allocate physical pages near the first CPU that touches them. If one thread initializes all data and workers on other sockets access it, benchmarks may unintentionally measure remote NUMA access.

### 17.2. Controlling for Locality

- Record CPU topology and NUMA nodes.
- Use CPU affinity when benchmark reproducibility requires it.
- Initialize data per worker/node if production workloads do so.
- Compare local vs. remote access.
- Measure memory bandwidth and cache/TLB misses if profiler tools support it.

Do not pin threads or alter NUMA policies purely to make benchmark numbers look prettier. Configurations must mirror real deployments.

## 18. Data Structures and Allocation Patterns

The same logical operation can carry very different costs depending on the structure:

| Structure | Allocation pattern | Concurrency risks |
| --- | --- | --- |
| Dynamic array | Large allocation on resize; append typically amortized `O(1)` | Resize requires coordination; multiple writers to same array must synchronize |
| Linked list | Typically allocates a node per insert | Allocator pressure, pointer chasing, locks on head/tail |
| Hash table | Bucket array and resizes; collision nodes per implementation | Hot buckets, resize pauses, lock striping, false sharing |
| Binary heap | Array-backed; resizes when exceeding capacity | Multiple workers pushing/popping contend on root/array |
| Queue | Ring buffer can preallocate; linked queue allocates nodes | Head/tail contention, producer/consumer coordination |
| Tree | Node allocation on insert/split | Lock coupling, rebalancing, allocator, cache locality |

### 18.1. Example: Array-Backed Queue vs. Linked Queue

A fixed-capacity ring buffer avoids allocating a node per enqueue. When full, it must block, reject, or grow per policy.

A linked queue grows dynamically, yet each enqueue may allocate a node and update `tail`. Multiple producers can contend on both the `tail` pointer and the allocator.

One cannot conclude a ring buffer is always faster: capacity, backpressure, false sharing at head/tail, and burst workloads all matter.

### 18.2. Preallocation Can Mask Problems

If production frequently resizes yet the benchmark preallocates a huge array upfront, results ignore resize pauses, data copying, and peak memory. Conversely, if production preallocates, a benchmark forcing constant resizing is unrepresentative as well.

## 19. Atomic and Lock-Free Structures

Atomic operations update variables atomically, yet are not free. Multiple workers executing CAS on the same memory location can cause cache-line ping-pong.

### 19.1. CAS Retry Loops

~~~text
repeat:
    old = atomic_load(counter)
    new = old + 1
until compare_exchange(counter, old, new) succeeds
~~~

When many workers increment the counter concurrently, many CAS attempts fail because the value changes between load and compare-exchange. Workers must retry; retry counts grow with contention.

### 19.2. Lock-Free Does Not Mean Wait-Free

- **Lock-free:** the system guarantees some operations continue completing in globally finite steps; an individual thread can still retry for a long time.
- **Wait-free:** every operation finishes in a bounded number of steps per thread.
- **Obstruction-free:** a thread running alone long enough can finish.

These progress guarantees do not directly state throughput, latency, or inter-thread fairness.

### 19.3. Memory Reclamation

Lock-free linked structures must also handle nodes removed while another thread still reads them. Reclaiming too early causes use-after-free; retaining too long inflates memory. Hazard pointers, epoch-based reclamation, and reference counting are ways to manage lifecycles.

Benchmarks must measure reclamation costs and retained memory, not just CAS execution time.

## 20. Reading Benchmark Results

Suppose we measure:

| Workers | Throughput (M ops/s) | p50 (µs) | p99 (µs) |
| ---: | ---: | ---: | ---: |
| 1 | 2.0 | 0.4 | 0.8 |
| 2 | 3.5 | 0.5 | 1.4 |
| 4 | 4.0 | 0.8 | 5.0 |
| 8 | 4.1 | 1.2 | 18.0 |

These are hypothetical numbers for practicing result interpretation:

- Throughput rises rapidly from 1 to 4 workers.
- From 4 to 8 workers, throughput barely grows.
- p99 climbs steeply even as throughput stalls.

A reasonable conclusion is that the system is nearing saturation or suffering contention/queueing. This table alone does not distinguish whether the cause is locks, the allocator, or memory bandwidth; lock waits, allocation rates, GC pauses, and hardware counters are also needed.

### 20.1. Do Not Pick by Peak Throughput Alone

If the SLA requires p99 below 5 µs, the 8-worker configuration fails despite having the highest throughput. If the goal is batch throughput and high latency is acceptable, that configuration may still be useful.

### 20.2. Throughput Dropping When Adding Workers

If throughput drops as workers increase, possible causes include:

- Lock convoys or CAS retries.
- Cache-line ping-pong.
- Excessive context switching.
- Allocator/GC contention.
- Remote NUMA access.
- Saturated memory bandwidth.
- Oversubscription relative to core count.

Measure further before swapping algorithms.

## 21. Step-by-Step Benchmark Process

1. **Define operations:** enqueue/dequeue, lookup/update, insert/delete, or traversal?
2. **Define data:** size, key distribution, hot keys, object sizes, and lifetimes.
3. **Define concurrency:** worker counts, producers/consumers, and sharing ratios.
4. **Define SLAs:** target throughput and p95/p99 latency.
5. **Create single-threaded baseline:** establish zero-contention cost.
6. **Scale workers:** measure scaling from 1 up to core count and oversubscription levels.
7. **Isolate contention:** private data, sharded data, shared data.
8. **Isolate allocation:** reuse, preallocate, allocate/free per workload.
9. **Measure GC and memory:** allocation rate, live set, peak memory, collection pauses.
10. **Measure hardware/runtime:** CPU utilization, context switches, cache misses, memory bandwidth, and NUMA.
11. **Run steady state:** long enough for GC, resizing, and background cleanup to occur.
12. **Run bursts and recovery:** observe queue drain, GC catch-up, or allocator pressure.
13. **Repeat:** warm-up, multiple trials, and report percentiles.
14. **Verify correctness:** confirm results and absence of lost updates/data races.

## 22. Mini Project: Concurrent Queue Benchmark

**Context:** A service receives jobs from multiple producers and processes them with multiple consumers. It must pick between a lock-based queue, sharded queue, or ring buffer.

### 22.1. Variants

- Queue with one lock protecting head/tail.
- Queue sharded by producer or key.
- Fixed-capacity ring buffer.
- Linked queue allocating a node per enqueue.

### 22.2. Workloads

Run combinations:

1. 1 producer / 1 consumer.
2. N producers / 1 consumer.
3. 1 producer / N consumers.
4. N producers / N consumers.
5. Steady load and bursty load.
6. Small payloads and large payloads.
7. Nearly empty queue and frequently full queue.

### 22.3. Metrics

- Enqueue/dequeue throughput.
- p50/p95/p99 wait times.
- Lock wait and lock hold durations.
- Allocation bytes/op and GC pauses.
- Average and maximum queue depth.
- Dropped/rejected/backpressure counts.
- CPU utilization and context switches.

### 22.4. Completion Criteria

The project succeeds when it identifies the throughput saturation point, explains contention or allocation causes with metrics, and selects a queue matching SLAs rather than relying on single-worker results.

## 23. Practice Exercises and Hints

### Exercise 1 — Throughput

A benchmark completes 6 million operations in 2 seconds. What is the throughput?

**Hint:** 3 million operations/second.

### Exercise 2 — Latency Percentiles

What does p99 indicate?

**Hint:** 99% of samples have latency less than or equal to the p99 value per the percentile convention.

### Exercise 3 — Scalability

Throughput doubles when scaling from 1 to 4 workers. What is the speedup?

**Hint:** 2; efficiency is 50%.

### Exercise 4 — Lock Contention

Why can a global mutex limit throughput?

**Hint:** Only one worker can enter the critical section at a time.

### Exercise 5 — Lock Convoy

What happens if the lock owner is preempted while holding the lock?

**Hint:** Waiting workers behind it are further delayed.

### Exercise 6 — False Sharing

Why can two independent counters on the same cache line slow each other down?

**Hint:** Cache coherence must transfer cache-line ownership between cores.

### Exercise 7 — Lock-Free

Does lock-free guarantee every thread finishes in a bounded number of steps?

**Hint:** No; that is wait-free.

### Exercise 8 — Allocation Rate

How does allocation rate differ from live set?

**Hint:** Allocation rate is bytes created over time; live set is currently reachable objects.

### Exercise 9 — Object Pooling

Why can a global pool become a bottleneck?

**Hint:** Multiple workers must synchronize when borrowing/returning objects.

### Exercise 10 — Garbage Collection

Why can GC raise p99 even if the mean barely changes?

**Hint:** A few pauses or CPU contention create outliers.

### Exercise 11 — Little's Law

Throughput is 500 requests/s, and average time in the system is 20 ms. What is the average number of requests `L`?

**Hint:** `L = 500 × 0.02 = 10`.

### Exercise 12 — Amdahl

If 25% of a workload is sequential, what is the ideal maximum speedup?

**Hint:** `1 / 0.25 = 4x`.

### Exercise 13 — Open-Loop

Why does open-loop expose overload more clearly than closed-loop?

**Hint:** Offered load does not automatically slow down when responses slow down.

### Exercise 14 — Coordinated Omission

What can a benchmark miss if it sends the next request only after the previous request finishes?

**Hint:** Requests that would have been sent while the system was paused.

### Exercise 15 — Python GIL

Why does `ThreadPoolExecutor` in CPython not prove linear multi-core scaling for CPU-bound code?

**Hint:** The GIL limits concurrent execution of Python bytecode across multiple cores.

### Exercise 16 — Cache Locality

Why do arrays usually have better locality than linked lists?

**Hint:** Consecutive elements lie adjacent in memory.

### Exercise 17 — Preallocation

What costs might a benchmark that preallocates an entire array overlook?

**Hint:** Resizing, copying data, and peak memory when growing capacity.

### Exercise 18 — Queue Depth

What does continuously growing queue depth while throughput stays flat indicate?

**Hint:** Arrival rate exceeds service rate, or the system cannot keep up with load.

### Exercise 19 — NUMA

Which metrics can remote NUMA access affect?

**Hint:** Memory latency and bandwidth.

### Exercise 20 — Reading Benchmarks

Throughput barely grows from 4 to 8 workers while p99 spikes sharply. What should be inspected?

**Hint:** Lock waits, queue depth, allocator/GC, cache coherence, and memory bandwidth.

## 24. Checklist and Summary

Before trusting concurrent benchmark results, check:

1. **Workload:** do operations and data distributions match production?
2. **Concurrency:** were multiple worker counts and oversubscription tested?
3. **Sharing:** is data private, sharded, or shared?
4. **Contention:** were lock wait, hold time, and CAS retries measured?
5. **False sharing:** do workers write to the same cache line?
6. **Allocation:** what are bytes/op and allocation rate?
7. **Lifetime:** do live set and retained memory match reality?
8. **GC:** collection counts, pauses, and concurrent CPU?
9. **Queueing:** queue depth, offered load, and service rate?
10. **Latency:** were p50/p95/p99 and sample counts reported?
11. **Load model:** open-loop or closed-loop; is there coordinated omission?
12. **Warm-up:** were setup/JIT/warm-up excluded from steady-state?
13. **Runtime:** which GIL, allocator, and collector are running?
14. **Hardware:** core topology, caches, NUMA, and memory bandwidth?
15. **Instrumentation:** do measurement tools introduce contention/allocations?
16. **Correctness:** are results free of lost updates and data races?
17. **Sustained load:** did the run last long enough for resizing, GC, and cleanup?
18. **Reproducibility:** were runs repeated and configurations documented?

### Key Points to Remember

- Big-O does not capture lock waits, cache coherence, allocators, or GC.
- Throughput and latency are separate metrics; inspect p95/p99 as well.
- Lock contention and lock convoys stall workers; false sharing bounces cache lines across cores.
- Lock-free can still suffer contention, CAS retries, and reclamation overhead.
- Allocation rate differs from live set; pooling can cut allocations while raising memory retention or contention.
- Queueing grows sharply as resources near saturation; Little's Law relates request count, throughput, and time in the system.
- Amdahl's Law shows sequential fractions cap speedup.
- Open-loop exposes overload; closed-loop can hide coordinated omission.
- Arrays, linked lists, hash tables, trees, and queues have distinct allocation/locality profiles.
- Benchmarks must model real concurrency, contention, object lifetimes, and workloads.

**Conclusion:** A benchmark that ignores contention or allocation measures only an idealized slice of the system. Multiple workers can turn locks, atomics, cache lines, and allocators into bottlenecks; short-lived objects can create GC pressure and raise p99 even while average throughput stays high. To choose the right data structure, measure under realistic concurrent load, separate private/sharded/shared access, track allocations and live sets, use open-loop when evaluating overload, and report throughput, queue depth, and percentile latencies together. Benchmark results are meaningful only when the workload and test environment mirror how the structure will actually be used.
