# CPU and Memory Limits When Scaling Spring Batch

A batch job processing 5 million records may run fast on a developer laptop, yet become unusually slow when deployed to Kubernetes even while dashboards show spare CPU. Another job quadruples partition count with zero throughput gain; another worker keeps restarting with `OOMKilled` even though the JVM only uses 60% of its configured heap. These are symptoms of **CPU limits, memory limits, and process/container resource governance** — not always algorithmic bugs or Spring Batch errors.

The **CPU and Memory Limits** lesson belongs to the **Resource pool** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its objective is to scale Spring Batch on large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed workers **within actual resources**: understanding `requests/limits`, CPU throttling, cgroups, JVM heap and native memory; sizing threads/partitions/chunks; designing backpressure; measuring true bottlenecks; and ensuring restartability, retries, and idempotency when workers hit resource limits.

Examples focus on **Linux, Kubernetes, Java 17+, Spring Batch 5.x, and Spring Framework 6.x**. CPU/memory figures are **values for practice**, not default recommendations for every application. Certain JVM container-awareness behaviors depend on JDK build/update, kernel, container runtime, and cgroup v1/v2; always verify against metrics from the **actual process**.

## 1. Three Limit Layers to Inspect Together

When a manager distributes multiple partitions, available resources depend on **at least three layers**:

```mermaid
flowchart TD
    CL["Cluster / node: allocatable CPU, memory, pressure"] --> K["Pod / container: requests, limits, cgroups"]
    K --> J["JVM: heap, native memory, GC, thread pools"]
    J --> B["Spring Batch: Step, chunk, partition, reader, writer"]
    B --> E["JDBC / HTTP / broker pools and downstream"]
    E --> C["Valid committed throughput + restartability"]
```

- **Node/cluster:** physical/virtual resource limits, other processes competing for CPU, memory pressure, and scheduler/eviction policies.
- **Container/cgroup:** usable CPU time and memory accounted by the kernel for the process group.
- **JVM:** Java heap, thread stacks, metaspace, JIT code cache, direct buffers, native allocations, and garbage collector.
- **Spring Batch:** active tasks/partitions, chunk size, batch item buffering, requests/replies, and retry queues.
- **External services:** JDBC connection pools, HTTP quotas, broker prefetch, and database locks can cap throughput earlier than CPU.

**Do not conflate:** node CPU count ≠ container CPU quota; `-Xmx` ≠ total RAM used by the JVM; partition count ≠ active partition count; and `JobExecution=COMPLETED` ≠ business data written once accurately when out-of-transaction side effects exist.

## 2. Kubernetes CPU Request, CPU Limit, Memory Request, and Memory Limit

A Pod can declare `resources.requests` and `resources.limits` for each container.

| Configuration | Primary Role | If Usage Exceeds It |
| --- | --- | --- |
| `requests.cpu` | Used by the scheduler for placement; under CPU contention, typically shapes CPU weight | Can use more than request if policies/limits permit |
| `limits.cpu` | Caps CPU time via kernel cgroup quota | **Throttling**: process is delayed on CPU, normally **not killed** simply for hitting CPU limit |
| `requests.memory` | Used by the scheduler for memory placement; relates to QoS/eviction and runtime memory protection | Not a hard cap; can use more than request |
| `limits.memory` | Memory ceiling kernel enforces on the cgroup | Under memory pressure without enough reclaim, can be **OOM killed** |

Kubernetes uses **CPU units**: `1000m = 1 CPU`, `500m = 0.5 CPU`. A 2-CPU limit is not necessarily two pinned physical cores; it is typically a **CPU time budget** per quota period. `memory` uses byte units such as `Mi` and `Gi`: `1Gi = 1024Mi`.

**Unit warning:** `400m` CPU is 0.4 CPU; `400M` memory is decimal megabytes, distinct from `400Mi`. A single character typo shifts limits dramatically. Never write `m` on memory intending "megabytes."

### 2.1. Example of Reading a Configuration Properly

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "4Gi"
```

In this configuration, the scheduler accounts for **0.5 CPU and 1Gi memory** when placing the Pod on a node. The container can consume up to **2 CPUs of time** under quota mechanics and up to **4Gi** of memory under cgroup limits. Never interpret this as the application **always getting 2 dedicated CPUs** or 4Gi of strictly isolated physical RAM.

If a limit is declared without a request, Kubernetes may default request equal to limit unless another admission-time default applies. `LimitRange` or cluster policies can also mutate resource values; inspect manifests **post-admission**.

## 3. CPU Throttling: Container Still Has Work Yet Runs Out of CPU Time

Suppose a worker has a **2 CPU** limit yet uses an 8-thread executor for heavy JSON parsing. Within a hypothetical 100 ms quota period, the cgroup may have **200 ms total CPU time** distributed across running CPUs. When multiple threads execute simultaneously across multiple cores, the quota can burn out before the period ends; threads are **throttled** until the next period replenishes quota.

```mermaid
sequenceDiagram
    participant W as 8 CPU-bound threads
    participant C as cgroup CPU quota
    participant OS as Linux CPU scheduler
    W->>C: Concurrently request CPU
    C->>OS: Grant remaining CPU time in period
    OS-->>W: Run in parallel, consume quota
    Note over C: Period quota exhausted
    C-->>W: Throttled, wait until next period
    Note over W: Wall-clock latency climbs without code sleeping
```

Common symptoms:

- CPU usage hovers near limit while throughput stops climbing.
- `cpu.stat` shows increasing `nr_throttled` or `throttled_usec`.
- Chunk duration, HTTP p95, and database transaction duration stretch in wall-clock time.
- GC/JIT also compete with worker threads for CPU time.
- Adding executor threads fails to help and sometimes increases scheduling/GC overhead.

**Do not conclude merely from `nr_throttled > 0` that the job is broken or that all latency comes from throttling.** Inspect **growth rate over time**, CPU utilization, queue waits, GC pauses, and throughput. Brief occasional throttling may have minimal impact; sustained throttling on the critical path warrants action.

## 4. Memory Limits: Exceeding Them Does Not "Just Slow Down Like CPU"

Memory limits behave differently from CPU limits:

1. The JVM allocates heap/native memory, buffers, threads, sockets, and page cache.
2. Kernel/cgroups charge memory according to accounting policies.
3. Near the ceiling, the kernel attempts cache reclaim and induces memory pressure.
4. If reclaim falls short, the **OOM killer** terminates a process inside the cgroup; Kubernetes marks the Pod/container `OOMKilled`.

Typical signs include container restarts, dropped broker connections, and `StepExecution` stuck in `STARTED` when the JVM is killed abruptly before updating metadata.

**Distinguish three scenarios:**

| Scenario | Symptom | Interpretation |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | JVM throws exception, may log or write heap dump | Heap cannot hold more objects; can happen **before** cgroup OOM |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer allocation failure | Direct memory cap/pressure; heap is not necessarily full |
| Kernel/container `OOMKilled` | Pod last state reason, `memory.events: oom_kill` | Kernel killed the process due to memory pressure; JVM may **fail to log any exception or heap dump** |

Exit code **137** usually indicates `SIGKILL`, which alone is insufficient to prove OOM: an operator or orchestrator can also send `SIGKILL`. Verify **`reason: OOMKilled`**, cgroup counters, events, and node state before confirming root cause.

## 5. Reading Real CPU/Memory Limits from cgroup v2

On Linux **cgroup v2**, many containers expose controller files under `/sys/fs/cgroup`. Where permitted:

```bash
cat /proc/self/cgroup
cat /sys/fs/cgroup/cgroup.controllers

