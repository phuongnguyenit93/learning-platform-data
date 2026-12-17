# Bounding memory of concurrent tasks

## Why is bounding each task alone not enough?

A task may use an acceptable amount of heap when running in isolation, yet multiple tasks running concurrently can cause the heap to climb rapidly and force the garbage collector (GC) to work much harder. If each request holds its own input, intermediate objects, results, buffers, and context, total memory scales with the number of active tasks. Queues can also hold payloads and references for unprocessed tasks.

For example, a file-processing task might need 12 MiB for input data, 18 MiB for intermediate objects, and 10 MiB for results. If 20 tasks run simultaneously, live concurrent memory can reach hundreds of MiB, before even counting shared caches, thread stacks, direct buffers, metaspace, and other processes inside the container. Adding workers to raise throughput can make the application hit the heap limit or container memory limit before CPU is used effectively.

Therefore, memory must be managed by **per-task budgets and total budgets across running tasks**. Applications must estimate memory demand, accept additional work only when budget remains, bound queues, release reservations promptly, and reduce how many objects must stay alive in a single pass.

## 1. Types of memory a task can hold

Before setting limits, separate the heap from other resource types. Not every byte a task consumes resides in the Java heap.

| Component | Examples | How to manage |
|---|---|---|
| Heap input | `byte[]`, `String`, DTOs, deserialized object graphs | Bound input sizes, stream, avoid holding copies |
| Intermediate objects | Collections, maps, parse trees, transformed objects | Process in batches/chunks, controlled reuse, drop references early |
| Heap output | Result lists, response objects, serialization buffers | Bound result count, paginate, stream output |
| Shared heap | Caches, metadata, configuration, dictionaries | Separate budget, size limits, and eviction |
| Thread stacks | Platform thread stacks and related execution areas | Bound platform thread count; tune stack size appropriately |
| Direct/off-heap | Direct `ByteBuffer`, native allocations, memory mappings | Bound pools/buffers and track native memory |
| JVM native | Metaspace, code cache, GC structures, compiler/runtime | Monitor JVM and reserve off-heap headroom |
| Other process memory | Agents, sidecars, or auxiliary processes in the cgroup | Include in the corresponding container budget |

A heap limit does not automatically bound direct memory, thread stacks, or memory mappings. Conversely, a container memory limit spans broader scope than the heap and can encompass multiple memory types as well as processes sharing the same cgroup.

### 1.1. Allocated memory and live memory are not the same

A task may allocate 100 MiB of objects in total across its run yet hold at most 20 MiB at once if old objects are reclaimed by GC after each batch. Conversely, a task allocating only 30 MiB that retains its entire object graph until completion can produce a 30 MiB live set for a long duration.

When setting concurrency limits, pay special attention to **peak live memory**: the memory of a task that stays reachable and can coexist with other tasks at a single point in time. Allocation rate still matters because rapid allocation raises GC pressure, yet total allocated bytes cannot directly substitute for the heap reserved concurrently.

### 1.2. Distinguishing memory budget from `-Xmx`

`-Xmx` sets the maximum limit for the Java heap. It is not a budget dedicated exclusively to tasks. Part of the heap is already occupied by caches, singletons, sessions, and other requests. Therefore, you cannot divide `-Xmx` by average task size and treat the result as safe concurrency.

Task budgets must be calculated after reserving space for the baseline live set and safety margins. At the same time, the container needs headroom for non-heap/native memory and other processes.

## 2. Budgeting memory for the application and container

A simple budgeting model can start from these quantities:

- `C`: container memory limit.
- `H_max`: JVM heap limit (`-Xmx`).
- `H_base`: baseline heap live set excluding newly admitted tasks.
- `N_peak`: reserve budget for non-heap, native, direct buffers, and JVM stacks.
- `O_peak`: budget for other processes or shared memory within the container scope.
- `S`: safety margin for load variance, GC, bursts, and estimation error.

The safe heap limit cannot exceed `-Xmx`, and the container memory budget must leave room for off-heap components:

\[
H_{safe}=\min(H_{max},\ C-N_{peak}-O_{peak}-S)
\]

