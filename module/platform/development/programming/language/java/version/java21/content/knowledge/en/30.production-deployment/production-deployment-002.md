# Setting Appropriate CPU, Memory Limits, and Heap in Containers

When running Java 21 in Docker or Kubernetes, CPU and memory limits must be configured so that the JVM accurately understands the container's allocated resources while leaving enough memory for both the heap and native regions. The heap is not the entire memory footprint of the process: metaspace, code cache, thread stacks, direct buffers, native libraries, and garbage collector activity also consume memory within the container limit.

A solid configuration starts from the container's resource limits, then measures the real workload to choose heap size, the number of processors visible to the JVM, and thread pool sizes. There is no single fixed heap ratio or CPU count that fits every application. Always verify JVM behavior in the exact Java 21 runtime under the same resource limits used in production.

## 1. Distinguishing CPU Request, CPU Limit, Memory Request, and Memory Limit

In Kubernetes, `requests` and `limits` serve different roles:

| Resource | Request | Limit |
|---|---|---|
| CPU | CPU amount used for Pod scheduling and calculating CPU share weights during contention | CPU cap enforced via quota; the container may be throttled when exceeding its allowed CPU share within a period |
| Memory | Memory amount used for Pod scheduling and determining priority when a node runs low on memory | cgroup memory limit; exceeding the limit can cause the kernel OOM killer to terminate the process |

Example:

- `requests.cpu: "500m"` equals half a CPU in Kubernetes units.
- `limits.cpu: "2"` allows the container to consume up to the equivalent of two CPUs under quota.
- `requests.memory: "512Mi"` is used for scheduling.
- `limits.memory: "1Gi"` sets the container's memory limit.

A CPU limit typically causes throttling rather than killing the process. A memory limit is a harder boundary: when memory charged to the cgroup exceeds the allowed limit, the kernel may kill processes inside the container.

Do not confuse CPU request with the number of CPUs the JVM sees. HotSpot typically uses the container's actual CPU limit (quota/cpuset) to determine processor count; requests mainly affect the scheduler and CPU shares. If the request is `500m` while the limit is `2` CPUs, the JVM can see a limit close to `2` CPUs rather than `0.5` CPU.

## 2. How Docker and cgroups Enforce Resource Limits

Docker and Kubernetes on Linux use cgroups to limit and account for resources. The JVM needs to read cgroup information to compute container-appropriate ergonomics.

Example running a container with limits:

```bash
docker run --rm \
  --memory=1g \
  --cpus=2 \
  my-java-app:21
```

In this example, the container has a 1 GiB memory limit and a CPU quota equivalent to two CPUs. Docker also supports CPU affinity configuration via `--cpuset-cpus` if you need to restrict the container to a specific set of CPUs.

On Linux, cgroup information commonly appears in files such as:

| cgroup v2 | Common cgroup v1 | Meaning |
|---|---|---|
| `memory.max` | `memory.limit_in_bytes` | Memory limit |
| `memory.current` | `memory.usage_in_bytes` | Memory currently charged to the cgroup |
| `cpu.max` | `cpu.cfs_quota_us` and `cpu.cfs_period_us` | CPU quota and period |
| `cpu.stat` | `cpu.stat` | CPU usage and throttling statistics |
| `cpuset.cpus.effective` | `cpuset.cpus` | Set of CPUs allowed to run on |

Actual paths depend on how the runtime mounts cgroups and configures container namespaces. Do not assume every image sees the exact same cgroup directory tree.

Note that `memory.current`/`memory.usage_in_bytes` is a cgroup-level metric, not solely the Java heap or a single process's RSS. Depending on configuration, charged memory can also include other processes in the same cgroup and page cache. Therefore, when comparing JVM metrics against container metrics, clarify the scope of each measurement.

## 3. Enabling and Verifying HotSpot Container Awareness

HotSpot on Linux supports recognizing container limits. The `-XX:+UseContainerSupport` option is enabled by default in current HotSpot Linux configurations, including Java 21. When active, the JVM can use cgroup CPU and memory limits for ergonomic decisions.

You can specify it explicitly when you want the configuration to be unmistakable:

```bash
java -XX:+UseContainerSupport -jar application.jar
```

If this option is disabled with `-XX:-UseContainerSupport`, the JVM may fall back to host resources instead of container limits. That can cause the JVM to size the heap or thread counts larger than what the container is actually granted.

To inspect the system and container information detected by the JVM:

```bash
java -XshowSettings:system -version
```

To inspect a running application, check JVM information with:

```bash
jcmd <pid> VM.info
jcmd <pid> VM.flags
```

