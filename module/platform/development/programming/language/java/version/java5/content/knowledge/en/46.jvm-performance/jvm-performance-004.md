# JVM Ergonomics and Environment-Based Auto-Configuration

## 1. What Is JVM Ergonomics?

JVM ergonomics is the HotSpot mechanism that automatically selects certain runtime configurations based on the environment in which the JVM is running. The goal is to provide a reasonable starting point without requiring an application to specify every parameter manually.

Decisions can be influenced by:

- The number of CPUs the JVM can use.
- The amount of RAM the process is allowed to use.
- Container CPU and memory limits.
- Operating system, architecture, and runtime type.
- JDK version, vendor, and selected collector.
- JVM options passed by the operator.

Ergonomics can affect heap sizing, garbage collector selection, the number of internal GC workers, compiler threads, and certain runtime limits. These are defaults computed from the environment, not a fixed configuration that is identical on every machine.

Key point: the JVM automatically chooses an initial configuration and some adaptive parameters; the application still needs to be measured under real workloads. Ergonomics does not inherently know your latency targets, throughput targets, request limits, or business concurrency model.

## 2. What Environment Does the JVM See?

The JVM relies on the resources reported to it by the runtime and operating system. In bare metal or VM environments, this information usually reflects the CPU and memory allocated to the machine by the OS. In containers, the information needs to be checked against container quotas and memory limits.

For example, a host with 32 logical CPUs and 64 GB of RAM may run a container limited to only 2 CPUs and 2 GB of RAM. A container-aware JVM should calculate based on the resources the container is allowed to use, rather than defaulting to all resources of the host.

Several concepts to distinguish:

| Concept | Meaning |
| --- | --- |
| Host CPU/RAM | Physical resources or underlying VM resources |
| Container CPU quota | Amount of CPU the runtime/container allows over time |
| CPU affinity/cpuset | Set of CPUs on which the process is allowed to run |
| Container memory limit | Memory ceiling that the container can use |
| Container memory request | Resource amount used by the scheduler for placement; not necessarily a hard limit |
| JVM available processors | Number of processors recognized by the JVM to compute certain internal configurations |

In Kubernetes, memory limit and CPU limit have different meanings. Memory limit is typically a hard ceiling; CPU limit is typically enforced via quota/throttling. CPU request is a resource amount used for scheduling, not a guarantee that the JVM can always run exclusively on that many CPUs.

## 3. Ergonomics and Processor Count

The JVM uses processor information to choose several configurations such as the number of GC workers, compiler threads, and other runtime components. You can observe the processor count the JVM sees via the API:

~~~java
public class RuntimeResources {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        System.out.println(
                "availableProcessors="
                + runtime.availableProcessors());
    }
}
~~~

`Runtime.availableProcessors()` returns the number of processors available to the JVM as perceived by the runtime. This value can be smaller than the host's logical CPU count when the JVM detects container quotas, cpusets, or process limits.

Do not use the host core count to deduce how many internal threads the JVM should have. Nor should you assume that increasing the number of GC workers always makes GC faster: if the CPU quota is small, too many workers can compete for CPU with application threads and increase throttling.

## 4. Container-Aware JVM

Modern HotSpot JDKs can detect container resource limits on Linux. Container support was introduced in JDK 10 and backported to some JDK 8 updates, commonly seen starting around 8u191; specific cgroup v1/v2 support details depend on the distribution and exact version.

On supported runtimes, container support is enabled by default in appropriate environments. You can check or configure it explicitly with:

~~~bash
java -XX:+UseContainerSupport -version
~~~

Not every vendor or older JDK behaves the same way. Before relying on container awareness, check the runtime version, operating system, cgroup version, and actual JVM diagnostics.

A container with a small memory limit can cause the JVM to choose a significantly smaller max heap than the same application running directly on the host. If the JVM does not detect container limits, it may size the heap and threads according to the host, increasing the risk of the container being OOM-killed.

## 5. Ergonomics in Heap Sizing