# CPU quota / period and consumption, throttling stats
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat

# Memory limit, current charge, and OOM events
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

This example assumes **the process's cgroup is mounted directly at `/sys/fs/cgroup`**. In some systemd/container setups, processes live in sub-cgroups or differently namespaced mounts. Identify the **exact cgroup path from `/proc/self/cgroup` and `/proc/self/mountinfo`**, plus parent cgroup limits; never misread the root cgroup and assume the process is uncapped.

### 5.1. Interpreting cpu.max

Example:

```text
cpu.max = 200000 100000
CPU quota ≈ 200000 / 100000 = 2 CPU
```

The two numbers represent `quota` and `period` in microseconds. If it reads `max 100000`, that cgroup **declares no CPU quota at that level**; parent cgroups, cpusets, or scheduler contention can still constrain it.

`cpu.stat` typically includes:

```text
usage_usec      35000000
user_usec       30000000
system_usec      5000000
nr_periods          6000
nr_throttled         850
throttled_usec    9200000
```

These numbers are illustrative. `nr_periods` is total elapsed periods, `nr_throttled` is periods experiencing throttling, and `throttled_usec` is accounted throttled time. **Compare deltas on the same cgroup across identical intervals** rather than treating cumulative counters as current rates.

### 5.2. Interpreting memory.max, memory.current, memory.events

```text
memory.max     4294967296
memory.current 2910851072
memory.events:
  low 0
  high 12
  max 1
  oom 1
  oom_kill 0
```

`4294967296 bytes = 4Gi`. `memory.max=max` usually means no hard cap **at that specific cgroup**. `memory.current` is cgroup accounting, not identical to Java heap used or JVM-only RSS. `memory.events` reports pressure/limit events; `oom` does not always trigger `oom_kill` immediately.

In cgroup v2, `memory.stat` breaks down categories like `anon`, `file`, and `kernel`, separating anonymous memory from file cache/tmpfs and kernel accounting. Pages used by `emptyDir` with `medium: Memory` also consume the memory budget. Do not look only at the heap graph.

## 6. If the System Uses cgroup v1

Some Linux/container environments still use cgroup v1. Common paths:

```bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat

cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
```

This is an **illustrative layout**, not guaranteed across every distro/mount. Negative quota (`-1`) in `cpu.cfs_quota_us` generally indicates no quota at that level. Cgroup v1 CPU `throttled_time` is typically in **nanoseconds**, unlike `throttled_usec` in v2. An astronomically large memory limit in v1 can denote unbounded per kernel/ABI convention, not that the JVM can actually use that much RAM.

**Never mix v1 and v2 metrics** in the same expression or compare throttling times without converting units.

## 7. JVM Memory: Xmx Is Only One Part of the Process

A container's memory budget must accommodate both Java heap and native/off-heap memory:

```mermaid
flowchart TD
    L["Container memory limit"] --> H["Java heap: objects, chunks, caches"]
    L --> M["Metaspace + class metadata"]
    L --> C["JIT code cache"]
    L --> S["Thread stacks + JVM/GC native memory"]
    L --> D["Direct/NIO/TLS/network buffers"]
    L --> N["JNI/native libraries/malloc"]
    L --> F["Page cache, mmap, tmpfs, and kernel charges"]
```

Do not naively treat `memory limit - Xmx` as "free memory" available at will. Other regions grow with threads, connections, payloads, classloading, and GC behavior. File cache is partly reclaimable, yet should not be counted entirely as guaranteed headroom; memory overhead also varies with runtime/kernel and co-located processes in the cgroup.

| Region | Directly Bounded by `-Xmx`? | Growth Drivers |
| --- | --- | --- |
| Java heap | **Yes** (heap ceiling) | Large batch chunks, item graphs, caches |
| Metaspace | No; separate flags | Many classes/classloaders |
| Code cache | No; separate flags | JIT-compiled code |
| Thread stacks | No | Many executor/consumer/GC threads |
| Direct `ByteBuffer` | Outside heap; separate cap mechanisms | Network buffers, streaming |
| JNI/native malloc | No | Compression, TLS, image/parser/native libs |
| cgroup page cache/tmpfs | No | File scans, memory-backed temp files, mmap |

A JVM with `-Xmx2g` **can still** OOM a `3Gi` container if native+file memory exceeds headroom. Conversely, high heap utilization alone does not prove a memory leak; GC may retain reserved/committed heap for expected demand.

## 8. Example RAM Budget for One Worker JVM

Suppose a worker is allocated **memory limit 4Gi = 4096Mi**:

| Budget Line Item (Illustrative) | MiB |
| --- | ---: |
| Java heap target/max | 2253 |
| Thread stacks and JVM/GC/JIT/native | 450 |
| Direct buffers, network, TLS, compression | 350 |
| File cache/tmpfs/kernel accounting and variance | 400 |
| **Planned headroom** | **643** |
| **Total** | **4096** |

With `-XX:MaxRAMPercentage=55.0` and the JVM recognizing the 4Gi limit, theoretical max heap is roughly **2253MiB**. Remaining items are an **illustrative budget**, not exact allocations enforced by the JVM. Measure actual RSS/cgroup memory and high-water marks under benchmark loads.

```text
container_limit
  >= heap_committed_or_resident
   + native_memory
   + direct_and_network_buffers
   + thread_stacks_resident
   + other_charged_memory
   + safety_headroom
```

**A dangerous mistake:** setting `-Xmx4g` inside a `memory.limit=4Gi` container. As heap approaches max, metaspace, thread stacks, buffers, or cache can easily push usage over the hard cap. Yet you also should not hardcode `55%` for every job: workloads with tiny native overhead can afford larger heaps, while heavy I/O/direct-buffer workloads need wider headroom.

### 8.1. Memory Budget by Chunk/Thread Count

Suppose each deserialized item occupies around **300KiB** on the heap, and a worker runs **4 concurrent chunks × 250 items/chunk**:

```text
Minimum item payload ≈ 4 × 250 × 300KiB
                     ≈ 293MiB
```