Heap budget available for concurrent tasks:

\[
B_{tasks}=\max(0,\ H_{safe}-H_{base}-S_{heap})
\]

Where `S_heap` is a dedicated margin for live set fluctuations, allocation bursts, and GC. This is a planning model, not an exact JVM or kernel measurement formula. Calibrate it using actual application metrics in the deployment environment.

Illustrative example:

| Component | Hypothetical budget |
|---|---:|
| Container memory limit | 1,536 MiB |
| JVM `-Xmx` | 1,024 MiB |
| Reserved non-heap/native/direct/stacks | 220 MiB |
| Other processes and shared memory | 80 MiB |
| Container safety margin | 120 MiB |
| Baseline heap live set | 600 MiB |
| Heap safety margin | 200 MiB |

From these hypothetical figures, the maximum heap available for tasks is estimated as:

\[
B_{tasks}=\min(1024,1536-220-80-120)-300-100=224\ MiB
\]

If each task needs around 28 MiB of peak live memory, the initial limit by memory budget is:

\[
N_{memory}=\left\lfloor\frac{224}{28}\right\rfloor=8\ tasks
\]

The number 8 is only the ceiling from the memory model. Actual concurrency must also be bounded by CPU, connection pools, downstream capacity, thread pools, queues, and latency targets. If a task can spike in size, use size-based reservations or input limits instead of relying on an average value.

## 3. Estimating memory for a single task

### 3.1. Breaking down by processing stage

A pipeline may consist of reading input, parsing, transforming, business processing, and building output. Objects from each stage may coexist or be released before the next stage finishes.

| Stage | Questions to measure |
|---|---|
| Reading input | Is the entire payload kept in `byte[]` or `String`? |
| Parsing | Does the parser build an object graph larger than the input data? |
| Transformation | Are input and transformed copies held simultaneously? |
| Business logic | Which collections/maps grow with record count? Are there temporary caches? |
| Output | Are all results accumulated before sending? |
| Cleanup | After completion, are objects still retained by queues, callbacks, `ThreadLocal`, or caches? |

Wire payload size is usually smaller than post-deserialization heap size. For instance, JSON containing many keys and strings can generate many objects, wrappers, arrays, and references. The amplification factor depends on format, parser, domain structure, and JDK; never apply one fixed multiplier to every payload.

### 3.2. Estimating through measurement

Allocated bytes per task can be measured with JFR, allocation profilers, or controlled benchmarks. To estimate peak live memory, inspect post-GC heap, heap dumps, object retention, and tasks alive within the same time window.

An empirical approach:

1. Run a task with small, medium, and large inputs.
2. Record allocated bytes, peak heap, and post-GC heap.
3. Repeat across increasing concurrency levels.
4. Compare heap growth per added task against baseline.
5. Take high percentiles of actual sizes, not just the mean.
6. Leave margin for abnormal inputs and shared objects omitted from single-task tests.

Creating a heap dump for every run is unnecessary; heap dumps can be slow and memory-intensive. Use JFR or profilers to find trends first, then take heap dumps when investigating specific retention.

### 3.3. Heterogeneous task sizes

If all tasks are roughly similar in size, a simple task-count cap may suffice. If one task processes a 2 MiB image while another processes a 200 MiB file, giving every task an identical slot does not reflect actual heap demand.

When costs vary, use **weighted reservation**: each task must reserve an estimated byte amount; the scheduler admits the task only if total reservations stay within budget. Reservations may be grown when the pipeline enters a heavier stage, with an explicit policy when growth cannot be granted.

## 4. Task-count limits and byte-based limits

### 4.1. Fixed concurrency limits

Fixed concurrency limits are easy to implement: for example, at most 8 heavy tasks running at once. This works well when each task has relatively stable memory usage already measured under representative load.

The drawback is wasting resources on small tasks while still risking unsafety when tasks are larger than expected. Small tasks occupy the same slot as large ones; conversely, 8 oversized tasks can blow through the budget.

### 4.2. Weighted memory budget limits

