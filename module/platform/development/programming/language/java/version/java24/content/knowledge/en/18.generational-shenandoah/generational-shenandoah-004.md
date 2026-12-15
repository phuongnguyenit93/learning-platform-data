# Enabling -XX:+UseShenandoahGC and -XX:ShenandoahGCMode=generational When Supported by Your Distribution

> **Chapter:** Generational Shenandoah — **JAVA_VERSION_JAVA24**. This hands-on lesson guides you through identifying a HotSpot build that supports Shenandoah, enabling **Generational Shenandoah** with two VM options, verifying the selected mode via logs/VM flags, and evaluating impact on real workloads. This is part of testing and upgrading to newer JDKs, alongside Stream Gatherers, the Class-File API, virtual threads, AOT, and Java 24 security capabilities.

**Updated through November 2026:** **JDK 24: JEP 404 — Generational Shenandoah (Experimental)**, requiring `-XX:+UnlockExperimentalVMOptions`; **JDK 25: JEP 521 — Generational Shenandoah** became a **product feature**, requiring no experimental unlock. **JDK 26–27** continue to support this mode according to the `java` documentation, but enabling `-XX:+UseShenandoahGC` alone still **defaults to `satb` (single-generation)** rather than automatically choosing `generational`. **JEP 535**, targeted to JDK 28, proposes changing the default; **do not apply that future default to JDK 27**. Additionally, **not every JDK distribution bundles Shenandoah**: always verify the runtime before launching.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish single-generation Shenandoah from Generational Shenandoah and explain why **young/old** regions can improve collection of short-lived objects.
2. Identify your JDK version and vendor, test **`-XX:+UseShenandoahGC`**, and detect unsupported builds.
3. Use the correct flags for **JDK 24 experimental** and **JDK 25–27 product**; avoid confusing them with ZGC modes or `--enable-preview`.
4. Verify **both collector and mode** via `-XX:+PrintFlagsFinal`, `-Xlog:gc`, and GC startup/cycle logs; do not rely solely on exit code.
5. Understand the roles of `ShenandoahGCMode=generational`, `satb` mode, and `ShenandoahGCHeuristics=adaptive`, and avoid applying incompatible heuristics.
6. Run an example allocating many short-lived objects and a small set of long-lived objects, then inspect GC logs/JFR.
7. Design an A/B experiment covering GC pauses, throughput, CPU, heap/RSS, and **degenerated/full GC** occurrences.
8. State conditions for adopting Generational Shenandoah in production, rollback plans, and risks when changing JDKs/distributions.

**Prerequisites:** Basic understanding of the JVM heap and garbage collection; a supported JDK 24+ or JDK 25 LTS build that **includes Shenandoah in its HotSpot build**. Plain Java examples require only `javac` and `java`. No external libraries outside the JDK are required.

## 2. Why Is a Generational Mode Needed for Shenandoah?

**Shenandoah** is a garbage collector aimed at **low pauses**, performing much of its object marking and evacuation concurrently with application threads (*mutators*). Collection may still involve brief application pauses; “concurrent GC” **does not mean zero pause**.

In **single-generation** mode (traditional `satb`), Shenandoah considers a broader managed object set whenever a collection cycle is needed. In most Java applications, many objects are created and die quickly while a smaller set lives long; repeatedly processing long-lived objects causes the GC to perform unnecessary work.

**Generational Shenandoah** logically divides the heap into:

- **Young generation:** Where new objects are allocated, most with short lifetimes.
- **Old generation:** Where long-lived objects are managed after *promotion* or per collector strategy.
- **Cross-generation references:** The GC must track references from old objects to young objects to ensure live objects are not mistakenly reclaimed. Barriers and remembered-set mechanisms serve that purpose.

~~~mermaid
flowchart TD
    A["Application allocates objects"] --> B["Young generation"]
    B --> C{"Object survives GC cycles?"}
    C -->|"No"| D["Reclaimed in young"]
    C -->|"Yes, per age/load policy"| E["Promoted to old"]
    E --> F["Old generation"]
    F --> G["Old/global cycles when needed"]
    H["Old → Young references"] --> I["Barrier / remembered set"]
    I --> B
