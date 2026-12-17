# Shenandoah and Availability Across Distributions and Platforms

## Lesson Objectives

Shenandoah is a concurrent garbage collector (GC) oriented toward short application pause times. Most marking, relocation, and reference-updating work runs concurrently alongside application threads. As a result, pause times depend far less on total heap capacity than when compaction occurs primarily inside a long stop-the-world pause.

However, you cannot conclude whether a JVM includes Shenandoah solely from the Java version number. Shenandoah was integrated into upstream OpenJDK starting in JDK 12, backported to JDK 11 update branches and certain JDK 8 releases, yet vendors may enable or exclude the collector when building. CPU architecture, operating system, packaging, and vendor support policies also affect real-world availability.

This lesson presents Shenandoah's mechanisms, runtime trade-offs, modes, and configuration, followed by how to verify availability by JDK distribution and platform.

After this lesson, you will be able to:

- Explain why Shenandoah performs most GC work concurrently.
- Describe the main phases of a Shenandoah cycle and the pauses that still remain.
- Understand the high-level roles of regions, marking, evacuation, forwarding, and barriers.
- Analyze benefits and costs regarding CPU, memory headroom, allocation, and throughput.
- Distinguish SATB, IU, passive, and generational modes by version.
- Identify Shenandoah's integration history across OpenJDK 8u, 11u, and 12+.
- Assess differences among upstream OpenJDK, Red Hat builds, Oracle JDK, and other vendor binaries.
- Check usability across specific OSes, CPU architectures, and packages.
- Enable Shenandoah, read GC logs, and design a benchmark against your current collector.

## 1. What Is Shenandoah?

Shenandoah is a HotSpot collector designed to reduce the time application threads must stop for GC. The collector performs concurrent marking and concurrent evacuation/compaction: while the application keeps running, Shenandoah marks live objects, chooses regions to reclaim, relocates live objects, and updates references.

With collectors that must stop the application throughout a large compaction phase, pause duration is often driven by the volume of data to process. Shenandoah moves most of that work into concurrent phases, making pauses tend to depend much less on total heap size.

This does not mean zero pauses or low latency for every workload. Initialization/finalization phases, root scanning, thread synchronization, and certain update steps still require pauses. CPU contention, allocation pressure, thread counts, and native interactions also affect latency.

### 1.1. Design Goals

Shenandoah is worth testing when an application has strict tail-latency requirements and a large heap where long compaction pauses are a major problem.

Key goals:

- Perform marking concurrently with the application.
- Evacuate and compact objects concurrently.
- Keep mandatory pauses brief by minimizing work required inside STW.
- Allow the collector to handle large heaps without pauses scaling proportionally with total heap size.
- Preserve correctness while application threads keep reading and writing references during object relocation.

### 1.2. Shenandoah Is Not a Pause-Free Collector

Shenandoah still has short pauses. They typically cover marking setup, final marking, initiating reference updates, and completing reference updates.

Beyond GC pauses, the application can still experience slowdowns from:

- Concurrent GC workers competing with application threads for CPU.
- Allocation pacing when GC needs extra time to keep up with the allocation rate.
- Non-GC safepoints.
- Lock contention, I/O, OS scheduling, or container CPU throttling.

Therefore, when evaluating Shenandoah, measure pause time, application latency, throughput, and CPU consumption together.

## 2. Region-Based Heap Model

Shenandoah divides the heap into equally sized regions. A region is the unit the collector uses to manage marking, identify regions rich in garbage, and execute evacuation.

A cycle can select a set of regions holding a high ratio of dead objects. The collector relocates live objects to other regions so source regions can be freed. After references are updated, old regions can be reused.

~~~mermaid
flowchart TD
    H["Shenandoah heap"] --> R1["Region A: many live objects"]
    H --> R2["Region B: mostly garbage"]
    H --> R3["Region C: mixed live and dead"]
    R2 --> E["Select regions for evacuation"]
    R3 --> E
    E --> D["Relocate live objects"]
    D --> U["Update references"]
    U --> F["Old regions reclaimed"]
~~~

