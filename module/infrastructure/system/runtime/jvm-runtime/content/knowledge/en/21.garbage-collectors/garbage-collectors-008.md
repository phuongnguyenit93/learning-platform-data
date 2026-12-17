# Generational ZGC and Mode Support Changes Across JDKs

ZGC is a HotSpot garbage collector designed for large heaps and low application pause times. Most object marking and relocation work runs concurrently with the application; phases requiring thread pauses are kept brief using mechanisms such as colored pointers, load barriers, and thread coordination at appropriate points.

Initially, ZGC had only a single generation (non-generational). Starting in JDK 21, HotSpot added **Generational ZGC**, splitting the heap into a young generation and an old generation to exploit the fact that many newly created objects die quickly. Across subsequent JDK releases, this mode progressed from experimental to default, and then became the sole supported mode.

When selecting ZGC, evaluate both aspects: whether the workload suits a low-latency collector, and which ZGC mode the running JDK supports. A configuration that was valid on JDK 21 may no longer make sense on JDK 24 and later.

## 1. What Problem Does ZGC Solve?

Traditional GCs often require one or more stop-the-world (STW) pauses to mark, copy, or compact objects. With large heaps, waiting for all application threads to stop for most of the work can lengthen pauses and degrade a service's tail latency.

ZGC aims for:

- Very short pause times with minimal direct dependence on heap capacity.
- Collecting and relocating objects concurrently with application threads for most of the cycle.
- Support for large heaps.
- Reduced GC pause impact on latency-sensitive applications.

ZGC does not eliminate STW entirely. Operations such as root processing or phase transitions requiring thread coordination can still pause the application briefly. ZGC also consumes CPU and memory to perform concurrent work. If CPU quota is insufficient or allocation rate exceeds collection capacity, the application can still face memory pressure and latency issues.

### 1.1. When Should You Evaluate ZGC?

ZGC is worth testing when:

- The service has a large heap and strict p99/p999 latency requirements.
- Pauses from the current collector consume a significant share of the latency budget.
- The workload allocates many objects while still requiring solid throughput.
- Sufficient CPU headroom is available for concurrent GC.
- Operations teams can monitor GC logs, JFR, and heap occupancy.

ZGC is not automatically best for every application. With small heaps, strict throughput priorities, or tight CPU limits, G1 or Parallel GC may fit better. Benchmark under realistic load and SLA rather than picking a collector by reputation.

## 2. How ZGC Performs Concurrent Work

ZGC is a concurrent, compacting collector. It can mark live objects and relocate objects to new locations while application threads continue executing.

Conceptually, a cycle includes:

1. Identify roots and start marking.
2. Mark reachable objects.
3. Choose reclaimable regions/pages and plan relocation.
4. Copy live objects to new locations while the application keeps running.
5. Update or handle references so they point to valid objects.
6. Reclaim old regions once no needed references remain.

Exact phase names and ordering change across ZGC versions and modes. Do not use this conceptual flow to assume identical log lines across every JDK.

### 2.1. Colored Pointers

ZGC uses metadata bits in object references—commonly described as **colored pointers**—to encode state related to marking and relocation. This lets the runtime recognize a reference's current state and how to handle it upon access.

Colored pointers are a HotSpot implementation detail. Java applications must not decode references themselves or assume any specific object address bit layout. References remain opaque values in the Java language.

### 2.2. Load Barriers

When an application thread reads a reference, ZGC may execute a load barrier to check reference state. If the object has already moved, the barrier can follow forwarding metadata to the new location so the application continues using a valid reference.

Load barriers are a core mechanism allowing ZGC to relocate objects concurrently without stopping the entire application throughout relocation.

Barriers carry a cost on the reference-access path. HotSpot optimizes fast paths and slow paths according to object state, yet you should not assume load barriers are completely free. Measure CPU, throughput, allocation, and latency on real workloads when evaluating performance.

### 2.3. Concurrent Does Not Mean Zero CPU Cost

