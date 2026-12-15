# Goals and Official Status of Generational Shenandoah in JDK 25

## 1. Why Does Shenandoah Need a Generational Mode?

A Garbage Collector (GC) is responsible for reclaiming memory from objects that are no longer used by the program. In many Java applications, objects are allocated at a high rate, yet most live for only a short time: objects representing requests, DTOs, iterators, temporary buffers, mapping results, or intermediate data. A smaller fraction of objects live longer, such as caches, sessions, configuration, and shared structures.

That is the **generational hypothesis**: in many workloads, most objects die young, while a smaller portion live long. A generational GC exploits this characteristic by dividing the heap into regions by age:

- **Young generation:** holds newly created objects; collected more frequently.
- **Old generation:** holds objects that have survived multiple cycles; collected on its own cadence, typically less frequently.

Shenandoah is originally a concurrent GC, aiming for short pause times by performing most marking and object evacuation work concurrently with application threads. Before Generational Shenandoah, the collector's primary mode was single-generation: the GC processed the heap as a single generation. With the addition of generational mode, Shenandoah can focus on reclaiming young objects without having to frequently process all long-lived data.

The goal of Generational Shenandoah is to improve **sustainable throughput, resilience to load spikes, and memory utilization**, while continuing to maintain Shenandoah's concurrent, low-pause characteristics. This is a design goal; actual improvements depend on the workload, heap, CPU headroom, allocation rate, and how the application retains references.

```mermaid
flowchart TD
    A["Application creates object"] --> B["Young generation"]
    B --> C{"Is object still referenced?"}
    C -->|"No"| D["Reclaimed in young collection"]
    C -->|"Yes and survives multiple cycles"| E["Promoted to old generation"]
    E --> F["Old generation collection on its own cadence"]
    F --> G["Reclaims old objects no longer reachable"]
    D --> H["Memory is reused"]
    G --> H
```

The lesson **“Goals and Official Status of Generational Shenandoah in JDK 25”** belongs to the **Generational Shenandoah** chapter of the `JAVA_VERSION_JAVA25` module. It focuses on the rationale behind its introduction, its official status in JDK 25, how to enable the mode, differences from single-generation Shenandoah, and verification methods using GC logs/benchmarks.

The Java 25 module also covers compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR. This lesson focuses on Generational Shenandoah as a runtime/GC change; the instructions below only use statuses and JVM options applicable in JDK 25, while mentioning JDK 24 in the historical context to explain the removal of the experimental unlock requirement.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why generational collection suits workloads with many short-lived objects.
2. Distinguish between single-generation Shenandoah and Generational Shenandoah.
3. Describe the JEP 404 milestone in JDK 24 and JEP 521 in JDK 25.
4. Enable Generational Shenandoah using current JDK 25 JVM flags.
5. Understand why generational mode is not enabled by default simply by being present in JDK 25.
6. Verify the collector that is actually activated and read GC logs using current methods.
7. Design measurements to compare pause, throughput, allocation, CPU, and memory.
8. Identify cases where the workload is unsuitable or a JDK distribution does not provide Shenandoah.

## 2. Official Status: JEP 404 and JEP 521

Generational Shenandoah has two key milestones:

| JDK | JEP | Status | Significance |
| --- | --- | --- | --- |
| JDK 24 | **JEP 404 — Generational Shenandoah (Experimental)** | Experimental feature | Introduced generational mode experimentally to evaluate correctness and performance |
| JDK 25 | **JEP 521 — Generational Shenandoah** | Product feature | Promoted generational mode from experimental to product feature |

**In JDK 25, Generational Shenandoah is a product feature, no longer an experimental feature.** This is a key change in this lesson. When running JDK 25, unlocking experimental VM options is no longer required to enable this mode.

