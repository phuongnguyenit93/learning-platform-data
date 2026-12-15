# JEP 490: Removing ZGC's Non-Generational Mode in Java 24

## 1. Lesson Objectives and Current Status

**ZGC (Z Garbage Collector)** is HotSpot's garbage collector focused on **low latency**: most collection work runs **concurrently with application threads** (*mutators*), limiting long *stop-the-world* (STW) pauses. Originally, ZGC managed the heap as **a single generation** (*non-generational*). A later design separated objects into a **young generation** and an **old generation** to take advantage of the fact that many objects die early.

The direct topic of this lesson in the **"ZGC Is Now Generational-Only"** chapter is **JEP 490 — ZGC: Remove the Non-Generational Mode**, integrated into **Java 24**. This is a **JVM implementation and GC selection** change, not Java syntax, a preview library, or a mechanism that an application must enable with `--enable-preview`.

This lesson belongs to module `JAVA_VERSION_JAVA24`, aimed at using modern JDKs in a verifiable way. After this lesson, you will be able to:

1. Accurately describe the Java 21 → 23 → 24 milestones related to Generational ZGC.
2. Explain why the young/old model is useful yet does not guarantee that every workload becomes faster.
3. Launch **Generational ZGC** on JDK 24+ using the **`-XX:+UseZGC`** flag, without carrying over legacy configuration.
4. Distinguish between GC **minor/major collections**, concurrent cycle duration, and **STW pause times**.
5. Configure `-Xmx`, `-Xms`, and `-XX:SoftMaxHeapSize`, and monitor headroom using metrics.
6. Audit, fix, and test application configurations when upgrading from older JDKs.

### 1.1. Accurate Status as of November 2026

| Version | JEP | ZGC Mode and Meaning |
| --- | --- | --- |
| **Java 21** | **JEP 439: Generational ZGC** | Introduced **generational** as a selectable mode; non-generational still existed |
| **Java 23** | **JEP 474: ZGC: Generational Mode by Default** | Changed **ZGC's default** to generational; deprecated non-generational mode |
| **Java 24** | **JEP 490: Remove the Non-Generational Mode** | **Removed the non-generational ZGC implementation**; no option left to revert to the old mode |
| **Java 25–27** | Inherited change | **`-XX:+UseZGC` selects generational ZGC** on supporting JVMs; do not use `ZGenerational` to select a mode |

**Two things not to confuse:**

- **Generational ZGC is the only ZGC mode starting in JDK 24**, **which does not mean ZGC is HotSpot's default collector**. In standard HotSpot builds, **G1 remains the default collector**. To explicitly use ZGC, specify `-XX:+UseZGC`.
- **The `-XX:+ZGenerational` and `-XX:-ZGenerational` flags have been removed from effective configuration**. Some JDK 24/25 builds may **accept and ignore them with a warning**, while newer releases may report **`Unrecognized VM option`**. Even if the JVM still starts, **both variants must be removed** when modernizing configuration.

> **Applicable knowledge scope:** We do not teach operating non-generational ZGC as a current option. The old flags appear only in the **table for identifying legacy code/configuration to remove**. Other Java 24 mechanisms such as Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography have status independent of the GC; do not attribute every change to ZGC simply because they share a JDK upgrade.

## 2. Why Two Generations Are Needed

### 2.1. The Weak Generational Hypothesis (Most Objects Die Young)

A request-processing application typically creates many very short-lived objects: buffers, temporary DTOs, concatenated strings, and pipeline elements. A smaller number of objects live longer: caches, shared data, business object graphs, and connection pools.

```text
Object lifetime (intuitive model)

Many new objects
        │
        ▼
  ┌───────────────┐
  │ Young         │ ─── die early ───→ reclaimed frequently
  │ generation    │
  └───────────────┘
        │
        │ objects surviving one or more GCs,
        │ eligible to promote across generations
        ▼
  ┌───────────────┐
  │ Old           │ ─── live longer ─→ reclaimed less frequently
  │ generation    │
  └───────────────┘
```

With the previous **non-generational ZGC**, there was no young/old separation for flexible generational collection. Although ZGC still targeted very short pauses, repeatedly processing long-lived objects alongside short-lived ones could cause **unnecessary CPU cost and GC work**.

