# Evaluating ZGC, Shenandoah, and collectors included in the chosen JDK build

The **garbage collector (GC)** determines how the JVM locates and reclaims Java objects that are no longer in use. Collector choice directly affects application **latency**, **throughput**, **CPU**, and **memory footprint**. No single collector is always best for every system: a latency-sensitive transactional service differs sharply from a CPU-bound batch job, and a JVM inside a small container differs from a host with tens of gigabytes of heap.

In **Java 27**, when running on the **HotSpot VM**, the main options to evaluate are **G1**, **ZGC**, **Shenandoah** (if built into your JDK distribution), **Parallel GC**, and **Serial GC**. Some builds also ship **Epsilon GC** for specialized testing, though Epsilon performs no reclamation and is not a normal option for long-running services.

In particular, this lesson highlights three practical updates:

1. **JDK 27 — JEP 523:** HotSpot selects **G1 GC by default in all environments**, including resource-constrained ones, when no other collector is specified.
2. **JDK 24 — JEP 490:** ZGC operates exclusively in **generational mode**; do not use non-generational ZGC flags from older guides.
3. **JDK 25 — JEP 521:** Generational Shenandoah became a product feature. However, in **JDK 27**, selecting Shenandoah still defaults to single-generation **`satb` mode**; to use generational Shenandoah, specify `-XX:ShenandoahGCMode=generational` explicitly on a supporting JDK build.

For this lesson in the Java 27 **JVM, memory, and garbage collection** chapter, the guiding rule is: **verify the exact running JDK binary, start with a simple configuration, measure on a representative workload, and only then switch collectors or tune**. Do not assume availability solely from generic articles about "Java 27."

## 1. Why can you not pick a GC by algorithm name alone?

Choosing a collector is a multi-objective balancing problem:

| Objective | Definition | Example question |
|---|---|---|
| **Latency** | Time for a request/task to complete | Do API p99/p99.9 values violate SLOs? |
| **GC pause** | Time the application pauses for a GC phase or safepoint | Are there abnormally long pauses? |
| **Throughput** | Useful work completed per unit of time | How many requests/s or records/s? |
| **CPU overhead** | CPU spent on GC and collector barriers | How does GC contend with business logic for CPU? |
| **Memory footprint** | Java heap, native memory, and actual RAM | Do RSS/container memory approach limits? |
| **Headroom** | Free space available to absorb allocation bursts | Does the heap have room while concurrent GC runs? |
| **Stability** | Variance over long runs and traffic spikes | Are there Full GCs, allocation stalls, OOMs, or timeouts? |

A GC with tiny pauses **can still** reduce throughput if it performs heavy concurrent work or incurs extra CPU/barrier costs. A high-throughput GC **can still** miss SLOs if pauses are long. A larger heap can reduce collection frequency while raising footprint and pressuring containers or neighboring processes.

Thus, the right question is not "which GC is most modern?" but:

> Given the same JDK version, resource limits, and business load, which collector meets the highest-priority SLOs at an acceptable cost?

## 2. Distinguishing stop-the-world, concurrent, and generational

### Stop-the-world (STW)

During an **STW pause**, relevant Java application threads pause while the JVM performs a coordinated task. This is one potential source of increased response latency.

- **Serial GC** performs GC primarily as STW with a single GC worker.
- **Parallel GC** performs collection phases primarily as STW using multiple GC workers.
- **G1** combines STW phases with concurrent phases.
- **ZGC** and **Shenandoah** are designed to run most expensive work **concurrently with the application** to keep pauses short.

"Concurrent" **does not mean zero STW ever**. Every collector still coordinates with the JVM and has phases or conditions requiring pauses. Fallback reclamation under memory exhaustion or overload can also differ from the normal path.

### Generational GC

Many Java objects are short-lived. A **generational collector** exploits this property by separating young objects from long-lived objects:

```text
Application allocates objects
       |
       v
Young generation  -- survives multiple rounds --> Old generation
       |                                               |
       +--- most objects die early                     +--- lives longer
```

This diagram conveys the concept only; memory organization, marking, relocation, and reference updates differ per GC.

In Java 27:

- **G1** is a generational collector.
- **ZGC** is **generational-only**.
- **Shenandoah** has single-generation `satb` mode and user-selectable `generational` mode when supported by the build.
- **Serial** and **Parallel** use traditional generational layouts.

Do not assume "generational is always faster": outcomes depend on object survival rates, allocation rates, heap size, write barriers, and CPU.

## 3. Collector comparison table for Java 27 evaluation

| Collector | Typical target | Key execution style | HotSpot selection flag | Considerations |
|---|---|---|---|---|
| **G1** | Balance latency and throughput | Generational, mostly concurrent, with STW evacuation | `-XX:+UseG1GC` | JDK 27 default; should be the baseline |
| **ZGC** | Very low latency | Generational, mostly concurrent work | `-XX:+UseZGC` | Needs adequate CPU and headroom; watch allocation stalls |
| **Shenandoah** | Low-pause/concurrent GC | Concurrent evacuation; `satb` or `generational` | `-XX:+UseShenandoahGC` | Verify collector is built into the JDK and choose mode explicitly |
| **Parallel** | High throughput with tolerable STW | Parallel stop-the-world | `-XX:+UseParallelGC` | Pauses can be longer; fits batch workloads |
| **Serial** | Simplicity, minimal GC worker overhead | Serial stop-the-world | `-XX:+UseSerialGC` | Can suit tiny workloads; no longer default in small JDK 27 envs |
| **Epsilon** | Testing allocation/GC overhead | No garbage reclamation | `-XX:+UseEpsilonGC` plus experimental flag if supported | **Never** use as a general production GC |

