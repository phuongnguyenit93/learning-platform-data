# Shenandoah: Selecting `-XX:+UseShenandoahGC` in Environments That Actually Support It

> **Java 15 and modern JDK context:** Shenandoah is a garbage collector (GC) targeting **short GC pauses**, executing much of its collection and object relocation concurrently with application threads. **JEP 379 made Shenandoah a production feature in OpenJDK 15**. The primary startup flag remains **`-XX:+UseShenandoahGC`**, yet **not every distribution, build, OS, or CPU architecture bundles/supports Shenandoah**. The right operational practice is to **verify the exact runtime being deployed**, enable the collector with that flag, confirm via GC startup logs, and then benchmark. In OpenJDK JDK 25–27 builds that include Shenandoah, **SATB (single-generation) remains the default mode**, while **Generational Shenandoah is a separate choice** via `-XX:ShenandoahGCMode=generational`; do not confuse this with ZGC defaults.

## 1. Practical takeaway upfront

Once an image/runtime is confirmed to support Shenandoah, a starting configuration is:

~~~bash
java -XX:+UseShenandoahGC -Xms256m -Xmx2g -Xlog:gc=info -jar app.jar
~~~

- `-XX:+UseShenandoahGC`: instructs HotSpot to select **Shenandoah**.
- `-Xms256m`: configured initial/minimum heap size.
- `-Xmx2g`: cap on the **Java heap**, not the cap on total process RAM.
- `-Xlog:gc=info`: enables logging to observe the collector and GC events.
- `app.jar` is an illustrative filename; replace with your application's actual JAR.

**Mandatory condition:** the command is valid only when the JVM binary was **built with and can run Shenandoah** on the host. If the JVM reports unsupported, that is a **JDK distribution/platform** issue to resolve, not a Java syntax error. Never silently drop the flag and claim Shenandoah is still in use.

On a supporting OpenJDK **JDK 25–27** build, if you want **Generational Shenandoah** instead of the SATB default:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms256m -Xmx2g -Xlog:gc=info -jar app.jar
~~~

Starting in **JDK 25, Generational Shenandoah became a product feature** via JEP 521; `-XX:+UnlockExperimentalVMOptions` is unnecessary simply to select this mode on a compatible build. **Do not mechanically apply that mode flag to Java 15 or JDK 17**, where mainline lacked Generational Shenandoah.

**Do not infer:** `-XX:+UseShenandoahGC` automatically enables generational mode on JDK 25/26/27; per OpenJDK / Oracle JDK 27 man pages, `ShenandoahGCMode` still defaults to `satb` in builds with the collector.

## 2. What is Shenandoah and how does its goal differ from G1?

In a Java application, objects no longer reachable from GC roots become eligible for reclamation. Shenandoah is a **concurrent compacting collector**: it strives to perform most marking, object relocation, and reference updating **while Java threads keep running**. That is why it targets **short pause latencies even with large heaps**.

Conceptual diagram:

~~~text
          Java application threads
                  |
                  | create / access objects
                  v
          Java heap (regions)
                  |
           Shenandoah cycle
       +----------+-----------+
       |                      |
  Concurrent work        Brief pauses
  - marking              - coordination
  - evacuation           - certain GC phases
  - reference updates
       |                      |
       +----------+-----------+
                  |
             reclaim regions
~~~

This is a **mental diagram**, not an exact phase sequence for every mode/version. Exact mechanisms, barriers, and phase names evolve across collector implementations.

**Accurate points:**

- Shenandoah prioritizes **low pause latency**.
- Most GC work can run concurrently with application threads.
- Certain stages still require **safepoints/stop-the-world**.
- Under heap pressure or when GC falls behind allocation, **degenerated/full GC fallbacks** may occur, increasing pause durations.
- Concurrent work and barriers incur **CPU/memory overhead**.
- There is no general guarantee that enabling Shenandoah always boosts throughput or keeps every pause below 1 ms.

**Compared to G1:** G1 is a generational, region-based collector with pause-targeted stop phases; it is typically the default across many HotSpot setups. Shenandoah moves more steps concurrently to optimize pause latency. Which performs better depends on latency SLAs, allocation rate, live set, CPU quota, and memory footprint.

## 3. From Java 15 to today: know the right version milestones

| Version | Shenandoah role | Current interpretation |
| --- | --- | --- |
| Java 12–14 | Initial/experimental phase in mainline | Historical context only; do not use old experimental flags as production defaults |
| **Java 15** | **JEP 379: Shenandoah becomes a product feature** | `-XX:+UseShenandoahGC` is the primary flag name; the runtime must still include the collector |
| JDK 17 LTS | Shenandoah used in supporting OpenJDK builds | Verify vendor/platform; lacks mainline generational mode of JDK 25 |
| JDK 21 LTS | Supported by multiple vendors, possibly with varying backports | Do not infer mode/flag sets from version numbers alone if vendors backported changes |
| JDK 24 | **JEP 404: Generational Shenandoah in experimental state** | A developmental milestone; do not treat experimental configurations as general guides |
| **JDK 25 LTS** | **JEP 521: Generational Shenandoah becomes a product feature** | `-XX:ShenandoahGCMode=generational` can be chosen if the collector is packaged |
| JDK 26/27 | In supporting builds, `ShenandoahGCMode=satb` remains default per `java` command docs | Generational mode is opt-in; inspect logs/flags of the exact build |
| Future releases | Mechanisms/defaults may continue changing | Consult release notes/man pages of the actual runtime; do not guess |