**Generational ZGC** tracks generations to frequently process regions with higher garbage ratios while preserving its **concurrent, low-latency collection** design. The JVM automatically tunes decisions about generation sizes, GC thread counts, and promotion thresholds according to the workload.

### 2.2. Minor and Major Collections

| Concept | General Purpose | What to Understand |
| --- | --- | --- |
| **Minor collection** | Focuses on collecting the **young generation** | Typically serves fast allocation; the entire application is **not** paused for the full displayed duration of the collection |
| **Major collection** | Processes **both young and old generations** per ZGC's design | Does not automatically equate to a stop-the-world Full GC in other collectors |
| **STW pause** | The interval during which the JVM must pause application threads for a specific phase | Usually very short, but **cannot be inferred directly from the duration of an entire GC cycle** |
| **Concurrent GC work** | Marking, processing, and relocating/coordinating GC work while the application continues running | Consumes CPU and competes for resources with mutators even without causing an equivalently long STW pause |

Note that the terms **"minor/major" in ZGC have implementation-specific semantics** and must not be replaced by the old mental model "minor only copies Eden, major is always a system-wide Full GC." A major cycle in ZGC still has phases executed concurrently.

### 2.3. Inter-Generational References

Suppose a long-lived cache object in the old generation holds a reference to a newly created object in the young generation:

```text
Old generation                     Young generation
┌─────────────────┐                ┌──────────────────┐
│ CacheEntry      │                │ ResponseBuffer   │
│    value ───────┼───────────────→│                  │
└─────────────────┘                └──────────────────┘
```

When collecting the young generation, the GC **must not miss references from old to young**, otherwise it could mistakenly reclaim an object that is still reachable. Generational ZGC requires **barriers and cross-generational reference tracking** mechanisms to preserve correctness during concurrent collections.

This is the **JVM's responsibility**; Java code simply reads and writes ordinary references. Do not associate generational management with an API that developers call manually, or assume every reference assignment produces a separate GC event.

## 3. Progression: JEP 439 → JEP 474 → JEP 490

### 3.1. Java 21: Adding the Generational Option

JEP 439 introduced Generational ZGC in JDK 21 to address the cost of processing an unpartitioned heap. When reproducing **old behavior solely for research/migration**, historical documentation may mention:

```text
JDK 21 (historical syntax, DO NOT use on JDK 24+):
    -XX:+UseZGC -XX:+ZGenerational
    -XX:+UseZGC -XX:-ZGenerational
```

These flags are **not current best-practice instructions**. When running a program on modern JDKs, there is no need to "enable generational" by adding `+ZGenerational`.

### 3.2. Java 23: Generational Becomes the Default When Choosing ZGC

JEP 474 changed the default selection **within ZGC** to generational and marked non-generational as **deprecated for removal**. This milestone matters when comparing benchmarks before and after Java 23: both might pass `-XX:+UseZGC` while actually running **different modes**.

For most applications, generational handles workloads more efficiently. However, a small number of workloads whose object lifetimes **do not fit the "die young" hypothesis** may be affected differently. Therefore, one cannot claim generational always wins in every measurement.

### 3.3. Java 24: Officially Removing Non-Generational Mode (JEP 490)

JEP 490 **removed the non-generational mode implementation**, rather than merely changing the default and maintaining two code paths indefinitely. As a result:

- Only **one ZGC mode** remains to maintain and further optimize.
- Users no longer need or can use `ZGenerational` to toggle mode selection.
- Applications that previously opted into generational in Java 21/23 have a **simpler upgrade path with respect to GC selection**, though they still must verify configuration, logs, metrics, and performance on the target JDK.
- Pipelines still passing `-XX:-ZGenerational` **cannot ask a newer JVM to recreate the old mode**.

**This is not a change to the Java Memory Model, nor does it alter the semantics of `new`, `finalize`, `System.gc()`, or virtual threads in source code.** It changes HotSpot's heap management policy and implementation.

## 4. Enabling Generational ZGC on Modern JDKs

### 4.1. Minimal Startup

With **JDK 24+ supporting ZGC**:

```bash
java --version
java -XX:+UseZGC -Xlog:gc=info -version
```

The output typically contains:

```text
[...][info][gc] Using The Z Garbage Collector
openjdk version "..."
```

The key point is that **`-XX:+UseZGC` selects ZGC**, with no secondary flag to choose generational. Without `-XX:+UseZGC`, the JDK may select a different default collector, usually G1.