These flags are **candidates to test**; not every JDK vendor/OS/architecture ships all of them. In particular, HotSpot builds may omit Shenandoah or Epsilon. Verify against **the exact runtime** deployed.

Nor does the table promise an absolute pause bound for any collector. Technical traits and design goals are starting points; application measurements decide.

## 4. G1: the default baseline of HotSpot JDK 27

**Garbage-First (G1)** manages the heap as many **regions**, prioritizing regions with high reclamation yield while combining generational GC with concurrent phases. G1 balances throughput and pause time, making it a strong default starting choice for most apps.

### JDK 27 change: JEP 523

Prior to JDK 27, in certain resource-constrained environments (such as 1-CPU or low-RAM machines), HotSpot ergonomics could pick Serial instead of G1. Starting in **JDK 27, HotSpot defaults to G1 in all environments where G1 is built in**.

Upgrade implications:

- **No need to add `-XX:+UseG1GC`** merely to get G1 on standard HotSpot JDK 27.
- A tiny containerized service that previously ran Serial via JVM ergonomics may **switch to G1** upon upgrading JDK without any command-line change.
- **Serial still exists** and can be selected explicitly if benchmarks show it fits better.
- If a custom JDK image excludes G1 or uses a non-HotSpot JVM, inspect actual behavior rather than assuming blindly.

JEP 523 changes the **default collector**; it does not turn G1 into an absolute universal winner.

### Baseline configuration

```shell
java -Xms256m -Xmx1g -Xlog:gc -jar app.jar
```

This example is illustrative; choose `-Xmx` based on live set, process/container memory limits, and remaining headroom. When no GC flag is supplied, HotSpot JDK 27 selects G1 by default.

It can also be named explicitly:

```shell
java -XX:+UseG1GC -Xms256m -Xmx1g -Xlog:gc -jar app.jar
```

### MaxGCPauseMillis is a **goal**, not a guarantee

```shell
java -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -Xmx1g -jar app.jar
```

`MaxGCPauseMillis` provides a pause-time **target** guiding G1's collection choices; it does not establish a *hard real-time deadline*. If live set, allocation rate, heap size, or collection work prevent meeting the goal, pauses can still run longer.

G1 documentation recommends leaving GC settings at defaults first, tuning only pause target and heap size once data warrants it. Avoid pinning the young generation early with dedicated flags, as doing so hampers G1's pause adaptation.

## 5. ZGC on JDK 27: generational-only

**ZGC** is designed for applications with **low-latency** requirements. Most of ZGC's expensive work runs concurrently with application threads instead of concentrating reclamation into long STW pauses.

Per the **Java SE 27 GC Tuning Guide**, ZGC targets short pauses that mostly do not scale with heap size and adapts to workload behavior. However, "targeting sub-millisecond pauses" in documentation **is not an SLA** promising every request responds under one millisecond or that stalls cannot happen.

### Minimal configuration

```shell
java -XX:+UseZGC -Xms256m -Xmx1g -Xlog:gc -jar app.jar
```

**Important for Java 27:** since JDK 24, ZGC is **generational-only**. You **do not need and should not** copy `-XX:+ZGenerational` or non-generational ZGC flags from older JDK guides. That option was removed from current ZGC configuration.

### Headroom matters more than minor tweaks

Because ZGC reclaims garbage while the app keeps allocating objects, the heap needs enough space for:

- **Live set**: objects still referenced.
- **New allocations** arriving while GC runs.
- **Sudden spikes** in allocation rate.
- **Relocation and GC operational space**.

If `-Xmx` is too tight for the live set and allocation rate, ZGC can suffer **allocation stalls** or fall behind. The remedy is not always adjusting pause targets; first inspect allocation rate, remaining heap headroom, CPU available to concurrent GC, and live data volume.

### SoftMaxHeapSize does not replace Xmx

```shell
java -XX:+UseZGC \
  -Xms256m -Xmx1g \
  -XX:SoftMaxHeapSize=768m \
  -Xlog:gc -jar app.jar
```

`SoftMaxHeapSize` gives ZGC a **soft target** that heuristics try to stay below when load allows. The JVM can still exceed the soft target up to `-Xmx` when needed to avoid allocation stalls.

Do not read `SoftMaxHeapSize=768m` as a hard 768 MB memory limit. If a container grants only 768 MB total for the whole process, you must still account for native memory, thread stacks, code cache, metaspace, and other components.

### Returning unused memory

ZGC can **uncommit** unused committed heap memory depending on configuration and workload. This reduces memory footprint during idle periods while potentially adding commit/uncommit costs when load returns.