ZGC shifts substantial work from STW pauses into concurrent phases. Those phases run alongside the application and consume CPU. If a container has little CPU or application threads already saturate CPU, the collector may fail to keep up with the allocation rate.

Therefore, ZGC requires adequate CPU headroom. Increasing heap size without ensuring CPU capacity may only postpone when memory pressure surfaces.

## 3. Non-Generational ZGC and Single-Generation Limits

In non-generational mode, ZGC manages the heap as a single generation. The collector marks and collects objects within the same generational space without separating newly allocated objects from long-lived objects.

This can still satisfy low-latency and large-heap goals. However, many Java workloads exhibit:

- Very high short-term object creation.
- Most objects dying before living long.
- A small subset of objects retained across many cycles.
- Different mutation frequencies between new and long-lived objects.

Treating the entire heap under a single policy misses the opportunity to exploit these lifetime differences. This was the main motivation behind Generational ZGC.

### 3.1. Why Is the Generational Hypothesis Useful?

The generational hypothesis observes that in many applications, the majority of newly created objects soon become unreachable, while a smaller group persists longer.

If the collector collects the young generation more frequently, it can reclaim short-lived objects without doing equivalent work across the whole heap every time. The old generation is collected on its own cycle suited to long-lived objects.

This is a common pattern, not a law for every workload. An application that retains nearly all objects or allocates long-lived objects immediately may see smaller benefits than a service generating many temporary objects.

## 4. What Is Generational ZGC?

Generational ZGC splits the heap into two logical generations:

- **Young generation:** where new objects are typically allocated and short-lived objects are reclaimed frequently.
- **Old generation:** where objects surviving aging/promotion reside and are collected on a separate cycle.

Each generation maintains its own marking state and collection work. Young collections typically occur more often; old generation collections run less often and handle longer-lived objects.

~~~mermaid
flowchart TD
    A["New object allocated"] --> B["Young generation"]
    B --> C{"Object still reachable at young collection?"}
    C -- "No" --> D["Reclaim object"]
    C -- "Yes" --> E["Survives / aging"]
    E --> F{"Eligible for promotion?"}
    F -- "Not yet" --> B
    F -- "Yes" --> G["Old generation"]
    G --> H["Old-generation marking and collection"]
    H --> I{"Object still reachable?"}
    I -- "No" --> J["Reclaim object"]
    I -- "Yes" --> K["Remains in old generation"]
~~~

This diagram illustrates the conceptual lifecycle only. Promotion rules, collection timing, and page organization depend on the Generational ZGC implementation.

### 4.1. Young Collection

Young collection focuses on newly allocated objects and objects still in the young generation. Because many short-lived objects are already dead, the collector can reclaim most of the young area without processing the entire old generation each time.

Surviving objects may stay in young or be promoted to old based on age and collector policy. Do not assume an object is promoted after an exact fixed number of collections; that is an implementation decision.

### 4.2. Old Collection

Old collection processes objects that have lived longer and reside in the old generation. It can run concurrently with the application on a different cadence than young collection.

If the old live set is large, old collection still consumes CPU and concurrent execution time. Being generational does not make the old generation free or immune to memory pressure.

### 4.3. Tracking Cross-Generation References

When an object in the old generation points to an object in the young generation, young collection needs to know about that incoming reference without scanning the entire old generation every time.

The collector must maintain cross-generation reference metadata, typically via remembered sets or equivalent barrier mechanisms. Reference writes can invoke store/write barriers to record regions or edges requiring tracking.

ZGC's specific mechanism differs from G1's card table and remembered sets. Do not assume all collectors use identical structures or update paths.

## 5. Benefits and Costs of Generational ZGC

### 5.1. Expected Benefits

- Short-lived young objects can be reclaimed more frequently.
- Collection effort focuses on the generation with high garbage density.
- Long-lived objects do not necessarily get re-processed on every young collection.
- Allocation-heavy workloads can achieve higher throughput compared to non-generational ZGC.
- Preserves ZGC's low-pause goal.

