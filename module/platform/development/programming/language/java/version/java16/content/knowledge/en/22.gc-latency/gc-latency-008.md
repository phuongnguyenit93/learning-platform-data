# CPU, Throughput, and Footprint Trade-offs When Choosing a Collector

No garbage collector optimizes every goal simultaneously. Collectors that pause the application longer can achieve higher throughput because they spend less CPU on concurrent work; collectors that reduce pauses usually must perform extra work alongside the application, using CPU and potentially requiring more space in the heap. A suitable collector must satisfy latency requirements, CPU capacity, memory limits, and workload characteristics together.

On modern JDKs, G1 is a sensible default choice for many server applications. Parallel GC remains useful when throughput matters and longer pauses are acceptable. ZGC and Shenandoah target low latency by executing much of the GC work concurrently with the application; Serial GC suits small applications or resource-constrained environments. This lesson focuses on currently supported collectors, how to compare them fairly, and how to choose based on operational metrics.

## 1. Three Goals to Distinguish

### CPU for GC

GC uses CPU to find live objects, process references, move objects, or reclaim memory regions. GC CPU work can run:

- During stop-the-world pauses, when application threads pause and GC uses multiple worker threads.
- Concurrently with the application, when GC threads and application threads contend for CPU.

A collector with short pauses can still consume significant overall CPU. When CPU is constrained by a container or a heavily loaded machine, concurrent work can take execution time away from request handlers, compilers, background jobs, or business logic threads.

### Application Throughput

Throughput is the proportion of time the JVM spends executing application work rather than GC over a sufficiently long window. When comparing systems, also measure business throughput such as requests/second, messages/second, or batch records/second.

Throughput does not depend on GC alone. It is also affected by allocation rate, lock contention, I/O, JIT compilation, CPU quota, live set size, and time the application spends waiting outside the JVM.

### Memory Footprint

Footprint is the memory working set that a process actually holds and uses on the system. In container environments, the important metric is usually RSS or the memory working set reported by the container platform.

Do not conflate these metrics:

| Metric | Meaning |
|---|---|
| `-Xmx` | Upper limit of the Java heap |
| Heap reserved | Virtual address space reserved in advance by the JVM for the heap |
| Heap committed | Portion of the heap committed for use |
| Heap used | Portion of the heap containing objects as accounted for by the collector |
| RSS/working set | Physical memory currently used by the process as measured by the OS/container |
| Native memory | Memory outside the Java heap such as thread stacks, metaspace, code cache, and GC structures |

An application with a large `-Xmx` does not necessarily use that exact amount of physical RAM at all times. Conversely, looking only at heap used does not tell you the process's total footprint.

## 2. Why Do These Three Goals Often Conflict?

A stop-the-world collector can use multiple worker threads to finish a collection quickly. During the pause, the application does not run; once GC finishes, CPU is returned to the application. This approach can achieve high throughput but increases tail latency if a pause occurs right while processing an important request.

A concurrent collector performs part of its work while the application keeps running. Pauses may be shorter, but GC and the application share CPU usage. The collector also needs enough heap headroom so the application can keep allocating while GC processes objects.

~~~text
Stop-the-world collector
Application:  RUN ---- PAUSE GC ---- RUN -------- RUN
GC:                   COLLECT

Concurrent collector
Application:  RUN -------- RUN -------- RUN --------
GC:                 MARK/EVACUATE/RECLAIM
                    (runs partially concurrently)
~~~

The diagram illustrates the principle only. Every collector still has stop-the-world phases; "concurrent" does not mean the application never pauses.

## 3. Comparing Collectors Still Used on Modern JDKs

| Collector | Main Characteristics | Strengths | Costs to Weigh |
|---|---|---|---|
| Serial GC | Collects with a single GC thread, mostly stop-the-world | Simple, low overhead, suited for small workloads | Pauses can be long when heap or live set is large; does not leverage multiple CPUs |
| Parallel GC | Multiple GC threads working in parallel, mostly stop-the-world | High throughput with multiple CPUs; fits batch and pause-tolerant workloads | Pauses can be long; CPU spikes sharply during GC |
| G1 GC | Generational, parallel, and mostly concurrent; default on server-class HotSpot machines | Balances latency and throughput, controls pauses toward a goal | Concurrent work and remembered sets add CPU/memory overhead |
| ZGC | Concurrent collector targeting very low pauses; generational from JDK 24 | Reduces pause impact on request latency, fits large heaps and strict SLOs | Needs CPU headroom and heap headroom; throughput may be lower than throughput-focused collectors |
| Shenandoah | Concurrent collector targeting low pauses | Can fit latency-sensitive applications | Concurrent cost and native overhead; availability/features depend on JDK distribution and platform |