Regionization lets the collector target specific areas without compacting the entire heap in one long pause. Region selection and count depend on heuristics, garbage volume, free space, and allocation speed.

### 2.1. Concurrent Marking

Marking identifies objects still reachable from GC roots. Shenandoah can run most of the marking process while the application continues executing.

The application can still mutate the object graph during marking. Thus the collector needs barriers to record changes that could affect the live set. In SATB mode, marking preserves a view of the object graph as of cycle start by tracking overwritten references.

### 2.2. Concurrent Evacuation and Compaction

Evacuation moves live objects out of selected regions. While objects move, application threads may still hold or read references to them.

Shenandoah uses forwarding information and barriers to handle references while objects are being relocated. Conceptually, barriers let the runtime detect when an object has moved to a new location and ensure reads/writes uphold Java semantics.

This is a key part of Shenandoah's runtime cost. Barriers can add overhead to certain reference reads/writes and shift performance compared to collectors without the same style of concurrent relocation handling.

### 2.3. Updating References

After evacuation, the collector must update references so objects point to the new locations. Part of this work runs concurrently; initialization and completion phases require thread coordination.

Once the cycle finishes, freed source regions can return to allocation or be used in later cycles.

## 3. Main Phases of a Shenandoah Cycle

Phase names and details vary across versions and modes. A typical SATB cycle involves these steps:

~~~mermaid
flowchart TD
    A["Pause Init Mark"] --> B["Concurrent Marking"]
    B --> C["Pause Final Mark"]
    C --> D["Concurrent Cleanup"]
    D --> E["Concurrent Evacuation"]
    E --> F["Pause Init Update References"]
    F --> G["Concurrent Update References"]
    G --> H["Pause Final Update References"]
    H --> I["Concurrent Cleanup"]
    I --> J["Regions ready for reuse"]
~~~

### 3.1. Pause Init Mark

The JVM coordinates application threads and initiates the marking cycle. This pause usually covers setting up marking state and processing the initial root set.

Duration can depend on thread count, root set, thread stacks, and runtime state.

### 3.2. Concurrent Marking

The collector traverses the object graph to identify live objects while the application continues running. Barriers record reference mutations according to the marking mode.

Duration depends on live set, object graph structure, memory bandwidth, CPU allocated to GC workers, and the rate at which the application creates/writes references.

### 3.3. Pause Final Mark

The collector finishes marking, drains remaining buffers/changes, and selects regions for evacuation. This requires coordinating with the application to finalize marking state.

### 3.4. Concurrent Cleanup

The collector identifies and reclaims regions containing no live objects or ready for immediate reuse under the current state.

### 3.5. Concurrent Evacuation

Live objects in selected regions are moved to destination areas. Most evacuation runs concurrently. During this time, application threads can continue accessing objects, so barrier/forwarding logic ensures valid references.

### 3.6. Pause Init Update References

The JVM prepares the reference-updating stage after evacuation. This is a brief pause to establish state for the next step.

### 3.7. Concurrent Update References

The collector locates and updates references still pointing to old addresses. Most of this work executes while the application continues running.

### 3.8. Pause Final Update References

The collector completes reference updates, synchronizes final state, and concludes the relocation cycle.

### 3.9. Concurrent Cleanup

Old regions no longer referenced can be freed for reuse.

Not every version or GC mode displays the exact same list of phases. When reading logs, rely on phase names emitted by the specific JDK you run.

## 4. Pause Times and Concurrent Overhead

Shenandoah aims for short pauses, yet cutting pauses is not free. The collector shifts part of the cost from STW pauses into concurrent work and barriers.

### 4.1. Remaining Pauses

Pauses primarily involve:

- Synchronizing application threads.
- Scanning and processing root sets.
- Finalizing marking state.
- Preparing or finalizing reference updates.
- Collector-related safepoint/VM operations.

An application with very many threads or root references can still observe noticeable pauses even when the heap is not huge.

### 4.2. Concurrent CPU Cost

GC workers need CPU while application threads run. If a container has a small CPU quota, concurrent GC can consume a substantial share of resources intended for the application.

Potential effects:

- Shorter pauses.
- Higher overall CPU usage.
- Lower throughput if CPU is shared too heavily.
- Higher request latency because application threads receive less CPU.
- Need to adjust GC worker count or concurrency.

### 4.3. Barrier Overhead

Read/write barriers support concurrent relocation and marking. They can add cost on code paths manipulating many object references.

Pointer-intensive workloads, rapidly mutating object graphs, or high-frequency memory-access workloads should be benchmarked carefully.

### 4.4. Memory Headroom

Concurrent evacuation needs free space to hold relocated objects while the application continues allocating new ones. A heap too close to its limit makes it hard for the collector to keep pace.

Monitor:

- Allocation rate.
- Live set.
- Free heap.
- Evacuation reserve.
- Concurrent GC duration.
- Pacing/stall events.
- Degenerated or Full GC.

Do not size the heap solely from average usage. Headroom is required for allocation bursts and concurrent evacuation.

## 5. Failure Modes and Allocation Pacing

Shenandoah must finish GC work fast enough relative to the application's object creation rate. If allocation outpaces reclamation, free space can run dry before the GC cycle finishes.

### 5.1. Pacing

Shenandoah uses pacing to throttle allocation threads when GC needs time to catch up. Pacing can introduce localized delays on allocating threads.

This matters when investigating latency: certain allocation threads may stall even when logs show no corresponding long STW pause.

### 5.2. Degenerated GC

If a concurrent cycle cannot finish under current conditions, Shenandoah can transition into a recovery step with higher application-stopping overhead. Degenerated GC completes the remaining work while stopped or via the version's recovery mechanism.

Repeated degenerated GCs usually signal a need to investigate allocation pressure, heap headroom, CPU starvation, or GC worker settings.

### 5.3. Full GC

If recovery is insufficient, the JVM may have to run a stop-the-world Full GC. This is a situation to avoid in low-latency workloads.

Shenandoah cycles repeatedly falling back to Full GC indicate that the configuration or workload does not fit current reclamation capacity.

### 5.4. Symptoms Requiring Investigation

- Frequent pacing/stalls.
- Concurrent cycles stretching close to or beyond allocation burst windows.
- Free heap dropping rapidly while GC is running.
- Repeated Degenerated GC or Full GC.
- CPU quotas or host contention starving GC workers of CPU.
- Live set close to `Xmx`, leaving no evacuation reserve.

## 6. Modes and Heuristics

Shenandoah can provide multiple marking/collection modes. Names and product, experimental, or diagnostic status depend on JDK distribution and version.

### 6.1. SATB Mode

SATB (Snapshot At The Beginning) is a common mode and the default in many Shenandoah builds. The collector preserves the marking view from cycle start by tracking modified references.

SATB is a single-generation mode in current HotSpot descriptions. This distinguishes it from generational mode in newer JDKs.

### 6.2. Incremental Update Mode

IU (Incremental Update) is another marking mode that has been offered experimentally in certain Shenandoah builds, such as Red Hat OpenJDK 21 documentation.

Do not assume IU is present or production-supported in every distribution. Verify flags on the specific runtime before using.

### 6.3. Passive Mode

Passive mode uses Stop-the-World cycles for diagnostics or testing. It does not represent Shenandoah's low-pause concurrent operational goal.

It can be helpful when comparing heap behavior or isolating barrier impact in tests, but should not be used as a normal low-latency production configuration.

### 6.4. Generational Shenandoah

Generational Shenandoah adds young/old generations to leverage the short lifetimes of most objects.

- JDK 24 introduced generational Shenandoah as experimental under JEP 404.
- JDK 25 finalized the feature under JEP 521.
- On supporting JDK 25 builds, it can be selected with `-XX:ShenandoahGCMode=generational`.
- Supported heuristics and options depend on version; generational mode does not necessarily accept every heuristic from legacy SATB mode.

Generational mode can improve throughput, load-spike handling, and memory utilization on suitable workloads. Still, benchmark on your exact distribution and workload rather than assuming generational is always faster.

### 6.5. Heuristics

Heuristics decide when cycles start and how much work the collector performs.