When detailed diagnostics of container detection are needed, enable unified logging during an investigative run:

```bash
java -Xlog:os+container=trace -jar application.jar
```

The trace level produces a large volume of output, so use it during investigation and lower the log level once you confirm the JVM detects the expected limits.

## 4. How CPU Limits Affect the JVM

CPU limits are usually enforced via quota over a time period. If a container exhausts its quota before the next period begins, threads can be throttled even when the host still has idle CPU capacity.

This affects:

- Application request-handling threads and executors.
- Parallel or concurrent GC threads.
- JIT compilers and runtime background tasks.
- `ForkJoinPool` and frameworks that read the processor count to set parallelism.
- Latency when load rises or multiple threads compete for CPU.

When CPU quota is too low, GC pauses may lengthen because the collector has fewer CPU cycles to complete parallel phases. Concurrent GC work can also contend with business threads, changing throughput and latency.

A CPU limit does not configure the application's thread count. A container with two CPUs can still spawn hundreds of threads; thread counts must be controlled based on workload type, blocking behavior, and memory headroom.

## 5. Controlling the Number of Processors Used by the JVM

`Runtime.getRuntime().availableProcessors()` returns the number of processors the JVM uses for certain runtime decisions. This is a useful value to check whether the JVM recognizes container limits:

```java
public class RuntimeResources {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        System.out.println(
                "Available processors: "
                        + runtime.availableProcessors());

        System.out.println(
                "Maximum heap (MiB): "
                        + runtime.maxMemory() / (1024 * 1024));
    }
}
```

If the JVM sees more CPUs than expected, check cgroups, CPU quota, cpuset, and the `UseContainerSupport` status.

### 5.1. Using ActiveProcessorCount when an override is needed

`-XX:ActiveProcessorCount=N` lets you specify the processor count the JVM uses for ergonomics, even when running inside a container:

```bash
java -XX:ActiveProcessorCount=2 -jar application.jar
```

This option affects decisions such as the number of GC workers and the parallelism reported by some runtime APIs. It does not create extra CPUs, change cgroup quota, or prevent container throttling.

Only override when there is a measured reason, such as the JVM detecting an unsuitable CPU count for the actual quota or the application requiring fixed parallelism. The value should align with the CPU limit and load distribution. Do not set a value higher than the quota just to spawn more threads; more threads do not increase CPU capacity once the container is capped.

### 5.2. CPU quota smaller than one core

Suppose Kubernetes sets a CPU limit of `500m`. That is a quota equivalent to half a CPU, yet `availableProcessors()` returns an integer. The JVM represents CPU capacity as an integer processor count according to the runtime version's ergonomic rules.

Therefore, verify the actual value and throttling behavior rather than assuming `500m` somehow makes `availableProcessors()` return `0.5`. If you need to align parallelism with the quota, consider `-XX:ActiveProcessorCount=1`, then measure throughput and latency under representative load.

## 6. Heap Is Not All Container Memory

A container's memory limit covers many memory regions beyond the Java heap. A Java process can use:

- **Java heap:** objects managed by the garbage collector.
- **Metaspace:** class metadata.
- **Code cache:** native machine code generated by the JIT compiler.
- **Thread stacks:** native stacks of platform threads. Virtual threads do not hold a dedicated native stack for their entire lifetime; their stacks are stored as data on the heap, while carrier platform threads still have native stacks.
- **Direct buffers:** off-heap memory regions, such as NIO buffers.
- **Native memory:** JNI libraries, runtime internals, allocators, and other native components.
- **GC internal structures:** data and structures supporting the collector.
- **Agents and profilers:** memory used by monitoring or instrumentation tools.

Consequently, setting `-Xmx` equal to the container memory limit is dangerous. Total process memory can exceed the cgroup limit before the heap even reaches `Xmx`, resulting in an OOM kill.

Think of the budget as:

`Container memory limit >= heap + non-heap/native + safety headroom`

Here, non-heap/native memory must be measured under a near-production workload. Headroom accounts for allocation spikes, thread growth, traffic bursts, JIT, GC, and native components.

## 7. Choosing Heap Size with Xms and Xmx

Two common options:

- `-Xms`: initial heap size.
- `-Xmx`: maximum heap size.

Example:

```bash
java -Xms256m -Xmx640m -jar application.jar
```

In this configuration, the initial heap is 256 MiB and will not grow past 640 MiB. These values are illustrative only; choose them based on live set size, allocation rate, GC behavior, and the memory limit.

Do not set `-Xmx` equal to the entire memory limit. For example, if a container has a 1 GiB limit and max heap is also 1 GiB, the JVM has insufficient room for metaspace, thread stacks, direct buffers, and native memory.