Actual gains depend on survival rate, allocation rate, live set, CPU headroom, and reference mutation patterns.

### 5.2. Costs and Trade-offs

Generational ZGC must maintain separate per-generation state and track cross-generation references. This can introduce:

- Barrier work on reference writes.
- Metadata and remembered-set tracking.
- Promotion work as objects age.
- Concurrent work for both young and old collections.
- More complex log reading since generation and collection type must be distinguished.

If a workload has few early-dying objects or nearly everything lives long, generational benefits may be modest. Use measurements rather than assuming generational is always faster.

## 6. Support History Across JDK Releases

ZGC modes have evolved substantially across JDK releases. Key HotSpot milestones:

| JDK | ZGC Status |
|---|---|
| JDK 11 | ZGC introduced as experimental, non-generational |
| JDK 15 | ZGC becomes a production feature |
| JDK 21 | Generational ZGC introduced as experimental; non-generational remains default |
| JDK 22 | Generational ZGC remains experimental, can be enabled explicitly |
| JDK 23 | Generational ZGC becomes default; non-generational mode deprecated |
| JDK 24 | Non-generational mode removed; ZGC is generational only |

These milestones describe OpenJDK/HotSpot. Vendors may backport changes, apply patches, or shift support timelines in their distributions. In operations, record exact vendor, version, and build number.

### 6.1. JDK 11: Experimental ZGC

ZGC entered HotSpot in JDK 11 as an experimental feature. Configuration typically required unlocking experimental VM options and enabling ZGC:

~~~shell
java -XX:+UnlockExperimentalVMOptions -XX:+UseZGC -jar service.jar
~~~

At this stage, ZGC was non-generational. Do not apply JDK 21 Generational ZGC flags to JDK 11.

### 6.2. JDK 15: Production ZGC

JEP 377 promoted ZGC to a production feature in JDK 15. From here, it could be enabled with:

~~~shell
java -XX:+UseZGC -jar service.jar
~~~

ZGC remained non-generational in releases prior to Generational ZGC. Becoming production-ready did not make ZGC the default collector or suitable for every application.

### 6.3. JDK 21 and JDK 22: Experimental Generational ZGC

JEP 439 introduced Generational ZGC in JDK 21. During the experimental phase, it could be enabled with:

~~~shell
java -XX:+UseZGC -XX:+ZGenerational -jar service.jar
~~~

On some builds or vendors, experimental flag status might require unlocking experimental VM options. Read startup messages and verify flags on the exact JDK being used.

Without enabling `ZGenerational`, ZGC still ran in non-generational mode in JDK 21/22. This period was useful for benchmarking both modes on representative workloads, though an experimental mode should not be treated as a default production configuration without assessing risk and vendor support.

### 6.4. JDK 23: Generational ZGC Becomes Default

JEP 474 made Generational ZGC the default mode in JDK 23 and deprecated non-generational mode.

For standard usage, only this is needed:

~~~shell
java -XX:+UseZGC -jar service.jar
~~~

There is no need to add `ZGenerational` to enable the default mode. During the transition, JDK 23 still allowed selecting non-generational mode on supported builds via the disable flag:

~~~shell
java -XX:+UseZGC -XX:-ZGenerational -jar service.jar
~~~

This mode is deprecated and should only be used for comparison or controlled migration. Avoid keeping this flag in long-term configurations without a clear reason.

### 6.5. JDK 24: Removal of Non-Generational Mode

JEP 490 removed non-generational ZGC in JDK 24. Starting from this release, ZGC has only generational mode.

Therefore:

- Do not pass `-XX:-ZGenerational` to request non-generational mode.
- Remove legacy transition flags from startup scripts.
- Use `-XX:+UseZGC` to select ZGC; generational mode is the sole behavior.
- Check startup logs and VM flags if older configs still pass obsolete or removed flags.