A collector being a **production feature** does not mean **every JDK provider must ship it**. Shenandoah is a HotSpot/OpenJDK feature that may be **excluded at build time** or lack support on a given CPU architecture.

### Do not confuse with ZGC

ZGC also targets low latency, yet followed a different mode trajectory: ZGC removed non-generational mode in JDK 24, whereas **Shenandoah in JDK 25–27 still documents both SATB and generational in supporting builds**. Therefore:

~~~text
UseShenandoahGC == true        -> Shenandoah collector selected
ShenandoahGCMode=satb          -> single-generation SATB
ShenandoahGCMode=generational  -> generational (JDK 25+ mainline)
~~~

Do not apply the “Generational ZGC is default” rule to Shenandoah. Read the collector name, mode value, and version separately.

## 4. Why must you verify the JDK distribution?

“Java 25” or “Java 27” refers only to the **Java platform feature version**, not a guarantee that all build-time HotSpot features match.

In practice, OpenJDK distributions like **Red Hat build of OpenJDK** document Shenandoah as an included collector; other images, including some Oracle JDK builds, may **omit Shenandoah**.

Differences to examine:

1. **JVM implementation:** HotSpot or another runtime; `-XX:...` is not part of the Java Language Specification.
2. **JDK vendor/distribution:** Oracle JDK, Temurin, Red Hat OpenJDK, Corretto, Liberica, Zulu, etc., and the exact deployed build/tag.
3. **Build options:** Was the collector compiled into the JVM?
4. **OS and architecture:** Does HotSpot have complete platform/barrier support for Shenandoah?
5. **Version/patch updates:** Modes/flags may change; vendors may ship different backports.
6. **Container base image:** An `eclipse-temurin:25` tag does not guarantee all other tags or slim images include the exact same options.

Never answer via a static “vendor X always has / vendor Y never has” table across all years and platforms. **An actual startup probe** on the target image/host is authoritative.

### Initial probe commands

~~~bash
java -version
java -XX:+UseShenandoahGC -version
~~~

The first command identifies the invoked runtime. The second requests startup with Shenandoah. If it exits with **exit code 0** and prints the expected version, the JVM accepted the flag in that setup; you should still enable logging in the next probe to verify the collector actively runs and check which mode was chosen:

~~~bash
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
~~~

If the JVM lacks support, errors may resemble “Option -XX:+UseShenandoahGC not supported”, “Unrecognized VM option…”, or vendor/build-specific initialization refusals. **Do not write scripts matching an exact fixed error sentence**: check non-zero exit status and inspect diagnostic logs appropriately.

### Probe in the actual deployment environment

Testing on a laptop is insufficient when production runs a different JDK. Probe:

- Inside the Docker image with the **exact digest/tag** slated for deployment.
- On real Kubernetes/host nodes where CPU architecture may differ.
- Under the exact container/service account and cgroup restrictions.
- With the final startup arguments injected via Helm/systemd/`JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`.
- In CI across each supported architecture group.

## 5. A fail-fast workflow before running the application

When a product requirement **mandates Shenandoah**, do not catch the failure and silently drop `-XX:+UseShenandoahGC` to run the default collector while still claiming “Shenandoah enabled.”

Workflow:

~~~text
1. Select a supported JDK image/vendor/version.
2. Probe java -XX:+UseShenandoahGC -version.
3. If the probe fails:
       FAIL DEPLOYMENT or select a supporting image per policy.
4. If the probe passes:
       Probe -Xlog:gc+init=info; confirm collector/mode.
5. Test actual Xms/Xmx and real memory/CPU limits.
6. Run smoke tests and workload tests.
7. Deploy with monitoring and rollback.
~~~

On POSIX-compatible Linux shells:

~~~bash
if java -XX:+UseShenandoahGC -version >/dev/null 2>&1; then
  echo "Shenandoah option accepted by this JVM"
else
  echo "Shenandoah unsupported by this JVM" >&2
  exit 1
fi
~~~

This is a **shell probe script**, not Java code. It lets pipelines stop early when unsupported, though it **does not prove the running service itself uses the collector**; that step requires inspecting startup logs/flags of the live process.

In PowerShell:

~~~powershell
java -XX:+UseShenandoahGC -version
if ($LASTEXITCODE -ne 0) {
    throw "This JVM cannot start with Shenandoah GC"
}
~~~

Do not assume every shell supports `if ...; then` or `$LASTEXITCODE`. Use the scripting syntax matching the chosen CI image.

## 6. The `-XX:+UseShenandoahGC` flag and scope of support

### 6.1. Primary flag

~~~bash
java -XX:+UseShenandoahGC -Xmx1g -jar app.jar
~~~

`-XX:+UseShenandoahGC` is a **HotSpot VM option**, not part of Java source code. The `javac` compiler has no flag to “enable the collector at compile time.” GC selection happens **at JVM startup**.

If the runtime lacks Shenandoah support, the JVM may refuse to start. If you specify conflicting GC selection flags, the JVM may report an error and fail to pick a collector. Never pass both `-XX:+UseG1GC` and `-XX:+UseShenandoahGC` expecting the JVM to pick the “faster” one.

