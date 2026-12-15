# Comparing Against Existing GC Configurations and Defining Selection or Rollback Criteria

## Lesson Objectives

Choosing a garbage collector (GC) is not just picking a garbage collection algorithm. This decision directly impacts latency, throughput, CPU, memory, and the ability to sustain SLOs under high application load. **Generational Shenandoah** is the generational mode of Shenandoah GC, leveraging the hypothesis that most newly created objects quickly become garbage while preserving concurrent collection to limit application pause times.

In **JDK 25**, **JEP 521 — Generational Shenandoah** promoted the feature from experimental status in JDK 24 to a **product feature**. However, generational mode remains an opt-in choice; Shenandoah defaults to `satb` mode (single-generation). Therefore, it must be compared against the currently running GC, tested on real workloads, and paired with a prepared rollback path before deployment.

The lesson **Comparing Against Existing GC Configurations and Defining Selection or Rollback Criteria** belongs to the **Generational Shenandoah** chapter of the **JAVA_VERSION_JAVA25** module. It brings together current options such as G1, Parallel, ZGC, Shenandoah SATB, and Generational Shenandoah, while incorporating relevant updates up to JDK 27.

After this lesson, you will be able to:

1. Explain the young/old generation model and the benefits of generational collection.
2. Distinguish Shenandoah `satb` mode from `generational` mode.
3. Enable Generational Shenandoah using official JDK 25 JVM options.
4. Compare GenShen with G1, Parallel GC, ZGC, and single-generation Shenandoah by workload.
5. Read GC logs and pick appropriate metrics to evaluate latency, throughput, CPU, and memory.
6. Design repeatable A/B benchmarks, holding run conditions constant and avoiding conclusions from a single run.
7. Define go/no-go criteria, canary, rollback, and post-rollback GC configuration verification.
8. Avoid experimental flags, unsupported heuristics, and outdated guidance.

> **Version milestones to remember:** JDK 25 finalized Generational Shenandoah without enabling it by default. JDK 27 still keeps Shenandoah's default mode as `satb`; `generational` must still be selected explicitly. Do not use the `-XX:+UnlockExperimentalVMOptions` syntax from the JDK 24 era on JDK 25 or newer.

## 1. Why Compare GCs by Workload?

A Java service may allocate millions of objects per second, yet most objects live only for a single request. Another service may retain many objects in caches, sessions, or data graphs for hours. The exact same GC can yield markedly different outcomes between the two cases.

Common goals that must be balanced:

| Goal | Meaning |
|---|---|
| **Latency** | Request response time; typically focused on p95, p99, and p99.9 |
| **Pause time** | Duration GC pauses application threads |
| **Throughput** | Requests or work units completed per unit of time |
| **CPU cost** | CPU used by GC and remaining CPU available to the application |
| **Heap footprint** | Heap capacity needed to sustain live data and reserve headroom |
| **Process/container memory** | RSS and actual memory, including heap, metaspace, code cache, thread stacks, and native memory |
| **Stability** | Ability to avoid allocation failures, degenerated/full GCs, OOMs, and latency spikes |

No single GC is always best for every goal. A collector with shorter pauses may still use more concurrent CPU, reducing throughput when a container is CPU-constrained. A collector delivering high throughput may have longer pauses while still satisfying batch job requirements.

### 1.1. Generational Hypothesis

Generational collection builds on a widespread observation: **most objects die young**. For example:

- Strings, iterators, intermediate DTOs, and per-request objects typically have short lifetimes.
- Caches, configuration, and shared data structures typically live longer.
- Objects surviving multiple young collection cycles can be moved to the old generation.

Instead of processing the entire heap on every cycle, the collector can collect the young generation more frequently and process the old generation on a less frequent schedule.

~~~mermaid
flowchart TD
    A["New object allocated"] --> Y["Young generation"]
    Y -->|No longer reachable| D["Reclaimed in young collection"]
    Y -->|Survives multiple cycles| P["Promotion / aging"]
    P --> O["Old generation"]
    O -->|No longer reachable| R["Reclaimed in old-generation cycle"]
    O -->|Still referenced| O