JDK 24 is historical context worth knowing when upgrading. JDK 24 configurations used to require adding `-XX:+UnlockExperimentalVMOptions`. The current configuration for JDK 25 does not need that flag:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -jar app.jar
```

Do not carry `-XX:+UnlockExperimentalVMOptions` forward from JDK 24 guides into JDK 25 configurations just to enable Generational Shenandoah. Production configurations should explicitly specify the JDK vendor/build and verify flags with the exact runtime to be deployed.

### 2.1. Product Feature Does Not Mean Enabled by Default

JDK 25 promoted the feature to product status, but Shenandoah still does not automatically switch to generational mode in every application. Two options have distinct meanings:

- **Collector:** select Shenandoah with `-XX:+UseShenandoahGC`.
- **Mode:** select generational mode with `-XX:ShenandoahGCMode=generational`.

If you only enable Shenandoah without specifying a mode, the default mode remains `satb`, i.e., single-generation Shenandoah. Product status means the feature is supported as a product option; it does not mean all JDK distributions must enable it by default.

### 2.2. Availability Depends on the JDK Distribution

Shenandoah is a HotSpot garbage collector, but you should not assume every JDK vendor/build packages the same set of collectors or uses the same build configuration. Before putting flags into production:

1. Confirm the JDK vendor, version, and build.
2. Check the vendor's documentation/release notes regarding Shenandoah.
3. Test-run the JVM with generational flags on the exact target runtime.
4. Check startup logs to confirm the selected collector.
5. Run benchmarks on the exact image/container to be deployed.

If the runtime reports `Unrecognized VM option` or the collector is unavailable, check the JDK build before modifying application configuration. The fact that JEP 521 is a product feature in OpenJDK 25 does not guarantee that a specific distribution compiled or packaged Shenandoah.

## 3. Single-Generation Shenandoah and Generational Shenandoah

### 3.1. Shenandoah Remains a Concurrent Collector

Generational mode does not turn Shenandoah into a stop-the-world GC that halts the application to collect the entire heap. Its core characteristics remain:

- The GC performs most work concurrently with application threads.
- Shenandoah uses marking and evacuation mechanisms to reclaim/relocate objects.
- Pauses still exist at certain phases that require synchronization with application threads; concurrent does not mean zero pauses.
- CPU and memory overhead for GC must still be accounted for in capacity planning.

The difference lies in how the heap is organized and how collection scope is selected by object age.

### 3.2. Single-Generation Mode

The `satb` mode is the single-generation mode. In this mode, Shenandoah does not split the heap into young and old generations to run separate generational collection cycles.

```text
Shenandoah mode = satb

Heap
+------------------------------------------------------+
|                  One generation                     |
|     New objects and long-lived objects together     |
+------------------------------------------------------+
```

Single-generation can be a good baseline if the application's workload does not clearly benefit from generational separation, or if the operations team already has stable configurations/benchmarks with current Shenandoah.

### 3.3. Generational Mode

Generational mode divides the heap into young and old generations. New objects typically start in young; objects that survive multiple collections can be promoted to old. Young collections focus on young objects. The old generation has its own cadence and heuristics to handle long-lived objects.

```text
Shenandoah mode = generational

