# CPU, Memory, and Thread Utilization in Spring Batch: Measuring Resources Properly Before Scaling

## 1. Context and Learning Objectives

In the **Metrics** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we need to measure performance to scale Spring Batch for large data workloads via **multi-threaded steps, parallel steps, partitioning**, and distributed processing models. Measuring CPU, memory, and thread utilization is a critical step in deciding whether to raise concurrency, optimize logic, shrink chunk size, or fix database/middleware bottlenecks.

A slow job whose dashboard shows `CPU = 15%` does not necessarily have abundant spare processing capacity. It could be that:

- Only a single CPU-bound thread is running on an 8-vCPU host, so the whole process shows ~12.5% normalized CPU.
- Dozens of worker threads are **WAITING** on a DB connection pool, HTTP timeout, or broker reply.
- The JVM is hitting **CPU throttling** from a container quota even while host CPU sits idle.
- Threads show `RUNNABLE` while actually blocked in native blocking I/O, not burning CPU continuously.
- Heap used looks normal while **RSS/container memory** climbs due to direct buffers, thread stacks, mmap, or native allocations.
- GC pauses fire frequently due to large chunk sizes and heavy object allocation, dragging down business throughput.
- Adding workers simply increases database contention, making `StepExecution` rollbacks and restarts more frequent.

**Goal:** Build a measurement approach with the **right scope and units**, pairing CPU/memory/thread signals with **committed throughput** and latency to pinpoint bottlenecks—and then scale with verification rather than staring at a single chart line.

After this lesson, you will be able to:

1. Distinguish **host CPU**, **container CPU**, **process CPU**, and **per-thread CPU time**.
2. Compute actual CPU cores used, quota utilization, and CPU time per successful business item.
3. Distinguish heap used/committed/max, non-heap, direct/native memory, RSS, container working set, and OOMKill.
4. Read GC pauses, allocation rate, and after-GC heap trends to tell normal peaks apart from memory leaks.
5. Distinguish `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` threads from **actually busy CPU**.
6. Measure `ThreadPoolTaskExecutor` active/pool/queue/rejection metrics alongside connection pool waiters.
7. Interpret these metrics across sequential chunks, multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking.
8. Configure Micrometer gauges, read Prometheus queries, and use JFR/thread dumps to validate hypotheses.
9. Design benchmarks, capacity guardrails, retry/restart checks, and resource tests under load.
10. Reconcile business outputs so throughput gains never mask lost data.

> **Version and scope:** Examples use Java 17+, Spring Batch **5.2.x**, Spring Framework 6, Micrometer, Spring Boot Actuator (if the app uses Boot), Prometheus, and container/Kubernetes platforms where applicable. Not every application includes Actuator or every metric named below out of the box. Prometheus series names depend on binder/exporter/version; verify against your live endpoint. Code snippets are reference configuration examples, not a full tested project.

## 2. Placing Metrics in the Right Resource Model

In a typical Spring Batch deployment:

```mermaid
flowchart TB
    S["Scheduler / JobLauncher"] --> J["JobExecution / manager step"]
    J --> E["TaskExecutor / partition handler"]
    E --> W1["Worker StepExecution 1"]
    E --> W2["Worker StepExecution 2"]
    E --> W3["Worker StepExecution N"]
    W1 --> CPU["CPU cores / cgroup quota"]
    W2 --> CPU
    W3 --> CPU
    W1 --> MEM["Heap + native memory + GC"]
    W2 --> MEM
    W3 --> MEM
    W1 --> DB[("Database / API / storage")]
    W2 --> DB
    W3 --> DB
    J --> JR[("JobRepository")]
```

**Three measurement layers that do not replace one another:**

| Layer | Question | Example metrics |
| --- | --- | --- |
| **JVM/process** | How much CPU and memory is the Java process consuming? | `process.cpu.usage`, heap, GC, process RSS |
| **Container/host** | Is the JVM constrained by quotas, memory limits, scheduler, or node pressure? | CPU throttling, container usage/limit, OOMKill |
| **Spring Batch/workers** | Which threads do business work, who is waiting, and is throughput rising? | Executor active/queue, `StepExecution` counts, reader/writer latency, committed items/s |

One process may run **multiple `JobInstance`s**, so total process CPU is not automatically isolated to one job. A container may also include sidecars; container usage does not necessarily equal JVM usage. Always define **scope** before blaming a specific step for a bottleneck.

## 3. CPU Utilization Is Not a Single Number

### 3.1. CPU Concepts

| Metric | Meaning | Common misinterpretation |
| --- | --- | --- |
| **Host CPU utilization** | Fraction of host CPU capacity in use | Host at 20% does not prove a container isn't throttled |
| **Container CPU usage** | CPU time consumed by the cgroup process group over time | Must be compared against container CPU quota/cpuset |
| **Process CPU load** | CPU ratio consumed by the JVM per API/exporter definition | May be normalized by core count, not "number of cores" |
| **CPU seconds** | Total execution CPU time across all threads | One wall-clock second can accumulate multiple CPU-seconds |
| **Per-thread CPU time** | User + system CPU per platform thread (where supported) | A `RUNNABLE` thread is not necessarily burning CPU continuously |
| **Load average / runnable pressure** | OS indicator of runnable/resource-waiting demand | Not equivalent to % CPU inside a container |

Suppose a JVM runs on an effective budget of 4 logical CPUs, and over a **10-second wall-clock** interval total thread CPU time increases by **32 CPU-seconds**:

```text
average_cores_busy = 32 CPU-seconds / 10 seconds = 3.2 cores

CPU utilization against 4-core capacity:
  3.2 / 4 × 100% = 80%
```

**This formula holds only when measured CPU time matches the exact process/container under inspection, and both the interval and CPU capacity are accurately defined.**

### 3.2. One Saturated Thread Is Not a Saturated Machine

A sequential CPU-bound processor saturates one full core out of 8 logical cores:

```text
Busy CPU cores              ≈ 1
Available effective cores   = 8
Normalized CPU utilization  ≈ 1/8 = 12.5%
```

When a dashboard displays 12.5%, it looks "low," yet **the sequential step has maxed out one thread's capacity**. Optimization requires partitioning or parallel execution on independent items—not simply raising `-Xmx`.

Conversely, a thread waiting 900 ms on the DB and using 100 ms of CPU shows low CPU load even though **wall time/item = 1 second**. Raising CPU allocation will not help while the DB remains the bottleneck.

### 3.3. What "100%" Means Depends on the Metric Source

- Some `top` tools report **100% of one core**; multi-threaded processes can exceed 100%.
- Some `process.cpu.usage` gauges report a **0..1** fraction normalized to visible CPU capacity.
- Prometheus CPU-seconds `rate` has units of **cores**: a rate of ~2.5 means roughly 2.5 CPU cores running, not 2.5%.
- Kubernetes HPA CPU utilization typically compares usage against **CPU requests**; it does not automatically match usage/CPU limits or `process.cpu.usage`.

**Never compare 80% from two different dashboards unless they share the same denominator.**

## 4. CPU Limits, Cpusets, and Throttling in Containers

A JVM running in Kubernetes might declare:

```yaml
resources:
  requests:
    cpu: "1000m"
    memory: "2Gi"
  limits:
    cpu: "2000m"
    memory: "4Gi"
```

This is a **container resources** snippet to place under `containers[].resources` in a Pod spec, not a complete Pod YAML.

- A `1000m` request corresponds to one CPU for scheduling and certain autoscaling mechanisms.
- A `2000m` limit corresponds to a CPU budget of roughly two cores under the runtime's quota scheduling.
- Memory limit caps cgroup/container consumption under runtime enforcement rules.
- A container can suffer **CPU throttling** once it burns its quota within a period, even when the host has idle capacity.

### Do Not Rely Solely on `Runtime.availableProcessors()`

Modern JDKs are container-aware, yet `Runtime.getRuntime().availableProcessors()` is not the sole source of truth across every cgroup, cpuset, quota, and dynamic resource change. When sizing thread pools, measure:

- Container CPU request/limit/quota and cpuset if assigned.
- CPU usage cores and throttled time/periods.
- Host node pressure.
- JVM `availableProcessors()` seen at startup.
- Actual CPU-bound parallel speedup via benchmarks.

An estimate of effective parallelism:

```text
effective_cpu_cores ≈ min(
    cores allowed by affinity/cpuset,
    CPU quota cores if a quota exists
)

Still requires benchmarking because SMT, NUMA, and other workloads affect it.
```

**Warning:** CPU throttling is an important signal, but never take a raw throttled-periods ratio and conclude you lost exactly 30% throughput; that metric counts periods with throttling, not directly the fraction of lost work.