Names you may encounter in HotSpot:

| Heuristic | High-Level Goal |
|---|---|
| `adaptive` | Adjusts cycles to maintain a target amount of free heap |
| `static` | Triggers based on fixed free-heap thresholds |
| `compact` | Collects more aggressively to reclaim space faster |
| `aggressive` | Diagnostic/testing mode; can incur heavy overhead |

Names, status, and support depend on JDK. Generational mode in JDK 25 documentation supports only the `adaptive` heuristic in the described configuration. Do not copy a flag from JDK 21 docs to JDK 25 or vice versa without checking.

## 7. Shenandoah vs. Other Collectors

Shenandoah is often considered alongside G1 and ZGC when applications need to balance latency, throughput, and footprint.

| Characteristic | G1 | Shenandoah | ZGC |
|---|---|---|---|
| Goal | Balance throughput and pause target | Low pauses via concurrent relocation/compaction | Low pauses via concurrent GC work |
| Heap model | Region-based, generational | Region-based; SATB single-gen, plus generational mode in newer JDKs | Region/page-based per ZGC implementation |
| Concurrent work | Concurrent marking; main evacuation usually in pauses | Marking and evacuation/compaction largely concurrent | Most work concurrent |
| Pauses | Can grow with work volume | Usually less dependent on total heap size than STW compactors | Designed for very short pauses |
| Costs | Can have notable evacuation pauses | Barrier and concurrent CPU overhead | Barrier, metadata, and concurrent CPU overhead |
| Must check | Pause target, mixed GC, humongous allocations | Pacing, evacuation reserve, barriers, degenerated GC | Version, mode, memory footprint, and allocation headroom |

There is no single best collector for every application. G1 can yield strong throughput with simple operations. Shenandoah can fit when long pauses are an issue and your distribution offers a supported build. ZGC is another low-latency option with its own implementation and footprint traits.

## 8. Integration History in OpenJDK

Whether Shenandoah is usable depends on both JDK version and how the vendor builds the JDK.

Key milestones:

| Milestone | Significance |
|---|---|
| JDK 12 | Shenandoah integrated into upstream OpenJDK as an experimental feature (JEP 189) |
| JDK 15 | Shenandoah becomes a product feature in OpenJDK (JEP 379) |
| OpenJDK 11u | Backported to 11u from 11.0.9; builds require build-time opt-in |
| OpenJDK 8u | Downstream backports exist; not every vendor build includes it |
| JDK 24 | Generational Shenandoah introduced as experimental (JEP 404) |
| JDK 25 | Generational Shenandoah finalized under JEP 521 |

Remember that upstream JDK version support does not mean every vendor-packaged binary enables the collector. Builds can differ in configuration, OS, architecture, and commercial support scope.

## 9. Availability by Distribution and Vendor

No single static table applies forever across all vendors. Vendors can change build configurations, platform matrices, support lifecycles, and packaging between updates.

### 9.1. Upstream OpenJDK

- OpenJDK 12 and later include Shenandoah in the source tree.
- OpenJDK 11u includes a backport requiring build-time opt-in; vendor binaries may enable or omit it.
- OpenJDK 8u has downstream backports; ask the vendor or inspect the binary.
- Custom builds may exclude the collector or omit support on specific architectures.

Thus, saying "JDK 17 has Shenandoah" is only true for builds where the collector was compiled and enabled.

### 9.2. Red Hat build of OpenJDK

Current Red Hat documentation confirms Shenandoah is included in Red Hat build of OpenJDK 8u, 11u, 17u, 21u, and 25u.

Red Hat publishes support on RHEL and Windows, yet you must read the support table per JDK version. For example, Red Hat does not ship a Red Hat build of OpenJDK 25 for Windows; the company distributes Eclipse Temurin 25 for that platform.

Supported RHEL architectures also vary across RHEL and JDK versions. Do not infer that every architecture supported in one OpenJDK release is supported in every other release.

### 9.3. Oracle JDK

Oracle JDK 27 `java` command documentation lists `-XX:+UseShenandoahGC` alongside `ShenandoahGCMode` and `ShenandoahGCHeuristics` options.