~~~

Generational collection does not make long-lived objects disappear on their own. It partitions work by object age and must still handle inter-generational references to ensure reachable objects are not mistakenly reclaimed.

## 2. What Is Generational Shenandoah?

**Shenandoah** is HotSpot's concurrent low-pause garbage collector. Most marking, relocation, and reference-updating work runs concurrently with application threads; brief stop-the-world phases remain. The goal is to reduce pause times and prevent pauses from scaling proportionally with heap size.

Shenandoah has two main modes in JDK 25:

| Mode | Model | Default |
|---|---|---|
| `satb` | Snapshot-at-the-beginning concurrent GC, single generation | **Yes** |
| `generational` | Snapshot-at-the-beginning concurrent GC, with young and old generations | No; must be explicitly selected |

In `satb` mode, Shenandoah does not split the heap into young/old to prioritize short-lived objects. In `generational` mode, the collector exploits object age to collect the young generation more frequently and the old generation on a separate cadence.

### 2.1. Expected Benefits

Generational Shenandoah targets workloads with these traits:

- High allocation rate.
- Most created objects exist only briefly.
- Substantial long-lived data alongside a large volume of short-lived objects.
- Need for low pause times while avoiding scanning the entire live heap too frequently.

If the young generation holds many dead objects, a young collection can focus work on that area instead of doing the same amount of work across the entire heap. The old generation continues to be collected concurrently on its own schedule.

### 2.2. Costs That Must Still Be Accounted For

Generational mode must maintain correctness when an object in the old generation references an object in the young generation. This requires appropriate barrier and bookkeeping mechanisms. Reference writes, promotion, and managing two generations can introduce overhead.

Consequently:

- Workloads with many short-lived objects can benefit from young-generation collection.
- Workloads with weak generational characteristics may not see commensurate gains.
- Workloads with dense inter-generational reference updates can incur additional barrier costs.
- The collector still needs CPU and heap headroom to perform concurrent work.
- Low pauses do not guarantee better throughput, RSS, or p99.

**JEP 521 is a product feature, not a performance guarantee for every application.** Selection criteria must rely on measured metrics from real workloads.

## 3. Status and Configuration in JDK 25

Generational Shenandoah entered JDK 24 as experimental. In JDK 25, JEP 521 finalized the feature as a product feature. Usage syntax in JDK 25:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

No need to enable `-XX:+UnlockExperimentalVMOptions` in JDK 25 to use this mode.

To run single-generation Shenandoah:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=satb \
  -jar app.jar
~~~

You can omit `ShenandoahGCMode=satb` since it is Shenandoah's default, though declaring it explicitly is helpful when establishing a test baseline.

### 3.1. Generational Shenandoah Heuristics

`-XX:ShenandoahGCHeuristics` determines how the collector decides when to start GC and how much work to perform. In JDK 25:

- The default heuristic is `adaptive`.
- When mode is `generational`, **only the default `adaptive` heuristic is supported**.
- Do not set `static` or `compact` for Generational Shenandoah.

Example appropriate configuration:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -XX:ShenandoahGCHeuristics=adaptive \
  -jar app.jar
~~~

You can omit `ShenandoahGCHeuristics=adaptive` entirely since it is the default. Do not add internal flags or tuning flags unsupported by JDK 25 documentation just to try controlling object age or promotion.

### 3.2. Checking JVM Build Support for Shenandoah

Not every JDK distribution, vendor build, or platform provides the same set of GCs. A product feature in OpenJDK does not mean every vendor's binary packages that collector. Notably, Oracle JDK 25 `java` command documentation does not list Shenandoah options, whereas Oracle JDK 27 documentation describes them. Therefore, before modifying deployments, check the **exact Java binary running in production**:

~~~bash
java -version
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
~~~

If the JVM reports an unrecognized option or unavailable collector, do not add experimental unlock flags to force it to run. Check the documentation for your vendor, platform, and build; if Shenandoah is needed, pick an officially supported runtime and test again.

You can inspect runtime flags:

~~~bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintCommandLineFlags \
     -version
~~~

For a running process:

~~~bash
jcmd 12345 VM.flags -all
jcmd 12345 VM.info
~~~

Replace `12345` with the actual PID. In containers, run the tool in the right process namespace with appropriate user permissions.

### 3.3. Verifying Mode and Heuristic

When using `jcmd`, look for the relevant values:

- `UseShenandoahGC` must be enabled.
- `ShenandoahGCMode` must be `generational`.
- `ShenandoahGCHeuristics` must be `adaptive`.

You can combine initialization and GC logs:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc+init=info,gc=info \
  -jar app.jar
~~~

Do not rely solely on Helm config files, Dockerfiles, or environment variables. Inspect the arguments and flags of the **actual JVM process**, because entrypoints, scripts, or platforms can override settings.

## 4. Comparing Shenandoah SATB and Generational Shenandoah

This is the most important comparison to determine whether gains come from generational mode or merely from switching to Shenandoah.

| Criterion | Shenandoah `satb` | Generational Shenandoah |
|---|---|---|
| Number of generations | One | Young and old |
| Short-lived object collection | No young-only collections | Has young collections |
| Old-generation collection | Handled within single-generation cycles | Has separate old-generation cycles |
| Model | Concurrent SATB, mark/evac/update | Concurrent SATB, with generational partitioning |
| Heuristic | Choices vary by build/JDK | Only `adaptive` is supported |
| Goal | Low pauses with single-generation model | Low pauses while exploiting the weak generational hypothesis |
| When worth trying | Workloads gaining little from age partitioning or needing a Shenandoah baseline | High allocation rate, many objects die young |
| Risks to measure | Broad heap work, concurrent CPU, and heap headroom | Barrier/promotion overhead, young/old cycle coordination, and concurrent CPU |

If GenShen does not improve over Shenandoah SATB, check whether the workload actually exhibits generational traits. Do not assume generational mode is always better just because other GCs use young/old generations.

## 5. Comparing Against Common GCs

The table below outlines selection guidance. Actual results depend on JDK build, platform, heap, CPU, and workload.

| GC | Orientation | Common Strengths | Trade-Offs to Measure |
|---|---|---|---|
| **G1** | General-purpose, balancing latency and throughput | Generational, adaptive pause-time goals, default on server-class in JDK 25 | Some stop-the-world phases; concurrent GC uses application CPU |
| **Parallel GC** | Throughput | Parallel collection, suited to batch or throughput-prioritized workloads | Stop-the-world pauses can be long |
| **ZGC** | Low latency | Concurrent, generational in JDK 25 | Requires CPU headroom and RSS measurement; not automatically faster than every GC |
| **Shenandoah SATB** | Low pause, single-generation | Concurrent collection, independent of object age partitioning | No young-only collections |
| **Generational Shenandoah** | Low pause while exploiting object lifetimes | Young collections focus on short-lived objects, separate old cycles | Barriers, promotion, young/old coordination, and concurrent CPU |
| **Serial GC** | Small workloads or few threads | Simple, minimal GC thread overhead | Unsuitable for many concurrent server workloads |

### 5.1. G1 — A Reasonable Baseline for Many Services

G1 is the default collector in JDK 25 on server-class machines; non-server-class machines may pick Serial by ergonomics. Starting in JDK 27, G1 becomes the default across all environments under JEP 523.

G1 is generational, incremental, parallel, mostly concurrent, and includes stop-the-world phases. It aims to meet pause-time goals with high probability, without guaranteeing an absolute pause ceiling.

G1 is a good baseline when:

- The application needs a balance between latency and throughput.
- The heap is large with substantial live data.
- Allocation/promotion varies over time.
- There is no evidence that the current GC is a bottleneck.

Do not abandon G1 simply because GenShen shows shorter pauses in a microbenchmark. Compare on the same workload and deployment conditions.

### 5.2. Parallel GC — When Throughput Matters More Than Pauses

Parallel GC typically fits batch jobs, data processing, or workloads able to tolerate longer pauses in exchange for higher throughput.

If a system runs Parallel GC and latency is not a strict SLO, GenShen may be an unnecessary upgrade. Measure total GC time, CPU, and work completed before switching collectors.