Not every JDK vendor packages the same set of collectors across every operating system. Before choosing Shenandoah or a specific collector, check the documentation and support status of the exact runtime you will deploy.

## 4. Serial GC: Low Overhead for Small Applications

Serial GC uses a single thread to perform collection work. Because it does not coordinate multiple GC workers, it has relatively low overhead and can be a reasonable choice for:

- Short-lived command-line applications.
- Small tools with small heaps and live sets.
- Environments with a single CPU or strict CPU limits.
- Applications without tight pause-time requirements.

Enable explicitly:

~~~text
java -XX:+UseSerialGC -jar small-tool.jar
~~~

Serial GC is not the default choice for every low-traffic application. A service with a small heap that still requires steady response times must measure pauses and tail latency. As workload grows, a single GC thread can become a bottleneck.

## 5. Parallel GC: Prioritizing Throughput

Parallel GC is also known as the throughput collector. It uses multiple GC worker threads to collect in parallel, reducing the time to complete GC work compared to a single thread on multi-CPU machines.

Suitable when:

- Work runs in batches or background jobs.
- Aggregate throughput matters more than individual request pauses.
- The application can tolerate longer pauses.
- The machine has enough CPUs to feed multiple GC workers.

Enable explicitly:

~~~text
java -XX:+UseParallelGC -jar batch-worker.jar
~~~

Parallel GC can achieve strong throughput because most collection work occurs during pauses; the application does not continuously share CPU with long concurrent phases. However, during pauses, application threads stop. A large GC can sharply spike latency or queue up requests behind it.

Do not choose Parallel solely because a microbenchmark measures higher throughput. If the application serves interactive traffic directly, measure p95/p99 latency and request timeouts under the same workload.

## 6. G1: Balanced Choice and Common Default

G1 divides the heap into regions, collects by collection set, and executes several concurrent phases. It aims to meet pause-time goals with high probability while maintaining good throughput.

G1 is the default collector on common HotSpot server-class configurations. When there are no special requirements, start with the JVM default and measure before switching collectors.

G1 is typically suitable when:

- Server applications need a balance of throughput and latency.
- Heap is medium to large, and live set and allocation rate vary with load.
- Pauses need to be relatively short and predictable.
- Operations teams want to start from a collector with good ergonomics.

Enable explicitly if fixing benchmark configuration:

~~~text
java -XX:+UseG1GC -jar service.jar
~~~

### Where Does G1 Use CPU and Memory?

G1 performs part of its marking and refinement concurrently with the application. Those threads consume CPU while request handlers are running. G1 also maintains remembered sets to track cross-region references; those structures add native memory and update work.

In return, G1 can collect portions of the heap across multiple pauses instead of waiting for a full old-generation collection. This often avoids very long pauses, though it does not guarantee every pause is short.

### Pause-Time Goal Is Not a Hard Guarantee

You can set a pause goal:

~~~text
-XX:MaxGCPauseMillis=200
~~~

This is an ergonomic guidance target, not an absolute time limit. If heap, live set, allocation rate, or CPU do not allow it, G1 can exceed the goal. Pushing the target too low can make GC perform more work, hurting throughput or requiring a larger heap.

Avoid fixing the young generation size with options like `-Xmn` without evidence. G1 needs flexibility to size the young generation to balance pauses and collection efficiency.

### G1 Improvement in JDK 26

JDK 26 includes a G1 change aimed at increasing throughput by reducing synchronization between application threads and GC threads under JEP 522. This is a runtime improvement; actual benefit still depends on workload, CPU, and configuration. When comparing collectors, state the exact JDK build because results across different JDKs can vary.

## 7. ZGC: Prioritizing Very Low Latency

ZGC performs most heavy work concurrently with the application and targets very low pauses that do not scale linearly with heap size. It is an option to consider when latency is a critical product requirement, such as:

- APIs with strict p99 SLOs.
- Trading or interactive processing systems needing reduced pause spikes.
- Large heaps where pauses must not scale with heap size.

Enable ZGC:

~~~text
java -XX:+UseZGC -jar latency-service.jar
~~~

Starting in JDK 24, ZGC is a generational collector; the old `ZGenerational` option has been removed. When using modern JDKs, do not copy old instructions requiring a separate flag to enable generational mode.

### CPU and Heap Headroom

Because ZGC does heavy work concurrently, GC needs CPU while the application keeps running. If CPU quota is too low or the machine is saturated, concurrent GC may fail to keep up with the allocation rate.