The heap is the memory area the JVM uses to allocate objects. HotSpot automatically chooses initial and maximum heap values based on detected memory and runtime rules.

Two basic options:

| Option | Role |
| --- | --- |
| `-Xms` | Initial heap size |
| `-Xmx` | Maximum heap size |

If unspecified, the JVM chooses values via ergonomics. Actual values can differ across JDKs, vendors, architectures, collectors, and container limits.

When explicit limits are needed, you can set:

~~~bash
java -Xms512m -Xmx2g -jar application.jar
~~~

This example sets an initial heap of 512 MB and a maximum heap of 2 GB. This is only a syntax example, not a recommendation for every application. Choose values based on measured heap usage, allocation rate, GC pauses, native memory, and container limits.

`-Xms` and `-Xmx` affect the heap, not total process memory. If `-Xmx` is set close to the container's memory limit, the JVM can still be OOM-killed due to off-heap/non-heap memory.

## 6. Heap Percentage in Containers

Modern HotSpot runtimes provide RAM percentage options to calculate heap size based on the amount of memory the JVM perceives:

- `-XX:MaxRAMPercentage`: percentage used to compute the maximum heap limit relative to the RAM the JVM treats as available.
- `-XX:InitialRAMPercentage`: percentage used to compute the initial heap relative to available RAM.

Example:

~~~bash
java -XX:InitialRAMPercentage=25.0 -XX:MaxRAMPercentage=60.0 -jar application.jar
~~~

The values 25% and 60% only illustrate how to configure them. Defaults vary by JDK/vendor and runtime conditions; do not copy these percentages without measuring.

When `-Xmx` is specified, the max heap value is set explicitly and typically takes precedence over the `MaxRAMPercentage` calculation. Avoid setting multiple conflicting parameters and guessing from a single parameter; check the final flags the JVM applies.

The heap percentage must leave room for other memory areas:

| Memory area | Example components |
| --- | --- |
| Java heap | Objects, arrays, application data |
| Metaspace | Class metadata |
| Code cache | Native code generated by the JIT compiler |
| Thread stacks | Platform thread stacks |
| Direct/off-heap buffers | NIO direct buffers and libraries using native memory |
| GC/runtime native memory | Heap management structures, GC, and JVM internals |
| JNI/native libraries | Native libraries and off-heap allocations |

The container limit must cover total process memory and related components, not just the heap. If the heap takes up too much, metaspace, direct buffers, or thread stacks can run out of space even if the heap has not reached `-Xmx`.

## 7. CPU Count and ActiveProcessorCount

On JDK 10 and above, `-XX:ActiveProcessorCount` allows specifying the number of processors the JVM uses when computing certain internal configurations:

~~~bash
java -XX:ActiveProcessorCount=2 -jar application.jar
~~~

This option is useful when the environment has a CPU quota or scheduler limit that the JVM/provider does not detect properly, or when simulating CPU counts during testing.

Do not use it to "increase actual CPU". Setting a number larger than the allocated resources does not give the container more CPU; it can cause the JVM to spawn too many workers and increase contention.

Before overriding, check `Runtime.availableProcessors()`, container CPU quota/cpuset, and the number of workers the JVM is creating. Only set an explicit value when there is evidence the runtime misdetects it or policy requires a specific limit.

## 8. Ergonomics and Garbage Collector Selection

HotSpot can select a default collector based on the JDK, platform, and runtime configuration. The default collector has changed across JDK generations; therefore, do not assume a specific collector is always the default on every machine.

Commonly encountered modern collectors include:

- G1 GC: general-purpose collector aiming to balance throughput and pause times.
- Parallel GC: throughput-oriented, using parallel GC phases.
- ZGC: low-latency collector; availability and characteristics depend on the JDK/version.
- Shenandoah: low-latency collector on supported distributions.

Not every collector is available in every vendor, platform, or JDK build. Check the runtime before using a specific collector.

You can request a collector explicitly, for example:

~~~bash
java -XX:+UseG1GC -jar application.jar
~~~

This overrides the default policy. Only change collectors when you have measurable goals such as pause time, throughput, or memory headroom and have tested with a representative workload.

## 9. GC Ergonomics and Pause Goals

Collectors can automatically adjust certain heap regions, worker counts, and collection cycles based on runtime state. With G1, the JVM uses allocation, occupancy, and pause goal information to choose how to collect.

`-XX:MaxGCPauseMillis` is a pause target for some collectors, not a guarantee that every pause will always be below that value. Setting a pause target too low can force GC to do more work or reduce throughput trying to meet it.

Before tuning GC:

1. Collect GC logs under a representative workload.
2. Identify pause times, frequency, allocation rate, and concurrent work duration.
3. Inspect post-GC heap occupancy and signs of promotion pressure.
4. Cross-check container CPU throttling and memory limits.
5. Change only one group of parameters at a time to understand its impact.

Do not copy an old set of GC flags from another server. Some flags may have changed meaning, been deprecated, or been removed from newer JDKs.

## 10. Internal Workers and Thread Sizing

The JVM has internal threads such as:

- GC workers for parallel collection phases.
- Concurrent GC workers for work running concurrently with the application.
- JIT compiler threads to compile hot methods.
- Service threads and other runtime management threads.

Their counts and behavior are influenced by processor count, collector, runtime version, and workload. Depending on the collector, flags like `ParallelGCThreads` or `ConcGCThreads` can adjust worker counts, but should only be overridden after observing GC logs, CPU usage, and pause behavior.

Distinguish internal JVM threads from application thread pools. JVM ergonomics does not automatically pick the right thread count for every `ExecutorService` your application creates. Application pool sizing should be based on CPU-bound/I/O-bound task types, downstream limits, latency, and backpressure.

In containers with small CPU limits, application threads and GC/compiler workers compete for the same quota. If thread counts increase while the CPU quota stays constant, throughput can drop and tail latency can rise.

## 11. How to See the Final Flags the JVM Applies

`-XX:+PrintFlagsFinal` displays flag values after the JVM processes defaults and overrides:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

In the output, pay attention to:

- Flag name.
- Final value.
- Source/kind label displayed by the runtime, such as ergonomic or command line.
- Flags related to heap, collector, GC workers, and compiler.

To see the JVM flags selected at startup:

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

Output and labels can vary by JDK version. This is a way to observe the current runtime, not a contract that a value will stay unchanged after a JDK upgrade.

## 12. Inspecting a Running JVM with jcmd

For a running JVM, use `jcmd` to view the actual configuration:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
~~~

Meaning:

| Command | Information |
| --- | --- |
| `VM.flags` | Active VM flags currently applied |
| `VM.info` | Runtime/JVM and environment information provided by the command |
| `GC.heap_info` | Summary of heap and collector state per implementation |

Command names and output fields depend on the JDK. View the list of commands supported by the JVM with:

~~~bash
jcmd <pid> help
~~~

Run under a user with appropriate attach permissions. Do not attach arbitrarily to production processes if operational policy does not permit it.

## 13. Observing Container Detection and GC Logs

On JDKs supporting container diagnostics, you can request system information:

~~~bash
java -XshowSettings:system -version
~~~

This option is available on modern JDKs starting from JDK 10. To diagnose container detection on HotSpot supporting unified logging:

~~~bash
java -Xlog:os+container=trace -version
~~~

GC logs can be enabled via unified logging:

~~~bash
java -Xlog:gc*=info -jar application.jar
~~~

Unified logging with `-Xlog` was introduced in JDK 9. On older JDKs, the logging syntax differs; do not mix syntaxes across runtime versions.

Correlate logs with container memory limits, CPU quotas, and metrics. Logs show how much CPU/RAM the JVM sees; container metrics show what the process actually consumes and whether throttling/OOM is occurring.

## 14. Impact of Environment and Configuration Changes

Two runs of the same JAR can receive different configurations when:

- Running on a different JDK/vendor.
- Running on different bare metal, VM, or container environments.
- CPU quota, cpuset, or memory limit changes.
- Changing the collector or passing additional JVM options.
- Changing thread count, allocation rate, or workload.

When upgrading the JDK, record baseline flags, heap, collector, GC logs, and performance metrics before and after. Do not assume previous ergonomic values stay the same.

Also check indirect option sources:

- Startup scripts and service definitions.
- The `JAVA_TOOL_OPTIONS` environment variable.
- `JDK_JAVA_OPTIONS` on supported runtimes.
- Container image configurations, orchestration manifests, and launcher wrappers.

An option injected from the environment can make actual behavior differ from the command line an operator sees in deployment docs.

## 15. When Should You Let the JVM Choose Automatically?

Start with the current JDK's defaults when:

- The application does not yet have a reliable measured baseline.
- The workload and resource limits are not yet stable.
- There is no evidence that the default collector is causing problems.
- You want to benefit from default improvements when upgrading the JDK.

Then observe heap, GC, CPU, native memory, and latency. Ergonomics is a good baseline to start from; it is not a guarantee of optimal performance for every workload.

If a different configuration is needed, document the goal and evidence: for example, reducing memory footprint, keeping the heap within container limits, capping worker counts, or meeting a pause objective.

## 16. When Should You Override?

Override when one of these clear reasons applies:

- Container memory limit is low and calculated headroom is needed for native memory.
- The JVM does not accurately detect CPU quota/cpuset.
- The application has a stable heap target and the required size has been measured.
- The workload has specific latency/throughput characteristics that have been benchmarked.
- Operational policy requires explicit resource limits.

An example container configuration:

~~~bash
java \
  -XX:InitialRAMPercentage=25.0 \
  -XX:MaxRAMPercentage=60.0 \
  -XX:ActiveProcessorCount=2 \
  -jar application.jar
~~~

The values are illustrative only. Only use `ActiveProcessorCount` when you need to adjust the processor count the JVM perceives; only use heap percentages after accounting for native memory and measuring real load.

Do not set too many flags simultaneously without understanding them. Each override should have an owner, a goal, a baseline, benchmark results, and a plan to remove or revisit it when upgrading the JDK.

## 17. Example of Calculating a Container Memory Budget

Suppose a container has a 2 GiB memory limit. You should not default to `-Xmx2g`, because the heap is not the entire process memory.

An illustrative budget:

| Component | Illustrative budget |
| --- | ---: |
| Max Java heap | 1.0 GiB |
| Metaspace and code cache | 160 MiB |
| Thread stacks | 160 MiB |
| Direct/native buffers | 180 MiB |
| GC/JVM/native libraries | 180 MiB |
| Headroom for variance | 344 MiB |
| Total | 2 GiB |

These are not JVM default ratios. Actual usage depends on class count, thread count, direct buffers, JNI, collector, and workload. Measure RSS/container memory and native memory tracking if deep analysis is needed.

The key point is that max heap must leave room for native memory and headroom. If a container is OOM-killed, the JVM may not have time to throw `OutOfMemoryError` or write a heap dump.

To analyze native memory managed by the JVM, you can enable Native Memory Tracking at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
jcmd <pid> VM.native_memory summary
~~~

Native Memory Tracking has overhead and does not necessarily account for all allocations from third-party native libraries. Cross-check results with RSS/container metrics; do not use NMT as a substitute for total process memory measurement.

## 18. Distinguishing Java Heap OOM from Container OOM Kill

The two situations are not the same:

| Situation | Symptom |
| --- | --- |
| Java heap exhausted | JVM may throw `OutOfMemoryError: Java heap space` |
| Native memory exhausted | May encounter `OutOfMemoryError: unable to create native thread`, direct buffer memory, or native allocation failure |
| Container exceeds memory limit | Kernel/container runtime may kill the process; JVM may fail to write a heap dump or final logs |