Setting `-Xms` equal to `-Xmx` can reduce runtime heap resizing, but it can also cause the JVM to commit more heap earlier. Use it only when you understand the impact on memory footprint and startup time. For containers with tight memory limits, check actual memory usage after startup.

## 8. Using MaxRAMPercentage to Size Heap Relative to Container Memory

Instead of hardcoding `-Xmx`, HotSpot supports percentage options:

- `-XX:MaxRAMPercentage`: maximum percentage of memory the JVM uses to calculate maximum heap.
- `-XX:InitialRAMPercentage`: percentage used to calculate initial heap when `-Xms` is not specified.
- `-XX:MinRAMPercentage`: maximum percentage used to calculate heap in small-memory configurations under HotSpot ergonomics; this is not a minimum heap size.

Example:

```bash
java \
  -XX:MaxRAMPercentage=60.0 \
  -jar application.jar
```

With a 1 GiB container memory limit, 60% corresponds to roughly 614 MiB of maximum heap. The remaining ~410 MiB is left for other memory regions and headroom. This is only an arithmetic example; the right percentage must be determined by measurement.

If `-Xmx` is specified, that absolute maximum heap value takes precedence; do not expect `MaxRAMPercentage` to cap it lower than `-Xmx`. Pick a clear strategy:

- Use `-Xmx` when you need an absolute, predictable heap ceiling.
- Use `MaxRAMPercentage` when you want the heap to scale automatically with the container memory limit.
- Use `-Xms` or `InitialRAMPercentage` to control initial heap after considering startup behavior and memory commitment.

Do not copy a percentage blindly from another service. An application with many threads, direct buffers, JNI, or agents may need a lower heap percentage than a pure-Java application.

## 9. Example Memory Budget for a 1 GiB Container

Suppose a container has a 1 GiB memory limit. One starting point for benchmarking is allocating around 60% for maximum heap:

| Component | Illustrative budget |
|---|---:|
| Maximum Java heap | 614 MiB |
| Metaspace, code cache, GC native | 100 MiB |
| Thread stacks | 80 MiB |
| Direct buffers and native libraries | 100 MiB |
| Headroom for spikes and unforeseen overhead | 130 MiB |
| **Total** | **1,024 MiB** |

This breakdown illustrates the budgeting approach, not fixed JVM quotas. Non-heap memory varies with loaded class count, platform thread count, stack size, direct buffers, agents, and native libraries.

To choose realistic numbers:

1. Run a representative workload and measure RSS/container memory.
2. Monitor heap used, committed, max, and post-GC heap levels.
3. Measure thread count and stack configuration.
4. Track direct buffers and native memory if the application uses them.
5. Ramp load to expected peak and observe remaining headroom.
6. Choose `Xmx` or `MaxRAMPercentage` so a safe margin remains below the memory limit.

## 10. Docker Example for Java 21

A straightforward configuration:

```bash
docker run --rm \
  --memory=1g \
  --cpus=2 \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=60.0 -XX:ActiveProcessorCount=2" \
  my-java-app:21
```

`JAVA_TOOL_OPTIONS` is read by the JVM at initialization, so it can pass JVM flags when the image entrypoint does not honor `JAVA_OPTS` as expected.

In the example, the JVM sets max heap to 60% of container memory and uses two processors for ergonomics. On Linux with container support enabled, the JVM can also detect the CPU limit automatically; `ActiveProcessorCount` is set explicitly here to fix the processor count used for runtime ergonomics.

Before applying this, verify that the image actually runs Java 21 and that no other environment variable or startup script injects `-Xmx` or overrides flags.

## 11. Kubernetes Deployment Example

Example configuration of a Java 21 container with a 1 GiB memory limit and 2 CPU limit:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-api
  template:
    metadata:
      labels:
        app: java-api
    spec:
      containers:
        - name: app
          image: example/java-api:21
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=60.0 -XX:ActiveProcessorCount=2"
          resources:
            requests:
              cpu: "1"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