This omits object headers, input/output copies, queues, SQL batches, retry contexts, message serialization, or caches. If processing retains both `Input` and `Output` simultaneously, peak usage can be far higher. **Do not estimate RAM solely from compressed CSV file sizes or wire JSON sizes**: in-JVM object graph footprints are usually very different.

## 9. JVM Container Awareness and Key Flags

Modern HotSpot/OpenJDK builds (including JDK 17 in supported configurations) enable `UseContainerSupport` by default so the JVM detects cgroup limits for heap/CPU ergonomics. Still, exact behavior depends on **JDK build/update, cgroup version, and runtime**.

Key options:

| JVM Flag | Effect | Notes |
| --- | --- | --- |
| `-XX:+UseContainerSupport` | Enables JVM container detection | Enabled by default on HotSpot JDK 17 |
| `-XX:MaxRAMPercentage=55` | Computes heap cap as % of detected RAM | Does not bound total native memory |
| `-Xmx2250m` | Absolute Java heap cap | If set alongside percentage, `-Xmx` takes precedence for max heap |
| `-XX:InitialRAMPercentage=...` | Sets initial heap size as % | Need not equal maximum |
| `-XX:ActiveProcessorCount=2` | Overrides CPU count used for various JVM ergonomics | Does not change kernel CPU quota or pin two cores |
| `-Xss512k` | Sets stack size per Java thread | Too small risks `StackOverflowError`; test thoroughly |
| `-XX:MaxDirectMemorySize=...` | Caps certain JVM direct buffer allocations | Does not cover all native/JNI allocations |
| `-XX:NativeMemoryTracking=summary` | Enables Native Memory Tracking | Adds overhead; must be enabled at startup |

To inspect how the JVM detects container limits, e.g. in a test environment:

```bash
java -XshowSettings:system -version
java -Xlog:os+container=debug -version
```

Output verbosity depends on the JDK. Use `Runtime.getRuntime().availableProcessors()` to observe what CPU count the JVM sees, but **never assume** it equals `requests.cpu`, `limits.cpu`, or host core count across all versions. `ActiveProcessorCount` changes what the JVM sees; it **creates zero extra CPU time** when quota is tight.

### 9.1. Do Not Set Flags by "Magic Formulas"

For instance, `MaxRAMPercentage=90` might suit a heap-centric app with tiny native overhead, yet for remote chunking with broker buffers, HTTP connections, and compression, 10% headroom may fail. Likewise, `ActiveProcessorCount=32` under a 2-CPU limit will not speed up CPU-bound work; it may coax GC/executors into spawning too many threads.

**Always verify actual max heap** via `jcmd`/JMX and **container `memory.current`** at runtime. If running an older JDK 17 build that misreads cgroup v2, consider upgrading JDK updates before piling on overrides.

## 10. Illustrative Kubernetes Deployment for Remote Workers

Example Spring Batch worker receiving `StepExecutionRequest` or `ChunkRequest` from a broker, deployed as a 4-replica `Deployment`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-batch-worker
spec:
  replicas: 4
  selector:
    matchLabels:
      app: invoice-batch-worker
  template:
    metadata:
      labels:
        app: invoice-batch-worker
    spec:
      containers:
        - name: worker
          image: example.invalid/invoice-batch-worker:5x
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=55.0"
```

The image is a **placeholder**, omitting broker config, secrets, health checks, termination grace periods, and storage; **it is not a complete production manifest**. In real deployments, inspect final resource values applied by admission/`LimitRange`.

In this example:

- **4 worker JVMs**, each with nominal limits of **2 CPU, 4Gi**.
- Total nominal limit across the worker pool is **8 CPU and 16Gi** when all four replicas run, though node scheduling/quotas/overhead and contention still shape real throughput.
- `requests.cpu=500m` and `requests.memory=1Gi` are lower than limits, so Pods generally land in **Burstable** QoS unless configured otherwise; never treat a 1Gi request as a guarantee that 4Gi is always freely available.
- Each replica has its **own heap/pools/threads**. If 4 workers each maintain a 20-connection HTTP pool, the cluster can open roughly 80 HTTP connections; memory and FDs are accounted per JVM/node.

Never run **duplicate manager job launches** inside every replica of a worker Deployment; managers and workers play distinct roles in remote partitioning/chunking. Replicas should consume work via broker/partition handlers with idempotency keyed by business ID.

## 11. Thread Count Is Not CPU Core Count

Consider two workload classes:

| Processing Type | Behavior When Adding Threads Under Same CPU Limit | What to Measure |
| --- | --- | --- |
| **CPU-bound**: large JSON parsing, hashing, encryption, math | Adding threads past available CPU time rarely boosts throughput; can raise context switching and GC pressure | CPU usage, throttling, items/s, GC CPU |
| **I/O-bound**: waiting on HTTP, JDBC, broker | More threads can help because several are blocked | HTTP/JDBC pools, upstream quotas, pending queues, memory/FDs |
| **Mixed**: read DB → HTTP → transform → write DB | Bottleneck can shift from CPU to pools/APIs | Measure each phase instead of inferring from one metric |

**CPU-bound example:** if each item consumes roughly **20ms CPU time** and the container has a 2-CPU quota, theoretical throughput ceiling before overhead is:

```text
2 CPU-seconds per second / 0.020 CPU-seconds per item
= roughly 100 items/second
```

Adding 32 worker threads will not turn that CPU-time ceiling into 1,600 items/s. For I/O-bound work, throughput can scale past CPU count only if HTTP/DB/brokers, memory, and FDs permit.

## 12. Bounded TaskExecutor for a Multi-Threaded Step

A Spring-managed `ThreadPoolTaskExecutor` with a bounded queue:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchExecutorConfiguration {

    @Bean("batchTaskExecutor")
    ThreadPoolTaskExecutor batchTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("invoice-step-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

With queue capacity 16, the executor scales up to **`corePoolSize`** first; only once the queue fills does it create additional threads up to **`maxPoolSize`**. Never assume `maxPoolSize=4` means four threads are always running. Tasks are rejected when total capacity fills; monitor `active/queued/rejected` and choose an explicit backpressure policy.

Illustrative Spring Batch 5.x step wiring:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> reader,
        ItemProcessor<Invoice, InvoiceResult> processor,
        ItemWriter<InvoiceResult> writer,
        ThreadPoolTaskExecutor batchTaskExecutor) {

    return new StepBuilder("invoiceStep", jobRepository)
            .<Invoice, InvoiceResult>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(batchTaskExecutor)
            .build();
}
```

This method lives inside a `@Configuration` class, assuming `Invoice`/`InvoiceResult` DTOs, reader/processor/writer beans, and batch infrastructure. **Never blindly run a stateful reader/writer across multiple threads.** Before enabling an executor, verify thread-safety contracts, listeners, transaction state, and restartability; many workloads fit **partitioning by ID/file range with per-partition `@StepScope` readers** better.