### 6.2. Old experimental flags are unnecessary for production modes

JEP 379 made Shenandoah a product feature in JDK 15. Hence, when wanting **standard Shenandoah mode on a supporting build**, you do not need `-XX:+UnlockExperimentalVMOptions` just to unlock the collector.

For **Generational Shenandoah**, JDK 24 was experimental; **since JDK 25 it became a product feature under JEP 521**, so current JDK 25+ guidance requires no experimental unlock for that mode on supporting builds.

**Do not turn** an experimental flag from an older release into modern guidance for JDK 27.

### 6.3. Mode configuration flags for Shenandoah in JDK 25–27

~~~bash
# Shenandoah SATB default (when supported by build):
java -XX:+UseShenandoahGC -Xmx2g -jar app.jar

# Explicitly choose generational:
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xmx2g -jar app.jar
~~~

Defaults can change in future JDKs; when SLA targets depend on mode, **verify the active mode in startup logs** and consider configuring it explicitly.

When generational is enabled, `ShenandoahGCHeuristics` supports only **`adaptive`** in current JDK 25/27 documentation. Do not copy `static`/`compact` or other SATB heuristic tuning into generational mode without verifying documentation for that exact version.

## 7. SATB and Generational Shenandoah in modern JDKs

### 7.1. SATB single-generation (default in JDK 25–27 docs)

`satb` stands for **Snapshot-At-The-Beginning**, a concurrent marking technique. In this mode, Shenandoah collects using a **single-generation** model, matching Shenandoah's design prior to Generational mode reaching mainline.

~~~text
ShenandoahGCMode=satb:
    Heap divided into regions
            |
    concurrent marking/evacuation
            |
    reclaim garbage
~~~

Do not equate “single generation” with “no regions,” “not concurrent,” or “not low latency.” Shenandoah SATB remains a low-pause concurrent collector.

### 7.2. Generational Shenandoah (JDK 25+ product feature)

Generational mode organizes collection into **young** and **old** generations, taking advantage of the fact that many newly allocated objects die quickly:

~~~text
Allocated objects
       |
       v
Young generation
       |
       +-- short-lived objects -> reclaimed
       |
       +-- survive multiple cycles -> promoted
                                      |
                                      v
                               Old generation
~~~

Potential benefits:

- Short-lived objects are handled more efficiently.
- Higher throughput in allocation-heavy workloads.
- Improved responsiveness during allocation spikes / young collections.
- Preserves Shenandoah's low-pause orientation.

There is no guarantee generational beats SATB on every workload. Measure **tail latency, throughput, CPU, memory, and allocation stalls**. Young/old phases, heuristics, and overhead still depend on implementation and application behavior.

### 7.3. Mode is not the collector

Comparison table:

| Choice | Flag | What changes |
| --- | --- | --- |
| Select Shenandoah instead of default GC | `-XX:+UseShenandoahGC` | **Garbage collector** |
| Select generational mode when supported | `-XX:ShenandoahGCMode=generational` | **Shenandoah's mode** |
| Select SATB if supported by build | `-XX:ShenandoahGCMode=satb` | **Shenandoah's mode** |
| Select G1 instead of Shenandoah | `-XX:+UseG1GC` | **Different collector** |

Before comparing SATB vs Generational, make sure both commands run on the **same HotSpot build** supporting both modes.

## 8. Heap sizing: `-Xms` and `-Xmx` before over-tuning

With Shenandoah, GC tries to reclaim concurrently, meaning the application keeps allocating objects while the collector runs. Without **heap headroom**, allocators may have to wait on GC or enter fallback paths.

A starting setup:

~~~bash
java -XX:+UseShenandoahGC -Xms256m -Xmx2g -jar app.jar
~~~

- `-Xmx` caps the maximum **Java heap**, not guaranteeing enough RAM for all workloads.
- `-Xms` governs initial/minimum heap size per VM semantics.
- The live set (reachable objects) must stay below the heap ceiling **with enough headroom for ongoing allocations**.
- High application allocation rates can outpace the concurrent collector, especially when CPU is throttled.
- Do not raise `Xmx` indefinitely if there is a memory leak; profile retained objects and bound caches.

### Heap ≠ total process memory

~~~text
Total process memory consumption (model):
   Java heap
 + metaspace + code cache
 + thread stacks
 + NIO direct/native buffers
 + JNI/native allocations
 + GC/JVM overhead
 + other runtime allocations
~~~

Each region can differ across reservations, committed memory, and RSS; this diagram reminds you that `-Xmx` is **not** the container memory limit.

In Kubernetes/containers, never set `-Xmx` equal to the entire container memory limit. Leave **native headroom** and measure real RSS/working set.

### Conditional budget example

For a container limited to 2 GiB RAM, a test configuration might be:

~~~bash
java -XX:+UseShenandoahGC -Xms128m -Xmx1280m -jar app.jar
~~~

Do not assume “1280m is always optimal for a 2GiB container.” It merely illustrates a **max heap smaller than the container limit**, leaving room for other regions. Applications using many threads, direct memory, or JNI may need even more headroom.

## 9. Heuristics, uncommit, and tuning flags