A weighted budget controls total expected memory held by active tasks:

\[
\sum_{i=1}^{n} reservation_i \le B_{tasks}
\]

A task reserving 10 MiB consumes less budget than a task needing 80 MiB. This fits workloads with heterogeneous sizes, provided estimates are conservative enough and an absolute per-task cap exists.

### 4.3. Combining both limits

In practice, maintain all of the following:

- `maxConcurrentTasks`: task-count limit to control CPU, threads, and concurrent operations.
- `memoryBudgetBytes`: limit on total memory reservations across tasks.
- `maxTaskReservationBytes`: per-task cap to prevent one job from monopolizing nearly the whole budget.
- `queueCapacity`: limit on queued task count.
- `maxQueuedPayloadBytes`: limit on total payload held in the queue if the queue stores data on the heap.

Tasks are dispatched only when all required conditions are met. Do not accept thousands of large payloads only to wait on a semaphore at the worker; the queue itself can exhaust the heap before tasks even start.

## 5. Example implementing lease-based memory reservation

Java has no byte-weighted semaphore in the standard library. A simple reservation manager can be built. Each task reserves budget upfront; upon completion, the lease is closed to return the reserved amount.

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class MemoryBudget {
    private final long limitBytes;
    private long reservedBytes;

    MemoryBudget(long limitBytes) {
        if (limitBytes <= 0) {
            throw new IllegalArgumentException("limitBytes must be positive");
        }
        this.limitBytes = limitBytes;
    }

    synchronized Lease tryReserve(long bytes) {
        if (bytes <= 0 || bytes > limitBytes - reservedBytes) {
            return null;
        }
        reservedBytes += bytes;
        return new Lease(this, bytes);
    }

    private synchronized void release(long bytes) {
        reservedBytes -= bytes;
        if (reservedBytes < 0) {
            throw new IllegalStateException("Memory reservation underflow");
        }
    }

    synchronized long reservedBytes() {
        return reservedBytes;
    }

    static final class Lease implements AutoCloseable {
        private final MemoryBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(MemoryBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                owner.release(bytes);
            }
        }
    }
}
```

Example usage in a synchronous task:

```java
MemoryBudget budget = new MemoryBudget(224L * 1024 * 1024);
long estimatedBytes = estimateTaskMemory(request);

MemoryBudget.Lease lease = budget.tryReserve(estimatedBytes);
if (lease == null) {
    throw new OverloadedException("Insufficient memory budget to accept task");
}

try (MemoryBudget.Lease reservation = lease) {
    processInBoundedBatches(request);
}
```

`try-with-resources` guarantees the reservation is returned whether processing succeeds or throws an exception. `Lease.close()` is idempotent to prevent releasing a reservation twice. This manager tracks logical budget only; it does not measure actual heap and does not prevent the JVM from allocating past the reservation.

### 5.1. Submitting tasks to an executor

For asynchronous tasks, the reservation must be held from admission until the task truly finishes. If the executor rejects the task before accepting it, the caller must release the reservation immediately:

```java
MemoryBudget.Lease lease = budget.tryReserve(estimatedBytes);
if (lease == null) {
    rejectAsOverloaded(request);
    return;
}