Heap
+---------------------------+--------------------------+
|      Young generation     |      Old generation     |
|  New / short-lived objects|  Longer-lived objects   |
|  Collected more frequently|  Collected on own cadence|
+---------------------------+--------------------------+
```

One technical point to understand: objects in the old generation can still reference objects in the young generation. The GC must track inter-generational reference relationships so it does not miss reachable objects. A generational collector uses appropriate remembered-set/barrier mechanisms to find relevant references when collecting the young generation.

Do not oversimplify this as “the old generation is never scanned when young GC runs” or “every object surviving a single GC immediately becomes old”. Classification, promotion, and collection cadences are managed by the collector's implementation and heuristics.

### 3.4. Comparing the Two Modes

| Aspect | `satb` (single-generation) | `generational` |
| --- | --- | --- |
| Heap division by age | No | Yes, young and old |
| Collection focus | Heap as a single generation | Can focus on the young generation |
| Short-lived objects | Collected in single-generation cycles | Have the opportunity to be reclaimed via young collections |
| Long-lived objects | Same heap generation | Kept in the old generation after promotion |
| Remembered set between generations | Not needed in the young/old model | Needs to track old-to-young references |
| Heuristics | Runtime-dependent choices available | Only `adaptive` is supported in generational mode |
| JVM option | `-XX:ShenandoahGCMode=satb` or leave default | `-XX:ShenandoahGCMode=generational` |

Neither mode is universally better across all applications. Generational mode is especially worth trying when an application has a high allocation rate, most objects die young, and the old live set is relatively stable. For workloads that retain most objects long-term or involve heavy complex reference mutations, the benefit may be smaller and requires benchmarking.

## 4. Conceptual Operating Model

### 4.1. Young Collection

When the young generation needs collection, the collector identifies objects that are still reachable within the young generation as well as young objects referenced from other regions. Unreachable objects can be reclaimed; surviving objects may remain in young or be promoted according to the collector's rules.

The goal is to avoid processing the entire old live set on every cycle that collects young objects.

### 4.2. Old Generation Collection

The old generation holds longer-lived objects. It can be marked and collected on its own cycle when heuristics determine it is necessary. If the old generation grows rapidly, the application may still incur significant overhead from old/global cycles or full GCs. Generational mode does not eliminate the need to manage the old live set.

### 4.3. Promotion and Inter-Generational References

A young object can live long and be promoted. When an old object holds a reference to a young object, the collector must know which old regions contain references that need to be examined during a young collection. This is why a generational GC requires mechanisms to record/maintain remembered sets and write barriers.

These mechanisms carry overhead: extra work when the application writes references, additional metadata, and GC operations. Therefore, the benefit of collecting the young generation must outweigh the cost of barriers and generational management.

### 4.4. Pauses Still Need to Be Measured

Shenandoah performs much of its work concurrently, but pause/safepoint phases still occur. When evaluating Generational Shenandoah, measure:

- Pause duration and p50/p95/p99/max distribution.
- Total GC time and percentage of CPU spent on GC.
- Young, old, mixed, or full/global collection events per the build's logs.
- Degenerated/full GCs and their causes if they appear.
- Allocation rate, promotion, and live-set growth.
- Application latency while GC is running.

Do not look solely at average pause values. A system with low average pauses that occasionally experiences very long pauses can still violate latency SLOs.

## 5. Configuring Generational Shenandoah in JDK 25

### 5.1. Two Essential JVM Flags

Basic configuration:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -jar app.jar
```

Meaning:

| Flag | Role |
| --- | --- |
| `-XX:+UseShenandoahGC` | Selects Shenandoah as the garbage collector |
| `-XX:ShenandoahGCMode=generational` | Selects Shenandoah's generational mode |
| `-XX:ShenandoahGCMode=satb` | Selects single-generation mode; this is the default mode |
| `-XX:ShenandoahGCHeuristics=adaptive` | Selects the adaptive heuristic; this is the default and the supported heuristic in generational mode |

In generational mode, do not set the `static` or `compact` heuristics. The OpenJDK launcher documentation states that generational mode only supports the default `adaptive` heuristic. Let the collector manage heuristics automatically unless specific documentation for the build in use allows other choices.

### 5.2. Confirming the JDK Includes Shenandoah

Before launching the application, check on the exact JDK 25 runtime:

```bash
java --version

java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc \
     -version
```

The second command starts a short-lived JVM to confirm that the runtime accepts the flags and selects Shenandoah. It does not replace testing the production application, but helps detect early if a JDK build lacks the collector or does not support the mode.

While the application is running, you can inspect the process's flags and command line:

```bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

Cross-check this information with startup logs. Do not rely solely on config files or environment variables: a launcher, container entrypoint, or framework script may override JVM options.

### 5.3. Enabling Unified GC Logging

Modern JDKs use Unified Logging. A diagnostic configuration with rotation:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
     -jar app.jar
```

`-Xlog:gc*` collects relevant GC log groups; decorators record wall-clock time, uptime, level, and tags. Rotation bounds log file disk usage on long-running services.

During investigation, you can increase detail for heuristic decisions:

```bash
-Xlog:gc*=debug
```