~~~

This diagram illustrates **generational principles**, not the exact allocation, promotion, barrier, or collection scheduling algorithms in every JDK. Generational Shenandoah still inherits Shenandoah's goal of doing most work **concurrently**.

### Expected Benefits and Tradeoffs

| Aspect | Single-generation (`satb`) | Generational (`generational`) |
|---|---|---|
| Heap view | No logical young/old split for prioritized reclamation | Frequently focuses on young, manages old separately |
| Workloads with many short-lived objects | May scan/process more data than necessary | Potential to reclaim short-lived garbage with less work |
| Throughput, allocation headroom | Depends on workload and GC policy | May improve, **not guaranteed** |
| GC barriers and remembered sets | Barrier profile specific to `satb` | Adds work to track cross-generation interactions |
| Old-generation pressure | Collects under a single-generation model | Requires managing promotion/old cycles; old pressure can arise |
| Operational complexity | Fewer generation distinctions | Requires monitoring young/old and their interactions |

**Do not assume generational is always faster**: workloads retaining many long-lived objects, heavy old→young reference graphs, overly tight heaps, or limited CPU can yield different results.

## 3. Feature Status Across Exact Java Versions

A major addition in JDK 24 was **JEP 404: Generational Shenandoah (Experimental)**. In **JDK 25**, **JEP 521** promoted it to a JVM **product feature**; since then, `UnlockExperimentalVMOptions` is no longer required to select generational mode.

| JDK | Generational Shenandoah status | Required flags if HotSpot build supports it |
|---|---|---|
| **24** | **Experimental — JEP 404** | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **25** | **Product feature — JEP 521** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **26** | Product feature remains available | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **27** | Product feature remains available; `satb` is still Shenandoah's **default mode** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **28** (future relative to writing) | **JEP 535** aims to switch default to generational | **Do not use this assumption when configuring JDK 24–27** |

**Two different kinds of “default”:**

1. **JVM's default garbage collector:** A standard HotSpot JDK commonly selects G1 when no GC flag is specified; rules can depend on version and environment.
2. **Default mode inside Shenandoah:** When `UseShenandoahGC` **is** enabled on **JDK 24–27** without specifying a mode, the JDK 27 `java` manual describes the default as `satb`.

Do not pass `-XX:+UseZGC` and expect `ShenandoahGCMode` to take effect: **ZGC is a different collector** with its own history of moving to generational mode (JEP 490 removed non-generational ZGC in JDK 24). Also do not use `--enable-preview` for this GC: it is a **VM feature**, not a Java language preview.

## 4. Checking Whether Your JDK Distribution Includes Shenandoah

Seeing version **Java 25** or **Java 27** is not enough to conclude the build includes Shenandoah. Shenandoah is included in many OpenJDK-based distributions, while **Oracle JDK and Oracle OpenJDK builds have historically not bundled this collector**. Examples of vendors with supported builds include **Red Hat build of OpenJDK** and many **Eclipse Temurin, Amazon Corretto, and Azul Zulu** builds; even so, check the **exact OS, architecture, build, and container image**.

### Step 1 — Confirm Which JVM Is Actually Running

~~~shell
java --version
java -XshowSettings:properties -version
javac --version
~~~

In the output, note `java.vendor`, `java.version`, `java.vm.name`, and `os.arch`. On Windows, also verify that `PATH`/`JAVA_HOME` does not point to a different JRE/JDK than the one used for building.

### Step 2 — Test the Collector Flag First

~~~shell
java -XX:+UseShenandoahGC -Xlog:gc=info -version
~~~

**When supported by the build:** the JVM starts and logs confirmation of the selected collector. **When unsupported:** the JVM may return errors such as **Shenandoah GC is not supported in this VM** or **Unrecognized VM option**, then exit non-zero. Exact messages vary by vendor/build.

**Note:** A build might recognize a flag name while **not having the collector compiled into the runtime**. Therefore, merely grepping the flag name in `PrintFlagsFinal` **is not enough** to confirm support; an actual startup test remains essential.