**Starting from defaults** is easiest to maintain; change flags only after benchmarking. Commonly referenced flags in Shenandoah documentation:

| Flag | Meaning | When to consider |
| --- | --- | --- |
| `-XX:+UseShenandoahGC` | Select collector | When the build supports it and benchmarks show benefit |
| `-Xmx<size>` | Maximum heap | Adjust based on live set and headroom |
| `-Xms<size>` | Initial/min heap | Based on footprint/latency/commit behavior |
| `-Xlog:gc=info` | Log GC at info level | Basic diagnostics/observation |
| `-Xlog:gc*=info` | Log multiple GC tags | Deeper analysis; watch log volume |
| `-XX:ShenandoahGCMode=generational` | Select Generational Shenandoah | JDK 25+ build supporting feature and mode, when benchmarking |
| `-XX:ShenandoahGCMode=satb` | Select SATB | When pinning mode explicitly on supporting builds |
| `-XX:ShenandoahGCHeuristics=adaptive` | Adaptive heuristics | Default in JDK 25–27 man pages; usually unnecessary to specify |
| `-XX:ShenandoahUncommitDelay=<ms>` | Idle time before uncommit, build-dependent | Only with footprint goals after verifying option support |
| `-XX:-ShenandoahUncommit` | Disable uncommit when option exists | Restrict to cases with clear measurement backing |
| `-XX:ConcGCThreads=<n>` | Concurrent GC thread count | Advanced tuning based on CPU quota and logs |

The unit of `ShenandoahUncommitDelay` in many HotSpot builds is **milliseconds**; **never** guess units from a flag name. Check documentation and `PrintFlagsFinal`/help of the actual JVM before tuning.

### Heuristics in generational mode

In OpenJDK/Oracle `java` command docs for JDK 25–27, `generational` mode supports only the **`adaptive`** heuristic. Therefore:

~~~bash
# On JDK 25+ with generational Shenandoah:
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xmx2g -jar app.jar
~~~

You do not need to add `-XX:ShenandoahGCHeuristics=adaptive` since it is already the default in that documentation. Do not combine heuristics outside what the mode supports.

### Uncommit does not mean deleting objects

**Uncommit** returns unused memory regions back to the OS when policy permits. It does not delete reachable objects and does not fix memory leaks.

When `-Xms` is close or equal to `-Xmx`, the heap's ability to shrink and return memory changes compared to configs allowing heap variance; actual RSS also depends on OS, page mappings, and the JVM. Measure before choosing.

## 10. How to verify the collector and mode at startup

A solid process to avoid “thinking it is enabled when Shenandoah is not actually running”:

~~~bash
java -version
java -XX:+UseShenandoahGC -Xlog:gc=info -version
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
~~~

On a supporting build, logs can show **Using Shenandoah** along with mode, heap sizing, and worker information. **Do not write assertions against exact wording or memory addresses**, as JVM vendors and releases may change formatting.

A method to inspect processed options when needed:

~~~bash
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
~~~

This prints many flags. On Linux/macOS you can filter:

~~~bash
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseShenandoahGC|ShenandoahGCMode|ShenandoahGCHeuristics'
~~~

**Do not assume every terminal has `grep`**. In PowerShell, use `Select-String`:

~~~powershell
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version 2>&1 | Select-String "UseShenandoahGC|ShenandoahGCMode|ShenandoahGCHeuristics"
~~~

Output format varies by platform; verify the boolean `UseShenandoahGC` and value `ShenandoahGCMode` rather than matching fixed column spacing.

### To verify generational mode

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xlog:gc+init=info -version
~~~

Run this command only on **supporting JDK 25+ builds**. If JVM startup fails, check version, primary flags, build options, OS/CPU, and the real error before changing anything.

## 11. Observing a running process

On JDKs with `jcmd` and permission to attach to the process:

~~~bash
jcmd
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
~~~

PID `12345` is only an example; obtain the actual PID from the process list or `jcmd`.

- `VM.command_line`: shows arguments passed, helping catch injected flags.
- `VM.flags`: checks applied VM options; format may vary across releases.
- `GC.heap_info`: snapshot of heap info, **not sufficient proof** of latency performance.
- If attach is blocked by container/user permissions, that is an operational boundary; verify via startup logs and metrics instead.

File logging can be enabled:

~~~bash
java -XX:+UseShenandoahGC -Xms256m -Xmx2g -Xlog:gc*:file=gc-shenandoah.log:time,uptime,level,tags -jar app.jar
~~~

This uses Unified JVM Logging. Choose an appropriate verbosity level and configure rotation/storage. Avoid logging sensitive application data to uncontrolled destinations.

### What to watch in GC logs/telemetry

- Actual selected collector/mode;
- GC cycles, pauses, and phase durations;
- Signs of **degenerated/full GC** when concurrency falls behind;
- Heap occupancy, allocation rates, free headroom;
- CPU usage/throttling and GC thread counts;
- Backpressure and application p99 response time;
- Object churn, allocation stalls, native/container RSS.

Phase/tag names may differ between SATB and generational or across patch levels. Tie monitoring rules to versions/distributions and test after JDK upgrades.

## 12. Runnable Java 17+ program to measure a workload in the same runtime

The collector is not selected in Java source code; it is selected via **JVM startup options**. A standard Java program can be run under Shenandoah, G1, or ZGC to compare in the same environment.