### 5.3. ZGC — Another Low-Latency Option

In JDK 25, ZGC uses generational mode; non-generational mode has been removed. Do not use old instructions for toggling non-generational ZGC as a current rollback plan.

Both ZGC and Generational Shenandoah target low latency, yet have distinct implementations, barriers, memory behavior, and tuning. Compare directly using p99/p99.9, throughput, CPU, and RSS on the same workload; do not compare pause times alone.

### 5.4. Do Not Compare GCs on a Single Metric

One configuration may achieve lower pauses while:

- Increasing CPU due to concurrent GC.
- Reducing throughput under a CPU quota.
- Consuming larger heap or RSS.
- Experiencing prolonged old-generation cycles.
- Creating tail latency due to promotion or allocation pressure.

Evaluation must combine application SLOs with the actual resources the platform allocates to the process.

## 6. When Should You Try Generational Shenandoah?

GenShen deserves inclusion as a candidate when there is evidence of:

- High allocation rate with many short-lived objects.
- GC consuming a significant share of CPU or impacting tail latency.
- Heap holding both heavy short-lived allocations and long-lived live data.
- System needing lower pauses than the current baseline.
- Platform having sufficient CPU headroom for concurrent collection.
- The specific JDK runtime having Generational Shenandoah supported.

Examples of potentially suitable workloads:

| Workload | Why Worth Trying |
|---|---|
| API service creating many request DTOs, validation objects, and response objects | Many objects can die after a single request |
| Message-processing pipelines with intermediate objects | Temporary objects created per message |
| Data-transformation or payload-parsing services | Many temporary objects, allocation bursts |
| Caching systems with a large live set yet still creating many short-lived objects | Can separate young objects from long-lived data |
| Workloads needing low pauses with large heaps | Shenandoah is a benchmark candidate |

### 6.1. When Not to Switch Yet

Do not prioritize GenShen when:

- GC is not the bottleneck; latency lies mainly in database, network, locks, or application code.
- Allocation rate is low and most objects live long.
- Workload is CPU-constrained; concurrent GC can contend for CPU with application threads.
- Heap sits right against the container memory limit, leaving insufficient collector headroom.
- Current JDK build does not support Shenandoah.
- Agents, profilers, runtime, or deployment platform have not been verified with this collector.
- Representative workload tests and rollback criteria are not yet in place.

If an application needs high throughput and can tolerate pauses, Parallel GC may remain the right choice. If G1 steadily meets SLOs, changing simply to try a new GC is not an operational goal.

## 7. Preparing a Baseline Before Switching GC

Before testing GenShen, record the current setup:

1. JDK vendor, version, build, and platform.
2. Current GC and all related JVM flags.
3. Heap size, container memory limit, and CPU quota.
4. Allocation rate, live set, and ratio of long-lived objects.
5. Request rate, concurrency, dataset, and payload distribution.
6. Latency p50/p95/p99/p99.9 and throughput.
7. GC pauses, total GC CPU time, and GC phases.
8. RSS, heap occupancy, and memory growth timing.
9. Full/degenerated GC events, allocation failures, and OOMs.
10. External service latency to distinguish GC from external bottlenecks.

### 7.1. Enabling Unified GC Logging

Use unified logging instead of legacy GC logging flags:

~~~bash
java \
  -Xlog:gc*,safepoint:file=gc-baseline.log:time,uptime,level,tags \
  -jar app.jar
~~~

This log captures timing, GC phases, and safepoints. When more detail is needed, add log levels for relevant tags:

~~~bash
java \
  -Xlog:gc*=debug,gc+ergo=debug,safepoint=info:file=gc-detail.log:time,uptime,level,tags \
  -jar app.jar
~~~

Choose log levels matching diagnostic questions and monitor file sizes. Do not leave verbose debug logging on indefinitely in production without evaluating overhead and disk capacity.

### 7.2. Collecting Baseline Metrics