Setting `-Xms` equal to `-Xmx` prevents ZGC from uncommitting below the minimum heap size. That can trade footprint for latency stability, and should be measured in the actual deployment environment.

## 6. Shenandoah on JDK 27: verifying build support and **GC mode**

**Shenandoah** is a **low-pause** collector performing substantial marking and object evacuation concurrently with application threads. However, unlike reading "Java 27" in the abstract, you must verify **whether your specific JDK build includes Shenandoah**.

Some builds omit Shenandoah due to packaging choices, platform, or build configuration. If `-XX:+UseShenandoahGC` is rejected, treat that as an availability check result—do not hunt for undocumented flags to "unlock" it.

### Two relevant modes in JDK 27

| Mode | Configuration | Purpose |
|---|---|---|
| **`satb`** | `-XX:+UseShenandoahGC` (default mode on JDK 27) | Single-generation concurrent GC, snapshot-at-the-beginning |
| **`generational`** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Generational concurrent GC, suited for evaluating short-lived object workloads |

Example selecting default Shenandoah:

```shell
java -XX:+UseShenandoahGC \
  -Xms256m -Xmx1g \
  -Xlog:gc -jar app.jar
```

Example selecting **Generational Shenandoah**:

```shell
java -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms256m -Xmx1g \
  -Xlog:gc -jar app.jar
```

In Java 27, `ShenandoahGCMode=generational` **is no longer an experimental feature requiring extra unlock flags per old guides**: Generational Shenandoah became a product feature in **JDK 25 (JEP 521)**. Nevertheless, the default mode when selecting Shenandoah **remains `satb` in JDK 27**. Do not confuse this with changes planned for JDK 28.

### Practical differences from ZGC

Both ZGC and Shenandoah target low latency, yet **they are not the same algorithm**. They differ in barriers, heap organization, relocation mechanics, scheduling strategies, and overhead profiles. Generational Shenandoah is likewise not a clone of generational ZGC.

When evaluating Shenandoah, monitor:

- Whether **concurrent cycles** finish fast enough for the allocation rate.
- Whether **Degenerated GC** or **Full GC** occurs when space runs short for concurrent collection.
- CPU overhead and bytes allocated/moved.
- Stability under sudden load bursts and large live sets.
- Whether `satb` vs. `generational` produces measurable differences on the same workload.

There is no universal basis to claim Shenandoah is always faster or slower than ZGC. Measure directly on **the same JDK build if both collectors are supported**.

## 7. Serial and Parallel GC: still relevant options

### Serial GC

```shell
java -XX:+UseSerialGC -Xms128m -Xmx512m -jar app.jar
```

Serial GC uses minimal GC worker resources and executes collection phases mainly as STW. It can still fit:

- Small applications with light workloads.
- Certain workloads on CPU-constrained hosts.
- Short-lived jobs where pause duration is unimportant.

However, **JDK 27 no longer selects Serial automatically** merely upon detecting small hardware when G1 is built in and no other collector flag is given. If you want to retain Serial behavior after upgrading the JDK, select it explicitly and re-measure.

### Parallel GC

```shell
java -XX:+UseParallelGC -Xms256m -Xmx1g -jar app.jar
```

Parallel GC typically fits workloads prioritizing **throughput and batch completion time**, where longer STW pauses are acceptable. It employs multiple GC workers to collect rapidly during pauses.

A batch job processing millions of records may prioritize total elapsed runtime, while a transactional API caring about p99.9 latency chooses G1/ZGC/Shenandoah. Never extrapolate batch benchmark winners onto an API service or vice versa.

### Epsilon is not a reclaiming garbage collector

**Epsilon GC** is a *no-op* collector for testing: it allocates memory but **reclaims no objects**. If a program keeps allocating past the heap limit, it runs out of memory and terminates.

Some OpenJDK builds provide Epsilon under experimental configuration:

```shell
java -XX:+UnlockExperimentalVMOptions \
  -XX:+UseEpsilonGC \
  -Xmx256m -jar short-lived-test.jar
```

Never use Epsilon as a substitute for G1, ZGC, or Shenandoah in long-lived servers. It is useful only when **deliberately testing GC overhead, allocation behavior, or ultra-short tasks** where zero reclamation is understood.

## 8. Checking which collectors **actually exist** in the JDK build

This step is mandatory for evaluating "collectors included in the chosen JDK build."

### 8.1. Identify binary and vendor

```shell
java -version
```

Record:

- **Version**: exact Java 27 build and current patch level.
- **Vendor/distribution**: Oracle JDK, Temurin, Corretto, Red Hat, custom OpenJDK build...
- **JVM**: HotSpot or another implementation.
- **OS/architecture**: Linux/macOS/Windows; x86-64/AArch64...
- **Actual runtime image** inside containers or deployment environments.

If a developer's terminal uses a different `java` binary than the deployed service/container, availability conclusions will be wrong. In CI/CD, run checks **inside the application's actual runtime image**.

### 8.2. Check the default collector

```shell
java -Xlog:gc -version
```

HotSpot GC startup logs normally include a line like:

```text
[info][gc] Using G1
```

This is a **log format example**, not an actual check of the reader's machine. On typical HotSpot JDK 27 builds, G1 is default when no other collector option is passed.