Save as **`ShenandoahWorkloadDemo.java`**:

~~~java
public final class ShenandoahWorkloadDemo {
    private static final int ROUNDS = 8_192;
    private static final int BLOCK_BYTES = 16 * 1024;
    private static final int RETAINED_SLOTS = 32;
    private static volatile long observedChecksum;

    public static void main(String[] args) {
        // Allocate an array each round and retain a small sliding window.
        // Replaced arrays become eligible for GC.
        byte[][] retained = new byte[RETAINED_SLOTS][];
        long checksum = 0L;

        for (int i = 0; i < ROUNDS; i++) {
            byte[] block = new byte[BLOCK_BYTES];
            block[0] = (byte) (i % 251);
            block[BLOCK_BYTES - 1] = (byte) ((i / 251) % 251);

            retained[i % RETAINED_SLOTS] = block;
            checksum += block[0] & 0xff;
        }

        int liveSlots = 0;
        for (byte[] block : retained) {
            if (block != null) {
                liveSlots++;
            }
        }

        observedChecksum = checksum;

        System.out.println("rounds: " + ROUNDS);
        System.out.println("array bytes: " + BLOCK_BYTES);
        System.out.println("retained slots: " + liveSlots);
        System.out.println(
                "checksum positive: " + (observedChecksum > 0));
    }
}
~~~

### Compilation

~~~bash
javac ShenandoahWorkloadDemo.java
~~~

If the compiler supports targeting Java 15:

~~~bash
javac --release 15 ShenandoahWorkloadDemo.java
~~~

The program uses no preview features or internal GC APIs, so it compiles for Java 15. **However, compiling with `--release 15` does not choose the collector**; the collector is chosen at runtime.

### Running on a JDK with Shenandoah

~~~bash
java -XX:+UseShenandoahGC -Xms64m -Xmx256m ShenandoahWorkloadDemo
~~~

**Exact stdout produced by the program:**

~~~text
rounds: 8192
array bytes: 16384
retained slots: 32
checksum positive: true
~~~

Interpretation:

- `ROUNDS` is **8192**.
- `BLOCK_BYTES` is **16384** (16 KiB).
- `RETAINED_SLOTS` is **32**, all populated after 8,192 rounds.
- `observedChecksum` is positive because many iterations have `i % 251 != 0`.
- Nominal data allocated via arrays is `8192 × 16384 = 134217728 bytes`, i.e. **128 MiB**, excluding headers and other structures.
- At the end of the loop, 32 arrays remain referenced, representing roughly **512 KiB of array payload**; older arrays overwritten in `retained` become candidates for reclamation.
- Despite these allocations, **exact GC cycle counts and timing are not guaranteed**; different JIT/runtime/heap/modes can produce different GC logs.

**If startup reports the collector is unsupported, none of those stdout lines will appear.** Switch to a supporting build/JVM or another collector per policy.

### Enabling GC logs for the same program

~~~bash
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -Xlog:gc=info ShenandoahWorkloadDemo
~~~

GC log lines are **variable** output; there is no fixed full log output to assert. To compare against G1 on the **same runtime/hardware**, try:

~~~bash
java -XX:+UseG1GC -Xms64m -Xmx256m -Xlog:gc=info ShenandoahWorkloadDemo
~~~

**This is not a production benchmark**: a short allocation loop does not model real tail latency, workload mix, object lifetimes, pinned data, I/O, or CPU contention. The demo illustrates **startup-time GC selection**, not proving which collector is faster.

### Running Generational Shenandoah on JDK 25+

Only when supported by the JDK 25+ build:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms64m -Xmx256m -Xlog:gc=info ShenandoahWorkloadDemo
~~~

Program stdout remains identical; **collector/mode logs** differ, and GC cycle counts remain non-deterministic.

## 13. Two-tier JDK build compatibility check

### Tier A — Does the VM have the collector?

~~~bash
java -XX:+UseShenandoahGC -version
~~~

If it fails with “not supported”/“unrecognized,” production services cannot run Shenandoah on that binary. **Do not try other flags to force a feature missing from the build.** An image supporting G1 or ZGC can still run the app, just **without Shenandoah**.

### Tier B — Does the VM have the required mode?

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
~~~

On supporting JDK 25+ builds, the JVM can accept the mode; on mainline JDK 15/17, that mode does not exist. If uncertain about vendor/backports, always probe. When pipelines must verify configuration, inspect `gc+init` logs and confirm the exact mode.

**Collector availability and mode availability are two separate checks.**

### When fallback is necessary

A system may permit falling back to G1/ZGC when Shenandoah is unavailable, but only when **explicitly specified and approved**:

- Switching collectors alters pause latency, CPU usage, and footprint.
- Alerts/thresholds need adjustment.
- Benchmarks/tests run on Shenandoah do not prove the fallback meets SLAs.
- Never silently fall back while continuing to display “Shenandoah enabled.”

For workloads specifically requiring Shenandoah, it is better to **fail deployment with a clear error** and fix the base image.

## 14. Why can Shenandoah still experience GC pauses or Full GC?

Shenandoah low-pause does not mean “zero pause.” When concurrent GC cannot run fast enough relative to the allocation rate, you may observe:

- **Allocation pressure:** shortage of allocatable regions.
- **Pacing:** the application is slowed down to give GC a chance to catch up (depending on policy).
- **Degenerated GC:** part of the work transitions to a stop-the-world fallback.
- **Full GC:** an expensive fallback that can cause severe latency spikes.
- **OutOfMemoryError:** when memory conditions prevent satisfying an allocation.

Common root causes:

1. `-Xmx` is too tight for the **live set** or traffic bursts.
2. Memory leaks/unbounded caches grow the live set.
3. Severe CPU throttling starves GC threads of runtime.
4. Concurrent threads compete with the application for CPU.
5. Object churn / high allocation rates exceed reclamation capacity.
6. Native/container limits cause an OOM kill before Java heap hits `Xmx`.

Therefore, when p99 spikes suddenly, inspect **GC logs for degenerated/full cycles**, allocation stalls, CPU throttling, and memory. Do not just add RAM while ignoring the root cause.

## 15. Containers, Kubernetes, and real runtimes

### 15.1. In Docker

An illustrative example **valid only if the image is verified to have Shenandoah**:

~~~bash
docker run --rm --memory=2g my-shenandoah-jdk25-image java -XX:+UseShenandoahGC -Xms256m -Xmx1g -jar app.jar
~~~

This command assumes the image has no conflicting ENTRYPOINT and has `app.jar` at the expected path. The image name is illustrative; use your team's approved image.

**Important:**

- `--memory=2g` caps container RAM, not `Xmx`.
- `-Xmx1g` leaves room for native memory; this is merely a budgeting example.
- Verify the image's CPU architecture and build support.
- Do not rely on `docker run java -version` from an image different from production.

### 15.2. In Kubernetes

Illustrative configuration snippet:

~~~yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:+UseShenandoahGC -Xms256m -Xmx1g -Xlog:gc=info"
resources:
  requests:
    memory: "1536Mi"
  limits:
    memory: "2Gi"
~~~

This is **not a complete Deployment YAML** and not recommended sizing. It merely shows passing JVM options via container env and keeping **max heap below the memory limit**. Check other config sources like `JDK_JAVA_OPTIONS`/command lines to avoid conflicting collector flags.

When running across nodes with different architectures, verify every architecture; a build having Shenandoah on amd64 does not guarantee parity across all CPUs.

### 15.3. CPU quota and GC concurrency

Shenandoah needs CPU to mark/relocate objects while the application runs. If Kubernetes CPU limits are too low or nodes are overloaded, concurrent GC may fall behind. Monitor:

- CPU throttling time/rate;
- Per-process CPU and concurrent GC threads;
- Request rate and allocations per second;
- GC cycle durations and fallback events;
- Process RSS/container memory working set;
- Endpoint p95/p99 latencies.

Do not measure RAM savings alone; CPU trade-offs are central to choosing Shenandoah.

## 16. When should you test Shenandoah, and when should you not?

**Consider trying it when:**

- The service has strict latency SLOs, especially tail latency sensitive to GC.
- Heap/live set are relatively large and long pauses carry significant cost.
- Sufficient CPU and memory headroom can be allocated for a concurrent collector.
- You can select a **supporting JDK distribution** and control builds.
- Reliable benchmarking/monitoring environments exist.

**Avoid forcing it when:**

- The mandatory runtime/vendor lacks Shenandoah.
- G1 or ZGC already meets SLOs at lower cost.
- CPU quota is tightly constrained or the workload is too small to justify overhead.
- The team lacks observability for the collector and handling of startup/fallback failures.
- Adding another collector introduces complexity without measured gain.

### Decision-level comparison table

| Criterion | G1 | Shenandoah | ZGC |
| --- | --- | --- | --- |
| Goal | Balance throughput/pause and footprint | Concurrent low-pause GC | Concurrent low-pause GC |
| Enable on supporting HotSpot | `-XX:+UseG1GC` | `-XX:+UseShenandoahGC` | `-XX:+UseZGC` |
| Availability | Widespread, often default | **Depends on vendor/build/platform** | Depends on runtime/platform, though distributed differently from Shenandoah |
| Pause profile | Has STW evacuation pauses | Mostly concurrent, still has brief pauses/fallbacks | Mostly concurrent, still has pauses/fallbacks |
| Initial tuning | Heap, pause goal, logging | Heap/headroom, logs, mode if needed | Heap/headroom, logs |
| Best for all workloads? | No | No | No |

Do not infer Shenandoah is “faster than ZGC” from architecture alone; **benchmark on the exact runtime, CPU quota, heap policy, traffic, and latency metrics**.

### Metrics to collect

- p50/p95/p99/p99.9 response latency;
- Throughput (requests/s, jobs/s);
- Java heap used/committed/peak;
- Process RSS and container OOM events;
- CPU utilization/throttling, GC worker CPU;
- GC pauses, degenerated/full cycles;
- Allocation rate, live set, object churn;
- Startup time, warm-up, steady-state, soak;
- Application errors/timeouts, lock/contention.