When upgrading to JDK 24+, do not try to recreate non-generational mode by combining legacy flags. Benchmark Generational ZGC and re-evaluate heap sizing, CPU headroom, and latency.

## 7. Flag Selection Table by Version

| HotSpot Version | Starting Configuration | Notes |
|---|---|---|
| JDK 11 | `-XX:+UnlockExperimentalVMOptions -XX:+UseZGC` | ZGC experimental, non-generational |
| JDK 15–20 | `-XX:+UseZGC` | ZGC production, non-generational |
| JDK 21–22 | `-XX:+UseZGC -XX:+ZGenerational` | Enables experimental Generational ZGC |
| JDK 23 | `-XX:+UseZGC` | Generational is default; non-generational deprecated |
| JDK 24+ | `-XX:+UseZGC` | Only Generational ZGC remains |

Flags can vary by vendor or build. Verify with:

~~~shell
java -version
java -XX:+PrintFlagsFinal -version
~~~

For a running process:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

Do not infer the active mode solely from configuration files. A launcher might drop flags, a container might use a different JDK, or a vendor build might behave differently. Verify the live runtime.

## 8. Basic ZGC Configuration

A minimal configuration on modern JDKs:

~~~shell
java -XX:+UseZGC -Xms4g -Xmx4g -jar service.jar
~~~

`Xms` sets initial/minimum heap per JVM semantics; `Xmx` sets maximum heap limit. Size based on live set, allocation bursts, headroom, and container memory limits.

ZGC also supports a soft maximum heap size via:

~~~shell
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar service.jar
~~~

`SoftMaxHeapSize` is a soft target the collector tries to respect when feasible; `Xmx` remains the hard limit. Do not treat soft max as a guarantee that the process will never exceed that level.

### 8.1. Heap Size and Headroom

ZGC needs enough space for allocations to continue while concurrent collection runs. If the heap is too close to the live set, the collector has little room to relocate objects and absorb allocation bursts.

When sizing the heap, account for:

- Steady-state live set.
- Peak-hour allocation rate.
- Collector reclamation speed.
- Temporary object and buffer volume.
- CPU quota available for concurrent GC.
- Container memory limit, including native memory and non-heap components.

Do not set `Xmx` equal to total container memory. Metaspace, thread stacks, direct buffers, code cache, native libraries, and memory mappings also need RAM.

### 8.2. Uncommitting Memory

ZGC can return unused heap memory to the operating system under appropriate conditions. Related flags may include:

- `ZUncommit`: enables/disables uncommitting depending on JDK support.
- `ZUncommitDelay`: wait time before uncommitting eligible regions.

Defaults and flag availability depend on the JDK. If `Xms` equals `Xmx`, the ability to shrink committed heap may be constrained by the minimum heap. Check flags and GC logs before concluding why RSS does not drop immediately after load subsides.

Uncommitting heap does not mean overall process RSS will drop proportionally. Native memory, page cache, thread stacks, and allocators can retain memory separately.

## 9. Reading ZGC GC Logs

On JDK 9 and later, use unified logging:

~~~shell
java -XX:+UseZGC -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

You can add safepoint logging to correlate pauses:

~~~shell
java -XX:+UseZGC -Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags -jar service.jar
~~~

Phase names and level of detail differ between non-generational and generational modes as well as across JDKs. With Generational ZGC, logs can distinguish young and old generation activity.

### 9.1. What Information to Look For

- When did each GC cycle start and finish?
- Did the collection target the young or old generation?
- How long did STW pauses last?
- How long did concurrent phases take?
- How did pre/post-collection heap occupancy change?
- Did the allocation rate spike suddenly?
- Are there signs the collector is falling behind allocation?
- Was there significant safepoint synchronization wait time?

Do not inspect only a single pause line. ZGC is designed to run most work concurrently, so CPU time and concurrent cycle durations matter too.