You can inspect additional VM settings:

```shell
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version
```

`PrintFlagsFinal` prints many flags. Use it to inspect resolved JVM values; do not treat every internal flag listed as a stable configuration interface to tweak.

### 8.3. Probe each collector in a short-lived JVM

Each command is a **separate JVM invocation**:

```shell
java -XX:+UseG1GC -Xlog:gc -version
java -XX:+UseZGC -Xlog:gc -version
java -XX:+UseShenandoahGC -Xlog:gc -version
java -XX:+UseParallelGC -Xlog:gc -version
java -XX:+UseSerialGC -Xlog:gc -version
```

To probe Generational Shenandoah separately:

```shell
java -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc -version
```

If a flag is rejected, the JVM normally prints an error and exits non-zero. Never silently fall back to another collector in benchmarks while keeping the requested collector's label.

**Never combine multiple `-XX:+Use...GC` flags in one command** hoping the JVM picks the best one. Every trial must specify a single unambiguous configuration saved alongside results.

### 8.4. Distinguish "documented in CLI" from "compiled into binary"

Seeing `-XX:+UseShenandoahGC` mentioned in `java` documentation does not mean **every** JDK 27 binary compiles that collector in. JVM, architecture, build flags, and vendor all affect availability.

Therefore, evaluation records should list:

```text
JDK version: ...
Vendor + VM: ...
OS/arch: ...
Runtime image/hash: ...
G1: AVAILABLE/UNAVAILABLE
ZGC: AVAILABLE/UNAVAILABLE
Shenandoah satb: AVAILABLE/UNAVAILABLE
Shenandoah generational: AVAILABLE/UNAVAILABLE
Parallel: AVAILABLE/UNAVAILABLE
Serial: AVAILABLE/UNAVAILABLE
Collector selected for test: ...
```

Compare only collectors **actually supported by the target binary and test environment**.

## 9. Define success criteria before benchmarking

Begin with **SLOs and resource budgets**. For instance, a payment service might specify test criteria:

- HTTP request p99 latency stays within the operations-agreed SLO threshold.
- Zero timeouts or `OutOfMemoryError` under target load.
- Throughput does not drop beyond acceptable bounds versus baseline.
- Total JVM RAM stays under the container limit, covering **both heap and native memory**.
- CPU consumption stays within actual CPU quota.
- GC causes no abnormal pauses disrupting critical requests.

Never treat **GC pause p99** as the sole proxy for **request latency p99**. Request latency also depends on network, locks, database, queues, CPU scheduling, and other JVM pauses. Collect both metrics **over the same time window** to check correlation.

### Metrics to record

| Group | Metrics to capture | Why it matters |
|---|---|---|
| Business | Requests/s, jobs/s, batch duration | Measures user-facing impact |
| Latency | p50, p95, p99, p99.9, and timeouts | Measures distribution tail quality |
| GC | Count/cycles, pause durations, max pause | Detects application interruptions |
| Heap | Used/committed/max; post-GC occupancy | Evaluates live set and headroom |
| Allocation | Bytes/s, object churn, promotions | Measures object creation pressure |
| CPU | Process CPU, GC CPU, throttling level | Concurrent GC also consumes CPU |
| Process memory | RSS/working set, native memory, metaspace | Prevents container OOM even when heap is not full |
| Anomalies | Full GC, allocation stalls, degenerated cycles | Signs GC cannot keep up with load |
| Environment | CPU quota, RAM limit, image, OS, JVM build | Ensures runs remain comparable |

JFR or `GarbageCollectorMXBean` figures can vary across collectors. One collector exposes multiple beans/cycles (e.g., young and old), while another structures counts/times differently; **do not** mechanically compare raw `collectionCount` across algorithms.

## 10. Configuring heap and process memory for fair comparison

### Xmx is not a total RAM limit

```shell
java -Xms256m -Xmx1g -jar app.jar
```

`-Xmx1g` caps the **Java heap**, not total RSS. Outside the heap sit:

- Metaspace and class-related metadata regions.
- JIT code cache.
- Thread stacks, including platform/carrier threads.
- Direct buffers and off-heap/native/FFM allocations.
- Collector, JVM, and native library memory.
- Mapped memory regions and related OS resources.

For example, a container whose memory limit sits near `-Xmx` can get OOM-killed before Java throws `OutOfMemoryError: Java heap space`.

### Budgeting by evaluation goal

To benchmark two collectors fairly:

1. Use the same **maximum heap threshold** when comparing latency/throughput under an identical heap budget.
2. Keep CPU quota, memory limit, workload, and live set size identical.
3. Record **RSS/native memory**, because collectors have differing native overheads.
4. If one collector stalls repeatedly from insufficient headroom, record that failure under this budget before testing a larger heap.
5. Optionally run a **second round** allowing each collector its optimal heap size within a fixed **total RAM** budget to evaluate real deployment trade-offs.

Not every collector peaks at the exact same `-Xmx`. Thus reports should distinguish:

- **Equal-heap trial:** identical `-Xmx`, exposing trade-offs at a fixed heap size.
- **Equal-budget trial:** identical total RAM/container limit, letting configurations choose different optimal heaps.