## 17. Troubleshooting startup and runtime errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| “`UseShenandoahGC` not supported” | Build omits collector or platform unsupported | Pick a JDK build with Shenandoah; probe on actual host |
| “Unrecognized VM option `UseShenandoahGC`” | Non-HotSpot JVM or build missing feature | Verify vendor/implementation and docs |
| Generational mode rejected | Pre-productization JDK, vendor/backport, or unsupported flag | Confirm JDK 25+ build; probe specific mode |
| Starts cleanly but no Shenandoah logs | Logging tags not enabled, log redirected, or GC not selected | `-Xlog:gc+init=info`, `VM.flags`, verify command line |
| JVM runs G1 despite script intending Shenandoah | Flag ignored in wrapper or not passed | Inspect actual command/ENTRYPOINT/env vars |
| Multiple GC selection flags present | Layered configs overlapping | Remove conflicting flags; select only one collector |
| GC pauses remain high | Degenerated/full GC, heap pressure, safepoints | Inspect GC logs, headroom, CPU |
| CPU increases after switching collector | Concurrent GC/barrier overhead or contention | Benchmark and tune allocation/CPU, or reconsider collector |
| Memory usage increases | Heap min/max, uncommit policy, live set, native memory | Separate heap used/committed/RSS; profile retained objects |
| Container killed despite heap not full | Native memory + JVM overhead exceeded limit | Leave container headroom; check RSS/OOM events |
| `Xms=Xmx` yet RSS stays high | High min heap and limited uncommit | Use suitable heap policy; measure footprint |
| No GC events in a small program | Insufficient allocation or ample JIT/heap | Increase controlled workload; check startup GC separately |
| GC mode differs from online articles | Different version/vendor/backport | Consult docs for the **exact JDK** and `PrintFlagsFinal` |
| P99 worse than G1 after switching | Trade-offs or unsuitable workload | Halt rollout/rollback and analyze benchmark |
| Heavy CPU throttling on Kubernetes | Low quota, concurrent GC starved of CPU | Adjust resource budget; measure cycles/stalls |
| Java code compiles yet flag fails | GC is a JVM startup option, not a Java API | Use a JVM with Shenandoah and check flags |
| GC enabled but throughput target missed | Low-pause trade-off adds overhead; workload differs | Compare G1/ZGC and tune application |

### Do not retry endlessly when the collector is missing

If an image lacks Shenandoah support, re-running the exact command 100 times will not create the collector. Fix the root cause: pick a compatible build, change deployment policy, or select a tested alternative GC.

### Do not turn off observability to “fix” startup errors

Removing `-Xlog` because warnings appear does not resolve an unsupported flag. Read the actual error and verify collector/mode.

## 18. Controlled rollout and rollback plan

A viable plan:

1. Record baseline metrics of the running app: p99, throughput, RSS, CPU, GC pauses.
2. Identify current JDK binary/vendor/version and the approved JDK supporting Shenandoah.
3. Probe collector + mode on every target deployment architecture/OS.
4. Record exact JVM flags for canary and staging.
5. Run load tests: warm-up, steady load, burst, soak, cancellation, and graceful shutdown.
6. Compare SATB vs generational **if both modes are supported**.
7. Inspect latency spikes and degenerated/full collections.
8. Verify heap/native RSS headroom against cgroup memory limits.
9. Canary rollout at small traffic share, watching metrics and error rates.
10. If SLOs fail, roll back **both JDK image and JVM flags** per plan, not just one flag.
11. Record build digest, patch level, and exact values of all GC flags.
12. Re-benchmark when upgrading JDK feature versions or switching vendors, as mode heuristics can change.

**Note:** migrating to a JVM with Shenandoah can also alter JIT/libraries/runtime outside GC. Do not attribute all performance differences to the collector if baseline and trial differ in multiple variables.

## 19. Practical exercises with answers

**Question 1.** On an OpenJDK JDK 25 supporting Shenandoah, which flag selects this collector?

**Answer:** `-XX:+UseShenandoahGC`.

**Question 2.** Should you assume Oracle JDK and every Java 25 image include Shenandoah?

**Answer:** No. The collector can be excluded at build time or unsupported on a platform. Always probe the exact binary/container with `java -XX:+UseShenandoahGC -version`.

**Question 3.** `java -version` prints 27; does that suffice to prove Shenandoah is available?

**Answer:** No. Version alone does not reveal build-time features. Run a startup probe and inspect GC logs.

**Question 4.** Why shouldn't you habitually pass `-XX:+UnlockExperimentalVMOptions` when selecting standard Shenandoah on JDK 25?

**Answer:** Shenandoah was productized in JDK 15; generational mode also became product in JDK 25. No experimental unlock is needed for these production features.

**Question 5.** On OpenJDK JDK 25, does `-XX:+UseShenandoahGC` run generational mode by default?

**Answer:** No; JDK 25–27 docs show `ShenandoahGCMode=satb` is default. Select `-XX:ShenandoahGCMode=generational` explicitly if desired and supported by the build.

**Question 6.** Has Generational Shenandoah been official since JDK 15?

**Answer:** No. The Shenandoah collector became production in 15; Generational Shenandoah was productized under JEP 521 in JDK 25.

**Question 7.** Why shouldn't you copy `-XX:ShenandoahGCHeuristics=compact` from an SATB config into generational mode?

**Answer:** In OpenJDK 25–27 docs, generational supports only `adaptive` heuristics. An incompatible flag can cause startup errors or unintended behavior.