try {
    executor.execute(() -> {
        try (MemoryBudget.Lease reservation = lease) {
            processInBoundedBatches(request);
        } catch (Exception e) {
            recordTaskFailure(e);
        }
    });
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    lease.close();
    rejectAsOverloaded(request);
}
```

This is a minimal example when the task is accepted by the executor and runs to completion. If the system supports canceling queued tasks, provide a cancellation hook ensuring reservations are released when tasks are purged from the queue before running. If a task is already running, do not release its reservation solely upon sending an interrupt; wait until the task genuinely stops using memory. Releasing early can let the scheduler grant budget to a new task while the old task still holds objects.

### 5.2. Growing reservations by stage

A task might start with 5 MiB yet need an extra 30 MiB when generating output. Leases can support growing reservations via a `tryGrow(delta)` operation. If budget is insufficient, the task must fall back to streaming, use smaller batches, spill temporarily to storage, or fail with a controlled overload error.

Do not let tasks hold tiny reservations while freely allocating far beyond them. When using estimates, monitor drift between reservations and measured peaks; raise margins or change processing approaches if drift occurs frequently.

## 6. Admission control and bounded queues

A memory budget protects the system only if task admission is controlled. A request can consume memory while merely waiting, before any worker starts.

### 6.1. Admission before materializing payloads

Whenever possible, check request size, quotas, and budget before reading the entire body into the heap. With HTTP uploads, Content-Length can be used when reliable, while still bounding actual bytes read because headers may be missing or inaccurate. When size is unknown, stream with byte limits and abort when exceeded.

Avoid the sequence: receive request → deserialize entire large payload → enqueue object graph → wait for memory permit. That sequence consumes heap before admission. Instead: check limits → reserve budget → read/parse via streams or batches → process → release.

### 6.2. Queues also consume memory

A queue holding 2,000 request objects can retain payloads, headers, callbacks, futures, and contexts for every request. Even with only 8 running workers, the queue can tie up substantial heap.

Recommended bounds:

- Maximum items in the queue.
- Maximum total payload bytes held in the queue.
- Maximum size for a single item.
- Maximum wait time before a job expires.
- Maximum items per tenant or job type.

If the queue holds only IDs or small metadata while payloads sit in external storage, heap cost can be lower. However, re-reading payloads requires I/O bounds and timeouts.

### 6.3. Backpressure and overload responses

When memory budget is insufficient, the system can:

- Return HTTP 429 or 503 with appropriate retry guidance.
- Move jobs into a bounded durable queue and keep only small IDs/metadata in heap.
- Signal producers to slow submission rates.
- Pause consumers until a reservation is available.
- Cancel jobs past their deadlines or droppable under business semantics.

Do not block indefinitely on a semaphore in a request thread. Long waits continue holding request objects, contexts, and other resources. Set acquisition timeouts and cap total request duration.

## 7. Reducing memory needed per task

Lowering memory per task often yields better results than merely growing the heap or cutting worker counts.

### 7.1. Streaming instead of holding entire datasets

For large inputs, read and process incrementally rather than calling `readAllBytes()` or deserializing everything into one object graph. For outputs, write incrementally to a stream or file rather than accumulating everything in a `List` or `ByteArrayOutputStream`.

Example processing a file with a fixed buffer:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

void processFile(Path path) throws java.io.IOException {
    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(path)) {
        int read;
        while ((read = input.read(buffer)) != -1) {
            processChunk(buffer, read);
        }
    }
}
```

This example uses one 64 KiB buffer and processes chunk by chunk. `processChunk` must not retain a reference to the buffer since it will be overwritten on the next read. If data must be retained asynchronously, copy the needed slice or transfer ownership of a separate buffer.

### 7.2. Small batches and dropping references early

When processing 100,000 records, split into small batches and release batch collections after committing. Do not keep the input list, transformed list, and output list alive simultaneously if data can flow through a pipeline.

```java
while (hasNextBatch()) {
    List<Record> batch = readNextBatch(500);
    List<Result> results = transform(batch);
    writeResults(results);
    // Once no references to batch/results remain, GC can reclaim them.
}
```

Do not call `System.gc()` after every batch. Design scopes and drop references; GC decides collection timing based on collector and memory pressure.

### 7.3. Avoid duplicating data

A pipeline can accidentally hold simultaneously:

- Original byte array.
- Decoded String.
- Deserialized object graph.
- Transformed collection.
- JSON output string.
- Encoded byte array.

If each copy approaches payload size, peak live memory can be many times input size. Use streaming parsers, chunked output writing, bounded buffer reuse, or in-place transformations where semantics permit.

### 7.4. Bound collections, caches, and results

Never let a task build an unbounded `HashMap` or `ArrayList` proportional to input. Enforce max records, max unique keys, max result size, and truncation/pagination rules. When business rules require large results, stream results or write to storage instead of holding everything in the heap.

## 8. Combining memory budgets with CPU, threads, and connection pools