## 5. CPU Time per Successful Business Item

A helpful metric when optimizing code:

```text
cpu_seconds_per_committed_item
    = Delta(process_cpu_seconds_used)
      / Delta(unique_business_items_committed)

cpu_ms_per_item = cpu_seconds_per_item × 1000
```

For example, a process spends **240 CPU-seconds** completing **600,000 valid items**:

```text
240 / 600,000 = 0.0004 CPU-second/item
              = 0.4 CPU-ms/item
```

Suppose the process has a 4-CPU-core budget and is truly CPU-bound; the rough theoretical ceiling is:

```text
4 cores × 1000 ms/core/s / 0.4 ms/item
≈ 10,000 items/s
```

**This is only an approximate upper bound**, omitting contention, I/O waits, GC, locking, file decoding, retries, writer transactions, and database throughput. If adding workers raises CPU-ms/item from 0.4 to 1.2 due to locks/GC/serialization, parallel efficiency drops.

### Choosing the Right Denominator

- `readCount` is not necessarily committed items.
- `writeCount` is not necessarily new inserted rows when the writer uses UPSERT/`ON CONFLICT DO NOTHING`.
- Filters, skips, and retries in processors make process attempts differ from unique business items.
- Multiple jobs in one process mix CPU time across jobs so per-item CPU for a single job isn't isolated.
- Measure CPU cost over the **same item set/snapshot**, same output contract, and same measurement window.

In multi-job processes, you may need per-job CPU profiling or isolated benchmarks instead of attributing total process CPU time to one `JobExecution`.

## 6. Java Memory Has Multiple Layers

A dashboard showing only `heap used` is **insufficient** to declare memory safe.

```mermaid
flowchart TB
    C["Container memory usage / limit"] --> P["Process native memory / RSS"]
    P --> H["JVM Java heap"]
    P --> N["Metaspace / class metadata"]
    P --> T["Thread stacks"]
    P --> B["Direct / mapped buffers"]
    P --> V["Code cache / JIT / JVM native"]
    P --> L["JNI/native libraries + allocator overhead"]
    C --> K["Page cache and other cgroup accounting"]
```

Some regions are accounted differently across `RSS`, cgroup `memory.current`/working set, and tooling—do not treat this diagram as an exact additive equation.

### 6.1. Heap Used, Committed, and Max

| Metric | Interpretation |
| --- | --- |
| **Heap used** | Heap memory currently holding objects at measurement time |
| **Heap committed** | Heap memory the JVM has reserved/committed from the OS |
| **Heap max** | Heap cap near `-Xmx` or container-aware configuration |
| **After-GC heap occupancy** | Live data remaining after a major/old collection or suitable GC milestone |

`used` fluctuates with allocations and GC. An 85% heap peak right before GC does not prove a memory leak. Only when the **after-GC baseline** climbs steadily across equivalent workloads without dropping is there evidence to investigate retained objects/caches.

### 6.2. Non-Heap / Native / RSS

Includes metaspace, code cache, JNI/native allocations, direct/mapped buffers, thread stacks, allocator arenas, and other JVM runtime areas. When scaling from 8 to 200 worker threads, **thread stacks and context switching** can become a major cost.

If heap sits steadily around 2 GiB yet a 3 GiB container limit gets OOMKilled, check **RSS/native/direct buffers/thread counts/page-cache accounting** before assuming you just need to raise `-Xmx`.

### 6.3. OOMs Differ at JVM and Container Levels

| Scenario | Typical symptom | Meaning |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | JVM cannot allocate another heap object | Heap limit, leaks/working set/chunk size |
| `OutOfMemoryError: Metaspace` | Class metadata grows too large | Classloader leak, dynamic classes, metaspace cap |
| `OutOfMemoryError: Direct buffer memory` | Direct memory allocation fails | Direct-buffer usage, cap, native pressure |
| `unable to create native thread` | Cannot spawn another platform thread | Thread count, native memory, OS/pid limits |
| Container **OOMKilled** | Process killed by kernel/runtime, often without a Java stacktrace | Container memory accounting breached limit |

**Never** assume the absence of a Java OOME means no memory trouble exists. On OOMKilled, inspect container termination reason, memory usage/limit, JVM Native Memory Tracking if enabled, and off-heap allocations.

## 7. Why Do Chunk Size and Concurrency Increase Memory?

A Spring Batch chunk-oriented step buffers items so reader/processor/writer run transactionally. Chunk size is the **commit interval**, not thread count or I/O read bytes.

Suppose:

```text
chunkSize B = 300 items
average parsed input object = 2 KiB/item
average transformed output object = 2 KiB/item
concurrent worker StepExecutions C = 8
```

Theoretical payload for input+output lists:

```text
B × (2 KiB + 2 KiB) × C
= 300 × 4 KiB × 8
= 9,600 KiB ≈ 9.38 MiB
```

**Never treat 9.38 MiB as total heap.** `ArrayList`s, object headers, strings/arrays, copies, JDBC buffers, chunk retry buffers, reader page caches, serializers, and temporary objects can be vastly larger. If each item is 1 MiB instead of 2 KiB, the exact same concurrency produces completely different memory pressure.

A rough capacity budgeting model:

```text
estimated_peak_working_set ≈
    concurrent_chunks × peak_chunk_footprint
  + per_worker_reader_state
  + buffers/caches/JDBC/serialization
  + baseline JVM + safety_headroom

This is a budgeting model, not an exact physical law.
```

### Difference Between Chunk Size and `pageSize`

`JdbcPagingItemReader` retains state/page buffers tied to `pageSize`; `FlatFileItemReader` holds line/string buffers. Raising `chunk(1000)`, `pageSize(5000)`, and worker threads simultaneously multiplies working set across all three.

Measure **peak heap, allocation rate, and GC pauses** while changing one parameter at a time—never tune everything at once and lose visibility into cause and effect.

## 8. Allocation Rate and GC: Throughput Can Drop Even While CPU Is High

A pipeline processing 500,000 items/s where each item allocates many `String`s, `Map`s, DTO copies, JSON buffers, and boxed primitives can allocate gigabytes per second.

GC must reclaim those objects, causing:

- CPU spent on garbage collection rather than business processing.
- Stop-the-world pauses or concurrent GC overhead.
- Heap occupancy oscillation and allocation stalls.
- Tail latency spikes on chunk commits/replies.
- Memory pressure when producers allocate faster than workers finish.

### Metric Groups to Watch

| Group | Logical metrics | Meaning |
| --- | --- | --- |
| Heap | used/committed/max, after-GC occupancy | Working set and retained-data trend |
| GC | pause count/sum/P95 | Impact on latency |
| Allocation | bytes allocated/s | Object creation velocity |
| Promotion/old-gen | old-gen occupancy and collections | Long-lived data, pause risk |
| JVM buffers | direct/mapped buffer count/bytes | Off-heap pressure |
| Container | working set/limit, OOMKill | Whole-container budget |
| Process | RSS/native memory | Gap between heap and process footprint |

**Never treat `jvm_gc_pause_seconds_count` as processed items**; it counts pause events. Never substitute average GC pause for P99 business latency.

### GC Stress vs. Memory Leak

Two distinct patterns:

- **High allocation / healthy collection:** Heap climbs to 80%, drops back to 25% after each GC with no rising after-GC trend; throughput may still hold despite higher GC CPU.
- **Retained memory leak:** After each GC, baseline creeps 25% → 40% → 55% → 70% under similar load; investigate object retention, caches, listeners, and contexts.

A classic Spring Batch leak is storing item lists or large payloads inside singleton beans, `ExecutionContext`, or in-memory collectors across a `JobExecution`. **`ExecutionContext` should hold small checkpoint metadata**, never millions of business records.

## 9. Thread Utilization: Counting Threads Is Not Enough

Different thread metrics:

| Metric | Definition | What it does NOT prove |
| --- | --- | --- |
| **Live threads** | Number of living JVM threads | Does not prove threads are actively running |
| **Daemon threads** | Daemon threads inside the JVM | Not worker capacity |
| **Peak threads** | Highest live-thread count | Does not show current busyness |
| **Active executor tasks** | `ThreadPoolExecutor` tasks currently executing | May be waiting on I/O; not necessarily using CPU |
| **Executor pool size** | Worker threads currently instantiated | Differs from `maxPoolSize`/active |
| **Executor queue depth** | Tasks waiting for a thread | Not directly business items |
| **Task rejected count** | Tasks rejected under overload policy | Rejection does not mean durable retry happened |
| **Per-thread CPU time** | CPU seconds per thread | Needs sampling interval and platform support |
| **DB pool pending** | Threads waiting for a DB connection | Not the JVM thread pool queue |