```

In this example:

- Kubernetes reserves scheduling resources according to `requests`.
- The CPU limit is two CPUs via quota.
- The memory limit is 1 GiB.
- The JVM is configured for a 60% max heap ratio and uses two processors in ergonomics.

Setting a memory request smaller than the limit does not make the JVM treat the request as the heap limit. With HotSpot container support, the memory limit is the key input for heap ergonomics. Ensure the request reflects the memory the workload typically needs so the scheduler places Pods on suitable nodes.

In production, manage JVM flags through deployment configuration and version control, avoiding ad-hoc edits inside running containers that cause replicas to behave inconsistently.

## 12. Tuning Application CPU Usage and Thread Pools

After verifying how many processors the JVM sees, review application-managed thread pools:

- CPU-bound thread pools should be sized around actual CPU capacity and benchmarked.
- I/O-bound thread pools can have more threads since they spend most of their time waiting on I/O, but queues and concurrency must still be bounded.
- Connection pools must match database limits and replica counts.
- Do not create unbounded platform threads per request.
- Monitor queue depth, rejected tasks, context switching, and CPU throttling.

Virtual threads in Java 21 enable a thread-per-request model for blocking I/O workloads. However, virtual threads do not increase CPU quota. CPU-bound tasks still contend for the allocated CPUs; concurrency for CPU-heavy work still needs to be bounded.

Do not use `availableProcessors()` as the sole formula for sizing every thread pool. It is a useful input, but optimal worker counts also depend on blocking ratio, latency dependencies, queueing, and per-task memory.

## 13. Evaluating GC Within CPU and Memory Limits

G1 and Generational ZGC have different CPU and memory usage profiles. When a container is CPU-constrained, parallel or concurrent GC phases can be impacted by quota and throttling.

With G1:

- The number of GC workers is influenced by the processor count detected by the JVM.
- A low CPU quota can prolong evacuation phases.
- A heap that is too small relative to the allocation rate can trigger frequent GC cycles.

With Generational ZGC:

- Most collection work runs concurrently, so CPU headroom is needed for GC to keep pace while the application runs.
- The heap needs enough headroom for the application to continue allocating while GC collects.
- Low pause times do not mean low total CPU or memory footprint.

On Java 21, Generational ZGC is enabled with:

```bash
-XX:+UseZGC -XX:+ZGenerational
```

When benchmarking collectors, keep container limits and workloads constant. Monitor GC logs, pauses, allocation stalls, throughput, CPU throttling, and memory usage together. Do not switch GCs merely to mask a container lacking memory headroom.

## 14. Monitoring Memory and CPU in Containers

Monitor both JVM metrics and container metrics.

| Metric | Observation source | Purpose |
|---|---|---|
| Heap used/committed/max | `MemoryMXBean`, JFR, `jcmd GC.heap_info` | Track heap usage |
| Process RSS/working set | Container runtime, cAdvisor, OS | Measure actual process/container memory |
| cgroup memory current/limit | cgroup files, container metrics | Check usage against the limit |
| CPU usage | Container metrics | Measure actual CPU consumption |
| CPU throttled periods/time | cgroup `cpu.stat`, cAdvisor/Prometheus | Detect throttling caused by CPU quota |
| Available processors | `Runtime.availableProcessors()` | Verify the CPU count detected by the JVM |
| Thread count | JMX, JFR, thread dumps | Detect thread growth and stack memory usage |
| Direct buffer usage | `BufferPoolMXBean` | Track off-heap NIO memory |

You can query heap info from the process:

```bash
jcmd <pid> GC.heap_info
```

To inspect direct buffer statistics inside the application:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s: count=%d, used=%d MiB, capacity=%d MiB%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed() / (1024 * 1024),
            pool.getTotalCapacity() / (1024 * 1024)
    );
}
```

Do not rely solely on heap charts. If heap stays flat while RSS or container memory grows, investigate direct buffers, thread stacks, metaspace, code cache, and native allocations.

## 15. Distinguishing Java OutOfMemoryError from Container OOM Kill

There are at least two distinct failure modes to separate:

**Java OutOfMemoryError:** The JVM cannot allocate within a specific managed region, such as `Java heap space`, `Metaspace`, `Direct buffer memory`, or fails to create a native thread. Depending on the case, the JVM may throw an exception and log a stack trace.

**Container OOM kill:** Total memory charged to the cgroup exceeds the limit, and the kernel may send `SIGKILL` to the process. The application can be terminated without a chance to throw or log `OutOfMemoryError`. Even when heap has not reached `Xmx`, an OOM kill can occur if non-heap/native memory or other memory in the cgroup grows too large.

Signals to check:

- Whether the Kubernetes Pod has status `OOMKilled`.
- Container exit code and Pod events.
- Memory usage immediately prior to process termination.
- cgroup memory usage and memory limit.
- Heap, metaspace, thread count, direct buffers, and native memory.
- Concurrent CPU throttling or memory pressure.

Exit code `137` commonly corresponds to a process receiving `SIGKILL`, though that number alone does not prove OOM was the cause. Cross-check Pod status, events, and cgroup/kernel metrics.