### Avoid premature tuning with excessive flags

Start with collector + heap size + logging. Only after logs reveal a concrete issue should you test deeper flags. With G1, for instance, docs advise against arbitrarily pinning the young generation because it disrupts pause-goal adaptation.

In particular, never copy batches of flags from an older JDK into Java 27 without verifying whether they were renamed, removed, or changed in semantics.

## 11. Recording GC logs with Unified Logging

HotSpot JDK 27 uses **Unified Logging**. Minimal example:

```shell
java -XX:+UseG1GC -Xmx1g -Xlog:gc -jar app.jar
```

Detailed logging with file rotation:

```shell
java -XX:+UseG1GC -Xmx1g \
  '-Xlog:gc*,safepoint:file=gc-%p.log:time,uptime,level,tags:filecount=5,filesize=20M' \
  -jar app.jar
```

The quoting above targets Unix-like shells. In Windows PowerShell or container specs, pass **one complete JVM argument** per the environment's quoting rules. `gc-%p.log` is written in the process working directory unless another path is specified.

Key components:

- `gc*`: captures GC details and related tag sets.
- `safepoint`: helps distinguish non-GC JVM safepoint pauses.
- `time,uptime,level,tags`: adds decorators for event correlation.
- `filecount=5,filesize=20M`: log rotation policy; limits are approximate.
- `-Xlog:help`: prints syntax and tags supported by the exact binary.

Overly verbose logging adds CPU, I/O, and disk cost. In benchmarks, keep logging verbosity comparable across collectors and avoid unbounded `trace` logging in production.

### Read logs by symptom, not single line names

| Indicator | How to read it |
|---|---|
| Many short `Pause Young` events | Can be normal under high allocation rates |
| Long `Pause Full` | Investigate live set, promotion, heap headroom, or fallback trigger |
| ZGC `Allocation Stall` | Concurrent reclamation cannot keep up with allocation under current headroom |
| Shenandoah `Degenerated GC` / `Full GC` | Recovery path when concurrent collection falls behind |
| Post-GC heap occupancy climbs long-term | Distinguish legitimate cache growth, growing retention, and memory leaks |
| Steep GC CPU rise | May come from allocation churn, large live set, or GC concurrency/barrier overhead |

Not all collectors emit **the same log labels**. When interpreting results, save collector name, JDK build, and sample logs; do not just grep keywords and draw conclusions.

## 12. JFR, jcmd, and observability tools

**Java Flight Recorder (JFR)** captures CPU time, allocations, GC events, thread activity, and latency indicators, depending on event configuration.

Examples against a running JVM (replace `12345` with the real PID):

```shell
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 JFR.start name=gc-eval settings=profile duration=2m filename=gc-eval.jfr
```

Inspect reports in Java Mission Control or a compatible `jfr` tool. Attaching to a running process depends on OS permissions, container setup, and PID visibility.

**Do not** run diagnostic commands that force large GCs/heap dumps in production just for a chart without assessing cost. Heap dumps can hold sensitive data and trigger large pauses and storage use.

### Native Memory Tracking (NMT)

If RSS climbs without matching heap growth, inspect **native memory**. Launch the JVM with:

```shell
java -XX:NativeMemoryTracking=summary -Xmx1g -jar app.jar
```

Then:

```shell
jcmd 12345 VM.native_memory summary
```

NMT incurs overhead and has bounded visibility; it cannot automatically attribute every byte of non-JVM library RSS to a JVM category. Enable it only when investigating, and keep measurement settings identical across trials.

**JDK 27 note:** when using Generational ZGC, the JFR event `jdk.OldObjectSample` is disabled in JDK 27 due to implementation overhead. Do not conclude "no old object samples = no object retention or memory leak"; use other appropriate methods when investigating.

## 13. Reproducible A/B benchmark workflow

A collector comparison should be engineered as a controlled experiment, not a one-off run.

```mermaid
flowchart TD
    A["Select JDK 27 image + workload"] --> B["Verify available collectors"]
    B --> C["Define SLO, RAM, and CPU budgets"]
    C --> D["Run baseline G1"]
    D --> E["Warm-up / steady-state / load bursts"]
    E --> F["Collect latency, throughput, GC log, RSS, CPU"]
    F --> G["Change exactly one collector or mode"]
    G --> E
    F --> H{"Enough repetitions per config?"}
    H -- "No" --> E
    H -- "Yes" --> I["Compare distributions and decide"]
```

### Testing checklist

1. **Identical JDK 27 build**, application build, libraries, and workload parameters.
2. **Identical hardware/CPU quota**, memory/container limits, and OS settings.
3. **Identical data set**, read/write mix, object allocations, response sizes, and DB connections.
4. **Sufficient warm-up** so JVM JIT and app reach representative steady state, rather than comparing early minutes with late minutes.
5. **Measure steady-state** and **load bursts** separately.
6. **Run multiple trials** and record distributions/variance rather than picking a flattering average.
7. **Never change simultaneously** GC, thread counts, connection pools, heap, JDK version, and caching while blaming the delta on GC.
8. **Record failures** such as timeouts, OOMs, JVM startup rejections, or latency SLO misses; never discard failed trials.
9. **Monitor full process memory**, not just heap used.
10. **Never choose a collector from a synthetic allocation benchmark alone**; always confirm on business workloads.