A task typically holds multiple resources concurrently. Limiting concurrency by heap alone can still exhaust CPU or connection pools. Conversely, setting CPU limits too low can make tasks hold objects longer, increasing concurrent live bytes.

| Budget | Limit to set | Metrics to track |
|---|---|---|
| Heap per task | Reservation by peak live memory | Reservation bytes, heap live set, allocation/task |
| Total task heap | `memoryBudgetBytes` | Reserved bytes, rejected admissions, post-GC heap |
| CPU | Worker count, CPU quota, time slices | CPU time/task, throttling, runnable queue |
| Threads | Max platform threads, executor capacity | Thread count, active workers, queue depth |
| Database | Connection pool max, acquisition timeout | Active/idle/pending, acquisition latency |
| Direct/off-heap | Buffer pool capacity and max buffer size | Direct memory, buffer count/capacity |
| Queue | Capacity by items and bytes | Queue depth, queued payload bytes, oldest age |

Effective concurrency should be the minimum allowed by all budgets:

\[
N_{safe}=\min(N_{memory},N_{CPU},N_{connections},N_{threads},N_{service})
\]

This is a conceptual expression. Some limits are counts while others are rates or quotas; convert them to equivalent concurrency levels before taking the minimum.

### 8.1. Relationship between arrival rate, processing time, and live tasks

Little's Law states in steady state:

\[
L=\lambda W
\]

Where `L` is average tasks in the system, `λ` is arrival rate, and `W` is average time a task spends in the system. If each task retains an average of `M` bytes, memory held by tasks can be approximated as:

\[
H_{tasks}\approx L\times M=\lambda W M
\]

This is an average estimate; safe design must account for bursts, size percentiles, queue retention, and peak live memory. When the system overloads and `W` rises due to waiting, the number of tasks retaining data rises too, driving the heap even higher. This feedback loop can lead to higher GC pressure and worse latency.

### 8.2. Do not hold resources longer than necessary

If a task parses a file before calling a remote API, close the file before waiting on the API once required data has been read. If it queries a database and then runs long CPU work, return the connection lease to the pool before starting independent computation. Shortening resource hold times raises capacity without enlarging pools.

## 9. Observing and tuning memory budgets

Monitor both logical budgets and JVM/container metrics. Do not use a single heap metric to represent the entire memory footprint.

| Metric group | Suggested metrics | Purpose |
|---|---|---|
| Admission | Accepted/rejected, reservation bytes, reservation failures | Know whether budget is shedding load |
| Tasks | Active task count, estimated bytes/task, task duration | Compare reservations with actual lifetimes |
| Queue | Depth, queued payload bytes, oldest item age | Detect backlogs retaining heap |
| Heap | Used/committed/max, post-GC heap, live set | Track heap pressure and object retention |
| Allocation | Bytes/op, allocation rate, top allocation sites | Locate heavy object creation |
| GC | Pauses, frequency, promotion, old-gen occupancy | Detect GC pressure and abnormal promotion |
| Native/container | RSS, cgroup memory current/max, direct memory, OOM events | Cross-check heap against actual memory limits |

### 9.1. Using JFR and allocation profilers

Java Flight Recorder captures allocation events, GC events, threads, and execution durations. Allocation profiling identifies methods allocating heavily; heap dumps and dominator trees find objects kept alive by collections, caches, queues, or static references.

When comparing concurrency levels, record post-GC heap under identical load and time windows. If post-GC heap scales nearly linearly with task count, each task is retaining substantial objects. If allocation rate rises while post-GC heap stays flat, the issue is likely allocation churn and GC overhead rather than retention.

### 9.2. Calibrating reservations

Compare `estimatedBytes` against measured peak live memory. If reservations frequently sit below peaks, increase reserve factors or classify tasks by size. If reservations far exceed actual usage, reservations can be lowered to raise throughput while still verifying high percentiles and bursts.

Do not adjust budgets automatically from a single heap snapshot. GC may not have run, workload may be in a trough, and committed heap does not equal live heap. Use multiple measurement windows, representative loads, and container memory checks before changing limits.