| Group | Metrics to Save |
|---|---|
| Application | Throughput, p50/p95/p99/p99.9 latency, error rate |
| Heap | Used/committed/max, post-GC live set, occupancy |
| GC | Pause count/duration, total GC time, young/old cycles if available |
| CPU | Process CPU, CPU quota throttling, GC worker activity |
| Memory | RSS/container working set, native memory, OOM/restarts |
| Allocation | Bytes allocated/second, object allocation rate |
| Stability | Degenerated/full GC, allocation failure, safepoint duration |

Use the same measurement window between baseline and candidate. Do not compare an idle run against a high-load run.

## 8. Testing Generational Shenandoah

Start with the minimal configuration:

~~~bash
java \
  -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc*,safepoint:file=gc-genshen.log:time,uptime,level,tags \
  -jar app.jar
~~~

`4g` is illustrative only. Use heap sizing matching the baseline and ensure enough memory remains for metaspace, code cache, thread stacks, native allocations, and off-heap components.

Do not change heap size at the same time as GC mode in the initial comparison. Only adjust heap after measuring the collector's impact if you have a clear hypothesis.

### 8.1. Comparing Three Configurations

A minimal plan should cover:

~~~bash
# A — Current GC (e.g., G1)
java -XX:+UseG1GC -Xms4g -Xmx4g -jar app.jar
~~~

~~~bash
# B — Single-generation Shenandoah
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms4g -Xmx4g \
     -jar app.jar
~~~

~~~bash
# C — Generational Shenandoah
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms4g -Xmx4g \
     -jar app.jar
~~~

These commands assume the runtime supports the respective collectors. If the current GC is Parallel or ZGC, the baseline must keep that collector rather than switching to G1 just for convenience.

### 8.2. Holding Test Conditions Constant

- Use the same JDK build across GC comparison runs within a test round.
- Use the same application artifact and dependencies.
- Keep heap, container memory limit, and CPU quota identical.
- Use the same dataset, request mix, and concurrency.
- Warm up the application using the exact same procedure.
- Run long enough to capture both young and old cycles of GenShen.
- Repeat multiple times, ideally interleaving A/B/C order to reduce run-timing effects.
- Record throughput, latency, CPU, and RSS—not just GC pauses.

Do not draw conclusions from a short run if the workload has not triggered old-generation cycles or generated sufficient allocation pressure.

## 9. Reading Generational Shenandoah GC Logs

Start with:

~~~bash
grep -i shenandoah gc-genshen.log
~~~

On PowerShell:

~~~powershell
Select-String -Path gc-genshen.log -Pattern "Shenandoah"
~~~

Phase names and log contents can vary across JDK updates/builds. Use logs from the exact target runtime to identify young, old, concurrent, degenerated, and full GC cycles.

### 9.1. Signals to Watch

| Signal | Diagnostic Meaning to Check |
|---|---|
| Young collections occur frequently | May be normal behavior at high allocation rates; measure pauses and CPU |
| Old-generation cycle drags on | Inspect old live set, promotion speed, and reclamation capacity |
| Young cycle interrupts old marking | Check frequency and progress of old collections in logs |
| Degenerated GC | Concurrent cycle failed to complete as planned; investigate root cause |
| Full GC | May relate to heap pressure, allocation failure, or collector fallback |
| Allocation failure | Heap headroom or collection rate failed to meet allocation demand |
| GC CPU rises sharply | Concurrent GC is consuming significant resources |
| p99 rises while pauses remain low | Look for other bottlenecks such as CPU contention, promotion, locks, I/O, or scheduling |

Do not interpret a single log line as a performance verdict. Correlate GC logs with application latency, CPU throttling, and allocation rate on the same timeline.

### 9.2. Using JFR for Deeper Analysis

You can record JFR over a benchmark window:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -XX:StartFlightRecording=filename=genshen.jfr,settings=profile,duration=5m \
  -jar app.jar
~~~

Then view the summary:

~~~bash
jfr summary genshen.jfr
~~~

JFR helps align GC events with thread activity, allocations, lock contention, and application events. Use identical recording settings and workloads for baseline/candidate comparisons.

## 10. Metric-Driven Selection Criteria

Before testing, define specific targets:

- What is the current latency SLO?
- Is there a GC pause time limit?
- What minimum throughput must be maintained?
- How much CPU headroom remains in the container?
- Is there a hard memory/RSS limit?
- Is increased CPU acceptable to reduce tail latency?
- What error types will trigger a rollback?

### 10.1. Go/No-Go Matrix

| Criterion | GO When | NO-GO When |
|---|---|---|
| p99/p99.9 latency | Meets SLO and is more stable than baseline | Exceeds SLO or fluctuates heavily |
| GC pause | Meets pause targets | Prolonged pauses outside threshold |
| Throughput | Meets minimum product threshold | Throughput drops beyond acceptable margin |
| CPU | Retains headroom during peak hours | CPU throttling or application CPU starvation |
| Memory/RSS | Within container limits | Approaches memory limit or causes OOM |
| Young/old cycle | Old collection keeps up with promotion rate | Old generation grows continuously or many Full/degenerated GCs |
| Stability | No allocation failures, OOMs, or abnormal restarts | Repeated errors or crashes |
| Compatibility | Runtime, agents, and tools verified | Unresolved compatibility errors |

Specific numerical thresholds must come from your organization's SLOs and capacity budgets. Do not use a universal percentage of pause reduction or throughput gain as acceptance criteria.

### 10.2. Illustrative Scorecard Example

The table below only illustrates how to record results; it is not a JEP 521 benchmark:

| Metric | G1 Baseline | Shenandoah SATB | GenShen |
|---|---:|---:|---:|
| p99 request latency | 240 ms | 190 ms | 145 ms |
| GC pause p99 | 75 ms | 4 ms | 3 ms |
| Throughput | 10,000 req/s | 9,800 req/s | 9,650 req/s |
| Process CPU | 65% | 72% | 76% |
| RSS | 5.1 GB | 5.4 GB | 5.5 GB |
| Full/degenerate GC | 0 | 0 | 0 |

In this example, GenShen reduces p99 and pauses while using more CPU/RSS. The decision is GO only if CPU and memory stay inside the capacity budget, throughput meets requirements, and results repeat consistently.

If CPU throttling increases or throughput falls below the minimum, it must be NO-GO even with very low pause times.

## 11. Canary and Rollout Process

Do not change GC across the entire fleet at once on the first pass. Roll out in stages:

1. **Lab:** run controlled benchmarks with a representative workload.
2. **Staging:** verify integration, startup, heap, logs, and tool compatibility.
3. **Canary:** deploy to a small subset of instances or a slice of traffic.
4. **Observe:** monitor p99/p99.9, throughput, CPU, RSS, GC cycles, and restarts.
5. **Expand:** expand incrementally as thresholds are met.
6. **Hold:** hold long enough to observe peak load, promotion, and old-generation cycles.
7. **Complete:** document JVM flags, JDK build, benchmarks, and rollback conditions.

Do not monitor for just the first few minutes. A generational collector needs sufficient time to observe object aging, promotion, and old-generation collections.

### 11.1. Automated Guardrails

A deployment pipeline or platform can trigger rollback when:

- p99/p99.9 breaches SLO across consecutive windows.
- Throughput drops below the minimum threshold.
- CPU throttling rises above the capacity budget.
- RSS approaches the memory limit.
- Pod restarts/OOMs increase.
- Degenerated/full GCs or allocation failures repeat.
- Old-generation occupancy climbs steadily with no sign of stabilizing.

Thresholds, window counts, and evaluation durations must derive from real SLO/capacity policies, rather than using illustrative numbers from documentation as production defaults.

## 12. Building a Rollback Plan

Rollback must be a prepared and tested configuration change, not a command written on the fly during an active incident.

### 12.1. Reverting from GenShen to Shenandoah SATB

If Shenandoah SATB is a tested baseline:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=satb \
  -jar app.jar
~~~

`ShenandoahGCMode=satb` can be omitted since it is the default, but stating the mode explicitly makes post-rollback configuration checks easier.

### 12.2. Reverting to G1

If G1 was the prior collector:

~~~bash
java \
  -XX:+UseG1GC \
  -jar app.jar
~~~

Remove Shenandoah-only flags from startup scripts, Dockerfiles, Helm values, Kubernetes arguments, and environment variables.