### Step 3 — Test Generational Mode per Version

**Running on JDK 24:**

~~~shell
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc=info \
     -version
~~~

**Running on JDK 25–27:**

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc=info \
     -version
~~~

The `\` line continuation in examples is **Bash** syntax. In **Windows PowerShell/CMD**, write on **one line**:

~~~powershell
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc=info -version
~~~

On JDK 24/PowerShell, add `-XX:+UnlockExperimentalVMOptions` right after `java`.

**Goal:** Confirm that the combination of collector **and mode** is accepted by the JVM. Running `-version` tests startup only; it **does not allocate enough** to demonstrate real young/old cycles. The next section uses an allocating program.

### Why Might It Fail Even When Flags Look Right?

- You are using a build without Shenandoah compiled in.
- The architecture/OS or runtime image lacks collector support.
- Java 24 is missing `UnlockExperimentalVMOptions`.
- A misspelled mode value, such as `Generational` or `generation` instead of `generational`.
- Conflicting GC options (such as `-XX:+UseG1GC`/`-XX:+UseZGC` already set in `JAVA_TOOL_OPTIONS` or another script).
- The container image uses a different Java build than local, or a version lacking generational mode.

If unsupported, **do not force flags via scripts and ignore the exit code**. Choose a suitable vendor-supported JDK build or keep a working, tested collector.

## 5. Meaning of the Three Key Options

~~~text
-XX:+UseShenandoahGC
-XX:ShenandoahGCMode=generational
-XX:+UnlockExperimentalVMOptions    (required only on JDK 24)
~~~

| Option | Role | Operational notes |
|---|---|---|
| `-XX:+UseShenandoahGC` | Selects the **Shenandoah collector** | If the build does not support it, the JVM may fail to start. |
| `-XX:ShenandoahGCMode=generational` | Selects Shenandoah's **generational mode** | Omitting this on JDK 24–27 defaults the mode to `satb`. |
| `-XX:+UnlockExperimentalVMOptions` | Unlocks experimental VM options | Required for generational mode on **JDK 24**; unnecessary on JDK 25+ due to JEP 521. |
| `-Xms256m -Xmx256m` | Fixes initial/max heap in testing | Example only; not an optimal production heap size. |
| `-Xlog:gc*=info` | Logs GC activities | Logs are needed to verify and analyze cycles/pauses. |
| `-XX:ShenandoahGCHeuristics=adaptive` | Default heuristic policy | With `generational`, **only `adaptive` is supported** per the Java 27 manual. |

### What Is `satb`?

`satb` stands for **snapshot-at-the-beginning**, a method for marking live objects while the application runs. Under `ShenandoahGCMode=satb`, Shenandoah operates in a **single-generation** model. Generational mode still uses concurrent marking concepts, while adding **young/old** generations and mechanisms ensuring cross-generation references are seen accurately.

**What not to do:** Do not try single-generation Shenandoah settings like `-XX:ShenandoahGCHeuristics=static` or `compact` when `generational` is selected; the JDK 27 `java` manual explicitly states **only `adaptive` is valid**. On older versions, vendor documentation may differ, so always verify flags before running in production.

## 6. Writing a Workload to Verify Young/Old Collection

A program that continuously allocates new objects while retaining only a small fraction long-term helps highlight the purpose of generational GC. We need to **keep results used** so the JIT does not eliminate allocations, and **avoid forcing `System.gc()`** which makes the test differ from natural workloads.

Create **`ShenandoahWorkload.java`**:

~~~java
public class ShenandoahWorkload {

    // Prevent the JIT from treating the entire result as dead code.
    private static volatile long resultSink;

    public static void main(String[] args) {
        int waves = args.length > 0 ? Integer.parseInt(args[0]) : 60;
        int objectsPerWave = args.length > 1
                ? Integer.parseInt(args[1]) : 12_000;
        if (waves <= 0 || objectsPerWave <= 0) {
            throw new IllegalArgumentException("Arguments must be positive");
        }

        // Retain a pool of objects across multiple allocation waves.
        byte[][] survivors = new byte[2_048][];
        long checksum = 0;
        int saved = 0;

        for (int wave = 0; wave < waves; wave++) {
            for (int i = 0; i < objectsPerWave; i++) {
                byte[] block = new byte[2_048];
                block[0] = (byte) (wave + i);
                block[block.length - 1] = (byte) (wave - i);

                checksum += block[0] + block[block.length - 1];

                // Roughly 1/128 objects live longer than the rest.
                if ((i & 127) == 0) {
                    survivors[saved % survivors.length] = block;
                    saved++;
                }
            }

            if (wave % 10 == 0) {
                System.out.println("wave=" + wave
                        + " checksum=" + checksum);
            }
        }

        // Use the surviving array after the load finishes.
        for (byte[] block : survivors) {
            if (block != null) {
                checksum += block[0] + block[block.length - 1];
            }
        }
        resultSink = checksum;
        System.out.println("DONE waves=" + waves
                + " retainedSlots=" + survivors.length
                + " result=" + resultSink);
    }
}
~~~

With default arguments, the program **allocates approximately** `60 × 12_000 × 2_048` array payload bytes over the entire run—nearly **1.4 GiB total requested capacity over time**, **not** 1.4 GiB of simultaneously live objects. Object headers and alignment make actual total allocation even larger. A tiny fraction of arrays remain referenced via `survivors`; most become reclaimable once unreferenced.

**Important point:** GC cycle counts and log formats **are not fixed**: they vary with CPU, heap size, JIT, collector heuristics, container limits, and execution speed. Do not fabricate fake GC output; instead describe clearly what to look for.

Compile using any Java 21+ JDK:

~~~shell
javac ShenandoahWorkload.java
~~~

## 7. Running Generational Shenandoah and Recording GC Logs

### 7.1. JDK 24 Configuration (Experimental)

~~~shell
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-gen24.log:time,uptime,level,tags \
     ShenandoahWorkload
~~~

On Windows, put the entire command on **one line**. Choose a working directory where you have permission to create `gc-gen24.log`.

### 7.2. JDK 25–27 Configuration (Product)

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-gen.log:time,uptime,level,tags \
     ShenandoahWorkload
~~~

If you want log rotation for longer load tests, replace `-Xlog` with:

~~~text
-Xlog:gc*:file=gc-gen.log:time,uptime,level,tags:filecount=5,filesize=20m
~~~

Set `-Xlog:gc*=info` or more detailed tags while investigating; **do not leave debug/trace enabled indefinitely** in production because log volume and I/O can be significant.

### 7.3. Checking Whether Collector and Mode Were Accepted and Active

After running the program, look in the GC log for:

- Evidence the JVM started with **Shenandoah**.
- Appearance of **young/generational cycles** or corresponding cycle labels for your JDK build.
- **Concurrent** phases and short pauses.
- Pre-/post-collection heap occupancy, and any low-headroom warnings, **degenerated**, or **full GC** events if they occurred.

Exact log lines vary by version and vendor. **Do not treat a single line containing “Using Shenandoah” as sufficient proof that generational mode is active.**

To inspect flag values on the JVM itself:

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal -version
~~~

On JDK 24, add `-XX:+UnlockExperimentalVMOptions`. In the output, locate `UseShenandoahGC` and `ShenandoahGCMode`; combine this with the startup log to confirm. Flag names/types may display differently depending on build.

For a running service when you have its PID, you can use diagnostic tools:

~~~shell
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> VM.command_line
~~~

`<PID>` is the **actual process ID**; do not enter `<`/`>` literally in the terminal. Some commands depend on attach permissions or JDK configuration; if attach is unavailable, rely on startup GC logs and metrics.

## 8. Accurately Comparing Generational Shenandoah Against satb and G1

To evaluate the new mode, place **three configurations** side by side on the **same JDK/build** (if all three are supported by the build):

| Test | Collector/mode flags | Purpose |
|---|---|---|
| **G1** | `-XX:+UseG1GC` | Baseline using a widely deployed collector |
| **Single-generation Shenandoah** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | Isolate the effect of changing **collector** from changing **mode** |
| **Generational Shenandoah** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Evaluate **generational mode** on the same collector |

On **JDK 24**, add `-XX:+UnlockExperimentalVMOptions` for the generational configuration; traditional `satb` mode is not part of JEP 404 experimental flags. On JDK 25+, no unlock is required. Keep `-Xms`/`-Xmx`, CPU quota, GC logging, and program inputs identical; **do not tweak multiple GC flags at once**.

Example comparison commands on JDK 25–27:

~~~shell
java -XX:+UseG1GC \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-g1.log:time,uptime,level,tags \
     ShenandoahWorkload

java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=satb \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-satb.log:time,uptime,level,tags \
     ShenandoahWorkload

java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -Xlog:gc*:file=gc-gen.log:time,uptime,level,tags \
     ShenandoahWorkload
~~~

All three must print `DONE...` and the **same checksum**. If one configuration fails—for example with `OutOfMemoryError` or an unrecognized flag—do not include its early exit time in the comparison table.

### Why Not Measure the Three Across Three Different JDKs?

JDK 24/25/26/27 change compilers, GC implementations, runtime ergonomics, and much more. Testing G1 on JDK 24, satb on JDK 25, and generational on JDK 27 **cannot isolate** the effect of Shenandoah's generational mode. Measure on the **same JDK first**, then run cross-version upgrade tests independently, tagging each result set with its exact JVM version.

## 9. What to Measure and How to Read It

A **GC pause** is the interval during which application threads are paused for a GC step. A **concurrent phase** consumes CPU while the application keeps running. A collector that lowers pauses while adding substantial CPU overhead can reduce overall throughput.

| Metric | How to observe | Goal |
|---|---|---|
| **GC pause median, p95, p99, max** | GC logs or JFR, with enough samples | Measure latency impact |
| **Application throughput** | Requests/s, jobs/s, or transactions/s | Ensure pause optimization does not harm throughput |
| **Allocation rate** | JFR, profiling, application counters | Identify object allocation pressure |
| **Live set/old occupancy** | GC heap logs, JFR, `jcmd GC.heap_info` | Check pressure in the old generation |
| **Young/old cycle counts** | Shenandoah logs | Understand which regions are being reclaimed |
| **Degenerated / Full GC** | GC phase logs and fallback events | Detect when the collector loses concurrent progress |
| **GC CPU time** | JFR/OS CPU metrics, GC thread measurements | Detect CPU cost paid to reduce pauses |
| **RSS/container memory** | OS/container metrics | Not identical to `-Xmx` |
| **End-to-end p95/p99 latency** | Application load test | Evaluate what users actually experience |

**Do not claim fixed percentages of throughput gain or pause reduction** without measuring. Short-term averages can hide rare but very expensive Full GCs; always inspect distributions and extreme values.

### When You See “degenerated” or “full”

In Shenandoah, a concurrent cycle may **fail to keep up** with the allocation rate or lack evacuation space. The JVM may transition to **degenerated** (attempting to finish the work under a pause) or a heavier **Full GC** depending on the situation. This is a **signal to investigate**:

- Heap is too close to the live-set size.
- Application experiences allocation spikes faster than GC can keep up.
- CPU quota is too low for the amount of concurrent GC work.
- Retained/promoted object volume increased.
- Native memory/container limit or pressure outside the Java heap.

Do not assume “enabling generational is enough” to fix it; you may need to **increase `-Xmx` headroom**, reduce allocations/retention, or tune the workload. Any heap size change should be measured in a separate experiment.

## 10. JFR and Thread Metrics When Running a Service

You can record JFR during a service test run, for example:

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx256m \
     -XX:StartFlightRecording=filename=shenandoah.jfr,dumponexit=true,settings=profile \
     -jar your-app.jar
~~~

On JDK 24, include the experimental flag as shown in Section 7. Here `your-app.jar` is **your own application**, not a file created in this lesson; substitute your actual artifact. JFR writes the file on JVM exit as configured; for long-running services, use `jcmd <PID> JFR.start`/`JFR.dump` for bounded recordings.

Inspect the recording:

~~~shell
jfr summary shenandoah.jfr
jfr print --events jdk.GarbageCollection shenandoah.jfr
~~~

`jdk.GarbageCollection` provides summary information on GC events; detailed events and tag names can depend on the JDK and collector. Open the JFR file in JDK Mission Control or an appropriate analysis tool to view **GC pauses, heap occupancy, allocations, and CPU** together.

**Separate observation overhead:** Run diagnostic passes with detailed logging/JFR first; when benchmarking throughput/latency, keep identical instrumentation across comparison runs or measure separately so observation overhead does not skew results.

## 11. Heuristics: Use Only Adaptive with Generational

Many older Shenandoah guides use:

~~~text
-XX:ShenandoahGCHeuristics=static
-XX:ShenandoahGCHeuristics=compact
~~~

Those values are heuristics for different Shenandoah modes/generations and are **not recommended configurations for Generational Shenandoah on JDK 25–27**. According to the JDK 27 `java` documentation, when `ShenandoahGCMode=generational`, **only `adaptive` is supported**. Since `adaptive` is already the default, the safest approach is to **omit the heuristic flag** unless you have a specific measurement need.

~~~shell
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:ShenandoahGCHeuristics=adaptive \
     -Xmx512m -jar your-app.jar
~~~

The snippet above illustrates a valid value; **there is no need** to pass `ShenandoahGCHeuristics=adaptive` if using the default.

**Order of priority for changes:**

1. Confirm the build supports the collector.
2. Explicitly choose the mode.
3. Measure with an appropriate heap configuration and **default heuristics**.
4. Analyze GC logs, headroom shortfalls, promotions, and p95/p99.
5. Only adjust VM options documented for your exact JDK/build, changing one variable at a time.

Certain internal `Shenandoah*` flags used in experimental or downstream builds may be renamed, change defaults, or be removed. Do not copy a set of flags verbatim from JDK 21/23 into JDK 27 without checking `-XX:+PrintFlagsFinal` and vendor docs.

## 12. Comparing with ZGC and Avoiding Version Confusion

Generational Shenandoah **is not** Generational ZGC. Both collectors prioritize low pauses, but have distinct algorithms/tradeoffs and configuration lifecycles.

| Collector | Flag on appropriate JDKs | Notes |
|---|---|---|
| G1 | `-XX:+UseG1GC` | Widely used collector with generational GC and multiple brief pause phases. |
| ZGC (JDK 24+) | `-XX:+UseZGC` | JEP 490 **removed non-generational mode** starting in JDK 24; do not pass legacy `-XX:+ZGenerational`. |
| Single-generation Shenandoah (JDK 24–27) | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | `satb` mode is still documented as the default in JDK 27. |
| **Generational Shenandoah** | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Experimental in 24, product from 25; requires a build with Shenandoah. |

There is no **single best collector for all workloads**. If your application meets p95/p99 latency and throughput targets with default G1, there is no need to switch just because a newer collector exists. When low pauses on large heaps are the priority, test Shenandoah and ZGC under the **same application load** with predefined environment, sizing, and metrics.

## 13. Safe Deployment in CI/CD and Containers

### 13.1. Preflight Is Mandatory

A deployment pipeline should record:

- `java --version` and `java -XshowSettings:properties -version` to capture build/vendor.
- Final effective JVM flags **after accounting for** `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, container entrypoints, and Helm manifests.
- Smoke-test startup results with **both `UseShenandoahGC` and `ShenandoahGCMode=generational`**.
- Log confirmation that collector and mode were accepted by the JVM.
- JAR/container image version, heap size, CPU, and memory limits.