This shows why current version-specific documentation matters. Do not treat older vendor tables as valid for every Oracle JDK release. For a specific binary, still inspect the platform package and test starting the collector.

### 9.4. Eclipse Temurin and Community Builds

Temurin binaries can include the collector following upstream configuration, though availability depends on the release and platform package.

For example, the Temurin 27 release announcement notes two noteworthy platform limits:

- On RISC-V without the Zba extension, Adoptium advises against using the Shenandoah policy in JDK 27 because `SIGILL` may occur.
- Temurin 27 does not publish binaries for macOS x64 (Intel); users must use another suitable JDK release or macOS aarch64.

These are limits of a specific release and platform package. Do not generalize them to all JDK 27 builds across every vendor.

### 9.5. Other Vendors

Amazon Corretto, Azul Zulu, SapMachine, Debian, and other OpenJDK builds have their own Shenandoah integration/backport histories. Past status may no longer hold in newer releases.

When selecting a vendor, verify together:

- JDK feature release and update number.
- Vendor and build name.
- OS distribution and version.
- CPU architecture.
- Whether the collector is compiled/enabled.
- Support level: experimental, product, community tested, or commercial support.
- Security updates and lifecycle of that specific package.

## 10. Availability by OS and CPU Architecture

Shenandoah requires CPU-architecture-specific barrier code and implementation components. Collector support is therefore more than a Java flag.

### 10.1. Operating Systems

According to Shenandoah project information:

- Linux is the primary platform and is continuously tested.
- Windows is a secondary platform with testing coverage.
- macOS is an additional platform relying largely on community testing in the published matrix.
- Other OSes require checking specific port status and binaries.

Project status is informational and does not replace a vendor support matrix. Upstream port existence does not guarantee a vendor ships binaries or offers commercial support for that OS.

### 10.2. CPU Architectures

Architectures tracked by the project include x86_64 and AArch64; some ports like PPC64 and RISC-V have varying test coverage over time.

Points requiring caution:

- Do not assume support just because the JDK runs on that architecture.
- The collector may require assembly-level barrier implementations.
- A build may compile out Shenandoah on a given architecture.
- A release may have specific instruction-set bugs or constraints.
- A vendor may publish a binary for an architecture without supporting Shenandoah in that binary.

### 10.3. Verifying the Actual Platform

Before deploying, confirm:

1. OS and OS version.
2. CPU architecture.
3. JDK vendor and full version string.
4. Whether the binary is a JDK/JRE, container image, or custom runtime.
5. Whether the collector appears in VM flags.
6. Whether the JVM starts cleanly with Shenandoah on that exact platform.
7. Whether the vendor provides production support for that combination.

## 11. Verifying Shenandoah in a Specific JVM

### 11.1. Inspect Runtime Info

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Record vendor, version, runtime name, VM name, and OS architecture. These details distinguish two binaries sharing the same JDK feature release from different vendors.

### 11.2. Inspect JVM Flags

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Look for Shenandoah-named flags such as:

- `UseShenandoahGC`
- `ShenandoahGCMode`
- `ShenandoahGCHeuristics`
- `ShenandoahPacing`
- `ConcGCThreads`

Flag names and status vary across JDKs. Missing flags can indicate the collector/option was not compiled or is unavailable in that runtime.

For a running process:

~~~bash
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
~~~

### 11.3. Test-Starting the Collector

In a test environment:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc -version
~~~

This checks whether the JVM accepts the option and initializes the corresponding runtime. Then run a real test application to confirm the collector operates under workload.

With an application:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc*,gc+ergo=debug -jar app.jar
~~~

If the JVM reports an unrecognized VM option or collector unavailable, do not add experimental flags arbitrarily. Check vendor/build, platform, and version documentation.

### 11.4. Confirming Active GC

GC logs usually report the collector name or Shenandoah phases. You can also inspect collector info via MXBeans:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc
        : ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(
            gc.getName()
            + " count=" + gc.getCollectionCount()
            + " timeMs=" + gc.getCollectionTime());
}
~~~