### 12.3. Reverting to Parallel or ZGC

If the baseline was Parallel:

~~~bash
java -XX:+UseParallelGC -jar app.jar
~~~

If the baseline was ZGC in JDK 25:

~~~bash
java -XX:+UseZGC -jar app.jar
~~~

In JDK 25, ZGC uses generational mode; do not restore legacy non-generational ZGC configs that have been removed. For any rollback, reuse the verified JDK/runtime and keep only GC options valid for the selected collector.

### 12.4. Deployment Rollback Steps

1. Select the previously verified image/configuration revision.
2. Restore the exact baseline GC flag set and heap options.
3. Remove `ShenandoahGCMode=generational` if switching to another GC.
4. Roll out following the platform's safe deployment strategy.
5. Verify the JVM starts with the intended GC.
6. Confirm GC logs, readiness, throughput, latency, and memory return to acceptable levels.
7. Save logs and recordings from the failing version for post-mortem analysis.

**Note:** changing JVM flags typically requires restarting the process. Do not assume a running collector can be switched via a JMX or `jcmd` command.

## 13. Settings Not to Carry Over from Old Collectors

Each GC has its own tuning knobs and semantics. When switching collectors, do not copy all JVM arguments from the previous GC.

| Old Configuration | Issue When Switching |
|---|---|
| G1 young-generation sizing flags | Not equivalent tuning knobs for Shenandoah |
| Parallel GC thread/tenuring tuning | Does not carry the same default meaning for Shenandoah |
| ZGC-specific flags | Do not apply to Shenandoah |
| Shenandoah `static` or `compact` heuristics | Unsupported in Generational Shenandoah |
| JDK 24 experimental unlock | Unneeded for the JEP 521 product feature in JDK 25 |
| Internal/experimental Shenandoah aging flags | Should not be used as general production settings |
| Legacy GC log flags like `-XX:+PrintGCDetails`, `-Xloggc` | Use unified logging `-Xlog:gc*` on modern JDKs |

When switching GC, start with the minimal set of JVM options: GC selector, heap size, and necessary logging. Add tuning only after logs and benchmarks pinpoint a specific issue.

## 14. Differences from Older Guides

Some older guides describe Generational Shenandoah as experimental and require:

~~~bash
# Historical experimental-phase syntax, do not use for JDK 25.
-XX:+UnlockExperimentalVMOptions
~~~

In JDK 25, JEP 521 finalized the feature into a product feature. Current configuration:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

Additionally:

- Do not assume Generational Shenandoah is enabled automatically when selecting Shenandoah GC.
- Do not assume every JDK vendor/platform packages Shenandoah.
- Do not use `static` or `compact` heuristics for generational mode.
- Do not treat Shenandoah `satb` mode as generational; it is a single-generation mode.
- Do not treat another collector's benchmark results as a performance commitment.
- Do not apply legacy internal tuning flags without documentation supporting the current build.