### 9.2. Illustrative Log Example

~~~text
[info][gc] GC(12) Garbage Collection (Warmup)
[info][gc] GC(12) Pause Mark Start 0.120ms
[info][gc] GC(12) Concurrent Mark 18.400ms
[info][gc] GC(12) Pause Mark End 0.090ms
[info][gc] GC(12) Concurrent Relocate 7.800ms
~~~

This is a condensed example illustrating how to distinguish pauses from concurrent work, not a fixed output for every ZGC version. Actual phase names depend on JDK and collector mode.

### 9.3. Comparing Pause and Cycle Duration

- **Pause duration:** time the application is stopped in an STW phase.
- **Concurrent phase duration:** time the collector works concurrently with the application.
- **Cycle duration:** elapsed time from cycle start to finish as defined by the log.

A long cycle does not mean the application was paused throughout the entire cycle. Conversely, short pauses do not prove the collector has enough throughput; if concurrent work falls behind allocation, heap pressure can still build.

## 10. JFR and Operational Metrics

Java Flight Recorder helps correlate GC phases with allocation, CPU, and thread activity.

Start a recording:

~~~shell
jcmd <pid> JFR.start name=zgc-analysis settings=profile duration=120s filename=zgc-analysis.jfr
~~~

Read summary and metadata:

~~~shell
jfr summary zgc-analysis.jfr
jfr metadata zgc-analysis.jfr
~~~

Common GC events can include `jdk.GarbageCollection`, `jdk.GCPhasePause`, `jdk.GCPhaseConcurrent`, and allocation events. Event lists, phase names, and defaults depend on the JDK. Check metadata before writing event filters.

Example:

~~~shell
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCPhaseConcurrent zgc-analysis.jfr
~~~

Track together:

- p50, p95, p99, and p999 latency.
- Throughput and error/timeout rates.
- Allocation rate and live set.
- Young/old collection frequency.
- Pause duration and concurrent cycle duration.
- Application and GC CPU usage.
- Committed/used heap and process RSS.
- Container CPU throttling and memory pressure.

ZGC can cut pauses while consuming additional concurrent CPU. Measuring only pauses while ignoring throughput, CPU, and tail latency can lead to the wrong collector choice.

## 11. Comparing Generational ZGC with G1 and Shenandoah

| Criterion | Generational ZGC | G1 | Shenandoah |
|---|---|---|---|
| Primary goal | Low latency on large heaps, concurrent relocation | Balance throughput and pause target | Low-pause concurrent compaction |
| Generational | Young/old generations | Young/old regions | Depends on JDK/build and supported mode |
| Relocation | Concurrent, using colored pointers/load barriers | Mostly evacuation during pauses | Concurrent evacuation/compaction with barriers |
| Pause behavior | Designed for very short pauses | Pauses governed by target and workload | Designed for short pauses |
| CPU overhead | Needs CPU for concurrent phases and barriers | Has GC workers and concurrent phases | Needs CPU for concurrent phases |
| Fit | Latency-sensitive services, large heaps, ample CPU headroom | General-purpose balanced workloads | Low-latency services to be evaluated per vendor/JDK |

This is a directional comparison, not an absolute performance ranking. G1 is the default in many HotSpot server setups; ZGC or Shenandoah should be chosen after representative benchmarking.

### 11.1. ZGC vs. G1

G1 splits the heap into regions and typically performs evacuation during pauses. It tries to meet a pause-time goal by choosing how many regions to collect. Generational ZGC performs most marking and relocation concurrently, aiming for very short pauses.

If an application needs lower pauses than G1 can provide, ZGC is worth benchmarking. If G1 already meets the SLA with good throughput and simple configuration, switching collectors may not yield enough benefit.

### 11.2. ZGC vs. Shenandoah

Both ZGC and Shenandoah target concurrent compaction and low pauses. They differ in barrier architecture, heap management, and support levels across JDKs/vendors.