**Question 8.** Does `-Xmx2g` guarantee a 2 GiB container limit is safe?

**Answer:** No. Java heap excludes native memory, threads, metaspace, and GC overhead; leave headroom.

**Question 9.** Can Java code calling `System.gc()` select Shenandoah?

**Answer:** No. The collector is selected at VM startup via `-XX:+UseShenandoahGC`; `System.gc()` is not a GC-selection API.

**Question 10.** Does `javac --release 15` force the program to run Java 15's Shenandoah?

**Answer:** No. The compiler targets bytecode/API levels, while the runtime JVM determines GC.

**Question 11.** Does a successful probe command prove low-latency SLAs are met?

**Answer:** No. It only checks that the collector can start. SLAs require load tests and monitoring p99, pauses, CPU, and memory.

**Question 12.** Why can a service encounter Full GC despite using Shenandoah?

**Answer:** When concurrent GC cannot keep up with allocation or lacks headroom, degenerated/full GC fallbacks and large pauses can occur.

**Question 13.** If Shenandoah runs on an amd64 Linux image, is it guaranteed to exist on the corresponding ARM64 image?

**Answer:** Not guaranteed. Probe the exact image/platform/architecture.

**Question 14.** G1 meets SLOs with low CPU, whereas Shenandoah uses more CPU without improving p99. Is switching mandatory?

**Answer:** No. Choose the collector based on benchmark results and total operational cost, not a newer collector label.

**Question 15.** Why block deployment on Shenandoah failure if policy mandates it?

**Answer:** Silent fallback causes production to run an unapproved configuration; fix the runtime or use an officially evaluated fallback.

**Question 16.** Can `ShenandoahGCMode=generational` be used as-is on every JDK 21?

**Answer:** No. Mainline product generational arrived in JDK 25; vendors might backport, but you must verify the exact JDK distribution/build.

**Question 17.** Does `-XX:+UseShenandoahGC -Xlog:gc=info` produce an identical fixed line count on every machine?

**Answer:** No. GC event counts and format vary by runtime/workload/JIT/OS. Tests should separate app stdout from variable GC logs.

**Question 18.** Why inspect CPU throttling when evaluating Shenandoah?

**Answer:** Concurrent GC needs CPU to reclaim. If throttled, GC slows down and can trigger stalls or fallbacks, increasing p99.

## 20. Checklist for current environments

- [ ] Identified the exact JDK distribution/vendor/build, version, and OS/CPU architecture.
- [ ] Probed `java -XX:+UseShenandoahGC -version` on the **exact deployment runtime**.
- [ ] Confirmed `Using Shenandoah`/collector via startup logs or VM flags.
- [ ] Did not assume Shenandoah is the default collector solely due to a newer JDK version.
- [ ] For JDK 25–27, understood `satb` is default and generational is **opt-in** on supporting builds.
- [ ] Did not add old experimental unlocks just to select production features.
- [ ] Did not use heuristic/mode flags unsupported by the target JDK.
- [ ] Sized `-Xms`/`-Xmx` based on live set, peak allocation, and headroom.
- [ ] Left memory headroom for native RSS, stacks, metaspace, and direct buffers.
- [ ] Checked CPU quota/throttling and measured GC concurrency.
- [ ] Enabled GC logs at an appropriate level, watching degenerated/full GC and p99.
- [ ] Benchmarked against G1/ZGC under identical workloads and resource budgets.
- [ ] Tested failure/unsupported cases and established fail-fast or transparent fallback policies.
- [ ] Checked final Docker/Kubernetes/service startup args, not just a laptop.
- [ ] Prepared canary rollout, rollback plan, and decision metrics.
- [ ] Documented decisions by **specific JDK version and collector mode**, not merely `"Java 25"`.

## 21. Official and still-applicable references

- **JEP 379 — Shenandoah: A Low-Pause-Time Garbage Collector (Production), JDK 15:** https://openjdk.org/jeps/379
- **JEP 404 — Generational Shenandoah (Experimental), JDK 24:** https://openjdk.org/jeps/404
- **JEP 521 — Generational Shenandoah, product feature JDK 25:** https://openjdk.org/jeps/521
- **OpenJDK JDK 25 — `java` command / Shenandoah options:** https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/man/java.md
- **OpenJDK JDK 27 — `java` man page:** https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **Red Hat build of OpenJDK 25 — Generational Shenandoah release notes:** https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features
- **Red Hat Developer — Shenandoah GC tuning overview:** https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector
- **OpenJDK Shenandoah project documentation:** https://wiki.openjdk.org/display/shenandoah/Main
- **OpenJDK JDK 17 — `ManagementFactory` and GC MXBeans:** https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ManagementFactory.html

**Conclusion:** `-XX:+UseShenandoahGC` is the **correct flag name to select Shenandoah** on HotSpot/OpenJDK builds **that package and support this collector**. Always **probe the exact JVM build/platform to be run**, then confirm via GC startup logs and evaluate performance. On OpenJDK JDK 25–27 builds supporting it, `satb` remains the default mode while **Generational Shenandoah is a product feature selected explicitly** via `-XX:ShenandoahGCMode=generational`. Never copy experimental flags or incompatible heuristics; prioritize proper heap budgets, CPU headroom, monitoring, and benchmarking for evidence-based decisions.