**Only when preflight succeeds** should you enable it in staging or production. If the collector is absent, the pipeline should fail clearly or use a pre-planned fallback (such as G1)—**never silently add new flags and ignore JVM startup failures**.

### 13.2. Separating Configuration by JDK

A conceptual configuration template for deployment scripts:

~~~text
Java 24 + Shenandoah-supported build:
  -XX:+UnlockExperimentalVMOptions
  -XX:+UseShenandoahGC
  -XX:ShenandoahGCMode=generational

Java 25 / 26 / 27 + Shenandoah-supported build:
  -XX:+UseShenandoahGC
  -XX:ShenandoahGCMode=generational

Unsupported build:
  Do not attach Shenandoah flags; keep the selected collector,
  or switch to a JDK distribution verified to support it.
~~~

This is an **operational pattern**, not an executable shell script. If using Java 25 LTS, pick updates with vendor support and security patches; JDK 24 is a non-LTS release and **experimental mode is not a preferred configuration for long-term operations**.

### 13.3. A/B Measurement in Staging

~~~mermaid
flowchart TD
    A["Check vendor, JVM build, flags"] --> B{"Has Shenandoah?"}
    B -->|"No"| C["Use supported collector / pick another build"]
    B -->|"Yes"| D["Run G1 baseline"]
    D --> E["Run Shenandoah satb"]
    E --> F["Run Generational Shenandoah"]
    F --> G["Compare output, throughput, p95/p99,<br/>GC pauses, RSS, CPU, fallback"]
    G --> H{"Meets acceptance criteria?"}
    H -->|"No"| I["Keep baseline; analyze logs"]
    H -->|"Yes"| J["Canary → monitor → expand"]