### 4.2. Inspecting Initialization Logs to Verify Behavior

```bash
java -XX:+UseZGC -Xlog:gc+init=info -version
```

On OpenJDK 25.0.1, the initialization output includes lines such as:

```text
GC Workers for Old Generation: ... (dynamic)
GC Workers for Young Generation: ... (dynamic)
```

Thread counts and log fields are **details of the running JVM**, depending on CPU, version, and workload; do not treat one machine's specific numbers as a universal baseline. These lines help illustrate that ZGC is managing two generations; primary evidence of proper configuration also includes the JDK version and collector selection.

On Windows PowerShell, the `java`/`-Xlog` commands are similar:

```powershell
java --version
java -XX:+UseZGC -Xlog:gc=info -version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

### 4.3. Do Not Keep Legacy `ZGenerational` Flags

Lines that **must be removed** from `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, startup scripts, container manifests, or launcher commands:

```text
-XX:+ZGenerational
-XX:-ZGenerational
```

Replace the collector selection part with:

```text
-XX:+UseZGC
```

**Behavior when encountering old flags depends on the version:** on OpenJDK 25.0.1, running with either `ZGenerational` variant still starts but warns:

```text
OpenJDK 64-Bit Server VM warning: Ignoring option ZGenerational; support was removed in 24.0
```

On newer JDKs, the flag may trigger **`Unrecognized VM option 'ZGenerational'`** and prevent the JVM from **starting**. Thus, saying "Java 24 removed the mode" **does not mean every JDK 24 build immediately refuses to parse the flag**. Even if a warning appears instead of an error, the flag must still be removed so the configuration no longer carries misleading semantics.

## 5. Sizing and Observing the Heap: `-Xmx`, `-Xms`, `SoftMaxHeapSize`

### 5.1. Leaving Headroom for Concurrent Collection

ZGC works concurrently with the application. While the GC is identifying and reclaiming dead memory, application threads **can still allocate more objects**. The heap must have enough room for:

- **Live set:** data kept alive by application roots.
- **Allocation headroom:** free space to absorb allocations while the GC has not yet finished.
- Other runtime/GC needs and workload fluctuations.

If `-Xmx` is too tight against the live set, the application may experience **allocation stalls**, lower throughput, or `OutOfMemoryError` depending on the situation. If set too high, memory/container usage and infrastructure costs can exceed budget.

**`-Xmx` is the maximum limit of the Java heap**, not the **RSS limit of the entire process**; thread stacks, native allocations, metaspace, code cache, and other off-heap memory still exist.

Example for an application using ZGC:

```bash
java -XX:+UseZGC -Xms256m -Xmx1g -jar app.jar
```

These numbers are configuration examples only, **not ready-made recommendations for every production service**.

### 5.2. Soft Limit `-XX:SoftMaxHeapSize`

ZGC supports `-XX:SoftMaxHeapSize` to set a target heap usage under normal conditions:

```bash
java -XX:+UseZGC -Xms256m -Xmx1g \
  -XX:SoftMaxHeapSize=768m -jar app.jar
```

- `-Xmx1g`: hard ceiling of the heap.
- `SoftMaxHeapSize=768m`: **soft target** for ZGC's heuristics, not a hard allocation block.
- When headroom is tight or stalls must be avoided, ZGC **can temporarily exceed the soft limit up to `-Xmx`**.

Do not mistakenly assume this configuration rejects allocations as soon as 768 MiB is crossed. Conversely, if RSS hits the container limit, simply raising `-Xmx` without accounting for native overhead can trigger an **OS-level OOM kill**.

### 5.3. Returning Unused Memory to the Operating System

According to Oracle JDK 24–27 documentation, ZGC is able by default to **uncommit** unused portions of the heap after a period of time. Options to know:

| Option | Meaning | When to Consider |
| --- | --- | --- |
| `-Xms` | Minimum/initial heap size | When controlling footprint and heap expansion cost |
| `-Xmx` | Maximum heap size | Primary tuning knob; must leave reasonable headroom |
| `-XX:SoftMaxHeapSize=...` | Soft heap usage target | When balancing footprint and latency |
| `-XX:-ZUncommit` | Disables returning unused heap to the OS | Only when latency/footprint trade-offs are measured |
| `-XX:ZUncommitDelay=...` | Wait time before memory becomes eligible for uncommit | Tune with footprint and workload variability data |
| `-XX:+AlwaysPreTouch` | Requests touching heap pages early at startup | Can reduce page faults after startup but increases startup cost |