ZGC also needs enough heap headroom for the live set plus new objects allocated while GC runs. Setting `-Xmx` right against the live set can trigger allocation stalls or out-of-memory errors even if collector pauses remain low.

~~~text
Heap capacity
+--------------------------------------+
| Live set | GC headroom | Free margin |
+--------------------------------------+
          ^ application keeps allocating
            while GC runs concurrently
~~~

Required headroom depends on allocation rate, live set, GC cycle time, and system load. There is no single fixed ratio right for every application.

### Footprint and Uncommit

ZGC can uncommit unused heap memory to return it to the operating system. This behavior helps reduce footprint in environments sharing RAM across multiple processes. However, committing/uncommitting while the application runs can affect latency.

If very low latency is the top priority and heap demand is known to be steady, you can consider setting `-Xms` and `-Xmx` equal along with `-XX:+AlwaysPreTouch` to handle memory backing earlier at startup. This can increase footprint and startup time, so use it only when benchmarks prove it beneficial.

## 8. Shenandoah: Low-Pause Option When Supported by the Runtime

Shenandoah is a concurrent collector targeting low pauses whose pause times do not scale directly with heap size. Some JDK distributions ship Shenandoah, though support depends on vendor, platform, and build.

Verify on the exact runtime before putting it in configuration:

~~~text
java -XX:+UseShenandoahGC -version
~~~

If the runtime does not support it, the JVM reports an error on the option. Do not assume a JDK vendor includes Shenandoah solely because OpenJDK documentation describes it.

Shenandoah also performs heavy concurrent work, so it needs CPU headroom and can reduce throughput compared to throughput-oriented collectors. When comparing against ZGC, use the same workload, a JDK distribution verified to support both, and identical resource limits.

## 9. CPU, Throughput, and Footprint: Scenario View

| Scenario | Collector Worth Testing First | Reason | What to Measure |
|---|---|---|---|
| Small CLI, short-lived, small heap | Serial | Low overhead, no need for many GC workers | Startup, total runtime, RSS |
| Data batch processing, pause-tolerant | Parallel | Focuses on throughput and leverages multiple CPUs | Records/second, GC CPU, longest pause time |
| General backend server | Default G1 | Balances latency and throughput | p95/p99, throughput, GC CPU, committed heap |
| API with very strict tail-latency SLO | ZGC or Shenandoah if supported | Reduces pause impact on requests | p99/p99.9, CPU headroom, allocation stalls, RSS |
| Container with tight memory limit | Measure G1, ZGC, and workload-appropriate collectors | Heap hold/uncommit behavior and native overhead differ | RSS/working set, committed heap, native memory, OOM |
| Very low CPU quota | Measure default G1 and Serial/Parallel depending on workload | Concurrent GC can contend for CPU with the app | CPU throttling, GC CPU, throughput, tail latency |

This is a starting point for experimentation, not a rule for picking a collector solely by application type. Object structure, live set, allocation rate, and hardware can alter outcomes.

## 10. Footprint Is Not Just Heap Size

When a collector needs additional structures to manage the heap or perform concurrent work, native memory of the process can increase. G1 has remembered sets; other concurrent collectors have their own metadata, barriers, and worker state.

When evaluating memory footprint, record at least:

- RSS or container working set.
- Heap used, committed, and max.
- Metaspace and compressed class space if present.
- Thread count and thread stacks.
- Code cache.
- Direct buffers and native allocations used by libraries.
- Container memory limit and CPU quota.

A collector with lower committed heap can still have higher RSS if native overhead or thread count is large. Conversely, RSS may not drop immediately after GC because the JVM retains committed regions for reuse.

## 11. Designing a Fair Comparative Benchmark

Switching collectors only makes sense when compared on a representative workload. A benchmark that only allocates objects in a tight loop may not reflect production behavior.

### Hold Conditions Constant

In the initial comparison pass:

1. Use the same JDK version and same vendor/build.
2. Use the same machine or same instance type.
3. Keep CPU quota, memory limit, and application worker count identical.
4. Use the same dataset, request mix, concurrency, and run duration.
5. Keep heap settings comparable first to compare collectors; tune collector-specific flags later.
6. Run warm-up before measuring to reduce JIT compilation and cold-cache effects.
7. Repeat multiple times and compare medians plus percentiles, rather than picking one favorable run.

If measuring footprint, do not mechanically force `-Xms` equal to `-Xmx` for every collector. Separate two tests: one fixed-heap test to compare GC behavior; one realistic operational test to measure RSS and memory limits.

### Measure the Same Metrics