### Recommended results table

| Configuration | Collector available? | p99 HTTP (ms) | p99.9 HTTP (ms) | Throughput (req/s) | GC pause max (ms) | RSS peak (MiB) | CPU (%) | SLO met? |
|---|---|---|---|---|---|---|---|---|
| Baseline G1 | Fill measured | — | — | — | — | — | — | — |
| ZGC generational | Fill measured | — | — | — | — | — | — | — |
| Shenandoah satb | Fill measured | — | — | — | — | — | — | — |
| Shenandoah generational | Fill measured | — | — | — | — | — | — | — |
| Parallel | Fill measured | — | — | — | — | — | — | — |
| Serial | Fill measured | — | — | — | — | — | — | — |

**A `—` marks unmeasured cells, not zero.** Never fill in numbers from gut feelings that ZGC "must" have lower GC pauses everywhere or Parallel "must" yield the highest throughput.

## 14. Java 27 hands-on example: generating controlled allocation pressure

The example below creates a large number of short-lived `byte[]` arrays while keeping a small set alive across rounds. It demonstrates **how collectors behave and how to read GC metrics**, though it **does not fully represent a server application**.

Save as `GcComparisonDemo.java`:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class GcComparisonDemo {

    // Retain object group through the end of the program.
    private static volatile Object retained;

    public static void main(String[] args) {
        int rounds = Integer.parseInt(
            System.getProperty("demo.rounds", "60000")
        );
        int keep = Integer.parseInt(
            System.getProperty("demo.keep", "128")
        );

        if (rounds < 1 || rounds > 1_000_000
                || keep < 1 || keep > 4096) {
            throw new IllegalArgumentException(
                "demo.rounds must be in [1, 1000000], "
                + "demo.keep must be in [1, 4096]"
            );
        }

        byte[][] survivors = new byte[keep][];
        long checksum = 0L;

        for (int i = 0; i < rounds; i++) {
            byte[] data = new byte[8192 + (i % 4) * 1024];

            data[0] = (byte) i;
            data[data.length - 1] = (byte) (i >>> 8);

            // Overwrite one slot, letting older arrays become garbage.
            survivors[i % keep] = data;
            checksum += Byte.toUnsignedInt(data[0]);
        }

        retained = survivors;

        MemoryUsage heap = ManagementFactory.getMemoryMXBean()
            .getHeapMemoryUsage();

        System.out.println("Checksum: " + checksum);
        System.out.println("Heap used (bytes): " + heap.getUsed());
        System.out.println("Heap committed (bytes): " + heap.getCommitted());

        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println(
                "GC bean: " + bean.getName()
                + ", collections=" + bean.getCollectionCount()
                + ", collectionTimeMs=" + bean.getCollectionTime()
            );
        }

        // Keep reference alive past metric printing.
        if (retained == null) {
            throw new AssertionError("Missing data");
        }
    }
}
```

Compile:

```shell
javac --release 27 GcComparisonDemo.java
```

Run each collector in **a separate JVM**:

```shell
java -XX:+UseG1GC -Xms64m -Xmx256m -Xlog:gc GcComparisonDemo
java -XX:+UseZGC -Xms64m -Xmx256m -Xlog:gc GcComparisonDemo
java -XX:+UseParallelGC -Xms64m -Xmx256m -Xlog:gc GcComparisonDemo
java -XX:+UseSerialGC -Xms64m -Xmx256m -Xlog:gc GcComparisonDemo
```

If your JDK build supports Shenandoah:

```shell
java -XX:+UseShenandoahGC \
  -Xms64m -Xmx256m -Xlog:gc GcComparisonDemo