You can compute two ratios:

```text
active_fraction_of_current_pool = active_threads / pool_size

active_fraction_of_configured_max = active_threads / max_pool_size
```

For example, `active=4, pool_size=4, max=16`:

```text
active/current_pool = 4/4 = 100%
active/configured_max = 4/16 = 25%
```

Both numbers look contradictory yet are both valid under **different denominators**. Never use the second ratio to claim 12 more tasks can run immediately: executor queue policies may keep the pool from expanding, or the DB pool may already be saturated.

## 10. JVM Thread States Do Not Equal CPU Usage

Java `Thread.State` values:

| State | Typical meaning | Must verify additionally |
| --- | --- | --- |
| `NEW` | Not started yet | Not an active worker |
| `RUNNABLE` | Runnable in JVM; may be executing or in native I/O | CPU samples, native stacks, profiler |
| `BLOCKED` | Waiting for a monitor lock to enter `synchronized` | Contended monitor, owner, lock hold time |
| `WAITING` | Waiting indefinitely (`park()`/`wait()`/`join()`) | Idle pool, condition queue, or deadlock? |
| `TIMED_WAITING` | Timed wait/sleep/park | DB/network retry, backoff, polling |
| `TERMINATED` | Thread finished | No longer worker capacity |

**Never treat `RUNNABLE` as 100% CPU busy.** In the JVM, a `RUNNABLE` thread may sit inside a native socket/file read. Proving CPU-bound behavior requires **CPU time deltas + JFR/CPU profiling**.

**Never treat `WAITING` as always an error.** An idle executor pool normally parks workers in `WAITING`. Only when queues grow while workers remain `WAITING` should you suspect routing, synchronization, or missed notifications.

### Example Thread Dump Under Contention

A snapshot shows:

```text
4 threads RUNNABLE  in CPU transform
12 threads WAITING   on HikariPool.getConnection(...)
6 threads TIMED_WAITING in retry backoff
1 thread BLOCKED     waiting on shared writer monitor lock
```

You cannot diagnose the bottleneck from total `RUNNABLE` threads alone. Here, DB pool/retry/lock contention is likely the primary culprit. Take **multiple thread dumps over time** rather than one snapshot, and correlate with CPU profiles and DB metrics.

## 11. `ThreadPoolTaskExecutor`: Core, Queue, Max, and Rejection

Spring Batch local partitioning typically uses `TaskExecutorPartitionHandler` or DSL `partitioner(...).step(...).taskExecutor(...)`. Within one JVM, `ThreadPoolTaskExecutor` throttles how many worker `StepExecution`s run concurrently.

```mermaid
flowchart TD
    T["New partition tasks"] --> C{"Core threads have a slot?"}
    C -->|Yes| R["Execute on core thread"]
    C -->|No| Q{"Bounded queue has space?"}
    Q -->|Yes| E["Enqueue task"]
    Q -->|No| M{"Can pool grow up to max?"}
    M -->|Yes| X["Spawn additional thread"]
    M -->|No| F["Reject or CallerRuns policy"]
```

**Standard `ThreadPoolExecutor` behavior:** Uses core threads first, then enqueues; only when the queue fills does it try growing up to max. Therefore:

```text
corePoolSize  = 2
maxPoolSize   = 16
queueCapacity = 1000

Only ~2 threads may execute while the queue grows long,
because the queue still has capacity and the pool never needed to grow to max.
```

If `queueCapacity = 0`, it may use a `SynchronousQueue` handoff—so "queue depth 0" does not mean "no contention." When tasks cannot be accepted, they are rejected or run on the caller per policy.

### Sample Bounded Pool for Partition Workers

```java
@Bean("batchPartitionExecutor")
ThreadPoolTaskExecutor batchPartitionExecutor() {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("batch-partition-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();

    return executor;
}
```

`core=max=4` is an easy-to-analyze baseline; it is **not the optimal setting for every workload**. With local partitioning, consider CPU cores, readers, DB pools, `JobRepository` connections, and competing jobs. Rejected tasks **must never be silently dropped** or leave a `StepExecution` marked `COMPLETED`.

With `CallerRunsPolicy`, the manager thread can be forced to run a task itself, creating backpressure while altering coordinator behavior and latency. Only use it after testing handler/restart/lifecycle behavior.

## 12. Worker Concurrency Differs from Chunk Concurrency

A key distinction to prevent race conditions:

| Model | Where does concurrency happen? | Impact on reader/checkpoint |
| --- | --- | --- |
| **Sequential chunk step** | One chunk pipeline at a time | Simplest reader state |
| **Multi-threaded step** | Multiple chunks inside the same `StepExecution` | Reader state can be shared and commits occur out of read order |
| **Parallel steps** | Multiple `StepExecution`s across flows | Reader/state isolated per step if beans are properly scoped |
| **Local partitioning** | Multiple worker `StepExecution`s in the same JVM | Dedicated `@StepScope` reader per worker |
| **Remote partitioning** | Worker `StepExecution`s across multiple processes | Each worker JVM has its own CPU/memory/pools |
| **Remote chunking** | Manager reads, remote workers process/write | Must monitor manager and workers/requests separately |

**`@StepScope` does not create one reader per thread in a multi-threaded step.** Its scope is per `StepExecution`. If multiple chunk threads access a mutable cursor, raising thread count can corrupt checkpoints/ordering/restarts even as throughput rises.

With local partitioning, each worker `StepExecution` receives its own `ExecutionContext` and reader state, making resource isolation and restarts much cleaner than sharing one reader across chunk threads.

## 13. Distinguishing Manager and Worker Resources in Distributed Execution

In remote chunking:

```mermaid
flowchart LR
    M["Manager JVM<br/>reader + dispatch"] --> B[("Broker")]
    B --> W1["Worker JVM 1<br/>processor + writer"]
    B --> W2["Worker JVM 2<br/>processor + writer"]
    W1 --> DB[("Business DB")]
    W2 --> DB
    W1 -. "reply" .-> M
    W2 -. "reply" .-> M
```

Low manager CPU does not mean the job is idle: workers may be CPU-bound, DB-bound, GC-bound, or blocked on APIs. Queue/broker reply latency can also keep the manager waiting.

In remote partitioning, workers typically own their own partition readers; the manager may use very little CPU while worker JVMs process millions of records.

### Metrics Required on **Every Involved Process**

- Manager: CPU, heap/GC, thread pools, read/dispatch latency, pending replies/partitions.
- Worker: CPU, heap/GC, active threads, process/write/commit latency, retries/rollbacks.
- Broker: ready/unacked/in-flight, redeliveries, age.
- Database: active/pending connections, lock waits, query/commit latency.
- `JobRepository`: `StepExecution` status, read/write/commit counts, metadata update latency if measurable.
- Business sink: unique committed keys/s, duplicates/conflicts/mismatches, expected coverage.

**Never** sum `process_cpu_usage` fractions across pods and call that CPU cores: use per-process/per-pod CPU time rates, quotas, and proper normalization.

## 14. Spring Batch Metrics and Micrometer: What Is Built In?

Spring Batch 5.2 provides instrumentation for jobs, steps, and chunk-step operations. Reference Micrometer metric names:

| Micrometer metric | Type | Purpose |
| --- | --- | --- |
| `spring.batch.job` | Timer | Job execution duration |
| `spring.batch.job.active` | Long-task timer | Active jobs |
| `spring.batch.step` | Timer | Step execution duration |
| `spring.batch.step.active` | Long-task timer | Active steps |
| `spring.batch.item.read` | Timer | Item read duration |
| `spring.batch.item.process` | Timer | Item process duration |
| `spring.batch.chunk.write` | Timer | Chunk write duration |

Exported series may carry suffixes like `_seconds_count`, `_seconds_sum`, and `_max` depending on meter type and naming conventions.

**These metrics do not tell you `ThreadPoolTaskExecutor` queue depth or container memory limits.** You need Micrometer JVM/process binders, Actuator/exporters, and custom executor gauges if not already provided.

### Component Responsibilities

- **Micrometer `MeterRegistry`:** creates and registers JVM/process/app meters.
- **Spring Boot Actuator** (if used): exposes metrics endpoints and exporter integration.
- **Prometheus registry/exporter:** translates meters into scrapeable time series.
- **Container monitoring:** provides CPU quota/throttling, OOMKill, and memory working set.
- **JFR/thread dumps/heap dumps:** used when deeper root-cause analysis is needed.