Do not pick one simply because it had lower pauses in a synthetic benchmark. Use the same JDK vendor/build, heap, CPU quota, allocation profile, and realistic workload.

## 12. Workloads That Benefit and Do Not Benefit

### 12.1. Workloads Likely to Benefit

- API services with tight p99 latency targets.
- Large heaps with sizeable object graphs.
- High allocation rates with many short-lived objects.
- Applications needing to trim GC pause tails.
- Environments with CPU headroom for concurrent marking/relocation.

Generational mode is especially worth testing when most newly created objects die quickly and the old live set is relatively stable.

### 12.2. Workloads Unlikely to Benefit Much

- Small heaps where current GC pauses are already very short.
- CPU-bound services constrained by quota.
- Workloads where most objects live long with low garbage ratios.
- Applications bottlenecked by I/O or lock contention rather than GC.
- Cases where native memory or downstream latency is the actual bottleneck.

If an application retains too many objects, ZGC will not fix a memory leak. If CPU is scarce, a concurrent collector may contend for CPU with application threads.

## 13. Symptoms Requiring Investigation

| Symptom | Follow-Up Question |
|---|---|
| Short pauses yet p99 stays high | Is latency coming from CPU, I/O, locks, safepoint sync, or downstream? |
| Prolonged concurrent cycles | Does GC have enough CPU and heap headroom? |
| Old generation growing continuously | Is the live set genuinely growing, leaking, or are objects retained longer? |
| Very frequent young collections | Is allocation rate high or young capacity small relative to churn? |
| Rising promotion | Are objects living longer, caches expanding, or did the workload shift? |
| High process RSS despite low heap used | Is native memory, committed heap, uncommit delay, or allocator holding pages? |
| CPU climbed after switching to ZGC | Are concurrent GC and barrier work competing for CPU? |
| OutOfMemoryError | Heap max, native memory, allocation bursts, and GC progress need separate analysis |

Do not blame every OOM on the heap. ZGC deployments can encounter Java heap exhaustion, native memory exhaustion, or different container limits. Inspect error type, GC logs, and process metrics before adjusting `Xmx`.

## 14. Testing and JDK Upgrade Workflow

When migrating from non-generational ZGC to Generational ZGC or upgrading JDKs:

1. **Record baseline:** JDK vendor/version, collector, heap flags, CPU quota, memory limit, and workload.
2. **Measure baseline:** throughput, p95/p99/p999, GC pauses, cycle duration, allocation rate, and CPU.
3. **Verify current mode:** inspect startup logs and `jcmd <pid> VM.flags -all`.
4. **Check JDK milestones:** JDK 21/22 require enabling generational mode; JDK 23 defaults to generational; JDK 24+ removes non-generational mode.
5. **Remove legacy flags:** do not keep `-XX:-ZGenerational` when upgrading to JDK 24+.
6. **Size heap and CPU headroom:** ensure capacity for live set, allocation bursts, and concurrent work.
7. **Run representative workloads:** include peak hours, bursts, and slow downstream scenarios.
8. **Capture GC logs/JFR:** correlate young/old cycles, pauses, CPU, allocation, and latency.
9. **Check native memory/RSS:** avoid allocating total container memory to the Java heap.
10. **Compare before/after:** use identical data and conditions, checking both throughput and tail latency.
11. **Roll out in stages:** start with canary or a small instance group, watching OOMs, timeouts, and downstream saturation.
12. **Document configuration:** record JDK build, flags, and rationale so future upgrades are reproducible.

### 14.1. Do Not Use Legacy Flags as a Long-Term Rollback

In JDK 23, non-generational mode was deprecated. In JDK 24, it was removed. If Generational ZGC shows a regression in an application, check vendor patches, workload, heap sizing, and GC configuration; do not assume you can revert to non-generational via an old flag on a newer JDK.

If you need to compare non-generational and generational modes, use a JDK that still supports both—typically JDK 21/22 or the JDK 23 transition release—and note the experimental/deprecation status explicitly.