java -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms64m -Xmx256m -Xlog:gc GcComparisonDemo
```

**Understand the limits of this exercise:**

- The JVM **does not guarantee** fixed GC cycle counts or GC times across runs. Results depend on JIT, architecture, environment, and GC heuristics.
- `GarbageCollectorMXBean` can report different bean names by collector; `getCollectionCount()` or `getCollectionTime()` may also return `-1` if unsupported.
- Numbers from `GcComparisonDemo` **are not request latencies**. Selecting a production GC requires measuring a transactional/response-time workload.
- This brief benchmark does not capture full JIT warm-up, CPU contention, many connections, or real load bursts.
- If a configuration fails to start because a collector is unsupported, mark it **UNAVAILABLE**—never silently change flags while keeping the original trial label.

The example intentionally avoids calling `System.gc()` in the loop, because forcing GC manually distorts natural collector behavior under allocation.

## 15. Collector selection scenarios

### Scenario A — Standard HTTP service

Traits: moderate request load, balanced throughput and latency needs; no abnormal pause signs.

**Starting choice:** JDK 27's default G1, properly sized heap, monitored with logs/JFR. If it meets SLOs, do not switch GCs just to "upgrade algorithms."

### Scenario B — Tail-latency-sensitive API

Traits: p99.9 visibly affected by GC pauses; sufficient RAM headroom and CPU available for concurrent GC.

**Candidates:** ZGC. Include Shenandoah in comparisons if supported by your JDK build. Evaluate latency, throughput, CPU, RSS, allocation stalls, and fallbacks together; never judge from mean GC pause alone.

### Scenario C — Batch job prioritizing completion time

Traits: total job runs for minutes; individual processing pauses barely impact end users directly.

**Candidates:** Parallel GC compared against a G1 baseline. Focus on wall-clock duration, throughput, CPU, and memory. If specific batch steps still require tail latency, measure that factor as well.

### Scenario D — Small service in a resource-constrained container

Traits: 1 CPU, limited RAM, low request concurrency.

**Candidates:** JDK 27 default G1 and explicitly selected Serial; compare footprint and latency. **Do not** assume the JVM still selects Serial automatically as in some older JDKs.

### Scenario E — High short-lived object churn, fluctuating live set

Traits: heavy allocation churn with bursts; long-lived objects form a modest fraction.

**Candidates:** G1 baseline; generational ZGC; generational Shenandoah if supported by the build. Measure allocation stalls, concurrent CPU, promotions, and required heap headroom. Never assume all generational collectors behave identically.

## 16. Symptom playbook before changing GC

| Symptom | Check first | Direction |
|---|---|---|
| Request p99 climbs yet GC pauses stay low | DB, network, lock contention, CPU throttling, queues | Diagnose the entire pipeline first |
| G1 suffers long Full GCs | Live set, heap headroom, humongous objects, allocation/promotion rate | Tune workload, heap, or GC with evidence |
| ZGC hits allocation stalls | `-Xmx`, live set, allocation rate, concurrent GC CPU | Add headroom, cut allocations, or reassess load |
| Shenandoah hits Degenerated/Full GC | CPU/headroom, allocation bursts, selected mode | Re-measure under right budget; test suitable mode |
| Low throughput, high GC CPU | Allocation churn, barriers, heavy concurrent work | Cut allocations, test Parallel/G1 or verified tuning |
| Low heap used yet container OOM | RSS, direct buffers, native memory, metaspace, stacks | Investigate off-heap; do not just raise `-Xmx` |
| Post-GC memory climbs long-term | Caches/retention, leaks, load shifts, classloaders | Analyze object graphs/heap rather than switching GC |
| Collector fails to start | Vendor, OS/arch, build flags, unsupported mode/flag | Verify runtime; never benchmark nonexistent configs |

Another collector can ease symptoms, yet **it cannot fix** an object leak or a slow SQL query. When post-GC heap grows, distinguish intentional object caching from unintended retention.

### When should you try increasing the heap?

If the system suffers recurring headroom starvation, raising heap **within the RAM budget** helps concurrent GC run smoothly. Yet enlarging the heap is no panacea: it can raise RSS, blow container budgets, or mask a leak until it fails at larger scale.

### When should you reduce allocations?

If logs/JFR show GC processing huge volumes of short-lived objects, optimizing allocations in code benefits **every collector**. Avoid needless copies of large lists, read data in reasonable batches, do not hold temporary objects overly long, and choose data structures guided by real profiles.

Do not build custom object pools for ordinary Java objects as a default optimization. Poorly designed pooling extends retention, adds contention, and increases code complexity.

## 17. Misconceptions to avoid

**"JDK 27 defaults to ZGC because ZGC has the lowest pauses."**

False. On HotSpot JDK 27, **G1 is the default** when no other GC is selected (JEP 523).

**"Shenandoah on JDK 27 defaults to generational mode."**

False per JDK 27 `java` configuration: the default mode is `satb`. Specify `-XX:ShenandoahGCMode=generational` explicitly to test generational mode.

**"The `ZGenerational` flag is still required to enable generational ZGC."**

No longer applicable. Since JDK 24, only generational ZGC exists; Java 27 does not use the old mode flag.

**"Concurrent collectors never pause."**

False. Concurrent GCs still have STW phases, safepoint events, and possible stalls/fallbacks when load outpaces reclamation.

**"Low GC pause p99 guarantees low request p99."**

False. Requests also depend on databases, I/O, scheduling, locks, queues, and other runtime work.

**"Raising `-Xmx` always reduces RAM usage."**

False. `-Xmx` raises the maximum heap limit; RSS and total process RAM depend on many additional components.

**"Looking at a single fastest run per GC is enough."**

False. Results must be measured across repeated trials with warm-up, representative load, and identical resource budgets.

**"Every JDK 27 build includes Shenandoah."**

No such guarantee exists. Verify on your actual JDK binary via startup flags and logs.

## 18. Hands-on exercises

### Exercise 1 — Default collector

A container has 1 CPU and 1 GB RAM, with no GC flag. Running standard HotSpot JDK 27 with G1 included, which collector runs by default? How does this differ from some earlier JDK environments?

### Exercise 2 — Selecting ZGC properly

Write the JVM command line to run `service.jar` with ZGC, 2 GB max heap, and GC logging. Is a separate flag needed to enable generational ZGC on Java 27?

### Exercise 3 — Two Shenandoah modes

Write two startup commands for `app.jar`: one using Java 27's default Shenandoah mode and one using Generational Shenandoah. Under what condition would both commands fail on a given JDK build?

### Exercise 4 — Heap and RSS

A JVM runs with `-Xmx2g` in a 2 GB container. Why can the container still be OOM-killed when heap usage is only 1.6 GB? Name at least three off-heap components.

### Exercise 5 — GC pauses vs. request latency

A load test shows low GC pause p99 yet high HTTP p99. Why should you hold off on switching collectors right away? What additional data should you gather?

### Exercise 6 — Allocation stalls

ZGC reports allocation stalls at peak load. List priority hypotheses to investigate and a measurement plan to separate causes.

### Exercise 7 — Batch job

You need to run a compute batch processing many objects with no strict pause SLO. Which collector will you pair Parallel against in the first experiment, and which metrics will you compare?

### Exercise 8 — Reproducibility

Two benchmark reports differ: Run A used Java 27 on 4 CPUs / 1 GB heap; Run B used Java 26 on 8 CPUs / 4 GB heap. Can you attribute the throughput delta to the collector? Why?

### Exercise 9 — Checking availability

`java -XX:+UseShenandoahGC -Xlog:gc -version` reports "not supported." What should you record in the report, and what next?

### Exercise 10 — Building a decision table

Create a results table with rows for G1, ZGC, Shenandoah `satb`, Shenandoah `generational`, Parallel, and Serial. For each config, record availability, `-Xmx`, p99.9 latency, throughput, RSS peak, CPU, and error count. Do not insert unmeasured placeholder guesses.

### Suggested answers

1. **G1** per JEP 523; JDK 27 no longer falls back automatically to Serial solely due to resource-constrained environments when G1 is present and no explicit choice is given.
2. `java -XX:+UseZGC -Xmx2g -Xlog:gc -jar service.jar`. Do not add `ZGenerational` on Java 27.
3. Default: `-XX:+UseShenandoahGC`; generational: add `-XX:ShenandoahGCMode=generational`. Must confirm the binary supports Shenandoah and that mode.
4. Because metaspace, code cache, direct/native buffers, thread stacks, collector metadata, FFM allocations, and more all consume off-heap memory.
5. Check database/network, locks, CPU throttling, request queues, and timestamp alignment between pauses and latency.
6. Check live set, `-Xmx` headroom, allocation bursts, GC CPU, and concurrent progress; compare trials with adjusted heap/budgets.
7. Compare **Parallel** against the **G1 baseline**; focus on wall-clock time, throughput, CPU, RSS, pauses, and errors.
8. No. Multiple variables changed simultaneously: JDK version, CPU count, heap size, and possibly other collector settings.
9. Record **UNAVAILABLE** for the current build; note vendor, OS/arch, and build. Never fabricate results under the Shenandoah label.
10. Leave unmeasured cells blank and apply one uniform load/measurement protocol; conclude only once data reaches sufficient reliability.

## 19. Summary

In **Java 27**, GC evaluation should start from **HotSpot's default G1**. ZGC is a prime candidate when application tail latency is genuinely impacted by GC. Shenandoah is a low-pause alternative requiring verification of **whether the JDK build includes it** and selection between **`satb` or `generational`**; in JDK 27, generational mode is supported where the collector exists, though **not the default mode**. Parallel and Serial remain valid options for matching workloads.

Never choose a GC based on "zero pause" marketing claims or charts from an unrelated system. Define SLOs, verify runtime availability, keep heap/RAM/CPU budgets consistent, capture GC logs and JFR, measure both p99/p99.9 response times and throughput/RSS, and evaluate reproducible trials.

The essence of GC tuning is **optimizing a system under real constraints**, not stacking as many JVM flags as possible. And when the issue stems from allocation churn, object retention, native memory, or downstream latency, the right fix often lives in application code or architecture rather than swapping collectors.

## References

- [Oracle Java SE 27 — HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): official guide for Java 27.
- [Oracle Java SE 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html): G1, Serial, Parallel, ZGC, and starting points for choosing a GC.
- [Oracle Java SE 27 — G1 GC](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): design, regions, generational layout, pause goal, and default status.
- [Oracle Java SE 27 — G1 GC Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): advice to start with defaults and measure before tuning.
- [Oracle Java SE 27 — ZGC](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html): generational-only since JDK 24, heap headroom, SoftMaxHeapSize, and uncommitting.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): UseG1GC, UseZGC, UseShenandoahGC, UseParallelGC, UseSerialGC, ShenandoahGCMode, unified logging.
- [Oracle Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): jcmd, GC.heap_info, JFR, and native memory diagnostics.
- [Oracle Java SE 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): practical JDK 27 changes, including JFR and GC flags.
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): G1 default in JDK 27 on HotSpot.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): removal of non-generational ZGC in JDK 24.
- [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): promoting Generational Shenandoah to a product feature in JDK 25.
- [JEP 318 — Epsilon: A No-Op Garbage Collector](https://openjdk.org/jeps/318): specialized collector performing no reclamation.
- [Inside Java — JDK 27: Default G1 in All Environments](https://inside.java/2026/07/20/quality-heads-up/): explains impacts on resource-constrained environments.
