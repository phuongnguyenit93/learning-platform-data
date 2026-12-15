# JEP 404: Generational Shenandoah, an Experimental Feature in Java 24

## 1. Context and Still-Applicable Technology Status

**Shenandoah** is a HotSpot garbage collector (GC) aimed at **low application pause times** (*low pause time*). It performs most of its work, such as object marking and evacuation, **concurrently with application threads** (*mutators*). This makes GC pause times less directly dependent on heap size than a collector that must process most of the heap during stop-the-world (STW) pauses.

However, **Shenandoah originally operated primarily as a single-generation collector** (*single-generation*): during collection, it had to consider many objects across different ages. Meanwhile, in many Java applications, **most newly created objects are very short-lived**, such as JSON payloads, request DTOs, and temporary buffers. Distinguishing new objects from long-lived ones allows the GC to frequently process the **young generation** rather than always scanning the entire object set.

**JEP 404 — Generational Shenandoah (Experimental)** introduces a generational mode into JDK 24. This lesson belongs to the **Generational Shenandoah** chapter in the `JAVA_VERSION_JAVA24` module, and distinguishes the **experimental context of JDK 24** from how to configure the **product feature on current JDKs**, following the note to use only still-applicable knowledge.

### Status from JDK 24 to JDK 27 (updated 29/11/2026)