A plain Spring Batch deployment **does not automatically have** `/actuator/prometheus` unless Boot Actuator and the Prometheus registry are installed and configured.

## 15. Configuring Metrics Endpoints and Access Control

Example when using Spring Boot/Actuator with a matching registry:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, info, prometheus
  metrics:
    tags:
      application: scaling-batch
```

Configuration depends on Boot version, endpoint security, and classpath dependencies. `prometheus` appears only when the registry/endpoint is present. In production, **never expose metrics endpoints publicly to the Internet**; use auth, network policies, TLS, or internal scraping.

Avoid placing high-cardinality `runKey`, `JobExecutionId`, `paymentId`, or `tenantId` tags on every series. Keep labels bounded: `application`, `job_name`, `step_name`, `pool`, `role`, `outcome`.

## 16. Java/Micrometer: Measuring Executor Active, Pool Size, and Queue Depth

Register a `MeterBinder` for a statically named pool:

```java
@Bean
MeterBinder partitionPoolMeters(
        @Qualifier("batchPartitionExecutor")
        ThreadPoolTaskExecutor executor) {

    return registry -> {
        ThreadPoolExecutor delegate =
                executor.getThreadPoolExecutor();

        Tags tags = Tags.of(
                "pool", "batch-partitions",
                "role", "local-worker");

        Gauge.builder(
                "batch.worker.threads.active",
                executor,
                ThreadPoolTaskExecutor::getActiveCount)
                .tags(tags)
                .description("Executor tasks currently active")
                .register(registry);

        Gauge.builder(
                "batch.worker.threads.pool",
                executor,
                ThreadPoolTaskExecutor::getPoolSize)
                .tags(tags)
                .description("Current executor threads")
                .register(registry);

        Gauge.builder(
                "batch.worker.queue.depth",
                delegate,
                pool -> pool.getQueue().size())
                .tags(tags)
                .description("Tasks waiting in executor queue")
                .register(registry);

        Gauge.builder(
                "batch.worker.queue.remaining",
                delegate,
                pool -> pool.getQueue().remainingCapacity())
                .tags(tags)
                .description("Available queue slots")
                .register(registry);

        Gauge.builder(
                "batch.worker.threads.max",
                delegate,
                ThreadPoolExecutor::getMaximumPoolSize)
                .tags(tags)
                .description("Configured max executor threads")
                .register(registry);
    };
}
```

**Interpret accurately:**

- `active` counts tasks currently running on threads—**it does not assert CPU is busy**.
- `pool` is currently instantiated threads, distinct from `max`.
- `queue.depth` counts `Runnable` tasks, **not items** or chunk records.
- `queue.remaining` measures queue slots, not free memory.
- `getThreadPoolExecutor()` requires the executor to be initialized; avoid calling it too early in lifecycle.
- If multiple jobs share the pool, gauges do not automatically separate each `JobExecution`.
- Micrometer gauges should reference long-lived objects (singleton beans) rather than short-lived objects per scrape/`JobExecution`.
- Some Boot setups already register executor metrics; avoid duplicate meters with conflicting names+tags.

### Executor Used on the Partition Manager

```java
@Bean("paymentManager")
Step paymentManager(
        JobRepository repository,
        @Qualifier("paymentWorker") Step worker,
        @Qualifier("paymentPartitioner") Partitioner partitioner,
        @Qualifier("batchPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("paymentManager", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

`paymentWorker`/`paymentPartitioner` are application-provided beans with a stable partition plan and worker `ExecutionContext`. This example shows **local partitioning**, not a remote worker. Never attach `taskExecutor` to a worker's chunk step unless the reader has been audited for thread safety.

## 17. JVM/Process Metrics: Use Built-In Binders Before Writing Custom Ones

With properly configured Micrometer/Actuator, you can observe metric groups such as:

| Group | Common Micrometer name | Illustrative Prometheus series |
| --- | --- | --- |
| Process CPU | `process.cpu.usage` | `process_cpu_usage` |
| System CPU | `system.cpu.usage` | `system_cpu_usage` |
| CPU count | `system.cpu.count` | `system_cpu_count` |
| JVM heap | `jvm.memory.used` | `jvm_memory_used_bytes{area="heap"}` |
| JVM heap committed | `jvm.memory.committed` | `jvm_memory_committed_bytes` |
| JVM heap max | `jvm.memory.max` | `jvm_memory_max_bytes` |
| JVM threads | `jvm.threads.live` | `jvm_threads_live_threads` |
| JVM thread states | `jvm.threads.states` | `jvm_threads_states_threads` |
| GC pauses | `jvm.gc.pause` | `jvm_gc_pause_seconds_count/sum` |
| JVM buffers | `jvm.buffer.memory.used` | `jvm_buffer_memory_used_bytes` |

**These are typical illustrative groups/names, not a guarantee every series exists.** Some memory pools report undefined `max`, and tags like `area`/`id`/`state` vary by binder. Inspect `/actuator/metrics` or your live exporter before writing PromQL.

### Do Not Sum All Pool `max` Values to Infer `-Xmx`

Depending on GC and pool reporting, `jvm.memory.max` for some pools may be undefined or non-additive. For accurate heap utilization, prefer **heap used and heap max over the exact same verified scope**, or export an application-level gauge from `MemoryMXBean.getHeapMemoryUsage()` if needed.

## 18. PromQL: Normalized CPU and CPU Cores in Use

For example, if `process_cpu_usage` is exported as a normalized gauge:

```promql
# Process CPU usage fraction per JVM instance
process_cpu_usage{application="scaling-batch"}

# Process CPU usage as %
100 * process_cpu_usage{application="scaling-batch"}

# System CPU usage if binder/exporter provides it
100 * system_cpu_usage{application="scaling-batch"}
```

**Never multiply `process_cpu_usage × host cores` to get cores if the binder's denominator already reflects container quota/cpuset rather than host cores**. To measure cores used from a CPU-time counter, use a counter with CPU-seconds semantics.

For example, if your exporter provides `process_cpu_seconds_total`:

```promql
# Average CPU cores used by the JVM over 5 minutes.
rate(process_cpu_seconds_total{application="scaling-batch"}[5m])
```

**This series is not automatically present across every Micrometer/Actuator combination.** If absent, use the container CPU usage-seconds counter provided by cAdvisor/monitoring, or `process_cpu_usage` with clear awareness of its denominator. Avoid inventing metric names that silently render "no data."

### CPU Usage Against Container Quota

When you have a container CPU counter and normalized quota-cores metric:

```text
effective_utilization =
    observed_cpu_cores_used / effective_cpu_quota_cores
```

Do not assume one PromQL snippet works across every exporter because Kubernetes/cAdvisor/Prometheus setups differ in labels and metric names. Match pod/container labels, CPU usage counter, and quota metrics **for the exact same container**, excluding sidecars if targeting the JVM worker.

## 19. PromQL: Heap, GC, and Native Pressure

The examples below assume time series are exported under these exact names:

```promql
# Heap used bytes for one JVM (summed across heap pools).
sum by (instance) (
  jvm_memory_used_bytes{
    application="scaling-batch", area="heap"
  }
)

# Heap committed bytes (distinct from heap max).
sum by (instance) (
  jvm_memory_committed_bytes{
    application="scaling-batch", area="heap"
  }
)

# GC pause time / second over a 5-minute window.
sum by (instance) (
  rate(jvm_gc_pause_seconds_sum{
    application="scaling-batch"
  }[5m])
)

# GC pause events / second.
sum by (instance) (
  rate(jvm_gc_pause_seconds_count{
    application="scaling-batch"
  }[5m])
)
```

**Interpretation warnings:**

- `jvm_memory_used_bytes` is a gauge—**do not apply `rate()` as if it were a counter**.
- `jvm_gc_pause_seconds_sum` is a cumulative timer sum, so use `rate()` to get GC pause time/s.
- Total GC pause time excludes part of concurrent GC thread CPU overhead.
- Heap used and process RSS do not share the same scope; use container/native metrics to inspect the gap.
- `max heap` can vary with JVM flags/container heuristics; verify before computing percentages.

### Heap Utilization Ratio

If a gauge `batch_jvm_heap_max_bytes` is reliably exported with exact max heap per JVM:

```promql
sum by (instance) (
  jvm_memory_used_bytes{area="heap"}
)
/
on(instance)
batch_jvm_heap_max_bytes
```

This is an **example using custom metric** `batch_jvm_heap_max_bytes`, not a built-in default. When multiple applications share an `instance` label, preserve distinguishing labels so vector matching does not collide across processes.

### When Heap Is at 60% Yet the Container Nears OOM

Place side by side:

```text
JVM heap used
JVM direct/mapped buffer memory
Process RSS
Container working set / memory.current
Container memory limit
Thread count / stack footprint
GC and native allocations
```

**Never raise `-Xmx`** just to improve "heap utilization" against a fixed container memory limit. Growing max heap shrinks native headroom and triggers OOMKill sooner.

## 20. PromQL: Threads and Executor Saturation

Suppose the custom gauges from section 16 are exported under Prometheus names:

```promql
batch_worker_threads_active{
  pool="batch-partitions",role="local-worker"
}

batch_worker_threads_pool{
  pool="batch-partitions",role="local-worker"
}

batch_worker_queue_depth{
  pool="batch-partitions",role="local-worker"
}
```

Active ratio against current pool size:

```promql
batch_worker_threads_active{
  pool="batch-partitions",role="local-worker"
}
/
clamp_min(
  batch_worker_threads_pool{
    pool="batch-partitions",role="local-worker"
  },
  1
)
```

Never call this ratio `CPU utilization`. If all 4 active threads are waiting on Hikari connections, this ratio reads 100% while process CPU is only 10%.

If the binder exposes `jvm_threads_states_threads`:

```promql
# JVM threads in BLOCKED state (depends on actual state label values)
sum by (instance) (
  jvm_threads_states_threads{
    application="scaling-batch",state="blocked"
  }
)
```

Actual label values may be uppercase or formatted differently by exporter; inspect live metrics before copying queries. JVM-wide thread states also include GC, HTTP, schedulers, and broker listeners—not only Spring Batch worker threads.

### Queue Depth and Throughput Must Be Plotted Together

```text
active threads ≈ max
executor queue rising
business committed items/s stays low
DB connection pending rising

=> much more likely downstream/DB-bound than CPU-starved.
```

Conversely:

```text
active threads ≈ max
CPU cores used ≈ effective quota
DB pending low
process/item CPU P95 high
queue rising

=> solid basis to investigate CPU-bound execution.
```

## 21. Creating Committed Throughput Metrics Without Breaking Transactions

To evaluate scaling, the most important metric is usually:

```text
business_throughput =
    delta(unique_valid_business_items_committed)
    / delta(wall_time_seconds)
```

Never equate `readCount`, `writeCount`, and committed rows when filters, skips, retries, or UPSERTs are involved.

PostgreSQL sink example:

```sql
CREATE TABLE processed_payment (
    run_key       varchar(160) NOT NULL,
    payment_id    bigint NOT NULL,
    net_amount    numeric(20,2) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

```sql
SELECT COUNT(*) AS committed_unique_payments
FROM processed_payment
WHERE run_key = :runKey;
```

The primary key guarantees one row per `run_key/payment_id`, yet **does not guarantee payload accuracy or input completeness**. Reconcile the exact key set and amounts/versions after the job. With a writer issuing `ON CONFLICT DO NOTHING`, `StepExecution.writeCount` still reflects items handed to the writer rather than new inserts.

### If You Need Near-Real-Time Counters

- Ensure hooks/callbacks run **only after the transaction has committed** with durable evidence.
- Never increment a single counter inside `ItemWriter.write` and treat it as committed; the transaction may roll back.
- In-process counters reset on JVM restart; Prometheus `rate` handles resets for counters without turning them into a business ledger.
- For authoritative numbers, use outbox/audit/sink queries or CDC with deduplication.
- With remote workers, never sum the same event at both manager and worker as two business completions.

## 22. Case A Analysis: CPU-Bound Processor

Suppose baseline shows:

```text
Worker active                   = 4 / 4
Container effective CPU quota   = 4 cores
Observed CPU cores used         ≈ 3.8
GC pause time/s                 low
DB connection pending           low
Process latency P95             high
Business commits/s              lower than arrival/s
```

Grounded diagnosis: processor is likely **CPU-bound**. Actions:

1. Use JFR/CPU profiler to locate hotspots: JSON parsing, cryptography, regex, reflection, serialization, algorithms.
2. Cut unnecessary allocations and object conversions.
3. If items are independent, split into more worker `StepExecution`s/partitions appropriately.
4. Scale CPUs/instances if quota is saturated; do not simply push thread counts far past core counts.
5. Re-measure CPU-ms per successful item and committed throughput after tuning.
6. Test ordering, idempotency, and restarts after changing concurrency.

**Never enable a multi-threaded reader automatically** if the reader/`ExecutionContext` is not thread-safe. Processor parallelism must preserve business semantics.

## 23. Case B: Low CPU, High Active Workers, Saturated DB Pool

```text
Process CPU usage                = 15%
Partition executor active        = 8 / 8
Executor queue depth            = 40 tasks
Hikari pool active               = 8 / 8
Hikari pool pending              = 18 waiters
DB lock wait / commit P95        = high
Business commits/s               = 600, unchanged when adding workers
```

Here, the 8 active workers are mostly **waiting on the DB**. Raising the executor to 16 simply throws more threads into connection/lock contention and rarely fixes the root cause.

Remediation path:

- Inspect query plans, indexes covering partition bounds, batch writer sizes, and lock waits.
- Check for hotspots: multiple workers updating a single summary row.
- Shorten lock hold times and shrink transaction sizes where appropriate.
- Cap concurrency and check total JDBC pool sizing across **`JobRepository` + business DB + other jobs**.
- Use idempotent staging/upserts keyed by business key and aggregate after a barrier if needed.
- Inspect DB server CPU and I/O—low JVM CPU does not mean the database is idle.

**Key signal:** `executor.active/max=100%` does not mean CPU-bound; active tasks may all be waiting on I/O.

## 24. Case C: Heap/GC-Bound Due to Oversized Items or Chunks

```text
CPU cores used                  high yet throughput drops
Heap used                       oscillating 75-95%
GC pause duration P95           rising
Allocation rate                 high
Chunk size                      10,000 items
Concurrent partition workers    12
Business commits/s              lower than 4-worker config
```

Investigation path:

- Profile heap allocations and retained objects.
- Shrink chunk size or inspect whether `ItemProcessor` creates multiple payload copies.
- Inspect retry buffering, `JdbcBatchItemWriter`, and reader page size.
- Curb per-item caches/logging; never hold all items in singletons.
- Size active workers to memory capacity, not CPU alone.
- Where needed, optimize storage format/streaming input and writer batching.

**Do not start by bumping heap close to the container limit**: leave headroom for thread stacks, direct buffers, and native memory. Testing against container OOMKill matters just as much as Java heap OOME.

## 25. Case D: High Thread Count, Low CPU, Empty Queue

```text
JVM live threads                 300
Executor active                  0 / 16
Executor queue depth            0
Process CPU usage                2%
No pending business work         true
```

This may be completely normal: worker pool is idle while broker listeners, HTTP, and JVM service threads remain alive. Never treat 300 live threads as a bottleneck on its own without checking:

- Thread count trend and per-thread memory overhead.
- Are threads leaking across each `JobExecution`/attempt?
- Are new threads spawned per job without shutting down afterward?
- Container PID limits and native memory headroom.
- Thread dumps for `WAITING`/parked states.

If `active=0` while the broker ready queue climbs, that points to **delivery/routing/subscription/queue ownership**—not "weak CPU."

## 26. Case E: Host Idle Yet Container CPU-Throttled

```text
Host CPU                        = 25%
Container CPU quota             = 1 core
Container CPU demand            > 1 core
Throttling periods/time         rising
JVM process latency             spiking during bursts
Worker threads                  8
```

Adding worker threads inside the same container adds queuing and throttling without adding any CPU capacity.

Options:

1. Measure quota, throttled seconds, and throughput.
2. Raise CPU limit/quota or scale out pods/processes if budget permits.
3. Align worker count to quota, trimming concurrency above effective capacity.
4. Reduce CPU-ms/item before buying more infrastructure.
5. For Kafka partitions / remote partition shards, ensure enough independent work exists to scale horizontally.

**Distinguish clearly:** quota-driven CPU throttling differs from JVM threads `BLOCKED` on monitor locks or `WAITING` on DB connections.

## 27. Case F: Remote Worker JVM OOMKilled While Manager Stays Healthy

In remote partitioning or remote chunking, the manager process may hold just 500 MiB heap with low CPU while a remote worker hits a huge-record file shard and gets OOMKilled.

If you monitor only the manager:

- The job may show only timeouts or unknown replies.
- Worker JVM stacktraces may not exist because the kernel killed the process.
- Manager queue depth may rise while the root cause is worker memory.
- Restarting early while workers/processes are still in flight can cause duplicate side effects.

Every **worker process/pod** therefore needs CPU/memory/GC/thread metrics and restart/termination reasons. Track `JobInstanceId`/partition name correlation in logs/traces without pushing dynamic IDs into metric labels.

Before restarting a `JobInstance`, verify the old worker stopped, inspect `JobRepository`/`StepExecution` status, and reconcile the business sink.

## 28. Thread Dumps, JFR, and Profiling at the Right Moment

Metrics only show **symptoms**. When you need root cause:

### 28.1. Thread Dumps

Use Java diagnostic tools with proper permissions:

```text
jcmd <pid> Thread.print -l
```

Compare **multiple snapshots** while the job is slow. Look for:

- Many threads waiting on the same monitor/lock.
- Hikari pool connection waiters.
- Blocking HTTP/RabbitMQ/Kafka receives or polls.
- `ForkJoinPool` starvation or long-queued executor tasks.
- Repeated retry/sleep/backoff stacks.
- Threads still alive after `JobExecution` that should have shut down.

**Thread dumps do not show how much CPU each stack consumed.** Pair them with per-thread CPU samples or JFR.

### 28.2. Java Flight Recorder

Controlled diagnostic command example:

```text
jcmd <pid> JFR.start name=batch-profile settings=profile
  duration=120s filename=/secure/diagnostics/batch.jfr
```

This illustrates a `jcmd` command; in practice, put options on **one line** per your CLI. JFR recordings add overhead and can capture sensitive data in stacks/arguments; follow approved access-control, disk-budget, and retention policies.

JFR reveals CPU samples, allocations, GC, thread park/monitor contention, I/O, and timelines. Capture **while representative workload** is running; profiling an idle job will never expose processor bottlenecks.

### 28.3. Heap and Native Memory

```text
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
```

`VM.native_memory` provides full detail only when **Native Memory Tracking was enabled** via JVM startup flags; calling summary does not retroactively turn NMT on in a running production JVM. Heap dumps can be huge and contain PII/keys; never generate or upload them to unsecured locations.

### 28.4. Start with Lightweight Sampling

Never run heavy deep-tracing Java profilers across hundreds of workers by default. Start with Micrometer/JVM/OS metrics, then bounded JFR sampling and targeted dumps. Measure monitoring overhead before/after, especially for custom per-item metrics.

## 29. Thread CPU Time via `ThreadMXBean`: For Diagnostics, Not Overuse

The Java Management API supports reading platform-thread CPU time on supported JVMs:

```java
ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

if (!bean.isThreadCpuTimeSupported()) {
    throw new UnsupportedOperationException(
            "Thread CPU time not supported");
}

if (!bean.isThreadCpuTimeEnabled()) {
    // Enable only per operational policy if permitted.
    bean.setThreadCpuTimeEnabled(true);
}

long threadId = Thread.currentThread().getId();
long cpuTimeNs = bean.getThreadCpuTime(threadId);

if (cpuTimeNs >= 0) {
    System.out.println("CPU ns: " + cpuTimeNs);
}
```

To compute utilization, take **two samples**:

```text
thread_cpu_ms_per_wall_s =
    (cpu_ns_t2 - cpu_ns_t1) / 1e6
    / elapsed_wall_seconds

Example: 400 ms CPU delta in 1 s:
  Thread used an average of 0.4 cores.
```

Never combine two samples if the thread terminated, its ID is no longer valid, or CPU timing was disabled. Enabling thread CPU timing incurs overhead and implementation constraints; use it selectively for diagnostics rather than emitting unbounded per-thread-ID metrics.

## 30. Retries, Rollbacks, and Restarts Easily Mislead Metrics

A job can read/process the same item multiple times:

```text
JobExecution #1:
  read 1000 items
  write succeeded 800
  last chunk rolled back
  FAILED

JobExecution #2 (restart same JobInstance):
  reader restores checkpoint
  reprocesses some items
  COMPLETED

Business sink:
  1000 unique committed items
```

Summing `readCount` and `writeCount` across all attempts yields numbers **over 1000**. CPU-seconds grow due to replay while the unique business item denominator does not grow proportionally. That is **real recovery cost**, which should be reported transparently rather than masquerading as fresh throughput.

### Split Metrics into Two Layers

**Execution-level:**

```text
read_attempts/s
process_attempts/s
write_attempts/s
retry_count
rollback_count
step_elapsed_seconds
worker_cpu_seconds
heap/GC/thread/queue metrics
```

**Business-level:**

```text
unique_committed_business_items/s
failed_business_items
quarantined/skipped_business_items
duplicate_conflict_items
expected_vs_committed_coverage
end_to_end_job_duration
```

Resources measured on the manager do not represent remote workers. When aggregating business-level metrics, deduplicate by a stable `runKey/paymentId` or equivalent key.

**Never use `JobExecutionId` as a business idempotency key**: it changes on restart. Keep identifying `JobParameters`/snapshots and partition names/bounds stable when resuming.

## 31. Throughput and Parallel Efficiency Formulas

Over the same snapshot:

```text
business_throughput =
    unique_committed_valid_items / end_to_end_duration_seconds

speedup(N) =
    duration_1_worker / duration_N_workers

parallel_efficiency(N) =
    speedup(N) / N
```

Example:

```text
1 worker: 80 minutes
4 workers: 25 minutes

speedup = 80/25 = 3.2
efficiency = 3.2/4 = 80%
```

These are illustrative figures; efficiency is not the sole metric since CPU quotas, DB capacity, and scheduling can differ across configurations.

### Amdahl's Law (Practical Interpretation)

If a fraction `s` of work must run sequentially and `1 - s` can run in parallel:

```text
Theoretical speedup(N) <= 1 / (s + (1 - s)/N)
```

With `s = 0.2` (20% non-parallelizable) and `N = 8`:

```text
speedup <= 1 / (0.2 + 0.8/8)
        = 1 / 0.3
        ≈ 3.33
```

**Limitations:** This is a simplified law ignoring contention and overhead that grow with `N`. In Spring Batch, the "serial" part can be startup, manager metadata, single writers, final merges, or publish barriers. An 8-worker job running only 3× faster is not automatically a thread pool bug.

## 32. Resource Benchmarks Must Verify **the Same Business Output**

A benchmark plan:

| Run | Worker concurrency | Chunk size | What to monitor |
| --- | ---: | ---: | --- |
| B0 | 1 | 200 | Baseline CPU-ms/item, heap/GC, committed/s |
| B1 | 2 | 200 | CPU cores, pool active, DB waits |
| B2 | 4 | 200 | CPU quota/throttling, GC, per-partition skew |
| B3 | 8 | 200 | Peak RSS, container memory, lock contention |
| B4 | 4 | 1000 | Chunk footprint, GC, and commit overhead |
| B5 | 4 | 200 | Fault injection: retry/restart cost |
| B6 | Remote 4 workers | 200 | Per-pod CPU/memory, broker in-flight, overall commit/s |

Every run must hold fixed: snapshot, reader query, processor rules, writer constraints, DB indexes, broker ACKs, restart policy, and expected outputs. Also record:

- Warm-up and initial GC state.
- P50/P95/P99 `read/process/write/commit` latency.
- Total CPU-seconds and CPU quota throttling.
- After-GC heap, peak RSS/container working set.
- Max live threads, active/pool, queue wait/rejections.
- DB pool active/pending, lock waits, API quota usage.
- Committed unique business keys and checksums/amounts.
- Failure/recovery duration, replayed items.

### **Hypothetical** Results Table

| Workers | CPU cores used | Peak container memory | GC pause time/s | Committed items/s | DB pending |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.8 | 1.1 GiB | 0.01 s/s | 600 | 0 |
| 2 | 1.6 | 1.5 GiB | 0.02 s/s | 1,120 | 0 |
| 4 | 3.2 | 2.2 GiB | 0.04 s/s | 2,000 | 1 |
| 8 | 3.8 | 3.5 GiB | 0.14 s/s | 2,050 | 7 |
| 12 | 3.9 | 4.2 GiB | 0.27 s/s | 1,850 | 15 |

Numbers are not a real benchmark. With a 4-core CPU quota and 4 GiB container memory limit, 12 workers can breach memory budgets while committed throughput **drops** despite more active threads. 4 workers may be the better balanced operating point depending on SLAs.

### Avoid Running Too Many Concurrent Experiments Against the Same DB

When multiple workers share a database with other jobs, trials are no longer independent. Use a controlled benchmark schedule or isolate workloads/background load, reporting confidence/variance instead of a single number.

## 33. JUnit: Testing Utilization and CPU-Cost Formulas

Deterministic calculations should be unit-tested separately from live CPU measurement:

```java
public final class CapacityMath {

    private CapacityMath() {}

    public static double busyCores(
            double cpuSeconds, double wallSeconds) {

        if (cpuSeconds < 0 || wallSeconds <= 0) {
            throw new IllegalArgumentException(
                    "Invalid CPU/wall time");
        }
        return cpuSeconds / wallSeconds;
    }

    public static double quotaUtilization(
            double cpuSeconds,
            double wallSeconds,
            double effectiveCores) {

        if (effectiveCores <= 0) {
            throw new IllegalArgumentException(
                    "Invalid core budget");
        }
        return busyCores(cpuSeconds, wallSeconds)
                / effectiveCores;
    }

    public static double cpuMsPerItem(
            double cpuSeconds, long committedItems) {

        if (cpuSeconds < 0 || committedItems <= 0) {
            throw new IllegalArgumentException(
                    "Invalid business sample");
        }
        return (cpuSeconds * 1000) / committedItems;
    }
}
```

JUnit 5:

```java
@Test
void computesCoreUsageAndQuotaRatio() {
    assertEquals(3.2,
            CapacityMath.busyCores(32, 10), 0.00001);

    assertEquals(0.8,
            CapacityMath.quotaUtilization(32, 10, 4),
            0.00001);
}

@Test
void computesCpuTimePerCommittedItem() {
    assertEquals(0.4,
            CapacityMath.cpuMsPerItem(240, 600_000),
            0.00001);
}

@Test
void rejectsZeroCommittedItems() {
    assertThrows(IllegalArgumentException.class,
            () -> CapacityMath.cpuMsPerItem(10, 0));
}
```

This unit test verifies **only the math**. It does not prove CPU metric exporters use the right scope/units or that the real worker has 4 cores. Verify live input numbers in the real environment.

## 34. JUnit: Observing Controlled Executor Saturation

Use latches to guarantee one task is running and two tasks are queued:

```java
@Test
void executorQueueDepthMeansWaitingTasks() throws Exception {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(1);
    executor.setMaxPoolSize(1);
    executor.setQueueCapacity(2);
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();

    CountDownLatch taskStarted = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);
    CountDownLatch finished = new CountDownLatch(3);

    try {
        executor.execute(() -> {
            taskStarted.countDown();
            try {
                release.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        });

        assertTrue(taskStarted.await(2, TimeUnit.SECONDS));

        executor.execute(finished::countDown);
        executor.execute(finished::countDown);

        assertEquals(1, executor.getActiveCount());
        assertEquals(1, executor.getPoolSize());
        assertEquals(2,
                executor.getThreadPoolExecutor()
                        .getQueue().size());

    } finally {
        release.countDown();
        assertTrue(finished.await(5, TimeUnit.SECONDS));
        executor.shutdown();
    }
}
```

**Meaning:** `active=1` does not mean one core is 100% CPU busy; the first task is **`WAITING` on `CountDownLatch`**. This test directly counters the misconception "active thread = CPU-bound."

Test fixtures may need adjusted interruption/timeout handling on slow CI runners. Never use `sleep` to build a "CPU benchmark," because OS schedulers and quotas make timing non-deterministic.

## 35. Integration Tests: Metrics Alongside Faults and Restarts

With `@SpringBatchTest`, PostgreSQL/Testcontainers, and a fail-once worker:

1. Create an immutable input snapshot, stable identifying `runKey`, and partition plan.
2. Run the first `JobExecution` with 4 worker `StepExecution`s.
3. Inject a writer failure **after some chunks have already committed**.
4. Record JVM/process CPU/heap/GC metrics and executor queue/active across both attempts.
5. Verify the first run `FAILED`, and restarting the same `JobInstance` succeeds.
6. Reconcile output unique business keys, payloads/versions, and skips.
7. Separate **attempt throughput** from **committed unique throughput**; CPU spent on replay is overhead.
8. For remote workers, test simulated process crashes/OOMKills, lost replies, and in-flight workers before restarting.

**Never wipe `JobRepository` between two executions** or add a new identifying `run.id` in a restart test. Doing so creates a brand-new `JobInstance` and fails to prove checkpoint/resume behavior.

### Scenarios Needed in the Test Matrix

| Scenario | What to verify |
| --- | --- |
| CPU-bound processor | Throughput scales near core quota, then plateaus |
| Small DB connection pool | Executor active high yet CPU low, pending climbs |
| Oversized chunk size | Peak heap/GC/rollbacks climb |
| Skewed partition data | Per-partition makespans diverge |
| Executor queue full | Rejections never silently lose work |
| Worker crashed after commit | Idempotency, zero duplicate business data |
| Manager/worker timeout | Never assume worker stopped when status is unclear |
| Container CPU throttled | Throughput plateaus even with idle host CPU |
| Container OOMKilled | Business output still has a clean recovery path |
| Micrometer exporter restart | Never reports negative cumulative counters as throughput |
| Retry storm | Process attempts/s high while unique commits/s stay low |
| Long job + heap retention | After-GC baseline does not climb unboundedly from state leaks |

**Test assertions must verify business invariants**, not just "CPU under 90%." CPU figures vary across CI/hardware; performance assertions need tolerances and isolated benchmark environments.

## 36. Runbook: High CPU Yet Low Throughput

1. Lock down `JobInstance`/`runKey`/snapshot, `JobExecution` ID, worker role, and when latency rose.
2. Confirm the **CPU denominator**: host/container quota/process cores, cgroup throttling, and metric units.
3. Compare unique committed items/s and process attempts/s over the same window.
4. Check GC pauses, allocation rate, and after-GC heap trend.
5. Check worker active threads, queue depth, DB pool pending, and API latency.
6. Use JFR sampling to pinpoint CPU hot methods if genuinely CPU-bound.
7. Hunt for lock contention, spin loops, or retries burning CPU without advancing business commits.
8. If CPU quota is saturated, cut CPU cost/item or add CPU capacity / horizontal workers carefully.
9. If GC-bound, shrink chunk/item memory footprint and object allocations—don't just add threads.
10. Re-test restart/idempotency and business outputs after tuning.

## 37. Runbook: Low CPU, High Active Threads, Slow Job

1. Inspect active/max/pool, queue depth, and rejected tasks on the **exact executor**.
2. Capture multiple thread dumps, separating normal `WAITING` from bottlenecked blocked/parked threads.
3. Inspect Hikari pool pending, DB lock waits, external API P95, and network/storage I/O.
4. Check broker request/reply, worker in-flight, Kafka lag, or Rabbit unacked in remote architectures.
5. If source readers wait on I/O, optimize file/DB access or the partition plan.
6. If the DB is the bottleneck, optimize queries/indexes/transactions before adding workers.
7. Bound concurrency/backpressure to prevent unbounded queues and retry storms.
8. After tuning config, test `StepExecution` state and restarts under fault injection.

## 38. Runbook: Rising Memory or Container OOMKilled

1. Check JVM heap used/committed/max, process RSS, and container memory usage/limit.
2. Read the termination reason: Java OOME or kernel/container OOMKill?
3. Correlate peak active workers, chunk/page sizes, and item sizes.
4. Inspect GC pauses, allocation rate, and **after-GC baseline trend**.
5. Check thread count/stacks, direct/mapped buffers, native libraries, decompression, and large file buffers.
6. Where authorized, use JFR/heap dumps/NMT to pinpoint retained memory or native allocations.
7. Lower concurrency/chunk size, remove unneeded per-item caches, and stream outputs.
8. Check connection/broker/client buffers and backpressure; never push heap up against the container memory limit.
9. After a crash, confirm the old worker stopped and check committed output; never launch an overlapping job with the same run key.
10. Restart the same `JobInstance` when safe; reconcile missing/duplicate items.

## 39. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Process CPU 12% ⇒ 88% headroom to speed up step" | One thread may be saturating 1 of 8 cores | Check CPU cores used, thread profiling, parallelism limits |
| Comparing host CPU% and container CPU% as one metric | Mismatched denominators/quotas | Normalize CPU scope and capacity |
| Looking only at live thread count | Confuses idle pools with bottlenecks | Check active/queue/states/CPU deltas |
| "Active=100% ⇒ CPU-bound" | Threads may be waiting on DB/API | Check DB pending, thread dumps, stage latency |
| `maxPoolSize=16` with huge queue expecting 16 threads | Core→queue→max scheduling behavior | Choose core/queue policy intentionally |
| Adding workers when DB pool is already saturated | Locks/timeouts/rollbacks spike | Optimize writer/queries and cap concurrency |
| Treating `@StepScope` as proof of a thread-safe reader | Shared cursor races inside one `StepExecution` | Isolate worker state per partition or audit |
| "Heap 40% so OOM is impossible" | Native/direct/stacks/page-cache consume memory too | Watch RSS/container metrics |
| Raising `-Xmx` right up to container limit | Starves native headroom, causes OOMKill | Budget heap + native + safety margin |
| Calling pre-GC heap spikes a memory leak | Misdiagnosis | Track after-GC retained baseline trend |
| Enabling dynamic per-item tags | Monitoring cardinality explosion | Low-cardinality tags + logs/traces |
| Counting `writeCount` as new DB inserts | Wrong under UPSERT/rollbacks | Reconcile unique committed business keys |
| Summing counters across attempts as unique items | Double-counts retries/restarts | Stable dedupe/`runKey` and reconciliation |
| Taking one thread dump to pinpoint CPU hotspots | Single snapshot is insufficient | Multiple dumps + JFR/CPU time |
| "Every `RUNNABLE` thread is burning CPU" | Native blocking I/O shows `RUNNABLE` | Thread CPU time + profiler |
| "`WAITING` is always an error" | Idle pools normally park workers | Pair with queue/age/throughput |
| Sizing pool max to host cores under a tight container quota | Severe throttling and context switching | Benchmark against effective cores/quota |
| Forgetting manager/remote worker metrics | Misses root causes in other JVMs | Instrument every process/pod |
| Running unguarded JFR/heap dumps | High overhead, disk/PII exposure | Controlled sampling, retention, security |
| Benchmarking across different datasets | Invalid throughput comparisons | Same snapshot + invariants |
| Scaling fast while dropping/duplicating output | Corrupted business data | Checkpoint/idempotency/restart tests |

## 40. Production Deployment Checklist

- [ ] Clearly state whether CPU metrics measure host, container, process, or per-thread, with an explicit denominator.
- [ ] Know CPU quota/cpuset and throttling metrics for every worker pod/container.
- [ ] Track process CPU cores used or normalized usage alongside effective core count.
- [ ] Track CPU-seconds per committed item in isolated benchmarks.
- [ ] Monitor heap used/committed/max, after-GC trends, and GC pauses.
- [ ] Monitor RSS/container memory usage/limit plus direct/native/thread-stack budgets.
- [ ] Distinguish Java heap OOME, direct-buffer OOME, native thread OOME, and container OOMKill.
- [ ] Size chunk/page sizes against memory footprint multiplied by concurrent workers.
- [ ] `ThreadPoolTaskExecutor` metrics cover active, pool size, max, queue depth, and rejections.
- [ ] Never equate `RUNNABLE` with CPU-busy or `WAITING` with immediate deadlock.
- [ ] Have thread dump/JFR runbooks ready to diagnose CPU/locks/GC when needed.
- [ ] Understand core→queue→max scheduling and overload policies.
- [ ] Readers/processors/writers preserve thread safety and `ExecutionContext` checkpoint semantics.
- [ ] Local partitioning gives each partition an isolated worker `StepExecution`/reader state.
- [ ] Remote partitioning/chunking exports CPU/memory/thread metrics on **every** manager/worker JVM.
- [ ] Track database/API/broker pool latency and queue/in-flight metrics to separate I/O waits from CPU-bound work.
- [ ] Track unique committed business items/s, retry/rollback counts, and expected output coverage.
- [ ] Metric tags are bounded in cardinality; metrics endpoints are not publicly exposed.
- [ ] Benchmark each concurrency/chunk-size change on the **same snapshot and rules**.
- [ ] Increase concurrency only when headroom exists and committed throughput actually improves without raising lock/OOM risk.
- [ ] Fault injection tests cover retries/restarts, worker crashes, idempotency, and in-flight ownership.
- [ ] Never turn `JobExecutionId` into a business run identity; identifying `JobParameters` stay stable across restarts.
- [ ] Have memory/CPU guardrails, overload/rejection handling, and backpressure plans.
- [ ] Have runbooks for high CPU, low CPU / high active threads, and memory/OOMKilled.
- [ ] Evaluate every scaling decision across **correctness, throughput, latency, and resource cost together**.

## 41. Self-Check Questions

**1. Process CPU is 12.5% on an 8-core host—does that guarantee the processor isn't saturated?** No. A single thread may saturate one full core; a sequential step cannot exploit the remaining cores without parallelism.

**2. Why can Kubernetes pod CPU load differ from host CPU%?** Container quotas/cpusets and denominators differ; a pod can be throttled even while the host has idle capacity.

**3. Does `executor.active=8` mean 8 cores are running CPU-bound?** No. Tasks may be `WAITING`/`BLOCKED` or waiting on DB/network I/O.

**4. Why can a container still get OOMKilled when heap used is 50%?** Container memory includes areas outside the Java heap; the cgroup memory limit can be hit before max heap.

**5. When is a heap sawtooth normal?** When heap rises during allocation and drops sharply after GC, the after-GC baseline stays flat, and pauses/throughput meet SLAs.

**6. With chunk 300, 2 KiB input, 2 KiB output, and 8 workers, roughly how big is the chunk payload?** Around 9,600 KiB ≈ 9.38 MiB, excluding framework/object overhead and buffers.

**7. Why shouldn't `jvm_memory_used_bytes` use `rate()` like a counter?** Because it is a gauge tracking current usage that rises and falls; `rate()` is for cumulative counters.

**8. Does `WAITING` prove a deadlock?** No. Idle pool threads normally park; inspect multiple thread dumps, lock ownership, and progress signals.

**9. Why can `corePoolSize=2, maxPoolSize=16` still run only two threads as the queue grows?** Executors normally enqueue tasks while core threads are busy and the queue has room, before scaling up toward max.

**10. High CPU while business commits/s drop—what do you check first?** CPU profiling, GC, lock spinning, and retries to determine whether CPU goes to business work or overhead.

**11. Low CPU, high DB connection pending, and worker pool fully active—should you add workers?** Not automatically. Fix DB/queries/transactions/concurrency first because the bottleneck is downstream.

**12. Does Spring Batch `@StepScope` create one reader per thread in a multi-threaded step?** No. It is scoped to `StepExecution`; multiple chunk threads in the same step can still share that reader.

**13. Why can't you take `readCount + writeCount` across two `JobExecution`s as unique items?** Retries, rollbacks, filters, and replays make counts overlap; authoritative completion must rely on committed business keys.

**14. Does low CPU on the job manager mean a remote job has light load?** No. Remote workers, brokers, or databases may be carrying the real CPU/memory load.

**15. Why can raising `-Xmx` worsen OOMKills?** Larger heap leaves less room inside the container limit, squeezing native memory, thread stacks, and direct buffers.

**16. Can CPU-ms/item be measured accurately if the same process runs three jobs?** Process CPU time is combined; you need profiling or isolated benchmarks to attribute CPU to one specific job.

**17. What operational conditions does a JFR recording require?** Representative load, authorization, overhead/disk budget, retention, and artifact security.

**18. When can you conclude scaling succeeded?** When committed business throughput rises, SLAs/latency are met, resource headroom is healthy, and retry/restart/ordering/idempotency tests still pass.

## References

- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): job/step/item metrics and Micrometer integration.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded, parallel, local/remote partitioning, and remote chunking.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): commit intervals and transactions.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `ExecutionContext`-backed checkpoints and restarts.
- [Spring Batch 5.2 — Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `StepExecution` and restart policies.
- [Micrometer — JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): JVM/system/process binders.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): gauges and object lifetimes.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter/rate semantics.
- [Spring Boot — Production-ready Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, system/process/JVM metrics, and custom instrumentation.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor` and scheduling.
- [Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread CPU time and management.
- [Java SE 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap monitoring.
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/17/jfapi/using-jfr.html): JFR recordings and profiling.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, gauge/counter usage.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests and limits.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): OOMKilled/termination and restart behavior.

> **Key takeaway:** **CPU, memory, and thread utilization are meaningful only in the right measurement scope and when correlated with business throughput, latency, and real resource constraints.** Low CPU does not prove processors/workers have spare capacity; high active threads do not prove CPU-bound execution; normal heap does not rule out native memory pressure or container OOMKills. In parallel/distributed Spring Batch, measure **every worker process, executor queue/active counts, GC, DB/API waits, and unique committed items/s**, while safeguarding **thread safety, checkpoints, idempotency, and restartability**. Successful scaling means **more valid business results per unit of resource**, not merely making a CPU or thread chart look good.