| Metric | Purpose |
|---|---|
| Application throughput | Requests/records processed per second |
| p50/p95/p99/p99.9 latency | Median and tail latency |
| GC pause count and duration | Frequency and duration of application pauses |
| GC CPU time | CPU spent on GC work |
| CPU utilization/throttling | CPU contention and container limits |
| Allocation rate | Rate of object allocation over time |
| Live set/heap occupancy | Amount of live data and heap pressure |
| Heap committed and RSS | Heap memory and process footprint |
| Full GC/allocation stall/OOM | Signs the collector cannot keep up with workload |

Do not look only at average pauses. A system with low average pauses yet high p99.9 can still violate its SLO.

## 12. Enabling Unified GC Logging on Modern JDKs

Unified logging is the current way to collect GC logs:

~~~text
java \
    -Xlog:gc*,gc+heap=info,gc+cpu=info:file=logs/gc.log:time,uptime,level,tags \
    -jar service.jar
~~~

In PowerShell or Windows Command Prompt, write the command on one line and adjust path separators for the OS.

Commonly useful tags:

| Tag | Information |
|---|---|
| `gc` | GC events and pauses |
| `gc+heap` | Heap state before/after events |
| `gc+cpu` | User, system, and real time of GC pauses |
| `gc+ergo` | JVM ergonomics decisions |
| `gc+phases` | Detailed GC phases |

Do not enable debug levels across everything in production without evaluating log volume and overhead. Start with `gc*` and add detailed tags when investigating.

You can verify active collector and flags:

~~~text
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

`VM.flags` shows active flags; `GC.heap_info` provides collector-specific heap info. Output depends on JVM version, so read it alongside GC logs and target runtime documentation.

## 13. Reading GC Logs to See Where the Collector Pays Costs

An analysis workflow:

1. Identify collector name and JDK build from startup logs or `VM.flags`.
2. Count pauses by type and duration of each pause.
3. Inspect p95/p99 of pauses, not just averages.
4. Check `gc+cpu` to see how much CPU GC consumes and whether `real` time is stretched by CPU scheduling.
5. Check heap before/after and allocation rate to understand allocation pressure.
6. Correlate timestamps with application latency, throughput, and CPU throttling.
7. Check for Full GCs, evacuation failures, allocation stalls, or concurrent cycles not finishing in time.

If pauses are short while throughput drops and CPU rises, the collector may be spending heavy CPU on concurrent work. If GC CPU is low while pauses are long, the workload may be stop-the-world heavy, have a large heap/live set, or lack enough GC workers/CPU. If RSS is high despite low heap used, inspect committed heap, native memory, and uncommit policies.

## 14. Example Benchmarking Three Configurations

Suppose an API service requires p99 under 100 ms. You can create three identical application runs:

~~~text
# Baseline: default G1
java -Xms2g -Xmx4g \
    -Xlog:gc*:file=logs/g1.log:time,uptime,level,tags \
    -jar service.jar

# Try Parallel to gauge maximum throughput
java -XX:+UseParallelGC -Xms2g -Xmx4g \
    -Xlog:gc*:file=logs/parallel.log:time,uptime,level,tags \
    -jar service.jar

# Try ZGC when p99 latency is the priority
java -XX:+UseZGC -Xms2g -Xmx4g \
    -Xlog:gc*:file=logs/zgc.log:time,uptime,level,tags \
    -jar service.jar
~~~

The heap numbers are examples only. In practice, determine live set, allocation rate, and memory limits before choosing `-Xms`/`-Xmx`. ZGC needs enough headroom to collect concurrently; the same `-Xmx` does not guarantee optimal conditions for every collector.

Run the same load scenario and record:

| Result | G1 | Parallel | ZGC |
|---|---:|---:|---:|
| Requests/second | Measured | Measured | Measured |
| p99 latency | Measured | Measured | Measured |
| p99 GC pause | Measured | Measured | Measured |
| GC CPU time | Measured | Measured | Measured |
| Peak RSS | Measured | Measured | Measured |
| Allocation stalls | Measured | Measured | Measured |

Pick the configuration that meets SLOs and resource limits under both normal and peak load. If two configurations both meet SLOs, prefer the one with better throughput and footprint/CPU suited to operational costs.