## 15. Sample Configurations by Goal

### 15.1. JDK 21/22: Testing Generational ZGC

~~~shell
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

This is a test configuration. Verify experimental status and flags per vendor/build. Do not deploy an experimental configuration without checking production support policies.

### 15.2. JDK 23: Using Default Generational ZGC

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

There is no need to specify `ZGenerational` for standard usage. Avoid `-XX:-ZGenerational` unless performing a controlled comparison on a JDK still supporting non-generational mode.

### 15.3. JDK 24 and Later

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Only generational mode remains in ZGC. Remove non-generational flags from legacy configurations and verify startup logs after upgrading.

Heap sizes in these examples illustrate syntax only. Choose values based on live set, allocation rate, memory limits, and CPU quotas for your service.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| ZGC never pauses the application | ZGC still has brief STW phases |
| Low pause means zero CPU need | Concurrent marking/relocation require CPU headroom |
| Generational ZGC is just a tuning flag | It changes heap management to young/old generations |
| JDK 21 defaulted to generational | JDK 21 introduced generational as experimental; non-generational remained default |
| JDK 23 still defaulted to non-generational | JDK 23 switched default to generational and deprecated non-generational |
| JDK 24 can still enable non-generational with `-XX:-ZGenerational` | JDK 24 removed non-generational mode |
| Young collections never touch old-generation metadata | The collector still processes cross-generation reference info per protocol |
| Generational ZGC is always faster than non-generational | Gains depend on object lifetimes, allocation, and workload |
| Short pauses prove GC is not a bottleneck | Concurrent CPU work, allocation pressure, and old-generation cycles can still impact performance |
| RSS equals heap used | Process memory also includes native memory, committed heap, and other regions |
| ZGC cures memory leaks | Reachable objects cannot be reclaimed simply by using ZGC |
| The same flag means the exact same thing across all vendors/JDKs | Check version, build, and release notes for the specific runtime |

## 17. Key Takeaways

- ZGC is a concurrent compacting collector designed for very short pauses and large heaps.
- Colored pointers and load barriers support marking, relocation, and object access while heap locations shift.
- Concurrent work still consumes CPU; ZGC requires CPU headroom and heap headroom.
- Generational ZGC splits the heap into young and old generations to exploit short-lived object behavior.
- Young collections frequently process new objects; old collections process long-lived objects on a separate cycle.
- Cross-generation references must be tracked using appropriate barriers/metadata.
- JDK 11: ZGC experimental, non-generational.
- JDK 15: ZGC production.
- JDK 21–22: Generational ZGC experimental, enabled via `-XX:+ZGenerational`.
- JDK 23: Generational ZGC default; non-generational deprecated.
- JDK 24: non-generational mode removed; ZGC is generational only.
- Read GC logs, JFR, heap metrics, CPU quotas, and RSS together; pause time is not the only metric.
- Choose ZGC based on latency SLA, heap size, allocation profile, and actual resources; benchmark before broad rollout.

When evaluating ZGC, start from latency requirements and object lifetime characteristics. Generational ZGC capitalizes on many newly allocated objects dying quickly, while concurrent relocation keeps pauses short. The JDK timeline—from experimental mode in JDK 21 to default in JDK 23 and removal of non-generational mode in JDK 24—makes verifying flags against the exact runtime a mandatory part of every upgrade workflow.

## Version References

- JEP 333 — ZGC: A Scalable Low-Latency Garbage Collector: https://openjdk.org/jeps/333
- JEP 377 — ZGC: A Scalable Low-Latency Garbage Collector (Production): https://openjdk.org/jeps/377
- JEP 439 — Generational ZGC: https://openjdk.org/jeps/439
- JEP 474 — ZGC: Generational Mode by Default: https://openjdk.org/jeps/474
- JEP 490 — ZGC: Remove the Non-Generational Mode: https://openjdk.org/jeps/490