MXBean names can vary across JDKs. Use GC logs as corroborating evidence to confirm Shenandoah cycles are actually running.

## 12. Basic Configuration

### 12.1. Enabling Shenandoah

~~~bash
java -XX:+UseShenandoahGC -jar app.jar
~~~

Use only when the binary supports the collector. Do not roll out the flag across production without platform checks and benchmarking.

### 12.2. Enabling GC Logging

On JDK 9 and later:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -Xlog:gc*,gc+ergo=debug,gc+stats=info:file=shenandoah.log:time,uptime,level,tags \
  -jar app.jar
~~~

Supported tags and log levels depend on the JDK. Run `java -Xlog:help` to see your runtime's logging capabilities.

Useful logs:

- `gc`: GC events and durations.
- `gc+ergo`: heuristic decisions.
- `gc+stats`: internal timing summaries if the build supports the tag.
- Phase logs showing marking, evacuation, and reference updates.

### 12.3. Selecting Mode

On builds supporting SATB:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -jar app.jar
~~~

On JDK 25 builds supporting generational mode:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -jar app.jar
~~~

On JDK 24, generational Shenandoah is experimental and requires unlocking experimental VM options:

~~~bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar app.jar
~~~

Exact syntax must be verified on the vendor build. Do not treat `UnlockExperimentalVMOptions` as a fix for a nonexistent flag.

### 12.4. Heap Sizing

Example:

~~~bash
java -XX:+UseShenandoahGC -Xms2g -Xmx8g -jar app.jar
~~~

`-Xms` sets initial/minimum heap and affects uncommit behavior. `-Xmx` sets the heap limit. Shenandoah needs headroom for evacuation and absorbing allocation bursts.

Setting `-Xms = -Xmx` can stabilize the heap and avoid runtime commit/uncommit activity, while keeping that entire heap committed. If footprint is a priority, pick a lower `Xms` suitable for the workload and measure resize/uncommit overhead.

### 12.5. AlwaysPreTouch

~~~bash
java -XX:+UseShenandoahGC -XX:+AlwaysPreTouch -Xms4g -Xmx4g -jar app.jar
~~~

`AlwaysPreTouch` tells the JVM to touch heap pages during startup to commit/fault memory early. This can reduce latency hiccups from first-touch page faults, yet lengthens startup and claims memory sooner.

Use only when footprint and startup characteristics fit the deployment.

### 12.6. Tuning Concurrent GC Threads

You can inspect or experiment with `ConcGCThreads` on supporting builds. Lowering GC workers frees CPU for the application yet slows GC; raising workers helps catch up with allocation yet increases contention.

Do not pick thread counts by guesswork. Benchmark and watch pacing, concurrent cycle duration, CPU utilization, and p99 latency.

## 13. Reading Shenandoah GC Logs

An example cycle may produce lines such as:

~~~text
GC(7) Pause Init Mark 0.8ms
GC(7) Concurrent marking 0.0ms->... 120.0ms
GC(7) Pause Final Mark 1.2ms
GC(7) Concurrent cleanup ... 2.0ms
GC(7) Concurrent evacuation ... 85.0ms
GC(7) Pause Init Update Refs 0.1ms
GC(7) Concurrent update references ... 60.0ms
GC(7) Pause Final Update Refs 0.4ms
GC(7) Concurrent cleanup ... 5.0ms
~~~

This is an illustrative log; formatting, phase names, and fields vary by JDK.

### 13.1. How to Read It

- `Pause` lines reflect work requiring application threads to stop.
- `Concurrent` lines reflect work running alongside the application.
- Marking time reflects object graph traversal and related costs.
- Evacuation time reflects live-object relocation.
- Update references time reflects fixing references after relocation.
- Cleanup time shows region reclamation/reuse steps.

Do not add concurrent durations into STW pause totals. Still, concurrent work consumes CPU and can slow down requests.

### 13.2. Heuristics Logs

`gc+ergo` explains why the collector starts a cycle, chooses regions, or changes decisions. When GC outliers appear, check:

- Free heap at cycle start.
- Allocation rate.
- Number of regions selected.
- Evacuation reserve.
- Concurrent cycle duration.
- Pacing and recovery events.