## 15. Common Collector Selection and Tuning Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Choosing a collector purely for low average pauses | Can miss p99, throughput, or CPU costs | Measure tail latency, throughput, and GC CPU together |
| Choosing ZGC for every service | CPU and heap headroom can become unnecessary cost | Choose only when latency SLOs justify the benefit |
| Choosing Parallel for APIs with strict SLOs | Long pauses can increase timeouts and tail latency | Benchmark G1 and low-pause collectors |
| Raising `-Xmx` without measuring live set | RSS may exceed memory limits | Measure live set, committed heap, and native footprint |
| Setting `MaxGCPauseMillis` too low | G1 may increase GC work or need more heap | Adjust after inspecting GC logs and real SLOs |
| Fixing young generation too early | Hinders G1 ergonomics | Let G1 auto-tune first |
| Comparing collectors across different JDKs | Confuses runtime improvements with collector differences | Use the same JDK build in benchmark runs |
| Benchmarking without warm-up | JIT and cold caches skew results | Separate warm-up from measurement phase |
| Looking only at heap used | Misses native memory and RSS | Track full process/container footprint |
| Forcing `-Xms` equal to `-Xmx` for all footprint tests | Can inflate RSS and misrepresent operational config | Run both controlled comparisons and production-config measurements |
| Using old flags from unversioned blog posts | Flags may be removed or behave differently | Check `java -XX:+PrintFlagsFinal -version` and docs for the running JDK |

## 16. Practical Collector Selection Workflow

1. Define latency SLO, minimum throughput, CPU quota, and memory limit.
2. Measure allocation rate, live set, and pause times of the current configuration.
3. Start with the JDK's default collector, typically G1 on server-class machines.
4. Enable appropriate GC logging and collect metrics under a representative workload.
5. If throughput is primary and pauses are acceptable, benchmark Parallel.
6. If tail latency is primary and current pauses violate SLOs, benchmark ZGC or Shenandoah when supported by the runtime.
7. If the workload is small and resources are constrained, test Serial when measurable evidence supports it.
8. Compare CPU, throughput, pause percentiles, RSS, and allocation stalls.
9. Adjust heap before adding numerous advanced tuning flags.
10. Deploy canary, monitor production, and keep a rollback plan.

## 17. Review Checklist

- [ ] Clearly defined latency SLO and throughput targets.
- [ ] Recorded CPU quota, memory limit, and machine type.
- [ ] Measured allocation rate and live set.
- [ ] Verified the actual collector on the target JVM.
- [ ] Started from defaults before changing collectors.
- [ ] Used the same JDK build, workload, and load conditions for comparison.
- [ ] Measured p95/p99/p99.9 latency and pauses, not just averages.
- [ ] Measured GC CPU time and CPU throttling.
- [ ] Measured committed heap, RSS, and native footprint.
- [ ] Verified headroom for concurrent collectors.
- [ ] Inspected GC logs before adding multiple tuning flags.
- [ ] Benchmarked under peak load and production-like workloads.
- [ ] Ran canary testing and prepared a rollback plan.
- [ ] Verified the collector is supported by the actual JDK vendor/platform.

## 18. Summary

- CPU, throughput, and footprint are interrelated goals that cannot be optimized independently.
- Serial has low overhead for small workloads; Parallel prioritizes throughput and accepts longer pauses.
- G1 is a balanced choice and common default on HotSpot server-class machines.
- ZGC and Shenandoah target low pauses via concurrent work, in exchange for CPU and heap headroom.
- ZGC is generational from JDK 24; do not reuse old removed generational options.
- Shenandoah should only be chosen after verifying runtime distribution and platform support.
- G1 has remembered-set and concurrent-work overhead; JDK 26 improves G1 throughput via JEP 522.
- `-XX:MaxGCPauseMillis` is a guidance goal, not a pause-time guarantee.
- `-Xmx` is not footprint; inspect committed heap, RSS, and native memory.
- Use unified GC logging, `jcmd`, and representative benchmarks to make decisions.
- No collector is best for all workloads; choose based on SLOs and metrics in your real environment.

Choosing a collector is an operational decision grounded in trade-offs. Start with an appropriate JDK default, measure pauses, throughput, CPU, and footprint on the same workload, and switch collectors only when data shows the new configuration solves a specific constraint without exceeding resource budgets.

## References

- [Available Collectors — Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/available-collectors.html) — characteristics and guidance for choosing Serial, Parallel, G1, and ZGC.
- [Garbage-First (G1) Garbage Collector — Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html) — latency/throughput goals, concurrent overhead, and remembered sets.
- [Garbage Collection Tuning Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/introduction-garbage-collection-tuning.html) — definitions of throughput, latency, footprint, and tuning strategy.
- [The java Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — options to enable collectors and configure runtime behavior.
- [The Z Garbage Collector — Java SE 24](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — generational ZGC, heap headroom, and uncommit.
- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522) — G1 throughput change in JDK 26.