## 16. Using Native Memory Tracking for Deep Investigation

Native Memory Tracking (NMT) helps analyze native memory categories managed by the JVM. It must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Then query it with:

```bash
jcmd <pid> VM.native_memory summary
```

You can capture a baseline and view diffs:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT introduces overhead and does not cover all native allocations performed by third-party libraries or the kernel. Use it alongside RSS, cgroup metrics, and heap metrics; do not treat NMT as the sole total-memory measurement.

If you need a heap dump to analyze object retention, check volume capacity and data sensitivity policies before enabling `-XX:+HeapDumpOnOutOfMemoryError`. Heap dumps can be large, contain sensitive data, and will not be written in time if the kernel terminates the process with `SIGKILL`.

## 17. Workflow for Choosing CPU Limits and Heap Size

A practical workflow:

1. Identify the container's actual memory limit and CPU limit, not just the requests.
2. Verify HotSpot detects container limits using `-XshowSettings:system`, `jcmd VM.info`, and `availableProcessors()`.
3. Measure off-heap memory and RSS under peak workload.
4. Choose `Xmx` or `MaxRAMPercentage` so that heap plus non-heap/native plus headroom stays safely below the memory limit.
5. Select the CPU limit based on target throughput and latency; monitor throttling under high load.
6. Override `ActiveProcessorCount` only if the JVM's detected CPU count does not fit your desired configuration.
7. Tune thread pools, connection pools, and concurrency based on CPU, I/O, and per-task memory.
8. Benchmark with G1 or Generational ZGC under the same resource limits.
9. Check for `OOMKilled`, Java OOME, GC pauses, allocation stalls, and p99 latency.
10. Store JVM flags and resource configuration alongside the application version so all replicas run consistently.

Whenever upgrading the JDK or changing the base image/container runtime, re-run container awareness checks. Never assume CPU/memory detection remains identical across changes to the kernel, cgroup mode, JVM vendor, or runtime.

## 18. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `-Xmx` equal to the memory limit | Heap consumes the entire budget; process risks OOM kill | Leave headroom for non-heap/native memory |
| Treating CPU request as CPU limit | Misjudging actual CPU quota | Check requests, limits, and cgroup settings |
| Disabling `UseContainerSupport` unintentionally | JVM may size using host resources | Keep container support enabled and verify at runtime |
| Setting `ActiveProcessorCount` too high | Thread/GC parallelism exceeds allocated CPUs, increasing contention | Align with quota and measure empirically |
| Setting `ActiveProcessorCount` too low | Underutilizing available CPU quota | Benchmark and verify processor count |
| Monitoring only heap usage | Missing direct/native/thread memory growth | Track RSS and cgroup memory |
| Increasing heap to fix an OOM kill | Can worsen memory pressure | Identify which memory region is actually growing |
| Assuming virtual threads need dedicated CPUs | Mis-sizing capacity for CPU-bound tasks | Limit CPU concurrency according to quota |
| Monitoring only average CPU usage | Missing periodic throttling spikes | Track throttled periods and throttled time |
| Using one `MaxRAMPercentage` across all services | Ignores differing native footprints | Measure each workload and size heap separately |

## 19. Starting Configuration and Validation Criteria

For a Linux container running Java 21, you can start with the following illustrative configuration and refine it based on measurements:

```bash
java \
  -XX:+UseContainerSupport \
  -XX:MaxRAMPercentage=60.0 \
  -XX:ActiveProcessorCount=2 \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar application.jar
```

Here:

- Container support enables the JVM to detect cgroup limits.
- Maximum heap is calculated as a percentage of container memory.
- Active processor count is pinned to two for ergonomics.
- GC logs are written to inspect collector behavior.

Do not deploy this configuration verbatim to production without measuring memory headroom and CPU throttling. If the JVM already detects two CPUs accurately and you do not need to pin processor count, you can omit `ActiveProcessorCount`. If the heap needs an absolute ceiling, use `-Xmx` instead of a percentage. If the workload has large native/direct memory requirements, lower the heap ratio.

Acceptance criteria should include: zero OOM kills, zero Java OOMEs, sufficient RSS headroom at peak load, acceptable CPU throttling, target throughput met, and p95/p99 latency within SLO.

## References

- [Oracle Java SE 21 — Java launcher options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle Java SE 21 — Container Awareness](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#advanced-container-options)
- [Oracle Java SE 21 — Memory Management](https://docs.oracle.com/en/java/javase/21/gctuning/)
- [Oracle Java SE 21 API — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html#availableProcessors())
- [Oracle Java SE 21 API — BufferPoolMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [Oracle Java SE 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