~~~

**Do not mix multiple JVM versions simultaneously:** Keep the JDK fixed when comparing modes. When evaluating a JDK 24 → 25 upgrade, create a separate experiment because JEP 521 and other HotSpot changes can affect results.

### 13.4. Rollback

If p99 latency increases, GC CPU spikes, frequent degenerated/full GCs appear, or OOMs occur:

- Roll back to the tested **JVM version + configuration pair**.
- If keeping Shenandoah, try switching back to `-XX:ShenandoahGCMode=satb` on JDK 24–27 after verifying compatibility.
- Or return to G1 / your baseline collector.
- Preserve GC logs and metrics from the trial run for root-cause analysis rather than blindly increasing heap size.

**Future note:** JEP 535 aims in JDK 28 to make generational Shenandoah's default and prepare to deprecate non-generational mode. Thus **do not rely on `satb` as an indefinite rollback option**; re-evaluate when migrating to JDK 28+ once that release ships.

## 14. Troubleshooting Table

| Symptom | Common cause | Resolution |
|---|---|---|
| `Shenandoah GC is not supported in this VM` | JDK build/OS/architecture does not include Shenandoah | Pick a verified distribution; check version/architecture. |
| `Unrecognized VM option 'UseShenandoahGC'` | Flag absent in build or non-HotSpot runtime | Check `java --version`, `java.vm.name`, try another build. |
| `experimental options not unlocked` (JDK 24) | Missing `-XX:+UnlockExperimentalVMOptions` | Add before `-XX:ShenandoahGCMode=generational`. |
| JVM starts, but logs show only `satb` | Only `UseShenandoahGC` enabled, mode flag missing | Specify `-XX:ShenandoahGCMode=generational`. |
| Running `-version` shows no Young GC lines | `-version` does not allocate a sufficient workload | Run an allocating program with GC logging; inspect flags. |
| `ShenandoahGCHeuristics=static` rejected | Generational supports only `adaptive` | Remove heuristic flag or use `adaptive`. |
| VM reports multiple collectors selected | `UseG1GC`/`UseZGC` present in env or another script | Standardize launch options; choose only one collector. |
| Low pauses, yet throughput drops | Concurrent GC/barriers consume CPU | Measure GC CPU, app CPU, allocation rate; consider sizing/another collector. |
| Logs show Degenerated/Full GC | Lack of heap headroom, allocation spikes, promotion pressure | Analyze logs, increase headroom cautiously, reduce retention/allocations. |
| High RSS despite fixed `-Xmx` | Native memory, metaspace, stacks, code cache, committed memory | Measure full process/container memory; do not treat `-Xmx` as an RSS cap. |
| Container fails to start after image change | New image uses a vendor JDK without the collector | Add a collector smoke test in CI on the exact runtime image. |
| Benchmark results swing widely across runs | Workload noise, JIT warm-up, OS/CPU quota, GC log I/O | Repeat enough runs, keep conditions identical, report median/P95/p99. |