In Spring Batch 5.x, tasklet step `throttleLimit` is **deprecated**; concurrency caps are also governed by repeat operations/step infrastructure. If tuning beyond defaults, consult your exact version's APIs and custom `RepeatOperations` instead of raising `maxPoolSize` and assuming all threads are used.

## 13. Partitioning: Bounding Active StepExecutions

A job with `gridSize=64` does not mean 64 partitions run concurrently on one worker. Actual concurrency is constrained by `PartitionHandler`, `TaskExecutor`, consumer/worker processes, and resource quotas:

```text
Remote partitioning:
  Manager creates 64 partitions
  4 worker processes
  2 concurrent partition executions per worker
  => nominal maximum of about 8 active partitions

Local partitioning:
  Manager creates 64 partitions
  One TaskExecutor with 6 active threads
  => nominal maximum of about 6 active partitions
```

**Size memory to active concurrency**, not merely total partition count. If each active partition holds 250MiB (reader buffers, processor caches, item graphs, output), 8 concurrent partitions can add roughly **2Gi** atop base overhead and shared pools; under a 4Gi worker limit, that may be excessive.

Keep partition identities stable to restart the same `JobInstance` cleanly. When a job fails with OOM, never arbitrarily rename partition keys/ranges to "fix" it if metadata already checkpointed old keys. You can lower **concurrency** while preserving **partition naming and snapshots**; test framework recovery before rollout.

## 14. Chunk Size, Prefetch, and Queues Are Memory Multipliers

Raising `chunk(100)` to `chunk(5000)` can trim transaction overhead, yet raises the items held on heap inside a single transaction. Remote chunking also serializes/copies items into `ChunkRequest`; broker listener prefetch and in-RAM queues can multiply peak memory.

Example:

```text
8 in-flight chunks × 200 items/chunk × 50KiB decoded/item
= 80,000 KiB ≈ 78MiB minimum payload
```

That figure **excludes** message headers, object copies, processor outputs, intermediate deserializer buffers, DLQ/reply queues, or temporary `byte[]` arrays. If clients keep multiple copies of the same chunk, peak memory climbs far higher.

| Parameter Raised | Potential Benefit | Memory Risk |
| --- | --- | --- |
| Chunk size | Fewer commits/roundtrips | Large batch item graphs, DB batches, and rollbacks |
| Executor threads | More CPU/I/O concurrency | Thread stacks, concurrent chunks, context switches |
| Queue capacity | Absorbs bursts | Queues hold payloads and get scanned by GC |
| Broker prefetch | Reduces delivery roundtrips | Many unacked messages/decoded chunks on workers |
| `gridSize` | Finer workload slicing | Metadata/manager buffers; active partitions depend on handler |
| HTTP/JDBC pools | Cuts connection wait times | Sockets, native buffers, and DB/server load |

**Principle:** use **bounded** queues and explicit backpressure. If a manager reads items faster than workers process them, unbounded queues move the backlog from the broker onto the heap; GC spikes and OOM can strike before upstream notices. With in-RAM `QueueChannel`, ensure capacity and delivery/ACK boundaries align with restarts.

## 15. Distinguishing Four Types of "Slow Job Due to Resources"

| Observation | Likely Cause | Evidence to Collect |
| --- | --- | --- |
| CPU near quota, `nr_throttled` and `throttled_usec` climbing rapidly | Cgroup CPU throttling | Cgroup deltas, CPU usage, items/s, chunk p95 |
| Heap used climbs to max, nonstop GC, eventually `Java heap space` | Insufficient heap or object retention/leak | GC logs, heap dump/test, allocation profile |
| Heap stable yet `memory.current` near limit, container `OOMKilled` | Native/direct/file cache/tmpfs/kernel charges or off-heap retention | `memory.stat`, NMT, thread counts, buffers, events |
| CPU low, memory headroom ample, throughput still low | JDBC/HTTP/broker pools, DB locks, I/O, or lack of runnable tasks | Pool pending, SQL waits, broker queues, executor stats |

**Do not diagnose from a single chart.** CPU throttling can stretch GC pauses; memory pressure can trigger reclaim and spike latency; HTTP timeouts can trigger worker retries, holding chunks longer and growing heap. Build a **cause-and-effect timeline** instead of concluding from high CPU alone.

### 15.1. CPU Throttling Differs from GC Pauses

A GC pause stops application threads while the JVM reclaims heap, whereas CPU throttling comes from the kernel cgroup metering CPU time. Both can happen together:

```text
T0  CPU quota exhausted
T1  GC threads must wait for CPU
T2  Wall-clock GC pause longer than expected
T3  Worker processes chunk slower
T4  Manager or HTTP client hits timeout
```

Seeing a GC pause and blindly enlarging heap may miss the CPU quota root cause. Conversely, if GC truly burns most of the CPU, raising the CPU limit may merely let the job burn CPU faster while live objects still lack heap. Measure **GC frequency, pause durations, allocation rate, CPU throttling, and committed throughput**.

## 16. JVM GC Diagnostics and Native Memory Tracking

In a test environment where you control JVM flags, enable GC logging:

```bash
java \
  -XX:MaxRAMPercentage=55.0 \
  -Xlog:gc*:file=/var/log/batch/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar invoice-worker.jar
```

The log directory must exist, be writable, and have rotation policies. Avoid overly verbose logging in production without accounting for storage, I/O, and performance impact. `GC logs` reveal heap behavior and pauses; **they cannot directly expose total native memory**.

Useful `jcmd` commands (requiring attach permissions and matching JDK/tools):

```bash
PID=12345

jcmd "$PID" VM.flags
jcmd "$PID" VM.info
jcmd "$PID" GC.heap_info
jcmd "$PID" Thread.print

# Only useful if the JVM enabled NMT at startup:
jcmd "$PID" VM.native_memory summary
```

**Native Memory Tracking (NMT)** must be enabled at JVM startup, e.g., `-XX:NativeMemoryTracking=summary`. It breaks down a portion of JVM-tracked native allocations (threads, classes, code, GC, etc.), yet **is not guaranteed to cover all native libraries, page cache, or cgroup memory**. NMT adds overhead, so measure in an appropriate environment.

Never run `jcmd` on JVMs outside your administrative authority, never attach recklessly on memory/CPU-starved hosts, and never write huge heap dumps to nearly full filesystems. Once a container is `OOMKilled`, the JVM is gone and cannot be attached to; rely on **historical metrics, cgroup events, and logs from the prior run**.

## 17. Kubernetes Diagnostics: Which Process Hit a Limit?

In namespaces where operators hold access, these commands gather evidence:

```bash
# Current metrics (requires metrics-server or compatible pipeline)
kubectl top pod invoice-batch-worker-xyz --containers -n batch

# Events, requests/limits, last terminated reason, restart count
kubectl describe pod invoice-batch-worker-xyz -n batch

# Previous container logs if still available
kubectl logs invoice-batch-worker-xyz -n batch --previous

# Inspect terminated container status
kubectl get pod invoice-batch-worker-xyz -n batch \
  -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
```

`invoice-batch-worker-xyz` and `batch` are **hypothetical** names. These commands only gather read-only information; they do not alter the cluster and do not require cluster-admin if RBAC grants read access. `kubectl top` is a point-in-time snapshot rather than a peak/historical chart; `metrics-server` may be absent or omit metrics.

When `describe` reports `OOMKilled`:

1. Correlate the **timestamp** with memory usage and `memory.events`.
2. Check `heap.max`, Java GC, direct buffers, thread count, and input/chunk sizes.
3. Look for spikes from prefetch/retries, JSON payloads, caches, or data compression.
4. Check for **sidecars** or Pod-level resource limits; do not assume every process in a Pod shares the same cgroup/limit.
5. Check node pressure/eviction events to distinguish **in-container OOM** from **Pod eviction caused by node memory pressure**.

Exit code 137 without a `reason` remains **insufficient proof**. Do not force an OOM conclusion and raise the wrong memory limit.

## 18. Spring Boot Actuator, Micrometer, and Cgroup Metrics

A worker dashboard should cover:

| Layer | Metrics | Meaning |
| --- | --- | --- |
| JVM heap | `jvm.memory.used`, `jvm.memory.max` by area | Heap and nonheap pressure, depending on metric tags |
| JVM threads | `jvm.threads.live`, `jvm.threads.peak` | Detect abnormal thread growth |
| JVM GC | pause count/time, allocation rate (if available) | GC cost under the same workload |
| JVM direct buffers | `jvm.buffer.memory.used` (if binder available) | Subset of NIO direct/mapped buffers |
| Process CPU | `process.cpu.usage`, CPU time | CPU demand; not CPU throttling |
| Cgroup CPU | `cpu.stat`, usage/throttling | Confirms kernel cgroup quota enforcement |
| Cgroup memory | `memory.current`, `memory.max`, `memory.events`, `memory.stat` | Reconciles total memory charge |
| Spring Batch | read/write/skip/rollback, chunk durations, `StepExecution` | Real progress and side effects |
| Downstream | JDBC/HTTP pool active/pending, broker backlog | Bottlenecks outside CPU/memory |

Exact metric names depend on Spring Boot/Micrometer/exporter versions; **never assume** every metric exists or carries identical semantics. `jvm.memory.used` measures JVM memory areas, **not cgroup `memory.current`**. Likewise, `container_memory_working_set_bytes` from Kubernetes/cAdvisor exporters is **not identical** to `memory.current` due to cache-exclusion rules.

With exporters providing standard counters, a throttled-period ratio can conceptually look like:

```promql
rate(container_cpu_cfs_throttled_periods_total[5m])
/
rate(container_cpu_cfs_periods_total[5m])
```

This is an **example metric query**, with no guarantee those exact names exist in every cgroup v2/monitoring stack. Filter accurately to the container/pod, guard against zero denominators, and prevent labels from double-counting previous containers after restarts. This ratio reflects **fraction of periods throttled**, not "fraction of CPU time lost," and does not by itself prove the job's primary bottleneck.

### 18.1. Track Both Utilization Ratios and Growth Rates

```text
memory_utilization = memory_current_bytes / memory_limit_bytes
heap_utilization   = heap_used_bytes / heap_max_bytes

CPU demand        ~= delta CPU usage time / delta wall time
Throttling signal  = delta nr_throttled, delta throttled_usec
```

These expressions are an **analytical framework**, omitting counter resets across container restarts or multi-CPU/parent-cgroup nuances. Never attach per-item/`stepExecutionId` metric labels across large partition counts or cardinality will explode; keep detailed IDs in logs/traces.

## 19. Diagnosing the JVM with the Java Management API

With JDK 17, you can periodically log heap, nonheap, thread count, and JVM-reported CPU count:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.ThreadMXBean;

public final class BatchResourceSnapshot {
    private BatchResourceSnapshot() {}

    public static void log() {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        long heapUsed = memory.getHeapMemoryUsage().getUsed();
        long heapMax = memory.getHeapMemoryUsage().getMax();
        long nonHeapUsed = memory.getNonHeapMemoryUsage().getUsed();
        int availableProcessors = Runtime.getRuntime().availableProcessors();

        System.out.printf(
                "processors=%d liveThreads=%d heapUsed=%d heapMax=%d nonHeapUsed=%d%n",
                availableProcessors,
                threads.getThreadCount(),
                heapUsed,
                heapMax,
                nonHeapUsed);
    }
}
```

In production apps, emit sampled metrics/timers rather than printing to stdout on every item. `availableProcessors` can influence executor/GC defaults; **do not rely on it alone to determine true CPU quota**.

To measure process CPU time, HotSpot often provides `com.sun.management.OperatingSystemMXBean.getProcessCpuTime()`, though availability varies by JVM/OS. MXBean heap + nonheap **still misses** many native allocations and page cache; cross-check against cgroup metrics.

## 20. CPU/Memory Limits and Spring Batch Restartability

A manager or worker killed by OOM or severely throttled can trigger:

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant DB as Database/JobRepository
    M->>Q: Dispatch partition/chunk
    Q->>W: Request
    W->>DB: Commit several chunks
    Note over W: Memory spikes, OOM kill
    Note over W: JVM cannot run close/listeners
    Q-->>Q: Request may redeliver
    M->>DB: Completion/timeout state may not be final
    Note over M,DB: Must reconcile, restart exact execution when valid
```

In **remote partitioning**, each worker `StepExecution` has partition metadata/`ExecutionContext`; an abrupt process death can leave executions in `STARTED`. In **remote chunking**, the manager reads items and awaits `ChunkResponse`; a worker may commit business writes before losing the reply, causing request redelivery.

Critical implications:

- **Container restart is not `JobInstance` restart.** Kubernetes spawns a new process without automatically transitioning crashed `StepExecution` records to `FAILED` safely.
- `@PreDestroy`, `ItemStream.close()`, and shutdown hooks **are not guaranteed to run** under kernel `SIGKILL`/OOM kill.
- Broker ACK and business DB commit **do not share an atomic transaction by default**.
- When workers call APIs/payments/emails, external side effects may have succeeded before the crash.
- `ExitOnOutOfMemoryError` triggers only when the JVM detects and throws a Java OOME; **it does not substitute for handling cgroup OOM kills**.

Therefore, any runbook that raises memory limits and restarts must inspect **`JobRepository`/`ExecutionContext`, request/reply queues, worker ownership, and business idempotency**.

## 21. Crash After Commit But Before Reply

Suppose a worker processes partition `invoiceWorker:partition03`:

```text
T1: Worker reads IDs [300000, 400000)
T2: Chunk transaction #40 commits to business DB
T3: Memory spikes while serializing reply/payload
T4: Kernel OOM-kills worker before ACK or sending StepExecution reply
T5: Broker redelivers the same request or manager restarts job
```

If the writer simply runs `UPDATE balance SET total=total+:amount` without deduplication, records committed at T2 can be added twice. Proper design requires a **business operation key/conditional update/idempotent upsert** or matching checkpoint/transaction guarantees.

**Never delete `BATCH_STEP_EXECUTION` rows or manually flip `STATUS='FAILED'` because of an OOM.** Older workers might still be running during timeouts/split-brain events. Confirm the old process is dead or fenced, then use `JobOperator.restart(...)` or metadata-compatible orchestration — never invent fresh identifying `JobParameters` and pretend that is a resume.

### 21.1. When CPU Throttling Causes False Timeouts

A tight CPU quota can stretch chunk/step execution, triggering HTTP `responseTimeout`, listener heartbeat failures, or manager repository/reply timeouts. A timeout **does not prove the worker is dead**. Before resending requests, verify process liveness, activity, `StepExecution`, and business outputs; redelivering while the old worker is still active risks duplicate processing.

Set timeouts from **real p95/p99 measurements under the target CPU limit**, not from an unthrottled developer workstation.

## 22. Manager and Workers Should Have Separate Budgets

In remote partitioning:

- **Manager:** creates partitions/`StepExecution`, dispatches requests, collects replies or polls `JobRepository`, holds aggregate state.
- **Worker:** reads source data, runs processors/writers, manages buffers and transactions; typically consumes more CPU/memory for item-heavy processing.

In remote chunking:

- **Manager:** owns the reader, slices chunks, serializes requests, and may hold pending `ChunkRequest/ChunkResponse`; memory pressure can be substantial.
- **Worker:** deserializes, runs processors/writers, connects to DBs/APIs, and replies; CPU/memory scales with business logic.

Never assume "light manager, heavy worker" fits every topology. If a remote-chunking manager reads millions of items into an unbounded queue, **the manager can OOM before the workers**. For reply aggregation, pending response maps and correlation windows also need caps and timeouts.

Use **separate requests/limits, thread/pool sizing, and alerting** for managers and workers based on load tests. Do not run multiple concurrent `JobInstance` executions inside one manager process if their combined memory exceeds budget.

## 23. Requests/Limits and the Horizontal Pod Autoscaler

CPU-based HPA typically compares actual CPU usage against **CPU request**, not CPU limit. For example, a worker with `request=500m` using `400m` registers roughly **80% request utilization**, even if the container limit is 2 CPUs.

Design consequences:

- Setting requests too low can trigger premature HPA scale-ups.
- Adding Pods raises **total CPU/memory requests and DB/HTTP/broker connections**, with no guarantee upstream can absorb them.
- Batch workers see fluctuating backlogs; queue depth/lag or pending partitions can reflect demand better than CPU utilization in several topologies.
- A Pod crash-looping on OOM does not become healthy by adding more replicas.
- CPU usage near the limit may indicate throttling; inspect throttling metrics before concluding scale-up helped.

HPA, event-driven scaling, and elastic worker pools are **additional operational tools**; Spring Batch does not automatically preserve partition ownership, idempotency, or `JobInstance` concurrency when Pod counts shift.

## 24. Low Resource Requests Can Cause Pod Eviction

Memory requests guide scheduler placement and influence QoS/eviction behavior. If a request is far lower than real usage, a Pod may run fine on an idle node yet get **evicted** when the node hits memory pressure. Eviction differs from a process exceeding `memory.max` and getting cgroup OOM-killed; inspect Pod reasons/events.

| Event | Symptom | Action |
| --- | --- | --- |
| Insufficient request capacity on nodes | Pod `Pending` / `Unschedulable` | Check node allocatable, resource requests, quotas |
| Low CPU limit | Slow worker, throttling | Measure `cpu.stat`, throughput, concurrency |
| Container hits memory limit | `OOMKilled`, rising restart count | Analyze cgroup memory, heap/native/queues |
| Node memory pressure | Pod `Evicted` or node events | Inspect requests/QoS/priority, node pressure |
| JVM/reader memory leak | Memory climbs with item count, never plateaus | Profile heap/native, check close lifecycles |
| Downstream overload | Low CPU, 429s/DB timeouts | Lower concurrency, tune quotas and retries |

Do not raise requests/limits on gut instinct. **Overly large requests** prevent Pods from scheduling even when the workload needs less; **overly small requests** let the scheduler overcommit nodes, creating unpredictable performance and eviction risks.

## 25. Four Principles to Reduce Peak Memory

### 25.1. Stream Instead of Materializing the Entire Dataset

Never `readAll()` millions of items into a `List` before running the batch if streaming/chunked readers work. `ItemReader` should yield items incrementally; processors transform item by item; writers flush measured chunks.

### 25.2. Avoid Unbounded Per-Item State Retention

Maps like `Map<Id, Payload> processedSoFar` grow with dataset size rather than active concurrency. When deduplication is needed, use **unique constraints/business keys** or durable partitioned/TTL stores instead of keeping every ID in heap until job completion.

### 25.3. Cap Parallelism and Concurrent Buffers

Measure concurrent chunks × item object size, in-flight HTTP/JDBC requests, broker prefetch, and queues. Lowering `chunk size` or `prefetch` can boost stability even though transaction count rises. Align timeouts, retries, and backpressure so queues do not pile up after brief blips.

### 25.4. Isolate Workloads with Distinct Memory Footprints

If PDF/ZIP parsing or ML enrichment allocates huge native buffers, consider a **dedicated worker pool** with its own memory limit and concurrency rather than mixing it with lightweight steps in the same process. That isolates blast radius when an unusually large item arrives.

**Optimization is not only to avoid OOM:** steady memory reduces GC overhead, makes durations/timeouts predictable, and lowers retry-storm risk.

## 26. Sizing Formula for Worker Cluster CPU and Memory

Suppose one worker is configured with:

```text
CPU request/worker     = 500m = 0.5 CPU
CPU limit/worker       = 2 CPU
Memory request/worker  = 1Gi
Memory limit/worker    = 4Gi
Worker replica count   = 4
```

Nominal totals:

```text
Cluster worker CPU requests    = 4 × 0.5 = 2 CPU
Cluster worker CPU limits      = 4 × 2   = 8 CPU
Cluster worker memory requests = 4 × 1Gi = 4Gi
Cluster worker memory limits   = 4 × 4Gi = 16Gi
```

These are only **declared totals**. Node allocatable capacity, system-reserved memory, placement, replica readiness, networking, DB/server quotas, and co-located processes govern actual execution capacity. Furthermore, a parent cgroup or namespace ResourceQuota can enforce bounds not shown by simple multiplication.