### 13.3. Summary Statistics

Some builds support `gc+stats` to print an end-of-run summary timing table. This table helps separate pause durations from concurrent durations per phase.

Check `-Xlog:help` or `jfr metadata` on your exact runtime if tags or events are missing.

## 14. Measuring with JFR and Application Metrics

JFR can record GC events and phase events depending on JDK/profile.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=shenandoah-study settings=profile duration=120s filename=shenandoah-study.jfr
~~~

Read summary:

~~~bash
jfr summary shenandoah-study.jfr
jfr metadata shenandoah-study.jfr
~~~

Print events if present in the recording:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause shenandoah-study.jfr
~~~

Event names and detail levels depend on JDK. GC logs are often more helpful for Shenandoah phase-specific details.

Metrics to track:

| Metric | Meaning |
|---|---|
| Pause duration p50/p95/p99 | Latency caused by STW phases |
| Concurrent cycle duration | How long the collector takes to complete a cycle |
| Allocation rate | Speed of application object creation |
| Post-GC live set | Volume of retained data |
| Free heap / evacuation reserve | Space available for relocation and allocation |
| Pacing/stall time | Allocation threads being throttled |
| Degenerated/Full GC count | Abnormal recovery events |
| GC CPU time | CPU resources spent on GC |
| Application throughput | Useful work completed |
| Request p95/p99 | Real impact experienced by users |
| RSS/committed heap | Memory footprint |

Do not look at GC pauses alone. A configuration with short pauses yet high CPU cost and low throughput may not suit the application.

## 15. When Should You Choose Shenandoah?

Shenandoah is worth benchmarking if:

- The application has a large heap and long compaction pauses are hurting p99.
- Latency matters more to the workload than peak raw throughput.
- Sufficient CPU headroom exists for concurrent GC.
- The heap can afford sufficient headroom for evacuation.
- Both JDK distribution and platform are vendor-supported.
- The operations team can monitor GC phases, pacing, and recovery events.

Proceed cautiously if:

- CPU quota is tight or the host is already saturated.
- Allocation rate is too high relative to GC capacity.
- Heap sits near live set, leaving little evacuation reserve.
- Pointer-intensive workloads make barrier overhead significant.
- The platform only has community-tested builds or lacks a support contract.
- The application already meets goals cleanly with G1 and has no real pause issue.

Do not switch collectors based on a single isolated microbenchmark. Run a production-like workload and compare tail latency, throughput, CPU, memory footprint, and failure modes.

## 16. Distribution and Platform Verification Process Before Production

1. Capture full `java -version` output.
2. Identify vendor, JDK update, OS, OS version, and CPU architecture.
3. Check the vendor's support matrix for that exact package.
4. Check `UseShenandoahGC` and mode flags in `PrintFlagsFinal`.
5. Test starting `-XX:+UseShenandoahGC` in staging.
6. Enable GC logging and confirm logs show Shenandoah phases.
7. Run a representative workload, including allocation bursts and peak concurrency.
8. Monitor pauses, concurrent cycles, pacing, and degenerated/full GCs.
9. Measure throughput, p95/p99, CPU, and memory footprint.
10. Verify vendor support status and security update policies.
11. Deploy only after binary, platform, and workload all pass checks.

## 17. Hands-On Exercises

### Exercise 1: Verify Collector Availability

Across at least two different JDK distributions:

1. Record `java -version`.
2. Record OS and architecture.
3. Run `java -XX:+PrintFlagsFinal -version`.
4. Look for `UseShenandoahGC` and `ShenandoahGCMode`.
5. Start a small program with `-XX:+UseShenandoahGC`.
6. Record whether the runtime accepts the flag and which collector GC logs confirm.
7. Cross-check against the vendor's support matrix.

Do not use results from one laptop to conclude all vendor platforms are supported.

### Exercise 2: Observe a Shenandoah Cycle

Run an application allocating an object graph at a steady allocation rate:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -Xms1g -Xmx4g \
  -Xlog:gc*,gc+ergo=debug,gc+stats=info \
  -jar allocation-workload.jar