## 15. Hands-On Exercises

1. **Real-world check:** Run `java --version`, then test `-XX:+UseShenandoahGC -Xlog:gc=info -version`. Record the exact JVM and support result rather than guessing from vendor name.
2. **JDK 24 flags:** Write the command enabling generational mode with `-XX:+UnlockExperimentalVMOptions` and explain why JDK 25 does not need this flag.
3. **Distinguishing satb/generational:** Enable only `UseShenandoahGC` on a supported JDK 27 build. Why is this command insufficient to prove generational mode is running?
4. **Checking via VM flags:** Use `-XX:+PrintFlagsFinal` to locate collector/mode and cross-check against the GC initialization log.
5. **Load and GC:** Run `ShenandoahWorkload` with `-Xms256m -Xmx256m` and inspect the GC log. Categorize lines relating to young/concurrent/old and any fallback events.
6. **Fair A/B:** On the same JDK and workload, measure G1, Shenandoah satb, and generational. Explain why comparing across different heap sizes is invalid.
7. **Heuristics:** Try `ShenandoahGCHeuristics=static` with generational in a **test** environment, record the error (if any), and restore default `adaptive`.
8. **Evaluating p99:** Suppose generational raises throughput slightly while significantly increasing p99 latency. Make a decision grounded in SLA rather than claiming “generational is always better”.
9. **Supportability:** A production image uses Oracle JDK without Shenandoah, while laptops use Red Hat OpenJDK. Write a checklist ensuring CI and production cannot silently run different collectors.
10. **JDK upgrades:** Explain JEP 404 in Java 24, JEP 521 in Java 25, and why JEP 535 (targeting Java 28) does **not** alter JDK 27's default.