The debug level generates more logs and can increase overhead/I/O. Enable it only during controlled diagnostic runs; use a level appropriate for your environment's logging policy.

Do not adopt legacy GC logging flags such as `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps`, or `-verbose:gc` as new configurations for JDK 25. Use Unified Logging for consistent selectors, levels, output, and rotation.

### 5.4. Verifying the Actual Mode

A configuration can be ignored or behave unexpectedly if:

- The JDK vendor/build does not include Shenandoah.
- The JVM command line is missing `-XX:+UseShenandoahGC`.
- Another startup script adds a collector flag or mode flag.
- The container is running a different JDK than the one used at build time.
- The logs you are viewing belong to a different process or container.

Combine three sources: `VM.command_line`, `VM.flags`, and the GC startup logs of the exact PID. Only include results in a generational benchmark after confirming the mode was selected.

## 6. Reading GC Logs to Identify Generational Activity

### 6.1. Read GC Cycles Rather Than Just Counting Them

When reviewing logs, distinguish between:

- **Young collection:** collects the young generation.
- **Old generation cycle:** processes long-lived objects in the old generation.
- **Mixed/combined work:** activities spanning multiple generations according to the build's implementation/logs.
- **Degenerated GC:** the collector must fall back to a path with more synchronous work when a concurrent cycle cannot finish as planned.
- **Full GC:** a global collection cycle; requires root-cause investigation and latency impact assessment.

Phase names and log formatting can vary between builds. Rely on tags, phase names, and the release documentation of the running JDK; do not hard-code a parser against a single log string.

### 6.2. Example Questions When Reading Logs

| Sign | Questions to Answer |
| --- | --- |
| Frequent young GCs | Is the allocation rate high? Does young collection reclaim many objects? |
| Increasing promotion | Are objects living longer than expected or is the young generation under pressure? |
| Continuously growing old generation | Are caches/sessions/object graphs retaining references long-term? |
| Prolonged concurrent cycles | Are CPU headroom, memory bandwidth, or live set capacity sufficient for GC completion? |
| Degenerated/full GCs appear | What conditions prevented the concurrent cycle from finishing? Is there allocation pressure or lack of free regions? |
| Pause p99 increases | Which pause phase coincides with latency spikes? Are there locks, safepoints, or other I/O? |
| GC CPU increases | Does the additional CPU trade off appropriately for throughput/latency? |

Do not conclude that generational mode has failed simply because the number of young GC cycles increases. Young collections may run more frequently while doing less work per cycle. Look at total GC time, pause distribution, throughput, promotion, and memory pressure together.

### 6.3. Combining GC Logs with JFR and Application Metrics

GC logs show cycles and phases; JFR provides timelines and JVM events; application metrics show what users actually experience. An investigation should correlate:

- GC pause timestamps and durations.
- Request latency p50/p95/p99, timeouts, and error rates.
- Allocation rate, heap occupancy, and live-set size.
- CPU utilization, throttling, and GC worker activity.
- Thread contention, blocking I/O, and safepoints.
- Old generation growth rate and count of full/degenerated GCs.

A short pause does not guarantee low request latency if application threads are CPU-throttled or waiting on a database. Conversely, a request p99 spike while concurrent GC is running is not necessarily caused by a stop-the-world pause; check CPU contention and memory bandwidth.

## 7. When Should You Consider Generational Shenandoah?

### 7.1. Workloads with Many Short-Lived Objects

Generational mode is worth benchmarking if the application has:

- High request volume creating many DTOs, collections, and intermediate objects.
- Serialization/deserialization or mapping that creates many temporary objects.
- Batch allocation bursts or traffic spikes.
- A relatively stable old live set compared to the volume of short-lived objects.
- Low-pause requirements while the application has CPU headroom for concurrent GC.

These traits are only signals to run an experiment. They do not prove on their own that generational mode will be faster in a specific application.

### 7.2. Workloads That May Benefit Less

Be cautious if:

- Most of the heap consists of long-lived objects or large caches.
- The application has a low allocation rate, and GC is not a bottleneck.
- CPU is tightly constrained or frequently throttled.
- Memory bandwidth is a scarce resource.
- The application has dense reference mutations where barrier overhead becomes significant.
- The heap is too small or the live set occupies nearly the entire heap, leaving the GC insufficient room to operate efficiently.

For workloads not dominated by GC, changing collectors can increase operational complexity without improving SLOs. Keep the current collector as a baseline and switch only when benchmarks show clear benefits.

### 7.3. Choosing a GC by SLO and System Cost

| Goal | Decision Questions |
| --- | --- |
| Low pause | Are p99/max pauses within the SLO? |
| Throughput | Does total requests/second increase or stay the same under the same resources? |
| CPU efficiency | How much CPU does GC consume per request? |
| Memory footprint | Are heap, RSS, and container memory within limits? |
| Load spike resilience | When allocation surges suddenly, how do latency/error rates behave? |
| Operational simplicity | Are logs, alerts, runbooks, and tuning clear enough to operate? |

Do not choose a GC solely by its “low pause” or “generational” label. A collector with low pauses that consumes too much CPU can reduce overall system throughput when containers are allocated few cores.

## 8. Benchmarking to Decide Whether to Switch to Generational

### 8.1. Compare at Least Three Configurations

For an application currently using another GC, collect at least three groups of results:

| Group | Configuration | Purpose |
| --- | --- | --- |
| A | Collector currently running in production, e.g., G1 | Real-world baseline |
| B | Single-generation Shenandoah | Measure the isolated impact of switching to Shenandoah |
| C | Generational Shenandoah | Measure the benefit of dividing the heap into generations |

If the application already uses Shenandoah, comparing B and C on the same JDK/build isolates the impact of generational mode. If using G1, comparing only A and C will not show whether differences come from the collector or from generational mode.

Illustrative configurations for the two Shenandoah modes:

```bash
# Baseline single-generation Shenandoah
java -Xms4g -Xmx4g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*:file=logs/shenandoah-satb.log:time,uptime,level,tags \
     -jar app.jar

# Generational Shenandoah
java -Xms4g -Xmx4g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*:file=logs/shenandoah-generational.log:time,uptime,level,tags \
     -jar app.jar
```

The heap values and file names are examples only. Use the same heap sizing, JDK vendor/build, CPU quota, memory limit, application artifact, remaining JVM flags, and dependency state across all runs.

### 8.2. Standardize the Workload

A meaningful benchmark needs to hold constant:

- Request mix, payloads, dataset, and read/write ratio.
- Concurrency or offered request rate.
- Number of objects created per operation.
- Ratio of short-lived objects to long-retained objects.
- Application cache state, connection pools, and database state.
- Warm-up duration and measurement window.
- CPU quota, memory limit, core count, and execution environment.

Include multiple scenarios: normal workload, allocation-heavy, sudden traffic spikes, and workloads with a large old live set. A benchmark that only allocates temporary objects may bias in favor of generational mode; one that retains objects long-term can expose old-generation overhead.

### 8.3. Measure More Than Pause Time

| Metric Group | Metrics to Record |
| --- | --- |
| Pause | p50/p95/p99/max, total stop-the-world time |
| Throughput | Requests/second or transactions/second |
| Latency | Application p50/p95/p99, timeouts, and error rate |
| GC work | Total GC time, count of young/old/full/degenerated cycles |
| Allocation | Bytes/second, allocation rate, object lifetime |
| Heap | Used/committed, live set after GC, young/old occupancy if provided by logs |
| CPU | Process CPU, GC CPU, CPU throttling |
| Memory | RSS, container memory, native memory, and heap |
| Stability | Count of full/degenerated GCs, OOMs, and latency spikes |

In particular, do not treat “shorter pauses” as a win if throughput drops sharply or application p99 degrades because concurrent GC contends for CPU with request threads.

### 8.4. Repeat and Report Distributions

Practical workflow:

1. Use the same binary and same JDK build for all variants.
2. Run warm-up following the exact same script.
3. Alternate configuration order to reduce bias from thermal throttling, background load, and page cache.
4. Repeat multiple times on production-representative hardware.
5. Save each sample and full logs; report median along with spread.
6. Report p95/p99/max, not just averages.
7. Record every full/degenerated GC and error/timeout.
8. Repeat under normal load and peak load.

Do not take a single fastest run as proof. If results vary widely across runs, investigate environmental or workload causes before choosing a GC.

## 9. Using JFR to Investigate GC and Application Impact

### 9.1. Starting a Recording

You can enable JFR at JVM startup:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     -jar app.jar
```

`profile` collects more data than `default` and can add overhead. Use the same settings when comparing two configurations; run an additional main benchmark pass without JFR enabled to verify results are not skewed by recording.

### 9.2. Recording on a Running JVM

Use `jcmd` to start a timed recording:

```bash
jcmd <pid> JFR.start name=Shenandoah settings=profile \
     duration=3m filename=shenandoah-runtime.jfr
jcmd <pid> JFR.check
```

After the recording completes:

```bash
jfr summary shenandoah-runtime.jfr
jfr print --categories GC shenandoah-runtime.jfr
```

You can open the JFR file in Java Mission Control to inspect timelines, GC phases, allocations, thread activity, and related events.

### 9.3. Correlating JFR with Request Metrics

When p99 increases, align timestamps across:

- GC pauses and GC concurrent phases.
- CPU utilization and throttling.
- Allocation spikes and promotion.
- Thread scheduling/contended locks.
- Request latency, timeouts, and error rates.
- Database/network latency.

If requests slow down while GC is running concurrently, you cannot yet conclude pauses are the cause. GC may be consuming CPU or memory bandwidth, slowing down application threads; or requests may be waiting on a DB or lock. JFR and application metrics help distinguish these cases.

## 10. Troubleshooting and Operational Scenarios

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `Unrecognized VM option` with Shenandoah flags | JDK build does not provide collector or a different runtime is used | Verify vendor/version/build; test flags on exact runtime |
| JVM still uses another GC | Missing `UseShenandoahGC`, options overridden, or logs belong to another process | Check `VM.command_line`, `VM.flags`, and startup logs |
| Generational mode fails to start | Typo in mode flag or unsupported build | Check spelling, vendor release notes, and command line |
| Heuristic flag rejected | Generational mode only supports `adaptive` | Remove `static`/`compact` config; use default heuristic |
| No young collections seen in logs | Mode not enabled, workload lacks pressure, or inspecting wrong process | Verify mode and check logs of exact PID |
| Young GC runs very frequently | High allocation rate or young generation under pressure | Inspect allocation profile, promotion, and total GC CPU |
| Old generation grows continuously | Large live set, caches/sessions holding references, or high promotion | Analyze object retention and old generation occupancy |
| Full/degenerated GC occurs | Concurrent cycle cannot finish or high heap pressure | Read phase logs, allocation rate, free space, and CPU headroom |
| Low pause but poor request p99 | Concurrent GC competing for CPU/memory bandwidth or non-GC bottleneck | Correlate JFR, CPU throttling, thread, and dependency metrics |
| CPU increases after switching mode | Increased barrier/GC work or unsuitable workload | Compare CPU/request and throughput; rerun controlled benchmark |
| Container OOM even though heap has not hit Xmx | Native memory, thread stacks, direct buffers, or container limit | Monitor RSS/cgroup and native memory, not just heap |
| Results vary widely across runs | Host noise, unstable workload, or benchmark too short | Alternate runs, fix offered load, and increase repetitions |

### 10.1. Do Not Arbitrarily Increase Heap to Mask Issues

Increasing `-Xmx` can provide extra headroom, but it also increases memory footprint and can alter GC behavior. Before increasing heap, determine:

- Actual live set after GC.
- Allocation and promotion rates.
- Whether the old generation is growing continuously.
- Whether the container has enough memory outside the heap.
- Whether concurrent GC has enough CPU to complete.

A larger heap does not fix object retention or leaks on its own. If the live set grows over time, investigate references and cache/session lifecycles before changing GC flags.

### 10.2. Do Not Call System.gc() to Force Benchmarks

Benchmarks must reflect collector behavior under real workloads. Calling `System.gc()` periodically can alter collection cadence and make results unrepresentative of production. If you need a diagnostic measurement of live set, run it separately and document the conditions; do not mix those results into throughput/latency benchmarks.

## 11. Practical Scenario: Evaluating Generational Shenandoah for an Orders API

### 11.1. Context

An order-processing service has the following characteristics:

- Request volume varies sharply by hour.
- Each request creates many DTOs, validation objects, collections, and serialization results.
- Some objects are retained long-term in caches and sessions.
- SLOs require low p99 latency, while containers have CPU and memory limits.
- The operations team wants to reduce GC pressure during peak hours.

This is a workload worth testing with Generational Shenandoah because many short-lived objects likely coexist with a group of long-lived objects. However, real measurements are needed to determine whether early reclamation of allocations sufficiently offsets generational barrier and concurrent GC costs.

### 11.2. Execution Procedure

1. Record the JDK vendor/build, application image digest, heap, CPU quota, memory limit, and current configuration.
2. Run baseline with the current production collector, saving GC logs, JFR, and request metrics.
3. Run single-generation Shenandoah with the same binary, heap, and workload.
4. Run Generational Shenandoah under the same conditions; confirm startup logs and VM flags.
5. Run identical warm-ups, then apply normal and peak loads.
6. Compare p95/p99/max latency, throughput, CPU/request, GC CPU, pauses, and memory.
7. Analyze young collections, promotion, old generation growth, and full/degenerated GCs.
8. Deploy to canary only if results meet SLOs, remain stable across multiple runs, and a rollback plan is ready.

### 11.3. Example Launch Command for Staging

```bash
java -Xms4g -Xmx4g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*:file=logs/orders-generational.log:time,uptime,level,tags:filecount=5,filesize=20M \
     -XX:StartFlightRecording=filename=orders-generational.jfr,settings=default,dumponexit=true \
     -jar orders-service.jar