## 10. Diagnostic example: heap climbs as concurrency increases

A file-processing service has `-Xmx` 1 GiB. Running 4 tasks, the heap is stable. When raised to 24 tasks, GC runs frequently, p99 latency spikes, and the container nears its memory limit.

Investigation workflow:

1. Measure peak live memory of one task for small, medium, and large files.
2. Check whether each task simultaneously holds byte arrays, decoded strings, object graphs, and output lists.
3. Inspect whether the queue retains payloads for unstarted tasks.
4. Measure post-GC heap across concurrency levels and check object retention.
5. Cross-check RSS/cgroup memory to see whether growth is in heap or native/off-heap.
6. Recalculate the memory budget after reserving headroom for caches, non-heap, direct buffers, stacks, and other processes.
7. Bound concurrency by byte reservations rather than worker count alone.
8. Switch file processing to streaming and small batches to lower peak live memory.
9. Bound queues by item count and total payload bytes; reject/apply backpressure when over budget.
10. Rerun mixed loads to confirm throughput, p99, GC, and container memory all stabilize.

For example, if peak live memory of a large file task is 40 MiB and task budget is 240 MiB, the memory-based limit is 6 tasks. If small tasks need only 8 MiB, a weighted budget can allow more small tasks concurrently as long as total reservations stay within 240 MiB and CPU/connection limits remain satisfied.

## 11. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Bounding only worker count | Large tasks can blow through the heap budget | Use byte-weighted reservations |
| Dividing `-Xmx` by average task size | Ignores baseline live set and task peaks | Reserve baseline, headroom, and measure percentiles |
| Bounding workers while leaving queues unbounded | Queues retain payloads and grow heap | Bound queues by items and bytes |
| Deserializing everything before admission | Heap grows before budget checks run | Admit before materialization; stream |
| Using allocated bytes instead of live memory | Wrong concurrency estimates | Measure peak live set and retention |
| Treating container memory limit as heap max | OOM even before heap is full | Leave room for native, stacks, direct, and other processes |
| Releasing reservation immediately when task is interrupted | Task may still be using objects | Release only after task genuinely stops |
| Not handling executor rejection | Reservations stay leaked while task never runs | Release on enqueue failure |
| Holding connections/locks while waiting on queues or I/O | Pools exhaust and tasks hold memory longer | Acquire near point of use, release early |
| Calling `System.gc()` after every batch | Increases pauses and lowers throughput | Manage scopes, drop references, and measure GC |
| Using one estimate for all input sizes | Large jobs breach budget | Classify sizes, weighted estimates, and max task size |

## 12. Checklist for designing concurrent task memory limits

Before deploying, answer:

1. What is the application's baseline heap live set under normal and peak load?
2. Do the container memory limit and `-Xmx` leave adequate headroom?
3. Which objects does a task hold at each stage, and what is peak live memory?
4. Can inputs be streamed or processed in batches?
5. Are any unnecessary data copies coexisting simultaneously?
6. Do byte reservations reflect actual task sizes?
7. Are task count, total reservations, max reservation/task, and queue bytes all bounded?
8. Does admission happen before deserializing/materializing payloads?
9. Do executor rejection, timeouts, cancellation, and shutdown release reservations promptly?
10. Are connections, buffers, locks, and threads released at proper chunk boundaries?
11. Are metrics recorded for reservations, queue bytes, post-GC heap, allocation rate, and cgroup memory?
12. Have load tests covered varied input sizes and burst traffic?

## Conclusion

Bounding memory for concurrent tasks must be grounded in peak live memory and the application's remaining available budget. `-Xmx` limits only the heap; container memory also encompasses non-heap, native, direct buffers, stacks, and other processes. Therefore, subtract baseline live set and headroom before determining task budgets.

Combine concurrency limits with weighted memory reservations, bounded queues, and admission control so total expected memory stays within budget. Cut peak memory via streaming, batching, and avoiding data duplication; hold reservations until tasks truly finish; monitor heap, allocations, GC, and cgroup memory for tuning. This approach sustains throughput without trading away heap and container stability.