**Completion criteria:** You know how to **verify that the collector actually exists**, enable **Generational Shenandoah** properly per version, and **verify mode/performance** on a workload—without confusing JDK 24 experimental status with JDK 25 product status or future planned defaults.

## 16. References

1. OpenJDK, [JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) — JDK 24; rationale, young/old model, and experimental status.
2. OpenJDK, [JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — promoted to a product feature starting in JDK 25; mode still selected explicitly.
3. OpenJDK, [JEP 535: Shenandoah GC — Generational Mode by Default](https://openjdk.org/jeps/535) — **default change targeted for JDK 28**, not the status of JDK 24–27.
4. Oracle, [`java` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, and `ShenandoahGCHeuristics=adaptive` options.
5. Oracle, [`java` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — HotSpot options for the release integrating JEP 521.
6. Red Hat, [Release Notes for Red Hat Build of OpenJDK 25](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features) — confirms JDK 24 requires experimental unlock and JDK 25 supports Generational Shenandoah.
7. OpenJDK Wiki, [Shenandoah GC](https://wiki.openjdk.org/display/shenandoah/Main) — collector details and **vendor/distribution bundling status**.
8. Oracle, [`jcmd` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.flags`, `GC.heap_info`, and diagnostic commands.
9. Oracle, [`java` Unified Logging — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework) — `-Xlog:gc*` and log rotation options.
10. Oracle, [Java Flight Recorder — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — `jfr summary` and `jfr print` tools for collector diagnostics.

> **Conclusion:** On **distributions with Shenandoah**, JDK 24 uses **`UnlockExperimentalVMOptions + UseShenandoahGC + ShenandoahGCMode=generational`**; JDK 25–27 use the **last two flags**. If the collector is unsupported, do not force the configuration. Before deploying to production, confirm the **exact mode**, run A/B comparisons on the same JDK/heap, and evaluate p95/p99, throughput, GC CPU, young/old cycles, and **degenerated/full GC** risks.