**If `-Xms = -Xmx`, ZGC cannot shrink the heap below the minimum**, so the effect of returning heap memory to the OS is essentially disabled. Pairing that with `AlwaysPreTouch` can suit workloads extremely sensitive to page faults with ample RAM, but **is not a recommended default for memory-constrained environments**.

## 6. Java Example: Observing Minor/Major Collections Without Guessing Outcomes

The following test application creates many short-lived objects while retaining a small number in a `Deque`. The goal is to generate a workload with differing young/old characteristics and **read GC logs**, not to prove which generation every object is guaranteed to reside in.

Create `ZgcLoadDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class ZgcLoadDemo {
    private static volatile long checksumSink;

    public static void main(String[] args) {
        Deque<byte[]> retained = new ArrayDeque<>();
        long checksum = 0L;

        for (int round = 0; round < 400; round++) {
            // Most byte[] arrays live only for a single short iteration.
            for (int i = 0; i < 128; i++) {
                byte[] data = new byte[16 * 1024];
                data[0] = (byte) (round + i);
                checksum += data[0];

                // A small fraction is strongly retained and may survive across GCs.
                if ((i & 31) == 0) {
                    retained.addLast(data);
                }
            }

            // Cap live data to avoid unbounded memory growth.
            while (retained.size() > 1_024) {
                retained.removeFirst();
            }

            if (round % 80 == 0) {
                System.out.println(
                    "round=" + round + ", retained=" + retained.size()
                );
            }
        }

        checksumSink = checksum + retained.size();
        System.out.println("checksum=" + checksumSink);
    }
}
```

### 6.1. Running on Linux/macOS

```bash
java --version
java -XX:+UseZGC -Xms128m -Xmx256m \
  -Xlog:gc*=info \
  ZgcLoadDemo.java
```

### 6.2. Running on Windows PowerShell

```powershell
java --version
java -XX:+UseZGC -Xms128m -Xmx256m -Xlog:gc*=info ZgcLoadDemo.java
```

**Why use `java ZgcLoadDemo.java`?** This is the modern JDK source-file mode: Java compiles and runs the source file directly. The program uses no preview features or external libraries. If you prefer pre-compiling, you can run:

```bash
javac ZgcLoadDemo.java
java -XX:+UseZGC -Xms128m -Xmx256m -Xlog:gc*=info ZgcLoadDemo
```

### 6.3. How to Read the Output

Log lines **may** look like:

```text
[...][info][gc] Using The Z Garbage Collector
round=0, retained=4
[...][info][gc] GC(...) Minor Collection (Allocation Rate)
[...][info][gc] GC(...) Major Collection (...)
...
checksum=...
```

**This is an illustrative log format, not a fixed transcript.** The number of GC cycles, cycle types, causes, and log ordering depend on CPU, heap, JDK, and allocation rate. Some runs may show only minor collections, or fewer logs than expected; this does not prove generational mode is disabled.

Do not use the count of `Minor Collection` or `Major Collection` events as the sole measure of performance. Also examine **STW pause durations**, concurrent processing time, CPU usage, and stalls.

### 6.4. Writing Logs to a File and Using JFR

In a test environment, record logs:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
  -Xlog:gc*=info:file=zgc.log:time,uptime,level,tags \
  ZgcLoadDemo.java
```

To further analyze allocation and GC behavior with **Java Flight Recorder**:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
  -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
  ZgcLoadDemo.java
```

The `zgc.jfr` output can be analyzed with **JDK Mission Control** or an appropriate JFR tool. Run `profile` recordings and verbose logging in test environments to avoid uncontrolled overhead on production metrics.

## 7. Reading GC Logs Correctly: A Concurrent Cycle Is Not an STW Pause

ZGC is designed so that heavy work runs **concurrently**, without stopping all application threads for the entire GC cycle. A log showing `GC(...) Minor Collection (...) 0.100s` **does not mean the application was stop-the-world paused for 100 ms**.

When inspecting performance, separate clearly:

| Metric/Event | Question to Answer |
| --- | --- |
| `Using The Z Garbage Collector` | Did the application actually select ZGC? |
| `Minor Collection` | When was the young generation collected, and for what cause? |
| `Major Collection` | When did ZGC need to process both generations? |
| **Pause phases** | How long were application threads paused in each phase? |
| **Concurrent phases** | How long did GC work run alongside the application? |
| **Allocation stalls** | Did the application have to wait for GC to free memory due to insufficient headroom? |
| **Heap used / committed / live set** | Which heap space is actually in use, and which limits need adjustment? |
| **CPU, throughput, p99 latency** | How does the collector directly or indirectly affect the service? |

ZGC aims for **very short pauses**, but that goal must not be turned into a **hard SLA that "every pause is under 1 ms"** across all applications, OSes, loads, or builds. Disruption can be influenced by safepoints, OS scheduling, JNI, VM operations, and other factors beyond a single GC phase.

### 7.1. Useful Log Levels

To check available tags on the running JVM:

```bash
java -Xlog:help
```

A few examples:

```bash
# View only basic GC information
java -XX:+UseZGC -Xlog:gc=info -jar app.jar

# View GC tags at info level (potentially many more lines)
java -XX:+UseZGC -Xlog:gc*=info -jar app.jar

# In test environments: increase verbosity if needed
java -XX:+UseZGC -Xlog:gc*=debug -jar app.jar
```

**Do not assume** that every JDK prints identical phase names or data details. GC log formatting and algorithms change across JDK releases; parsers relying on fixed strings must be re-tested when upgrading.

### 7.2. Do Not Treat GC Logs as the Sole Cause of Latency

If an endpoint is slow while GC logs look "clean", also check:

- Blocking I/O, connection pools, database/HTTP services, DNS, TLS.
- CPU saturation, container quota limits, scheduler delays, and native memory pressure.
- Thread contention, JIT compilation, and class loading.
- Rapidly rising allocation rates causing ZGC to require more CPU, even when STW pauses remain short.

A low-pause collector cannot substitute for tuning slow dependencies or resolving application-side queuing.

## 8. Upgrade Procedure from JDK 17/21/23 to JDK 24+

### 8.1. Inventory Configurations First

Do not search for flags on only a single command line. Check:

- Service startup scripts on Linux/macOS/Windows.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and other environment variables read by the JVM launcher.
- Dockerfiles, Kubernetes Deployment/Helm values, CI/CD, systemd units, application servers.
- Build/test JVM arguments (Maven Surefire/Failsafe, Gradle test/jvmArgs, IDE run configurations).
- Operations documentation and internal configuration templates.

Specifically search for **`ZGenerational`** with both `+` and `-` signs. Do not leave these files unedited just because a `java -version` command succeeded: it may not reflect the actual production configuration.

### 8.2. Updating Configurations by Intent

| Old Intent or Configuration | Handling on JDK 24+ |
| --- | --- |
| Selecting ZGC with `-XX:+UseZGC -XX:+ZGenerational` | **`-XX:+UseZGC`**, remove redundant `+ZGenerational` |
| Attempting non-generational with `-XX:+UseZGC -XX:-ZGenerational` | **No longer supported**. Remove `-ZGenerational`; evaluate generational performance or choose another supported GC |
| Selecting ZGC with `-XX:+UseZGC` on JDK 23 | Keep ZGC selection, but re-benchmark when upgrading JDKs due to other runtime changes |
| No GC flag set, relying on HotSpot default | **Does not automatically switch to ZGC**; typically remains G1 |
| Previously assuming `Major Collection` always means STW Full GC | Update dashboards/operational knowledge; read concurrent and pause times separately |
| Setting heap size too tight against live set | Measure allocation headroom, tune `-Xmx` and `SoftMaxHeapSize` using data |

### 8.3. Beware of the JVM Temporarily Accepting Obsolete Flags

On **OpenJDK 25.0.1**, `-XX:±ZGenerational` was observed to be **ignored with a warning**, while the JVM still started. Later JDK releases can **reject the flag** and fail immediately before running the application. A successful test check is not merely exit code 0; inspect **stderr/warnings** and ensure **no legacy flags remain**.

In CI, you can enforce **no `ZGenerational` string** in managed JVM configurations (while reviewing exceptions for historical documentation). Do not use `-XX:+IgnoreUnrecognizedVMOptions` as an upgrade strategy because it can **mask typos or disappeared flags**.

## 9. Comparing ZGC with G1 and Making the Right Choice