If you only monitor heap usage, you can miss native memory pressure. Also monitor container working set/RSS, thread count, direct buffers, metaspace, and process exit reason.

## 19. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using host CPU/RAM counts for containers | JVM or config may exceed container resources | Verify container-aware support and runtime view |
| Setting `-Xmx` equal to the memory limit | Leaves no room for native memory | Reserve headroom and measure total process memory |
| Assuming request equals hard limit | Scheduler request is not necessarily a memory ceiling | Distinguish request from limit |
| Fixing GC workers too early | Can increase contention and CPU throttling | Measure before overriding |
| Assuming the default collector is the same on all JDKs | Defaults change by version/vendor/platform | Check final flags |
| Treating `MaxGCPauseMillis` as a guarantee | It is a control target, not a hard SLA | Measure pause distribution and throughput |
| Using `ActiveProcessorCount` to add CPU | The flag only changes the processor count the JVM uses for sizing | Adjust actual quota and real limits properly |
| Checking only heap when investigating OOM | Native memory can get the container killed | Monitor RSS, metaspace, stacks, and direct buffers |
| Copying GC flag sets from older JDKs | Some flags changed or were removed | Verify on the exact target JDK |
| Not checking options injected from environment | Runtime may receive flags outside the main script | Check JAVA_TOOL_OPTIONS/JDK_JAVA_OPTIONS |
| Upgrading the JDK without re-measuring | Ergonomic defaults may change | Compare baseline and workload after upgrading |

## 20. Self-Check Exercises

### Exercise 1: Ergonomics

What problem does JVM ergonomics solve?

**Answer:** Automatically selects certain runtime configurations based on resources and environment to provide a reasonable starting point, reducing the need to manually specify every parameter.

### Exercise 2: Container memory

A container has a 2 GiB memory limit. Should you set `-Xmx2g`?

**Answer:** You should not do so by default. The heap must leave room for metaspace, code cache, thread stacks, direct/native memory, and headroom.

### Exercise 3: Processor count

Which Java API reports the number of processors the JVM perceives?

**Answer:** `Runtime.getRuntime().availableProcessors()`.

### Exercise 4: Heap percentage

What is `MaxRAMPercentage` used for?

**Answer:** Computes the maximum heap limit as a percentage of the RAM the JVM treats as available; actual value depends on the runtime and other overrides.

### Exercise 5: ActiveProcessorCount

Does `-XX:ActiveProcessorCount=2` grant additional physical CPU to a container?

**Answer:** No. It only adjusts the processor count the JVM uses when computing certain internal configurations.

### Exercise 6: GC pause

Does `MaxGCPauseMillis` guarantee every GC pause is smaller than the configured number?

**Answer:** No. It is a target for the collector, not a hard SLA commitment.

### Exercise 7: Observing flags

Which command lets you view VM flags after the JVM applies defaults and overrides?

**Answer:** `java -XX:+PrintFlagsFinal -version`; for a running process you can use `jcmd <pid> VM.flags`.

### Exercise 8: Container OOM

Why can a container be OOM-killed even when the Java heap has not reached `-Xmx`?

**Answer:** Total process memory also includes metaspace, code cache, thread stacks, direct buffers, GC/JVM native memory, and native libraries.

## 21. References

- [Java SE 25 Tools — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JVM options, heap, and runtime flags.
- [Java SE 25 Tools — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): inspecting a running JVM.
- [HotSpot Virtual Machine Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/): ergonomics, heap sizing, and garbage collectors.
- [Java SE 25 API — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): processors available to the JVM.
- [JEP 8182070 — Container Awareness](https://openjdk.org/jeps/8182070): background on container detection support in the JVM.

**Key takeaway:** JVM ergonomics automatically chooses certain configurations based on CPU, RAM, collector, JDK, and container limits. Observe actual values using PrintFlagsFinal, jcmd, and logs; budget for native memory; only override heap, GC, or processor count when you have clear goals and workload metrics. When upgrading the JDK or changing container limits, re-measure because defaults can change.