~~~

Perform:

1. Capture GC logs over a sufficiently long window.
2. Identify Init Mark, Final Mark, Evacuation, and Update References.
3. Sum pause durations and concurrent durations.
4. Measure CPU and request p99 over the same window.
5. Identify which phase consumes the most time.

### Exercise 3: Observe Pacing and Recovery

1. Create a workload with allocation bursts in a test environment.
2. Keep the heap small enough to observe allocation pressure easily without impacting shared hosts.
3. Monitor pacing/stalls and free heap.
4. Look for degenerated or Full GCs in logs if they occur.
5. Increase heap headroom or adjust GC worker count in separate runs.
6. Compare cycle duration, throughput, and p99.

### Exercise 4: Compare G1 and Shenandoah

Keep identical:

- JDK vendor and version.
- Heap size and CPU quota.
- Dataset and request mix.
- Warm-up, measurement duration, and concurrency.
- Logging/profiling overhead.

Compare:

- p50/p95/p99 latency.
- Throughput.
- GC pause distribution.
- Concurrent GC CPU.
- Allocation pacing.
- RSS and committed heap.
- Degenerated/full GC.

Write conclusions tailored to that specific workload. Do not generalize one application's result to all Java applications.

## 18. Common Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| Shenandoah has zero STW pauses | Pause phases remain for initializing and finalizing marking/updates |
| Pause times are identical at every heap size | Pauses depend less on total heap, yet still depend on root set, thread count, and runtime |
| Every OpenJDK 11 includes Shenandoah | 11u requires build-time opt-in; vendor binaries may omit it |
| Every JDK 8 includes Shenandoah | Only certain downstream backports contain the collector |
| JDK 17 means every vendor supports it | Verify binary, platform, and support matrix |
| Shenandoah only runs on Linux | Ports exist for other platforms, though test coverage and vendor support vary |
| Concurrent GC uses zero application CPU | GC workers contend with the application for CPU and memory bandwidth |
| Pacing is an STW pause | Pacing can stall individual allocating threads locally |
| Zero Full GCs means the collector is always healthy | Check allocation pressure, pacing, cycle times, and latency |
| Generational mode is available in every Shenandoah JDK | Availability depends on JDK version and build; JDK 24 experimental, JDK 25 finalized |
| An accepted flag means vendor production support | Check support policy and platform matrix separately |
| Low pause always means high throughput | Barriers and concurrent work can lower throughput |

## References

- [JEP 189: Shenandoah: A Low-Pause-Time Garbage Collector (Experimental)](https://openjdk.org/jeps/189)
- [JEP 379: Shenandoah: A Low-Pause-Time Garbage Collector](https://openjdk.org/jeps/379)
- [JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404)
- [JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521)
- [OpenJDK Shenandoah GC project: support, implementation, modes and diagnostics](https://wiki.openjdk.org/display/shenandoah/Main)
- [Red Hat build of OpenJDK 25 overview and distribution availability](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/getting_started_with_red_hat_build_of_openjdk_25/openjdk-overview)
- [Using Shenandoah with Red Hat build of OpenJDK 21](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/21/html-single/using_shenandoah_garbage_collector_with_red_hat_build_of_openjdk_21/index)
- [Oracle JDK 27 java command: Shenandoah options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Eclipse Temurin 27 release announcement and platform notes](https://adoptium.net/news/2026/10/eclipse-temurin-27-available)

## Key Takeaways

Shenandoah is a region-based collector using concurrent marking and concurrent evacuation/compaction to cut how long application threads must stop. It still has pauses in initialization and completion phases, while consuming CPU, memory headroom, and barrier overhead during normal execution. High allocation pressure can cause pacing, degenerated GC, or Full GC. Availability depends on JDK release, vendor build, OS, and CPU architecture: upstream OpenJDK 12+ includes Shenandoah, 11u requires build-time opt-in, and 8u relies on backports; vendors can change configurations and support matrices. Verify the exact binary via version, VM flags, and GC logs, then benchmark pauses, throughput, CPU, memory, and recovery behavior on your actual deployment platform.