**G1** and **ZGC** are both official GC options, but they make different trade-offs:

| Criterion | Generational ZGC | G1 |
| --- | --- | --- |
| Primary focus | **Minimizing STW pauses** via extensive concurrent work | Balancing throughput, pause goals, and heap efficiency |
| Generations | Young/old, self-tuning | Young/old, region-based heap |
| Selection flag | `-XX:+UseZGC` | `-XX:+UseG1GC` (often HotSpot's default) |
| Auxiliary GC CPU | Can require substantial concurrent CPU | Has its own STW and concurrent phases, different trade-offs |
| Heap headroom | Needs sufficient headroom while GC runs concurrently | Also needs appropriate heap, with different algorithms and costs |
| Decision criteria | p95/p99, stalls, throughput, CPU, and memory footprint | Same metric set on the same workload |

**Do not conclude that ZGC is always faster than G1**, or that G1 always uses less RAM. Measure using the **same JVM version, heap size, CPU limit, workload, traffic, and warm-up**. ZGC may be preferred for latency-sensitive services with adequate headroom/CPU; G1 is a strong choice for many server applications that do not require ultra-low pauses.

### 9.1. Fair Benchmarking

Example comparing the same application (heap values are illustrative only):

```bash
# Scenario A: Generational ZGC
java -XX:+UseZGC -Xms1g -Xmx2g -Xlog:gc*=info -jar app.jar

# Scenario B: G1
java -XX:+UseG1GC -Xms1g -Xmx2g -Xlog:gc*=info -jar app.jar
```

Run each case multiple times and separate **warm-up** from the measurement phase; track p50/p95/p99 endpoint latency, allocation rate, CPU, heap used/committed, GC pauses, and stall counts. **Do not compare solely by GC cycle count**, because collectors have different event structures.

## 10. Common Pitfalls

### "JDK 24 uses ZGC by default"

**False.** JEP 490 states that **when ZGC is selected**, only generational remains; it **does not** change the default collector from G1 to ZGC.

### "Adding `-XX:+ZGenerational` is the recommended way to enable ZGC"

**False.** On JDK 24+, use only `-XX:+UseZGC`. The `ZGenerational` flag is no longer an effective mode switch.

### "If `-XX:-ZGenerational` starts up, it is still running non-generational"

**False.** JDK 24/25 may print a warning and ignore it while still running **generational**; newer JDKs may reject the flag.

### "Generational ZGC makes every application faster"

**False.** It generally improves allocation-heavy workloads fitting the generational hypothesis, though certain specialized workloads may be impacted differently. JEP 490 also aims to **remove the old code path to reduce maintenance cost**, without guaranteeing speedups for every program.

### "A ZGC Major GC means the application pauses for the entire cycle"

**False.** ZGC performs most work concurrently. **Collection duration is different from pause duration**.

### "Setting `-XX:SoftMaxHeapSize` guarantees the heap never exceeds that limit"

**False.** It is a **soft limit**; the hard ceiling of the Java heap is `-Xmx`.

### "Small GC pauses prove the application cannot run out of memory"

**False.** Heap exhaustion, allocation stalls, native memory pressure, or OS OOM kills can still occur. Low latency does not replace capacity planning.

### "Generational ZGC requires developers to manage write barriers themselves"

**False.** The JVM/JIT handles barriers and cross-generational objects. No internal API or manual young/old partitioning code is needed.

## 11. Pre-Deployment Verification Checklist

### 11.1. Technical Checks

1. **Version:** record `java --version`, vendor, architecture, and OS; do not infer from project source code.
2. **Selected GC:** using production configuration, verify `-Xlog:gc=info` reports ZGC, not unintentionally G1.
3. **Obsolete flags:** audit for `ZGenerational`, warnings, and exit status. Remove both `+` and `-` variants.
4. **Correctness:** run regression/smoke tests on normal requests, caches, workers, and transactions.
5. **Headroom:** measure live set, allocation rate, heap used/committed, allocation stalls, and OOM behavior under high load.
6. **Latency:** separate application-wide p99 from **STW pause** and **concurrent cycle duration**.
7. **CPU/footprint:** measure CPU, RSS, non-heap, and GC workers in containers with production-like quotas.
8. **Comparison:** benchmark G1 vs. ZGC if choosing a collector; run long enough to observe steady state.
9. **Rollback:** prepare a deployment path back to a verified JDK/GC version, **never relying on the removed non-generational mode** as a rollback option on JDK 24+.

### 11.2. Sample Log Check and Expected Verification

```text
Command:
  java -XX:+UseZGC -Xlog:gc=info -version

Checks:
  [ ] JVM starts successfully
  [ ] Log reports "Using The Z Garbage Collector"
  [ ] No ZGenerational warnings
  [ ] Matches expected JDK version/vendor
  [ ] Production dashboards separate GC pauses and concurrent cycles
```

Do not hardcode `GC(0)`, minor/major collection counts, or pause times in test suites; they depend on runtime conditions. Tests should assert the **correctness contract** and evaluate performance only via statistically sound design thresholds.

## 12. Hands-On Exercises and Guided Answers

### Exercise 1 — Distinguishing the Three Phases

Explain the differences between JDK 21/JEP 439, JDK 23/JEP 474, and JDK 24/JEP 490. Why might `java -XX:+UseZGC` on JDK 22 not run the same mode as on JDK 24?

**Hint:** JDK 21 had opt-in generational; JDK 23 made generational default; JDK 24 removed non-generational.

### Exercise 2 — Fixing Startup Flags

Consider the legacy configuration:

```text
java -Xms512m -Xmx2g -XX:+UseZGC -XX:-ZGenerational -jar service.jar
```

Update it for JDK 25 and explain why the old mode cannot be retained.

**Answer:** keep `-Xms512m -Xmx2g -XX:+UseZGC` and **drop `-XX:-ZGenerational`**; to evaluate latency, benchmark a supported collector.

### Exercise 3 — Ignored Warning

On a JVM, `-XX:-ZGenerational` only emits `Ignoring option ...` and the process exit code is still 0. Can you conclude the application is using non-generational ZGC?

**Answer:** no; that mode has been removed. The flag is retained temporarily only for compatibility warnings and no longer changes behavior.

### Exercise 4 — SoftMax Is Not a Hard Cap

Given `-Xms512m -Xmx5g -XX:SoftMaxHeapSize=4g`. If an allocation spike occurs while ZGC is running, can the heap temporarily grow past 4 GiB?

**Answer:** yes, up to the `-Xmx5g` ceiling when the JVM needs to avoid stalls. Native memory must also be accounted for within the overall process limit.

### Exercise 5 — GC Logs and Latency

You see a minor collection lasting 140 ms while the dashboard reports GC pauses under 2 ms. Do the two numbers contradict each other?

**Hint:** no; 140 ms can be the **entire concurrent collection cycle**, not an STW pause. Check phase/pause logs, CPU, and endpoint latency.

### Exercise 6 — Designing a Benchmark

A REST service allocates many temporary DTOs and maintains a large cache. Design a comparison between G1 and ZGC with identical request load, `-Xmx`, CPU limit, and warm-up duration; list at least 5 metrics and one scenario where looking only at GC event counts leads to a wrong conclusion.

**Hint:** p99 latency, allocation stalls, throughput, CPU, live/committed heap, RSS, GC STW pauses. Different minor cycle counts across collectors do not imply corresponding differences in latency or cost.

## 13. Official Sources and Version Cross-References

- [OpenJDK — JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): the central Java 24 change removing non-generational mode.
- [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439): the young/old architecture introduced in Java 21.
- [OpenJDK — JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): generational default and non-generational deprecation in Java 23.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms non-generational ZGC was removed in Java 24.
- [Oracle JDK 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): guide to GC selection, heap, `SoftMaxHeapSize`, and uncommit.
- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html): confirms `ZGenerational` was removed and operational options remain valid.
- [Oracle JDK 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:+UseZGC` selection and GC switches in recent JDK releases.
- [Oracle JDK 24 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html): list of components removed upon upgrade.
- [Oracle Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): Java Flight Recorder analysis tool for GC/CPU/latency.

**Summary:** JEP 490 **does not introduce a new GC**, but **officially removes the old non-generational mode**, leaving ZGC on Java 24 and beyond as **generational-only**. Select ZGC with **`-XX:+UseZGC`**, remove all `±ZGenerational` flags from active configurations, leave sufficient **heap headroom** for concurrent collection, and verify with **GC logs, JFR, stalls, latency, CPU, and memory** instead of assuming pauses or throughput always improve.