### 26.1. Computing CPU Demand/Item from Benchmarks

If in a defined workload one item averages `0.015 CPU-second` to parse/transform:

```text
Target throughput       = 200 items/second
Theoretical CPU demand  = 200 × 0.015 = 3 CPU
```

If 4 workers each have a 1-CPU limit, total 4-CPU limit may suffice *for raw item CPU time*, **excluding GC, serialization, reads/writes, retries, and headroom**. Benchmark under real throttling. If per-item CPU scales with payload size, plan using p95/p99 distributions rather than just averages.

### 26.2. Size Memory to Peaks, Not Averages

Prioritize measuring **peak cgroup memory** in realistic runs across these phases:

1. Cold start and classloading/JIT warmup.
2. Input read/deserialization bursts.
3. Largest chunks and writer buffers.
4. Pending work accumulated during retries/backoff.
5. Worker reconnects after broker outages.
6. GC running inside CPU quota constraints.
7. Shutdown/restart and draining in-flight tasks.

Choose headroom from measured variance and failure modes. Never set a hard limit from `avg(memory.current)`, as a brief spike can still trigger an OOM kill.

## 27. Runbook: Job Slow, CPU Throttled, or OOMKilled

### Step 1 — Isolate the Scope

Record `jobInstance`/`jobExecutionId`, step, manager/worker role, Pod/container, incident timestamp, JDK version, and requests/limits config. Confirm whether the **old process is still alive** or already restarted.

### Step 2 — Gather Timeline Evidence

Correlate `cpu.stat`, `memory.current/events/stat`, CPU/heap/GC metrics, thread counts, executor active/queued counts, JDBC/HTTP pending, broker lag, and `StepExecution` counters. For OOM kills, pull events and metrics from the **pre-restart container**, not just the fresh container.

### Step 3 — Classify

| Primary Signal | Decision Direction |
| --- | --- |
| Sharp rise in `nr_throttled` + CPU usage near quota | Inspect CPU limit, lower CPU-bound threads, or raise quota with evidence |
| Low CPU yet high HTTP/JDBC pending | Tune downstream/connection pools; do not rush to add CPU |
| Heap repeatedly full and GC fails to reclaim enough | Profile retention, shrink chunks/caches, raise heap if budget allows |
| Heap steady, `memory.current` very high | Check native/direct/thread stacks/tmpfs/file cache; do not just raise `Xmx` |
| Pod `OOMKilled` right after broker reconnect | Measure prefetch/message buffers/retry storms and peak memory |
| Node `Evicted` | Inspect requests, QoS, node pressure; do not confuse with cgroup OOM |

### Step 4 — Relieve Pressure Without Breaking Correctness

Lower worker concurrency, bounded queues/prefetch, chunk sizes, or fan-out; adjust JVM heap/native headroom and resource limits using load tests. When scaling workers, recalculate DB connections, HTTP quotas, and per-node memory. Keep partition ranges/keys and business snapshots stable across restarts.

### Step 5 — Recover Spring Batch

Confirm old managers/workers are no longer processing the same partitions; reconcile `JobRepository`/`ExecutionContext`, pending requests/replies, and committed side effects. Once `JobExecution` is validly restartable, use controlled `JobOperator`/orchestrator mechanisms; never manually edit `BATCH_*` tables or spin up an unintended new `JobInstance`.

### Step 6 — Verify

The job must finish with a valid final status **and** zero missing or duplicate input/output business keys. Compare throughput, p95 chunk duration, CPU throttling, and peak memory before/after. If raising the limit still leaves memory climbing steadily over time due to a leak, the incident is not resolved.

## 28. Controlled Failure Injection and Load Testing

A safe lab uses an **isolated test environment**, fixed datasets, and simulated HTTP/DB/broker latencies. Never intentionally induce OOMs in production.

1. **CPU-bound baseline:** measure 1 worker, 1 CPU limit, threads 1/2/4/8; check throughput, CPU throttling, and context-switch trends.
2. **I/O-bound workload:** call mock HTTP with 300ms delay; measure threads 2/4/8 alongside HTTP pool/rate quotas.
3. **Varying CPU quota:** hold workload constant, test 500m/1/2 CPU limits on a test process; compare `cpu.stat` and chunk p95.
4. **Heap memory pressure:** increase input item sizes and bounded chunk sizes; measure heap used, GC, and peak `memory.current`.
5. **Native memory case:** exercise mock network/direct buffers; verify why heap used stays low while cgroup memory climbs.
6. **Prefetch/queue burst:** release a backlog of chunks after a broker outage; prove bounded queues prevent unbounded memory growth.
7. **Kill worker after business commit before ACK:** verify idempotency and accurate redelivery.
8. **Manager timeout under CPU throttling:** keep worker alive yet slow; verify duplicate partitions are not blindly redispatched.
9. **Pod OOM test:** in a sandbox only with a tight hard cap, observe `OOMKilled`, memory events, and controller restarts.
10. **Pod eviction simulation:** in a controlled test environment, study node pressure/QoS without impacting nodes shared with other users.
11. **Remote partitioning 4→8 workers:** measure throughput, total DB connections, HTTP quotas, and per-JVM CPU/memory peaks.
12. **Large-payload remote chunking:** compare chunk sizes 100/500/1000, prefetch 1/4/8, and heap/response latency.
13. **Soak run:** execute consecutive `JobInstance` runs; verify heap/nonheap plateau rather than leaking per job.
14. **Recovery drill:** restart the same `JobInstance` after valid failure and reconcile exact business outputs and `StepExecution` states.

### Sample Results Recording Table

| Case | Workers | CPU Limit/Worker | Memory Limit/Worker | Active Partitions | Committed Items/s | CPU Throttle | Peak Memory | Missing/Duplicate |
| --- | ---: | --- | --- | ---: | --- | --- | --- | --- |
| A | 1 | 1 | 2Gi | 1 | Measure | Measure | Measure | Measure |
| B | 1 | 1 | 2Gi | 4 | Measure | Measure | Measure | Measure |
| C | 4 | 2 | 4Gi | 8 | Measure | Measure | Measure | Measure |
| D | 8 | 2 | 4Gi | 16 | Measure | Measure | Measure | Measure |

This is an **experiment plan, not executed benchmark results**. Keep inputs, snapshots, downstream latencies, and database resources consistent when comparing.

### Post-Failure Verification Invariants

```text
Input unique business IDs                = 100,000
Output unique business IDs               = 100,000
Missing IDs                              = 0
Duplicate committed business operations  = 0
Unexpected partition overlap             = 0
Final JobExecution status                = COMPLETED after valid recovery
Unreconciled requests/replies            = 0 per operational policy
```

**Correct outputs matter more than thread counts.** If throughput rises while side effects duplicate or checkpoints fail to restart, that resource configuration is unfit for production batch.