## 15. Acceptance Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| G1 | Check JDK version/vendor and Shenandoah availability | Confirm exact runtime supports the collector |
| G2 | Run with `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | JVM starts with GenShen |
| G3 | Inspect `VM.flags -all` | Mode is `generational`, heuristic `adaptive` |
| G4 | Run Shenandoah SATB baseline | Single-generation comparison data collected |
| G5 | Run current GC baseline | Preserves baseline production configuration performance |
| G6 | Run high-allocation, short-lived-object workload | Measure young collections and latency |
| G7 | Run long-lived-object workload | Measure old-generation cycles and live heap |
| G8 | Run heavy reference-update workload | Measure CPU/barrier overhead |
| G9 | Run peak load with production CPU quota | Check whether concurrent GC causes CPU throttling |
| G10 | Run in container with production memory limit | No OOMs or RSS exceeding limit |
| G11 | Collect GC logs and JFR | Correlate pauses, phases, allocations, and application latency |
| G12 | Run long enough for old-generation cycles | Confirm old collection keeps up with promotion |
| G13 | Check degenerated/full GCs and allocation failures | No repeated incidents beyond threshold |
| G14 | Canary a traffic slice | Guardrails do not trigger rollback |
| G15 | Roll back to baseline collector | JVM starts with old GC, SLO recovers |
| G16 | Compare repeated A/B benchmarks | Repeatable results, not dependent on a single run |

## 16. Capstone Lab Exercise

You operate a Java order-processing service. Under rising load, the service allocates many DTOs, validation objects, mapping objects, and temporary objects per request. The current GC is G1; p99 rises during peak hours, though it is not yet clear whether GC is truly the root cause.

Execute:

1. Record JDK vendor/build, current GC, heap, CPU quota, and memory limit.
2. Enable unified GC logging and collect a baseline JFR.
3. Measure allocation rate, live heap, p99/p99.9, throughput, and CPU.
4. Check whether Shenandoah exists in the exact JDK distribution and platform.
5. Test-run Shenandoah SATB to get a same-collector baseline.
6. Run Generational Shenandoah with the `adaptive` heuristic.
7. Use identical dataset, request mix, concurrency, heap, and warm-up duration.
8. Let the workload run long enough to observe young and old-generation cycles.
9. Correlate GC logs with latency, CPU throttling, and RSS.
10. Repeat benchmarks, computing median and spread for each configuration.
11. Write go/no-go criteria based on SLOs and capacity budgets.
12. Deploy canary and verify guardrails.
13. Practice rolling back to G1 or Shenandoah SATB in staging.
14. Record launch commands, verification logs, and post-rollback outcomes.

**Acceptance deliverables:** G1/SATB/GenShen comparison table, GC log and JFR files, latency/throughput/CPU/RSS benchmarks, go/no-go criteria, rollout manifest, and verified rollback commands.

## 17. Project Adoption Checklist

- Verify JDK vendor/build and platform support Shenandoah.
- Use the JEP 521 product feature in JDK 25; do not add experimental unlock.
- Explicitly select `generational` mode; do not assume it is the default.
- Keep the `adaptive` heuristic for generational mode.
- Record baseline GC and application metrics before changing anything.
- Compare at least the current GC, Shenandoah SATB, and Generational Shenandoah.
- Use a representative workload with production-like allocation/lifetimes.
- Keep heap, CPU quota, memory limit, and request mix consistent.
- Measure p99/p99.9, throughput, CPU, RSS, and GC cycles.
- Observe old-generation progress, promotion, degenerated/full GCs, and allocation failures.
- Do not tune with internal flags or unsupported heuristics.
- Deploy canary with clear guardrails.
- Prepare rollback commands and deployment revision before rollout.
- After rollback, verify the actual collector via JVM flags and GC logs.
- Update documentation upon JDK upgrades; JDK 27 currently still keeps Shenandoah's default mode as `satb`.

## Official References

- [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): promotes Generational Shenandoah to a product feature in JDK 25.
- [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): design history and experimental phase prior to JDK 25.
- [Inside.java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): confirms JEP 521 product feature status in JDK 25.
- [Inside.java — What's New in Java 25 in 2 Minutes](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): syntax to enable Generational Shenandoah after finalization.
- [Oracle JDK 27 — The java Command, Shenandoah options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): current documentation on `UseShenandoahGC`, `ShenandoahGCMode`, `satb`/`generational` modes, and supported heuristics. JDK 25 must be verified per specific vendor build as not all binaries package Shenandoah.
- [OpenJDK JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirms default `satb` mode for Shenandoah, `generational` mode, and `adaptive` heuristic.
- [Oracle Java SE 25 — HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/): methodology for choosing GC and measuring throughput, latency, and footprint.
- [Oracle Java SE 25 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): G1 characteristics, generations, and pause-time goals.
- [Oracle Java SE 25 — G1 Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): baseline and how to read GC logs when comparing.
- [Oracle JDK 27 Release Notes — JEP 523](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): change making G1 the default collector across all environments in JDK 27.
- [Oracle JDK Migration Guide — Generational ZGC](https://docs.oracle.com/en/java/javase/25/migrate/jdk-migration-guide.pdf): generational ZGC mode and the removal of non-generational mode in JDK 25.