```

Use `settings=default` for lower-overhead recording; if deep investigation is needed, run a separate pass with `settings=profile`. Do not use metrics from a heavy JFR profile run as your sole benchmark result.

### 11.4. Interpreting Results

| Observed Result | Interpretation |
| --- | --- |
| Young collections increase while total GC CPU decreases | GC is reclaiming young objects in smaller cycles; check throughput and pauses to confirm benefit |
| Pause p99 drops, throughput stays steady | Likely an appropriate improvement if memory and error rates remain within limits |
| Low pause but CPU/request rises sharply | Concurrent GC may be competing for CPU with application threads |
| Promotion and old occupancy increase | Objects live longer than expected or allocation patterns grow the old generation |
| Full/degenerated GC appears | Investigate root cause; do not look only at young collection pauses |
| p99 increases without pause increases | Check CPU throttling, concurrent GC work, locks, and dependency latency |
| No significant difference | Workload may not benefit; keep simpler configuration if SLOs are already met |

Do not set a goal like “Generational Shenandoah must be X percent faster.” A reasonable goal is meeting SLOs at acceptable CPU/memory cost based on real application data.

### Self-Practice Exercises

1. Explain why workloads creating many short-lived objects can benefit from young collections.
2. Run the same application with Shenandoah `satb` and `generational`, saving GC logs for both.
3. Identify whether young/old activity appears in the logs; cross-check with the actual mode in `VM.flags`.
4. Create a workload with a large cache and long-lived objects, then compare it against a request workload creating many temporary objects.
5. Record JFR during a staging run and find relationships between GC, allocation, CPU, and request p99.
6. Write a rollout proposal stating measured benefits, risks, rollback thresholds, and re-benchmarking conditions after a JDK upgrade.

### Self-Assessment Questions

1. What object lifecycle characteristic does the generational hypothesis describe?
2. Which type of GC cost is Shenandoah designed to reduce?
3. How do JEP 404 and JEP 521 differ in feature status?
4. Why is Generational Shenandoah a product feature in JDK 25 yet not enabled by default?
5. What are the two main JVM flags to enable Generational Shenandoah?
6. How does `satb` mode differ from `generational` mode in heap organization?
7. Why must young collections still examine references from the old generation?
8. Which heuristic is supported in JDK 25 generational mode?
9. Why does low pause not guarantee low request p99?
10. Which metrics must be measured before moving to production?
11. Why must you compare both single-generation Shenandoah and generational mode?
12. When should you investigate full/degenerated GCs instead of looking only at young collections?

## 12. Checklists and References

### 12.1. Pre-Enablement Checklist in JDK 25

- [ ] Confirm JDK vendor, version, and build.
- [ ] Confirm the distribution includes Shenandoah.
- [ ] Use `-XX:+UseShenandoahGC` to select the collector.
- [ ] Use `-XX:ShenandoahGCMode=generational` to select generational mode.
- [ ] Do not add `-XX:+UnlockExperimentalVMOptions` just to enable the feature in JDK 25.
- [ ] Confirm the mode via command line, VM flags, and startup/GC logs.
- [ ] Do not set `static` or `compact` heuristics in generational mode; keep `adaptive`.
- [ ] Run smoke tests and integration tests on the exact production JDK/image.

### 12.2. Benchmark Checklist

- [ ] Have the current production baseline.
- [ ] Have results for single-generation Shenandoah and Generational Shenandoah.
- [ ] Hold binary, JDK, heap, CPU/memory quotas, and dependency state constant.
- [ ] Workload covers short-lived objects, long-lived objects, and load spikes.
- [ ] Report p50/p95/p99/max latency, throughput, error rate, and CPU/request.
- [ ] Report GC pauses, total GC CPU, young/old cycles, full/degenerated GCs.
- [ ] Track allocation, promotion, old live set, heap, and RSS/container memory.
- [ ] Repeat benchmarks, alternate run order, and report distributions.
- [ ] Use JFR for investigation, but keep a separate benchmark run without heavy recording.

### 12.3. Production Rollout Checklist

- [ ] Canary enabled only on an observable and rollback-capable subset of instances.
- [ ] GC logs stored with appropriate rotation and retention.
- [ ] Dashboards include GC pauses, p99, throughput, CPU, memory, and error rate.
- [ ] Alerts detect full/degenerated GCs, OOM, and SLO regressions.
- [ ] Runbook documents how to verify the mode and how to revert to the baseline collector.
- [ ] After upgrading JDK/vendor/build, rerun compatibility tests and benchmarks.
- [ ] Do not use benchmark results from smaller machines or differently configured staging environments as production commitments.

### 12.4. References

- [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): history of introducing generational mode into JDK 24 as experimental.
- [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): promotes generational mode from experimental to product feature in JDK 25.
- [OpenJDK 25 Release Notes — Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk25-features): flags to enable generational mode and differences from JDK 24.
- [OpenJDK 25 java launcher manual — Shenandoah options](https://man.archlinux.org/man/extra/jre25-openjdk-headless/java-openjdk25.1.en): `satb`/`generational` modes and `adaptive` heuristic.
- [OpenJDK Shenandoah Wiki](https://wiki.openjdk.org/display/shenandoah/Main): collector characteristics, logging, and Shenandoah operational documentation.
- [Red Hat Developer — A beginner's guide to the Shenandoah garbage collector](https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector): fundamentals on concurrent Shenandoah, GC logs, and diagnostic approaches.

**Conclusion:** Generational Shenandoah was promoted from experimental to a product feature in JDK 25 via JEP 521. This mode combines Shenandoah's concurrent, low-pause nature with young/old generation collection to exploit the fact that most objects die young. To enable it, select Shenandoah and generational mode using current JVM flags; no experimental unlock flag is needed. However, Shenandoah's default mode remains single-generation, and generational effectiveness must be verified through controlled benchmarks on the target system's exact JDK vendor/build, workload, and resource limits.