## 29. Common Mistakes

| Mistake | Why Is It Wrong? | Right Approach |
| --- | --- | --- |
| "CPU request = CPU hard cap" | Requests mainly guide scheduling/weights | Inspect limits/quotas and real CPU throttling |
| "Hitting CPU limit kills the Pod" | CPU quotas typically cause throttling | Measure `cpu.stat` and latency |
| "Memory limit behaves like CPU limit, only slower" | Memory pressure can trigger OOM kill | Track events/peaks; distinguish reclaim vs. OOM |
| "`-Xmx` is all the RAM the JVM uses" | Native/direct/stacks/cache live outside heap | Build a complete container budget |
| "Heap used is 60%, so OOMKilled is impossible" | Cgroup memory includes native/file charges | Read `memory.current/stat` and NMT |
| "Exit 137 always means OOMKilled" | `SIGKILL` can come from multiple sources | Check terminated reason/events |
| "4x threads = 4x speed" | CPU quota/DB/API/locks constrain scaling | Benchmark CPU vs. I/O workloads |
| "`gridSize=64` means 64 active partitions" | Depends on handler/executor/workers | Measure actual concurrency |
| "Set heap equal to container memory limit" | Leaves zero headroom for native/GC/JIT | Set max heap below limit per workload |
| "With 2-CPU quota, just set ActiveProcessorCount=16" | Creates zero extra CPU time | Override only based on testing |
| "`kubectl top` alone shows peak memory" | Point-in-time snapshot misses spikes/OOMs before restart | Retain time-series metrics and cgroup events |
| "CPU HPA scales against CPU limit" | Usually computes utilization against CPU request | Verify HPA target semantics |
| "Restarting the Pod equals restarting Spring Batch" | Does not automatically create a valid restart execution | Reconcile `JobRepository` and orchestrator |
| "On OOM, resend all messages" | Business side effects may already have committed | Idempotency + checkpoint/reconciliation |
| "Disabling checkpoints to save RAM is always good" | Can lose restart positions | Design item streams and idempotency |
| "Unbounded queues prevent losing tasks" | Turns backlogs into heap OOMs | Bounded queues + durable brokers/backpressure |
| "Adding replicas has no side cost" | Multiplies pools, DB connections, CPU/memory/node cost | Size cluster-wide |

## 30. Self-Check Questions

**Question 1.** A Kubernetes container has `requests.cpu=500m` and `limits.cpu=2`. A worker using 1 CPU exceeds its request—will it inevitably be throttled at 500m?

**Answer:** It exceeds the request, yet request is not a hard cap. The container can consume CPU time up to its 2-CPU limit depending on quota and real node contention.

**Question 2.** When hitting a CPU limit, what does the kernel usually do? Is it the same as hitting a memory limit?

**Answer:** CPU normally triggers **throttling**; memory can trigger an **OOM kill** if reclaim cannot keep up. They are two distinct mechanisms.

**Question 3.** With a 4Gi container limit, is JVM `-Xmx4g` a safe configuration?

**Answer:** Not by default. Heap is only part of RAM; metaspace, stacks, direct/native buffers, GC/JIT, and page cache also consume memory. Leave headroom and benchmark realistically.

**Question 4.** Does `memory.max=max` in a cgroup mean the JVM has no memory limit system-wide?

**Answer:** No. Parent cgroups, node memory, container runtimes, and OOM/eviction policies can still impose limits.

**Question 5.** Roughly what CPU quota does `cpu.max = 150000 100000` represent?

**Answer:** `1.5 CPU`, from `150000/100000`, assuming no tighter external bounds.

**Question 6.** Heap used drops after GC, yet `memory.current` stays very high. What should you inspect?

**Answer:** Direct/native allocations, thread stacks, class metadata, mmap/page cache/tmpfs, cgroup `memory.stat`, and NMT—not just raising `Xmx`.

**Question 7.** Why do 8 workers × 4Gi not guarantee a node can always handle 32Gi of batch workload?

**Answer:** Node allocatable/overhead, memory accounting, scheduling, parent cgroups, and other processes also consume RAM. That sum is merely declared limits, not strictly reserved physical memory.

**Question 8.** A worker is `OOMKilled` after committing a chunk but before replying. Is restarting the worker guaranteed not to write duplicates?

**Answer:** No. The broker may redeliver the request. You must verify `JobRepository`/`ExecutionContext` and business idempotency, especially for external APIs.

**Question 9.** Raising chunk size from 100 to 5000 cuts transaction count; why can it still slow down the job or cause OOM?

**Answer:** It enlarges simultaneous item graphs and buffers, rollback scope, and GC pressure, and can hold transactions/DB locks longer. Measure peak memory and committed throughput.

**Question 10.** `kubectl top` shows 2Gi RAM currently used, yet the Pod was just `OOMKilled` at a 4Gi limit. Is that a contradiction?

**Answer:** No. `kubectl top` is a snapshot of the **current** container, likely after a restart; the prior process's spike is gone. Inspect historical metrics and OOM events.

**Question 11.** HPA targets 80% CPU utilization. If request is 500m, what % of request does 400m usage represent?

**Answer:** About `80%` of request, regardless of whether the container CPU limit is 1 or 2 CPUs.

**Question 12.** When CPU usage is low yet the batch is slow, should you immediately raise the CPU limit?

**Answer:** No. Check reader/DB locks, HTTP/JDBC pool pending, broker backlogs, thread counts, and I/O waits; CPU may not be the bottleneck.

## 31. References

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, CPU throttling, memory OOM, scheduling, and units.
- [Kubernetes — Pod Quality of Service](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/): Guaranteed/Burstable/BestEffort and eviction behavior.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): CPU utilization relative to requests, scaling algorithms.
- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `memory.max`, `memory.current`, and `memory.events`.
- [Oracle Java 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `UseContainerSupport`, `MaxRAMPercentage`, `ActiveProcessorCount`, and GC/JVM flags.
- [Java 17 — ManagementFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ManagementFactory.html): inspecting heap/nonheap/thread management.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, and distributed processing.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): transactions/chunks and checkpoints.
- [Spring Framework — ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max/queue capacity and executor lifecycle.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): managing job execution restarts/stops.

**Remember:** **CPU and memory limits** are **container/process-level boundaries**, not merely thread pool sizes or Java heap sizes. CPU limits typically lead to **throttling**, memory limits can cause **OOM kills**, and `requests` serve scheduling/resource weighting rather than replacing limits. To scale Spring Batch safely, **observe cgroups + JVM + Batch + downstream together, budget both heap and native memory, bound active partitions/chunks/queues, prevent retry storms, and reconcile checkpoints/idempotency after any crash**. Sizing succeeds only when **accurate committed throughput rises**, not merely when thread counts or CPU/memory limits are larger.