| JDK | JEP / status | Practical conclusion |
| --- | --- | --- |
| **JDK 24** | [JEP 404](https://openjdk.org/jeps/404) — **experimental generational mode** | Requires enabling `-XX:+UnlockExperimentalVMOptions` and selecting `-XX:ShenandoahGCMode=generational` alongside `-XX:+UseShenandoahGC`. |
| **JDK 25 LTS** | [JEP 521](https://openjdk.org/jeps/521) — generational mode becomes a **product feature** | No need to unlock experimental; still **opt-in**. |
| **JDK 26** | Continues to support **product** mode | Select `ShenandoahGCMode=generational` if you want to use it; check your JVM distribution. |
| **JDK 27** | Product feature remains available | Once Shenandoah is selected, the default is `ShenandoahGCMode=satb` (single-generation), **not yet generational by default**. |
| **JDK 28 (future as of writing)** | [JEP 535](https://openjdk.org/jeps/535) has been **targeted** to switch Shenandoah's default to generational | **Do not retroactively apply** planned JDK 28 changes to JDK 27 or 25. |

**Important note:** The Shenandoah collector itself **is not a new feature in JDK 24**; it is the *generational* mode that was introduced under JEP 404. **Generational Shenandoah is no longer experimental on JDK 25–27**, but choosing the collector and GC mode remains a purpose-driven JVM configuration. Do not write “Shenandoah is generational by default on JDK 27”, and do not treat JDK 24-style experimental unlock flags as a required recommendation on JDK 25+.

This is a **change in the HotSpot VM**, not a preview language/API feature. **Do not use `--enable-preview`** to enable generational GC.

### Lesson Objectives

After this lesson, you will be able to:

1. Explain the purpose of JEP 404, the weak generational hypothesis, and Shenandoah's concurrent characteristics.
2. Distinguish **single-generation SATB**, **Generational Shenandoah**, **G1**, and **ZGC** based on operational needs.
3. Describe **young/old**, **promotion**, **old-to-young references**, and **remembered sets**.
4. Configure the correct flags for **JDK 24 experimental** or **JDK 25–27 product**.
5. Write a small Java workload, read **GC logs** to confirm the actual collector/mode, and compare throughput, p95/p99 latency, and memory.
6. Recognize limitations: concurrent GC still has STW phases and can encounter **degenerated/full GC** under resource pressure.
7. Plan testing and JDK upgrades based on data rather than mechanically copying old Shenandoah flags.

## 2. Why Add Generations to a Concurrent Collector?

A common characteristic of Java workloads is the *weak generational hypothesis*: **most objects die young**, while a small portion live longer. For an HTTP request, for example:

- Temporary `byte[]` arrays and `StringBuilder` instances for JSON parsing may become garbage right after the request.
- Temporary DTOs, mapping lists, and intermediate objects typically live for a short time.
- Configuration, routing metadata, caches, and connection pools typically live longer.
- Some objects live long *because references to them are retained*, yet they may no longer be useful to business logic; that is a memory leak, not something GC can fix automatically.

If a collector always inspects both young and old objects, it may repeat work on many objects that are still alive. **Generational collection** focuses on collecting young objects first, taking advantage of their high early mortality rate, while managing long-lived objects separately.

```mermaid
flowchart LR
    A["Mutator creates objects"] --> B["Young generation"]
    B -->|"Die early"| C["Reclaimed in young GC"]
    B -->|"Survive multiple cycles / promotion criteria"| D["Old generation"]
    D -->|"No longer reachable"| E["Old / global collection"]
    F["Old object holds new reference"] --> G["Remembered set"]
    G --> B
```

In Generational Shenandoah:

- **Young generation** receives most newly created objects and is collected more frequently.
- **Old generation** holds long-lived objects or objects **promoted** after meeting the criteria.
- **Young collections** can process the young portion without having to re-mark all old objects.
- **Old-generation collection** is still needed to reclaim old objects that are no longer reachable.
- **Global collection** can process the entire heap when needed; generational does not mean only young GCs remain.
- Both generations are managed together within **a single Java heap**; they are not two separate processes.

**Do not assume that objects are promoted after an exact number N of GCs.** Promotion, region age, and tenuring criteria are determined by the implementation and ergonomics, and can vary by JDK and workload.

### 2.1. Comparison with Single-Generation Shenandoah

| Aspect | Traditional Shenandoah `satb` | Shenandoah `generational` |
| --- | --- | --- |
| Heap organization | No young/old split for collection under the same generational model | Organizes into **young** and **old** |
| Goal | Low-latency concurrent GC | Maintain low latency while improving **sustainable throughput**, handling allocation spikes, and memory efficiency |
| Collection cycles | Typically marks/collects over a broader scope | Has **young cycles**, **old cycles**, and global operations when needed |
| Tracking required | Heap reachability, reference updates | Adds **old-to-young references**, remembered sets, aging/promotion |
| Overhead | Shenandoah barrier/concurrent work | Adds metadata/inter-generational reference tracking, which may increase CPU/barrier work on some workloads |
| Default on JDK 27 after enabling Shenandoah | **`satb`** | Must set `-XX:ShenandoahGCMode=generational` |

**Generational mode is not guaranteed to be faster on every workload.** If most objects are very long-lived, the allocation rate is low, or barrier overhead is high, the benefit may be small or negative. For workloads with many short-lived objects, improvements are often worth considering, but only measuring on the target JDK and application can decide.

## 3. Underlying Mechanics: Concurrent Marking, Evacuation, and Pauses

Shenandoah is a *concurrent compacting garbage collector*: much of the work of marking live objects and moving objects/updating references is performed concurrently with Java threads. That **does not mean there is no STW at all**.

### 3.1. A Modeled GC Cycle

```text
Java application threads (mutators):  =======================================>

GC work:         | brief STW |---concurrent mark---| STW |--concurrent evac--|
                 |           |                     |     |                  |
                 +-----------+---------------------+-----+------------------+
                           (simplified model, not a fixed timeline)
```

GC implementations include additional preparation steps, collection-set selection, reference updates, and completion. Exact phase names and boundaries **depend on the JDK**. Key points to remember:

- **STW phases still exist**, though Shenandoah tries to keep them short.
- Much of the work runs **competing for CPU with the application**; total CPU usage may be higher than another collector on some loads.
- **Evacuation** moves live objects out of selected regions to reclaim/compact memory.
- **Read/write barriers** ensure Java threads and the GC observe valid objects/references when running concurrently.
- If the GC cannot maintain enough free space ahead of the allocation rate, it may fall back to **degenerated GC** or **full GC** with longer pauses.

Therefore, do not write “Shenandoah never pauses the application” or “pauses are always under 1 ms”. This is not an SLA contract. Pause figures must be based on **GC logs of the specific workload**.

### 3.2. SATB and Generational Are Not Two Different JVM Types

SATB stands for **Snapshot-at-the-Beginning**, a concurrent marking technique based on maintaining a logical snapshot. On JDK 27, `ShenandoahGCMode=satb` represents the **single-generation** mode. The `generational` mode **also uses SATB/concurrent GC**, while adding young/old organization and management.

In other words, **`satb` in the flag name does not mean generational mode does not use SATB**. The main difference here is **whether or not the generational collection machinery is used**.

## 4. Remembered Set: Why Must Young GC Care About References from Old?

Suppose a long-lived `CustomerCache` object resides in the **old generation**, and its `latest` field points to a newly created `RequestSummary` object in the **young generation**.

```java
final class CustomerCache {
    // A long-lived object can update a reference to a new object.
    private volatile RequestSummary latest;

    void update(RequestSummary summary) {
        latest = summary;
    }
}

record RequestSummary(long accountId, long timestamp) { }
```

The Java snippet above only illustrates the **reference graph**. The code does not know which objects belong to young or old; HotSpot decides that.

If a young GC only marks from thread roots and ignores the **old → young** edge, it could mistakenly reclaim `RequestSummary` even though the cache still points to it. The solution is a **remembered set**: tracking old regions that may contain references into young.

```mermaid
flowchart TB
    subgraph Old["Old generation"]
        O["CustomerCache / Holder"]
        R["Other old regions"]
    end
    subgraph Young["Young generation"]
        Y["New RequestSummary"]
        G["Other temporary objects"]
    end
    O -->|"old → young reference"| Y
    O -.->|"write barrier marks region/card"| M["Remembered set / card table"]
    M -.->|"young GC scans reference sources"| Y
    G -->|"no longer reachable"| F["Reclaimed"]
```

Important points:

1. When Java code writes a new reference from old to young, a **write barrier** helps record this relationship; the program does not have to call a special API.
2. The **card table / remembered set** avoids having young GC scan every old object on every cycle.
3. **The remembered set is not a memory leak**, though it has update and scan costs; workloads that constantly update old-to-young references may see higher barrier overhead.
4. The garbage collector must maintain correctness when references change concurrently with collection. Thus the algorithm involves more complex synchronization phases and metadata than single-generation mode.
5. **The card table does not record one entry per reference** in the sense of an exact list of Java references: it is a tracking structure organized by memory regions/card units managed by the runtime.

### 4.1. Young Collection, Promotion, and Old Collection

A possible lifecycle:

```text
new byte[4096]              -> allocated in young
    |
    +-- No longer reachable -> reclaimed by young GC
    |
    +-- Still reachable via app/caches -> survives
                      |
                      +-- Continues living / promotion criteria
                                          |
                                          v
                                       old generation
                                          |
                                          +-- Still in use -> remains live
                                          +-- No references left -> reclaimed by old/global GC
```

The GC can adjust young/old sizing in response to workload characteristics. This is **ergonomics**, not a fixed split ratio mandated by the Java Language Specification.

Do not assume that “when young is full, all young objects are copied to old”. Unreachable objects are reclaimed; only live objects meeting appropriate criteria are retained/promoted.

## 5. How to Enable It Correctly on Each JDK

### 5.1. Java 24: JEP 404 Is Experimental

With an **OpenJDK/HotSpot build that supports Shenandoah**, use:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     -jar app.jar
```

The `\` line continuation is for Linux/macOS shells. In PowerShell/CMD, use a single line:

```text
java -XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc*=info -jar app.jar
```

**JEP 404 is an experimental JVM feature**; experimental flags must be unlocked before passing `ShenandoahGCMode=generational`. Without `-XX:+UnlockExperimentalVMOptions`, a JDK 24 JVM may reject the option with a message stating that experimental options must be unlocked.

- `-XX:+UseShenandoahGC` selects Shenandoah as the collector.
- `-XX:ShenandoahGCMode=generational` requests **generational mode**.
- `-Xlog:gc*=info` logs GC diagnostics using **Unified Logging**.
- **`--enable-preview` is not needed**, because this is not a Java source-level preview feature.
- This is the **JDK 24 experimental-specific** syntax for studying/evaluating JEP 404; it is **not** advice to keep forever when upgrading the JDK.

### 5.2. Java 25 LTS, 26, and 27: JEP 521 Made It a Product Feature

Starting in JDK 25, the generational option became a **product feature**, so the syntax is simpler:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     -jar app.jar
```

If you want to compare against **single-generation** Shenandoah on the same JDK:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*=info \
     -jar app.jar
```

Through **JDK 27**, merely passing `-XX:+UseShenandoahGC` **does not establish that generational mode is selected**; `ShenandoahGCMode` still defaults to `satb`. Set the mode explicitly and inspect flags/logs.

**JEP 535** aims to switch Shenandoah's default to generational in **JDK 28**, which is **a release after JDK 27** at the time of writing. Do not apply JDK 28 guidance to current JDK 25/27 deployments.

### 5.3. Do Not Confuse “Shenandoah Default” with “JDK Default GC”

`-XX:+UseShenandoahGC` **selects a specific collector**. If no GC is specified, many modern HotSpot server configurations choose **G1** by default. Even if Shenandoah changes its default mode to generational in the future, that **does not mean every Java application will run Shenandoah by default**.

To verify which collector is actually running:

```bash
java -Xlog:gc=info -version
```

This command uses the **default collector of the running JVM itself**. To verify Shenandoah, run with the appropriate collector selection flags.

### 5.4. Watch Out for JDK Vendors

Not every Java runtime distribution or custom image is built with Shenandoah. Some builds omit the collector, do not support a particular mode, or exclude it on specific platforms. In that case, the JVM may report errors like **“Shenandoah GC is not supported”**, **“Unrecognized VM option”**, or fail to start.

**Do not try to fix this with `--add-modules` or Maven dependencies.** Shenandoah lives in the **HotSpot GC build**, not as an independent Java SE module or a JAR you can add to the classpath.

Check:

```bash
java -version
java -XX:+PrintFlagsFinal -version
```

On the actual JVM, check whether `UseShenandoahGC` and `ShenandoahGCMode` exist and what values they accept; try running `-Xlog:gc*=info`. Always test on the **exact vendor/build, architecture, OS, and container image** you will use in production.

## 6. Standalone Java Example Creating Many Short-Lived Objects and Retaining a Few Long-Lived Ones

This program **does not depend on Shenandoah internal APIs**. It runs on JDK 24+ regardless of whether the selected collector is G1, single-generation Shenandoah, or generational Shenandoah. The goal is only to generate **repeatable** allocation load, not a formal benchmark.

Save the file **`AllocationLifecycleDemo.java`** in your lab environment:

```java
public final class AllocationLifecycleDemo {
    // A relatively long-lived object can point to a recently created object.
    static final class Holder {
        byte[] value;

        Holder(byte[] initial) {
            this.value = initial;
        }
    }

    // Ensure the result and the last batch remain observable via static fields.
    private static volatile long checksum;
    private static volatile Object lastBatch;

    public static void main(String[] args) {
        int rounds = args.length > 0 ? Integer.parseInt(args[0]) : 72;
        if (rounds < 1 || rounds > 1000) {
            throw new IllegalArgumentException("rounds must be 1..1000");
        }

        // Holders remain referenced throughout the loop.
        // If the run is long enough, some may become old objects.
        Holder[] holders = new Holder[4096];
        for (int i = 0; i < holders.length; i++) {
            holders[i] = new Holder(new byte[512]);
        }

        long sum = 0;
        for (int round = 0; round < rounds; round++) {
            // 2048 * 4096 bytes ~ 8 MiB payload/round.
            byte[][] batch = new byte[2048][];

            for (int i = 0; i < batch.length; i++) {
                byte[] data = new byte[4096];
                data[0] = (byte) (round + i);
                batch[i] = data;
            }

            for (int i = 0; i < batch.length; i++) {
                sum += batch[i][0];

                // Long-lived Holders update references to the new batch.
                // Under generational GC, some writes become old -> young.
                if ((i & 511) == 0) {
                    holders[(round * 4 + (i >>> 9)) % holders.length]
                            .value = batch[i];
                }
            }

            lastBatch = batch;
        }

        checksum = sum;
        System.out.println("rounds=" + rounds);
        System.out.println("holders=" + holders.length);
        System.out.println("checksum=" + checksum);
        System.out.println("lastBatchLength="
                + ((byte[][]) lastBatch).length);
    }
}
```

Compile with the same JDK you will test on:

```bash
javac --release 24 AllocationLifecycleDemo.java
```

How to run on **JDK 25–27** with product generational mode built in:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     AllocationLifecycleDemo 72
```

Same workload on **JDK 24**, adding just the experimental unlock flag:

```bash
java -Xms256m -Xmx256m \
     -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     AllocationLifecycleDemo 72
```

### 6.1. Explaining the Workload and Its Limitations

- Each `batch` holds many new arrays; most become unreachable once execution moves to the next batch.
- `holders` and some `Holder.value` fields maintain longer reference paths, giving the GC a chance to observe **long-lived objects**.
- `Holder.value = batch[i]` simulates **old → young** updates when a holder has been promoted. **It is not possible to determine with certainty which objects are old or young from Java code alone**.
- `lastBatch` and `checksum` help prevent the JIT from treating all computations as dead code and keep the last batch observable.
- Array sizes, loop counts, and `-Xmx256m` are only chosen to create easily observable pressure; results depend on the JDK, CPU, and GC. On resource-constrained machines, reduce `rounds`, `-Xmx`, or the element counts in the example.
- **Do not call `System.gc()` to “force a young GC”** and then conclude expected phase counts. Explicit GC has different semantics and easily skews the test.
- The program prints only the checksum and statistics. **There is no fixed output for the number of young/old GCs, promotions, or pauses**; these numbers are chosen by the runtime.

Do not run this code on production systems under load; the allocations are intentionally crafted to evaluate the collector.

### 6.2. A GC Configuration Does Not Dictate Business Behavior

The `checksum` and `lastBatchLength` results must be **identical** across collectors for the same binary and input. If they differ, that indicates a program bug, an intentional configuration difference, or an anomaly to investigate—not a feature where “generational mode automatically allows different outputs”.

## 7. Confirming the Collector and Mode via Flags + GC Logs

The fact that the JVM **runs successfully** is not enough to prove it entered **Generational Shenandoah**. There are at least three possibilities:

1. Running **single-generation** Shenandoah because only `UseShenandoahGC` was added.
2. Running Generational Shenandoah as intended.
3. Running **another collector** due to the wrong script/JDK/config, or the JVM refusing startup (in some cases when no supported collector is available).

### 7.1. Verifying Mode on JDK 25–27

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal \
     -version
```

Look in the output for the lines mentioning **`UseShenandoahGC`** and **`ShenandoahGCMode`**. With generational selected, the mode flag must have the value `generational`, not `satb`. The output may also indicate that the value source was the command line.

On **JDK 24**, add `-XX:+UnlockExperimentalVMOptions` immediately before experimental flags.

### 7.2. Readable and Retainable Logs

For a practical workflow, enable Unified Logging:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*,gc+heap=debug,gc+ergo=debug:file=shenandoah-gen.log:time,uptime,level,tags \
     AllocationLifecycleDemo 72
```

This example is for **JDK 25+**. It writes GC logs to `shenandoah-gen.log`. **Exact event lines vary across JDK builds**; look for collector information, generational mode, young/old activity, concurrent marking/evacuation, pauses, and signs of degenerated/full GC.

You can also log to the console for a quick check:

```bash
java -Xms256m -Xmx256m \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*=info \
     AllocationLifecycleDemo 72
```

On Windows PowerShell, write the entire command on **one line** or use proper PowerShell line-continuation syntax; the `\` in Linux/macOS shell commands is not a PowerShell line continuation.

### 7.3. Recognizing Issues, Not Just Counting Pauses

| Log signal | Correct interpretation |
| --- | --- |
| GC init logs **Shenandoah** and mode `generational` | The JVM selected the configured collector and mode. |
| GC init logs Shenandoah but `ShenandoahGCMode=satb` | Running **single-generation** Shenandoah. |
| **Young generation** events | Confirms the workload triggered young collections; counts depend on heap and allocation rate. |
| **Old/global** activity | Old generation also needed collection, or the whole heap required processing. |
| **Concurrent mark / evacuation** | GC work occurred while the application kept running; not all of it is STW. |
| **Degenerated / Full GC** | Sign of pressure or insufficient headroom during concurrent cycles; inspect pauses and causes in detail. |
| No GC events seen in the demo | Load may be too light or the JVM did not need a collection yet; do not conclude “the collector is off”. |
| High p99 despite small GC pauses | May be due to CPU saturation, locks, I/O, scheduling, or concurrent GC work; deeper profiling is needed. |

**Do not parse logs using rigid strings like `[GC(123)] young 2.35 ms`** unless tied to a specific JDK build. Unified Logging formats and event names change across versions. Save log files together with **java -version**, flags, and workload metadata when analyzing.

### 7.4. Using `jcmd` to Inspect the Live Runtime

For a running Java application, `jcmd` can inspect VM flags and the command line:

```bash
jcmd <PID> VM.flags
jcmd <PID> VM.command_line
```

Replace `<PID>` with the process ID. In containers/Kubernetes, attach tools and PID namespaces may be restricted. **Checking `java -version` on a dev machine does not replace verifying the production JVM**.

## 8. Distinguishing Generational Shenandoah from G1 and ZGC

Do not pick a collector just because its name includes the word **generational**.

| Collector | General characteristics | When worth testing |
| --- | --- | --- |
| **G1** | Region-based generational collector, default on many HotSpot servers; has STW phases and pause-target tuning mechanisms. | Reasonable baseline for most services when there is no evidence needing another collector. |
| **Shenandoah `satb`** | Single-generation low-pause concurrent collection. | Baseline comparison when already using Shenandoah long-term and evaluating the value of generational mode. |
| **Generational Shenandoah** | Low-pause concurrent + young/old to reduce work on old objects and handle allocation-heavy workloads. | Services needing good latency under allocation spikes that can accept measured CPU/concurrent barrier overhead. |
| **ZGC on JDK 24+** | Low-latency collector; **generational ZGC** is the maintained implementation on JDK 24+ after removing non-generational ZGC (JEP 490). | Comparison when very short pauses are the priority and the JVM vendor includes ZGC. |

**Do not make a universal ranking like “Shenandoah is faster than G1/ZGC”.** Throughput, CPU consumption, p95/p99 latency, resident memory, and GC pauses all depend on workload, CPU, heap, container limits, and JDK version.

### 8.1. Do Not Confuse Generational Shenandoah with Generational ZGC

The two collectors are **different** implementations with their own flags:

- Generational Shenandoah: `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`.
- ZGC on JDK 24+: `-XX:+UseZGC` (do not use the historical `-XX:+ZGenerational` flag to configure Shenandoah).

As of JDK 24, **non-generational ZGC was removed** under JEP 490. Old articles mentioning `-XX:-ZGenerational` should not be used for GC comparisons on modern JDKs.

## 9. Meaningful Benchmarking: Optimizing Latency, Throughput, and Headroom

A collector should be chosen based on **product goals**, not just how often “Concurrent GC” appears in logs.

### 9.1. Define Metrics Before Comparing

| Metric | How to measure and why |
| --- | --- |
| **Throughput** | Requests/s, messages/s, or operations/s over a representative load window. |
| **p50 / p95 / p99 / p99.9 latency** | Evaluate tail latency; record errors/timeouts and coordinated load generation. |
| **GC pause distribution** | Total STW time, max pause, degenerated/full GC events. |
| **Allocation rate** | MB/s or bytes/operation, one of the key drivers of young GC pressure. |
| **Live set / heap occupancy** | Reachable bytes after GC, remaining headroom during sudden load spikes. |
| **RSS / committed memory** | RAM cost at container/host level; not identical to `-Xmx` or live heap metrics. |
| **CPU utilization** | Mutator CPU vs concurrent GC CPU; avoid optimizing pauses at the cost of CPU saturation. |
| **GC cycles** | Counts of young, old/global, degenerated/full cycles and logged causes. |
| **CPU throttling / cgroup memory pressure** | Prevents misattributing tail latency to GC when the container is actually resource-throttled. |

### 9.2. Testing Three Configurations on the Same JDK

Suppose the application is packaged in `app.jar` and uses **JDK 25+** with Shenandoah:

**A — G1 baseline:**

```bash
java -Xms1g -Xmx1g \
     -XX:+UseG1GC \
     -Xlog:gc*:file=g1.log:time,uptime,level,tags \
     -jar app.jar
```

**B — Single-generation Shenandoah:**

```bash
java -Xms1g -Xmx1g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xlog:gc*:file=shen-satb.log:time,uptime,level,tags \
     -jar app.jar
```

**C — Generational Shenandoah:**

```bash
java -Xms1g -Xmx1g \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc*:file=shen-gen.log:time,uptime,level,tags \
     -jar app.jar
```

**These commands illustrate Linux/macOS shells**. `1g` is only an example assumption for comparison; it is not a universal recommended heap size. If the application needs more to run safely, pick an `-Xmx` suited to the cgroup and production conditions.

Execution steps:

1. Fix the **same JDK build, vendor, CPU architecture, JAR, workload, and input**.
2. Fix **`-Xms`, `-Xmx`**, and cgroup/CPU limits for the initial comparison runs.
3. **Warm up** sufficiently so the application reaches steady state and comparable JIT compilation.
4. Run **steady**, **burst/spike**, and **soak** loads; record throughput, errors, and tail latency.
5. Interleave run order to reduce bias from CPU thermals, page cache, downstream services, and noisy neighbors.
6. Collect GC logs, JFR/CPU profiles, and container metrics; **do not rely solely on `System.gc()` or GC cycle counts** for conclusions.
7. Set acceptance thresholds for p99, throughput, CPU, and RAM; do not automatically assume the mode with more young cycles is “better”.

### 9.3. Explaining Seemingly Contradictory Results

- **Short GC pauses but high request p99:** requests may be waiting on I/O, DB, locks, or CPU; concurrent GC may consume CPU alongside application tasks.
- **Generational has more GC cycles yet higher throughput:** young collections can be cheaper per cycle and avoid rescanning old; cycle count alone does not define performance.
- **Generational uses more CPU but less RAM:** this may be a good tradeoff if CPU headroom exists, or unsuitable under strict CPU cost SLAs.
- **An allocation demo shows very different results from production:** object lifetimes, thread counts, cache behavior, and allocation profiles differ.
- **G1 wins on a workload:** entirely possible; G1 is well-optimized for many scenarios and is not a misconfiguration.
- **Shenandoah hits degenerated/full GC:** low pause time is a **goal under appropriate resource and load conditions**, not a guarantee when the heap is near exhaustion.

## 10. Cautious Tuning: Headroom, Adaptive Heuristics, and Resources

### 10.1. Start with Default Ergonomics

On **JDK 27**, the `java` documentation lists `ShenandoahGCHeuristics=adaptive` as the **supported choice** when `ShenandoahGCMode=generational`. Therefore:

- **Do not copy `-XX:ShenandoahGCHeuristics=static`/`compact` from single-generation Shenandoah guides** and apply them to generational mode.
- Do not force legacy young/old tuning flags such as `-Xmn`, `NewRatio`, or `InitialTenuringThreshold` without verifying the target JDK contract and real data.
- Use the **minimal set of flags** so the system is easier to upgrade across JDKs; each flag should only be added when there is a measured problem and corresponding verification.
- Do not take JDK 24 experimental results as a baseline to carry a set of “mandatory” flags into JDK 27.

### 10.2. Leave Headroom for Concurrent Work

Shenandoah needs enough space in the heap to **keep allocating** while the GC marks and moves objects. If the allocation rate spikes and the heap is too tight, the collector can run out of evacuation space, leading to **degenerated/full GC**.

Practical steps:

1. Monitor **used heap, allocation rate, and live set** under both normal and spike loads.
2. Size **`-Xmx` and the container memory limit** with room for JVM native memory, threads/stacks, JIT code, metadata, direct buffers, and other memory consumers.
3. Avoid concluding “smaller heap means faster GC”. Lowering `-Xmx` too far can increase pressure and GC frequency.
4. Watch GC logs for **to-space exhaustion**, allocation failure, degenerated/full GC, and long pauses.
5. Only adjust specialized knobs after checking the JDK manpage, Shenandoah documentation, and measuring results on your workload.

**GC cannot cure a memory leak.** If reachable objects grow endlessly due to an unbounded cache or misheld global reference, generational mode cannot automatically reclaim them. Analyze heap dumps and retained sizes in a controlled environment.

## 11. Production Rollout and JDK Upgrade Testing

A system upgrading from JDK 24 to **JDK 25 LTS** or from 25 to **JDK 27** should treat GC as an important infrastructure configuration, not just a minor flag.

### 11.1. Safe Change Process

1. **Verify vendor/JDK support:** choose a HotSpot build with Shenandoah and generational mode support on the target OS/architecture. Oracle, OpenJDK community, Red Hat, Temurin, Corretto, and container runtimes may differ in build/support policies.
2. **Record baseline:** JVM version, flags, GC mode, `-Xmx`, `-Xms`, cgroup limits, throughput/p99, GC logs, and pre-change error rates.
3. **Update flags per JDK:** JDK 24 requires `UnlockExperimentalVMOptions`; JDK 25–27 do not need it for Generational Shenandoah. Do not assume generational mode is the default just because the JDK is newer.
4. **Run integration tests:** verify business flows, serialization, concurrent structures, virtual threads, JNI/foreign calls, latency/error budgets, and shutdown.
5. **Run A/B load tests:** G1, Shenandoah `satb`, and generational on the same JDK and workload; confirm the right mode in logs.
6. **Canary rollout:** expand rollout percentage only when p99, throughput, RSS, CPU, and GC errors are within acceptable bounds.
7. **Post-deploy observation:** track degenerated/full GC, allocation failures, restarts, cgroup OOMs, and downstream metrics.
8. **Explicit rollback:** revert to a collector/mode already measured as safe if a regression occurs; keep sufficient logs for root-cause analysis.
9. **Controlled JDK upgrades:** the same flag can behave differently across JDKs; do not use JDK 24 experimental performance to commit to JDK 27 targets.
10. **Prepare for JDK 28:** JEP 535 plans to flip Shenandoah's default; once that release ships, re-verify the new default. On JDK 27 and earlier, continue specifying `generational` explicitly if that is required.

### 11.2. GC Logs in Containers and CI

If the application runs in Kubernetes:

- CPU/memory **`resources.requests/limits`** must accommodate the allocation rate and the CPU needed by concurrent GC.
- Send GC logs to collected stdout/stderr or write to files with proper rotation to avoid filling the filesystem.
- In a containerized JVM, `-Xmx` is the **heap upper bound**, not the entire process memory limit. Heap + native memory + direct buffers + metaspace + thread stacks can push RSS past the cgroup limit.
- Avoid running GC experiments directly on production pods with sensitive data or RAM exhaustion risks.
- Always verify `java -version` and `-Xlog:gc` in the actual runtime image; tag names and log content can vary across JDKs.

**Do not pool virtual threads to reduce GC**; if a workload allocates too many objects, optimize the allocation profile, object retention, controlled buffer reuse, and external resource bounds. Virtual threads themselves are a scheduling model, not a replacement for memory design.

## 12. Common Mistakes and Symptoms

| Symptom / misconception | Cause | How to handle |
| --- | --- | --- |
| “JEP 404 is still experimental on JDK 27.” | Confusing JDK 24 status with newer JDKs. | **JEP 521 promoted it to product starting in JDK 25**; no experimental unlock needed. |
| “Enabling Shenandoah defaults to generational on JDK 27.” | `ShenandoahGCMode` still defaults to `satb`. | Pass `-XX:ShenandoahGCMode=generational` and verify. |
| “Shenandoah is Java's default collector.” | Confusing the chosen collector with a mode inside that collector. | Check `-Xlog:gc=info`, set `UseShenandoahGC` explicitly. |
| JVM reports unknown `ShenandoahGCMode` or Shenandoah not supported. | JDK build/OS/GC support varies. | Check vendor, `java -version`, `PrintFlagsFinal`, and a distribution with Shenandoah. |
| JDK 24 reports “experimental option ... must be enabled”. | Missing `UnlockExperimentalVMOptions`. | Enable that flag before the generational mode flag on JDK 24. |
| Using `--enable-preview` has no effect on GC. | `--enable-preview` is for Java preview API/language features, not GC. | Use HotSpot flags as shown in Section 5. |
| Using `ShenandoahGCHeuristics=static` with generational mode is rejected. | On JDK 27 generational mode only supports `adaptive`. | Keep default `adaptive`; do not copy single-gen heuristics. |
| GC log shows only SATB activity or no young/old. | Generational may not be enabled or workload did not trigger those cycles. | Check mode via `PrintFlagsFinal`; increase workload in a test environment. |
| **Degenerated/full GC** occurs with large pauses. | Insufficient heap headroom, allocation too fast, or live set too large. | Read GC logs, check allocation/live set, adjust heap/load before tuning obscure flags. |
| Higher CPU after enabling generational. | Concurrent tracing/barriers/remembered-set overhead or CPU contention. | Compare throughput/tail latency under the same CPU budget; profile GC vs mutator work. |
| RSS does not drop even though heap GC improves. | Committed heap, native buffers, metaspace/cgroups make RSS differ from used heap. | Measure RSS, live heap bytes, and native memory separately. |
| Poor p99 despite very short GC pauses. | Latency may stem from DB, network, scheduler, OS throttling, or concurrent GC work. | Correlate request tracing, CPU/JFR, and GC logs. |
| Memory leak still happens. | Roots/references still keep objects reachable. | Heap dump, path-to-GC-roots, fix cache/reference lifetimes. |
| Upgrading to JDK 28 changes default vs JDK 27. | JEP 535 targets changing the default in a future release. | Specify the desired collector/mode explicitly, verify on the new JDK before rollout. |

## 13. Self-Check Exercises and Practical Measurement Guide

1. Describe why the **weak generational hypothesis** allows young GC to avoid scanning the entire old generation in every cycle.
2. Draw `old Holder → young RequestSummary` and explain how the write barrier and remembered set prevent reachable young objects from being collected.
3. Run `AllocationLifecycleDemo` on **JDK 24** with the experimental flag, then on **JDK 25+** without the unlock flag. Record the JVM startup output and mode value.
4. On **JDK 27**, test `-XX:+UseShenandoahGC` alone and with `-XX:ShenandoahGCMode=generational`. Compare `satb` vs `generational` in `PrintFlagsFinal`.
5. Enable `-Xlog:gc*` and note concurrent phases, young/old, pauses, and degenerated/full (if any), without guessing a fixed GC count.
6. Run an A/B test of **G1, Shenandoah SATB, Generational Shenandoah** with the same JDK, `-Xms`/`-Xmx`, and workload; report throughput, p95/p99, CPU, RSS, and GC pauses.
7. Change `rounds` from 8 to 72 and 144. Explain why allocation rate can alter GC scheduling while the business checksum must remain exact.
8. Create a class holding many long-lived references and repeatedly updating them to point to new objects; observe allocation/GC pressure. Do not draw conclusions just from seeing a single “Young GC” line in the log.
9. Try `-XX:ShenandoahGCHeuristics=static` with generational on JDK 27 in a **test environment**; explain why this mode is not recommended when the docs only support `adaptive`.
10. Design a canary checklist to upgrade a service from JDK 24 to JDK 25 LTS: which flags to remove, which logs to keep, which metrics to compare, and how to roll back.
11. Identify at least three situations of high p99 **not directly related to STW GC** and name the corresponding observability tools.
12. Review JEP 535's plan for JDK 28 and explain why you cannot apply the conclusion “generational is the default” to JDK 27 as of the article date.

## 14. Official Sources and Takeaways

- [OpenJDK JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): **JDK 24** design source, targeting low pauses and generational GC.
- [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): **JDK 25** promotes generational mode from experimental to product.
- [OpenJDK JEP 535 — Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): targets future **JDK 28**; not the default state of JDK 27.
- [Oracle JDK 24 — `java` command: advanced GC options](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): how to run the collector and diagnose the JVM on JDK 24.
- [Oracle JDK 25 — `java` command: Shenandoah GC options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): runtime options after generational mode became a product feature.
- [Oracle JDK 27 — `java` command: `ShenandoahGCMode`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): default `satb`, `generational` mode, and `adaptive` heuristics restriction.
- [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): confirms JEP 521 as product.
- [Red Hat Build of OpenJDK 25 — Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): examples of JDK 25 product flags and comparison with JDK 24 experimental.
- [OpenJDK Shenandoah GC Wiki](https://wiki.openjdk.org/display/shenandoah/Main): Shenandoah architecture, diagnostics, and version-specific notes; check update dates since some pages discuss legacy single-generation mode.
- [Oracle JDK 27 — `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): verifying flags and command line in a live process.
- [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): avoids confusing legacy ZGC flags when comparing collectors in Java 24+.

**Key takeaway:** **JEP 404** introduced **Generational Shenandoah** in **JDK 24 as experimental**, leveraging young/old generations to improve efficiency on workloads where most objects die early while still aiming for **low-pause concurrent GC**. **JEP 521** made this mode a **product feature starting in JDK 25**, so `UnlockExperimentalVMOptions` is not needed on JDK 25–27. However, through **JDK 27, Shenandoah still defaults to `ShenandoahGCMode=satb`**, so to use generational mode you must explicitly choose `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`. **JEP 535** plans to change the default in **JDK 28**, which is not the current default. Choose your GC based on **GC logs, p95/p99, throughput, CPU, RSS, headroom, and A/B testing**, not on feature names or promises that concurrent GC will never have long pauses.
