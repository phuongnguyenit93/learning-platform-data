# Choosing the Supported ZGC Mode on Current JDKs — Generational ZGC, Configuration, and Verification (Java 11+)

## 1. Practical Conclusion: Which Mode Should Be Used on Current JDKs?

**If deploying on OpenJDK/HotSpot JDK 24 or later, including JDK 25 LTS, JDK 26, and JDK 27 (released 09/2026), the supported ZGC option is _Generational ZGC_.** Simply select the collector via the JVM option:

```bash
java -XX:+UseZGC -Xms512m -Xmx4g -jar app.jar
```

This is **JVM startup syntax**, not Java source code. Replace `app.jar` with the actual artifact and tune heap sizes to match your real load and memory limits. On a machine without sufficient RAM or a container whose memory limit is smaller than `-Xmx4g` plus native overhead, the 4 GiB example **is not suitable**.

**Do not add `-XX:+ZGenerational` or `-XX:-ZGenerational` to startup commands on new JDKs.** Starting in **JDK 24**, non-generational ZGC was **removed (JEP 490)**, and the `ZGenerational` option is no longer a supported mode switch. JDK 24 and some nearby builds may only **warn and ignore** the old option; newer JDK releases may **refuse to start** because the option is unrecognized. The safe, forward-compatible approach for the current JDK line is to **remove the old option completely**.

**You also do not need `-XX:+UnlockExperimentalVMOptions` to run ZGC on current JDKs.** ZGC achieved production status in **JDK 15 (JEP 377)**.

Key points to remember:

- **ZGC** is the **selected collector** via `-XX:+UseZGC`.
- **Generational** is the **internal heap-management model of modern ZGC**, not a flag you must manually turn on starting in JDK 24.
- If no collector is specified, **G1 remains the default** per HotSpot JDK 27 documentation, not ZGC.
- Choose ZGC for **measured latency goals**; do not assume ZGC outperforms G1 in every aspect.
- **Inspect the actual JVM**, rather than guessing from project names, Java source targets, JAR filenames, or environment variables not passed to the launch command.

### Quick Check Command

```bash
java -version
java -XX:+UseZGC -Xlog:gc -version
```

On OpenJDK HotSpot with ZGC, the output includes a line similar to:

```text
[0.008s][info][gc] Using The Z Garbage Collector
openjdk version "24.0.2" 2025-07-15
...
```

This is **one stdout/stderr excerpt from an actual test on Zulu OpenJDK 24.0.2**; version, uptime, and runtime name will vary. The line `Using The Z Garbage Collector` matters far more than the startup elapsed seconds.

## 2. What Is ZGC, and Why Does “Low Latency” Differ from “High Throughput”?

ZGC (*Z Garbage Collector*) is a collector for Java applications requiring **very short GC pauses**, designed to perform expensive GC work **concurrently with application threads** rather than halting all threads for long durations.

```text
                          Java application threads
                            |  run  run  run
                            |   |    |    |
                            v   v    v    v

  G1 (mostly concurrent): [ concurrent work ] -- [ some STW phases ]
  ZGC (concurrent design): [ concurrent mark/relocate/barriers ... ]
                                            | short pauses |
```

This is a conceptual diagram, **not** a real-time timeline or a guarantee of any fixed pause value.

### Four Quantities to Keep Separate

| Quantity | Question Answered | Notes |
| --- | --- | --- |
| **GC stop-the-world pause** | How long does a GC phase prevent application threads from running? | ZGC optimizes heavily for this |
| **End-to-end request latency** | How long until a request finishes? | Also affected by I/O, locks, network, DB, scheduling, JIT... |
| **Throughput** | How many requests/sec or units of work/sec does the system complete? | ZGC may trade some throughput for low latency |
| **CPU/memory overhead** | How many resources does the collector use alongside the app? | Concurrent work, barriers, and allocation headroom are not free |

If an SLA specifies `p99.9 < 50 ms` for HTTP requests, choosing ZGC **does not guarantee** all requests meet the SLA, because a request can wait 500 ms on a database even when GC pauses last fractions of a millisecond.

According to HotSpot documentation, ZGC targets **sub-millisecond pauses in many scenarios** with minimal dependence on heap size; however, this is **not a hard real-time bound** across every OS, VM, workload, or event. Always measure pause times and tail latency in your deployment environment.

### Why Does Concurrent GC Need Headroom?

While ZGC marks, collects, or relocates objects, application threads **continue allocating**. If the live set is already near `-Xmx` and the app allocates too rapidly, the collector may fail to free space in time. Consequences can include **allocation stalls**, GC pressure, OOM, or elevated latency.

Therefore, sizing `-Xmx` generously is one of the most effective tuning knobs when CPU and memory budgets permit. Never choose `-Xmx` to be barely larger than the live bytes seen in one snapshot.

## 3. ZGC Generations: What Are Young and Old For?

Many Java applications follow the **generational hypothesis**: most objects die young, while only a small fraction survive long-term. Generational ZGC exploits this by tracking objects across separate generations, optimizing the amount of work performed.

```text
        Many short-lived allocations
                    |
                    v
              Young generation
                    |
          +---------+----------+
          |                    |
          v                    v
   No longer live         Still live after GC
      reclaim                  |
                               v
                       Promotion / aging
                               |
                               v
                        Old generation
                               |
                       Collected as needed
                               |
                               v
                        Reclaim unreachable
                             old data
```

ZGC still performs most work under a **concurrent, low-pause model**. Implementation details such as when young/old collections run, heuristics, barriers, and aging thresholds can evolve across JDKs. Do not impose rigid rules like “every object surviving N young GCs moves to old” or “old GC is a full stop-the-world compaction” — those are not general ZGC contracts.

### Reading Cycle Names Correctly

On verified OpenJDK 24.0.2, JMX `GarbageCollectorMXBean` reports:

```text
ZGC Major Cycles
ZGC Major Pauses
ZGC Minor Cycles
ZGC Minor Pauses
```

These are **bean names in a specific runtime**, not a fixed Java SE standard list. Other JVM providers or versions may name or structure metadata differently. A **Minor Cycle** generally relates to young-generation activity, while a **Major Cycle** relates to broader work; do not equate every `Major` label with another collector's stop-the-world **Full GC**.

### Why Does Generational Usually Improve Efficiency?

Instead of scanning the whole heap during collections focused on newly created objects, the collector can focus on the young generation where most objects die quickly, cutting unnecessary work in the old generation when the workload fits the generational hypothesis.

However, if an app keeps **nearly every object alive long-term**, generational gains may differ from those of a churn-heavy app. Measure on **real workloads** rather than relying on the slogan “generational is always faster”.

## 4. Version Compatibility Table: Avoid Copying Obsolete Commands

This is a **transition table to determine current configuration**, not instructions for re-enabling removed modes.

| JDK | ZGC-Related Change | Meaning for Today's Configuration |
| --- | --- | --- |
| **JDK 11** | ZGC debuted as experimental (JEP 333), non-generational | Treat strictly as historical Java 11 context; do **not** use old experimental unlock flags on modern JDKs |
| **JDK 15** | ZGC became a production collector; `-XX:+UseZGC` no longer needs experimental unlock (JEP 377) | Foundation for the current startup flag |
| **JDK 21 LTS** | Generational ZGC introduced (JEP 439) as an opt-in mode | On JDK 21 environments, track the exact version; JDK 21-era options **must not be copied to 24+** |
| **JDK 23** | Generational ZGC became the default for ZGC (JEP 474) | No extra flag required to enable generational mode in JDK 23 |
| **JDK 24** | Non-generational mode removed (JEP 490); `ZGenerational` option no longer effective | **`-XX:+UseZGC` selects Generational ZGC** |
| **JDK 25 LTS** | ZGC is generational-only | Suitable for new LTS deployments with `-XX:+UseZGC` |
| **JDK 26 / JDK 27 (09/2026)** | Generational-only ZGC continues to be supported | Use `-XX:+UseZGC`, drop old `ZGenerational` flags |

**Two mistakes to avoid:**

1. **Java source target ≠ JDK runtime.** An application compiled with `javac --release 11` can run on JDK 25/27; at runtime, the JDK 25/27 JVM decides the collector and GC options. A Java 11 compilation target does not mean you use 2018-era experimental ZGC.
2. **JDK 21 LTS still being in use ≠ non-generational ZGC still being supported on new JDKs.** If operating JDK 21, verify exact JDK 21 documentation before changing flags; for new deployments on JDK 24+, only the single generational mode exists.

### Configuration Patterns to Remove When Upgrading

The following examples **should not exist in JDK 24+ configurations**:

```text
-XX:+ZGenerational
-XX:-ZGenerational
-XX:+UnlockExperimentalVMOptions     (if present solely to enable ZGC)
```

`-XX:+UnlockExperimentalVMOptions` is a HotSpot flag that still has other uses, **but is unnecessary to enable ZGC on current JDKs**. If it was only added because of a very old ZGC tutorial, remove it to avoid unintentionally enabling other experimental settings.

### Common Upgrade Errors

Observed on test JDK 24.0.2:

```text
OpenJDK 64-Bit Server VM warning:
  Ignoring option ZGenerational; support was removed in 24.0
```

On newer JDK builds, you may get `Unrecognized VM option 'ZGenerational'` and the JVM will fail to start. **Do not rely on a version merely warning and continuing** as proof the flag is valid; remove it from scripts, manifests, Helm values, and `JAVA_TOOL_OPTIONS`.

## 5. Is G1 the Default, Requiring Explicit Opt-In for ZGC?

**Yes, per HotSpot JDK 27 documentation:** G1 is the default collector. ZGC must be explicitly selected via `-XX:+UseZGC` if you want to measure or run it.

High-level comparison:

| Criterion | G1 | Generational ZGC |
| --- | --- | --- |
| Status | Default collector in HotSpot JDK 27 | Explicitly selected low-latency collector |
| Primary goal | Balance throughput and pause-time goals | Very short GC pauses across many heap sizes |
| GC behavior | Mostly concurrent, with STW evacuation phases | Concurrent design, short pauses |
| CPU overhead | Workload-dependent; usually strong for balanced goals | Concurrent GC/barriers may take CPU from the application |
| Heap headroom | Needs enough for live set and evacuation | Needs extra headroom while the app keeps allocating during GC cycles |
| Best fit | Typical servers, strong throughput, reasonable p99 | Strict latency SLAs proven unreachable with G1 |
| “Always better”? | No | No |

Do not choose by intuition (“newer ZGC must be faster”), nor revert to unmaintained collectors to chase throughput. **The goal is choosing a supported collector that meets measured SLAs.**

### Minimal Decision Rule

```text
              Collect G1 baseline metrics
                           |
                 Does p99/p99.9 meet SLA?
                       /       \
                     Yes        No
                     |           |
       G1 may suffice            Are GC pauses a major contributor?
                                    /          \
                                  No           Yes
                                   |            |
                        Investigate app/IO    Benchmark ZGC
                        DB/locks/network         |
                                                v
                              Do CPU/RSS/throughput/latency pass?
                                         /            \
                                       Yes            No
                                        |              |
                                Consider ZGC       Tune/keep G1/
                                                 adjust workload
```

If tail latency is driven primarily by networking or slow queries, ZGC may shrink GC pauses without **fixing the real bottleneck**.

## 6. Correct ZGC Startup Commands for JDK 24–27

### 6.1. Minimal Example

```bash
java -XX:+UseZGC -Xmx2g -jar app.jar
```

The `-XX:+UseZGC` option must appear **before** `-jar`. Any arguments after `app.jar` are **application arguments** and are not parsed by HotSpot as JVM options.

**Wrong:**

```bash
java -jar app.jar -XX:+UseZGC
```

In this case the flag typically goes into the application's `String[] args`, so the JVM may still use G1. Always check startup logs or active VM flags.

### 6.2. Example with Heap and GC Logs

```bash
java \
  -XX:+UseZGC \
  -Xms512m \
  -Xmx4g \
  -Xlog:gc*,safepoint:file=logs/zgc-%p.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

The syntax above uses `\` line continuations for **POSIX shells**; do not copy verbatim into PowerShell/CMD. **The `logs/` directory must exist and be writable by the process** before startup. In containers, use mounted volumes and policy-managed log rotation.

In PowerShell, place it on **one line**:

```powershell
java -XX:+UseZGC -Xms512m -Xmx4g -Xlog:gc*,safepoint:file=logs/zgc-%p.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
```

The `-Xms512m/-Xmx4g` example is illustrative only; a container with a lower memory limit can OOM kill as soon as the app uses memory. For new workloads, measure live set and allocation spikes before choosing `-Xmx`.

### 6.3. Verification Even Without `app.jar`

```bash
java -XX:+UseZGC -Xms64m -Xmx256m -Xlog:gc -version
```

If you see:

```text
[...][info][gc] Using The Z Garbage Collector
```

and exit code 0, the current JVM **accepts the flag and selects ZGC**. However, running `-version` alone does not prove GC works under production load or meets latency SLAs; test with a real program.

### 6.4. Setting Options Through Operations Systems

JVM arguments often appear in:

- service startup scripts and process managers;
- Dockerfile `ENTRYPOINT` or `CMD`;
- Kubernetes `command`/`args` and JVM heap sizing;
- Helm charts and environment variables such as `JAVA_TOOL_OPTIONS`;
- application server startup or buildpack configurations.

Do **not** specify conflicting collectors in two places, such as `-XX:+UseZGC` and `-XX:+UseG1GC`, hoping the JVM guesses your intent. Manage flags in a single version-controlled place, test startup commands in CI, and log active VM flags.

## 7. Verifying the Exact JVM/JDK/Collector Before Benchmarking

### 7.1. `java -version` and Binary Path

```bash
java -version
java -XX:+UseZGC -Xlog:gc -version
```

For deployments, verify the **actual Java binary path running the service**, not just `java` in a developer shell. In containers/Kubernetes, the image/runtime `java -version` is what matters.

Items to record:

- Java vendor/major/update version and JVM implementation;
- OS/architecture/container memory+CPU limits;
- full flags, especially collector, `-Xms`, `-Xmx`, `SoftMaxHeapSize`;
- runtime logs confirming which collector was actually chosen.

### 7.2. `-XX:+PrintFlagsFinal`

```bash
java -XX:+UseZGC -Xmx256m -XX:+PrintFlagsFinal -version
```

Look for entries such as:

```text
bool UseZGC = true
bool UseG1GC = false
size_t SoftMaxHeapSize = ...
```

The display above is **abbreviated**; actual output includes columns, metadata, flag origins, whitespace, and byte counts. Do not write layout-fragile regexes if running across multiple JDK vendors.

### 7.3. `jcmd` on a Running Process

On the same host with attach permissions:

```bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

Replace `<PID>` with the appropriate process ID; this is a **shell placeholder**, not literal syntax.

- `VM.command_line` reveals JVM startup arguments.
- `VM.flags` shows effective VM flags (detail depends on version).
- `GC.heap_info` reports heap/GC details where supported.
- Running `jcmd` requires appropriate tools/JVM/permissions; do not assume it exists in every custom JRE image.
- A container with multiple Java processes may have a non-JVM `PID 1` or separate PID namespaces; identify the exact process.

Do not rely solely on `jcmd -l` and a JAR name when multiple Java processes exist; confirm the exact PID/container instance.

### 7.4. Unified GC Logging

```bash
java -XX:+UseZGC -Xmx2g -Xlog:gc* -jar app.jar
```

`-Xlog:gc*` emits more GC events than `-Xlog:gc`, but also increases log volume. When deeper detail is needed, add targeted tags/levels:

```text
-Xlog:gc=info
-Xlog:gc*,safepoint
-Xlog:gc+heap=debug
```

The syntax and event tags are HotSpot Unified Logging conventions; **log format can change across JDKs**. Avoid dashboards brittlely expecting an exact string like `GC(3) Minor Collection` without validating schema/parsers.

## 8. Complete Java 11 Demo: Verifying the Selected Collector Without Guessing from Logs

This is a **standalone program** using Java management APIs to read collector state. It is **compiled with `javac --release 11`**, yet run on **JDK 24.0.2** with both ZGC and G1 flags. This demonstrates that **a Java 11 bytecode target does not lock the GC mode to Java 11**.

The program uses:

- `Runtime.version().feature()`: major JDK runtime version.
- `GarbageCollectorMXBean`: list of GC bean names.
- `com.sun.management.HotSpotDiagnosticMXBean`: HotSpot-specific API reading `UseZGC` and `UseG1GC`.
- `MemoryMXBean`: Java heap snapshot.

`HotSpotDiagnosticMXBean` belongs to module `jdk.management` and is **not a portable Java SE API across all JVM implementations**. This lesson covers HotSpot/OpenJDK with ZGC; on other runtimes, do not treat this example as unconditionally portable.

### File `ZgcModeProbe.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import com.sun.management.HotSpotDiagnosticMXBean;

public final class ZgcModeProbe {
    private static String option(
            HotSpotDiagnosticMXBean bean, String name) {
        try {
            return bean.getVMOption(name).getValue();
        } catch (IllegalArgumentException ex) {
            return "<unsupported>";
        }
    }

    public static void main(String[] args) {
        HotSpotDiagnosticMXBean hotSpot =
                ManagementFactory.getPlatformMXBean(
                        HotSpotDiagnosticMXBean.class);

        System.out.println(
                "jdkFeature=" + Runtime.version().feature());
        System.out.println(
                "useZgc=" + option(hotSpot, "UseZGC"));
        System.out.println(
                "useG1gc=" + option(hotSpot, "UseG1GC"));

        List<String> names = new ArrayList<>();
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            names.add(gc.getName());
        }
        Collections.sort(names);
        System.out.println("collectorBeans=" + names);

        byte[][] liveWindow = new byte[32][];
        long checksum = 0;

        for (int i = 0; i < 5000; i++) {
            byte[] bytes = new byte[32 * 1024];
            bytes[0] = (byte) i;
            checksum += bytes[0];
            liveWindow[i % liveWindow.length] = bytes;
        }

        MemoryMXBean memory =
                ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = memory.getHeapMemoryUsage();

        System.out.println(
                "maxHeapPositive=" + (heap.getMax() > 0));
        System.out.println(
                "activeWindowSlots=" + liveWindow.length);
        System.out.println("checksum=" + checksum);
    }
}
```

### Compile and Run Commands

```bash
javac --release 11 --add-modules jdk.management ZgcModeProbe.java

java --add-modules jdk.management -XX:+UseZGC -Xms64m -Xmx256m ZgcModeProbe

java --add-modules jdk.management -XX:+UseG1GC -Xms64m -Xmx256m ZgcModeProbe
```

Because this is a **HotSpot-specific diagnostic exercise**, if a runtime lacks `HotSpotDiagnosticMXBean`, the program would need a fallback/null check or should only run on HotSpot-family JVMs. These commands were tested on **Zulu OpenJDK 24.0.2** and worked.

### Verified Stdout: ZGC (JDK 24.0.2)

```text
jdkFeature=24
useZgc=true
useG1gc=false
collectorBeans=[ZGC Major Cycles, ZGC Major Pauses, ZGC Minor Cycles, ZGC Minor Pauses]
maxHeapPositive=true
activeWindowSlots=32
checksum=4700
```

### Verified Stdout: G1 (Same JDK and Heap Sizing)

```text
jdkFeature=24
useZgc=false
useG1gc=true
collectorBeans=[G1 Concurrent GC, G1 Old Generation, G1 Young Generation]
maxHeapPositive=true
activeWindowSlots=32
checksum=4700
```

**Valid conclusions from the two outputs:**

1. **`useZgc=true`** and **`useG1gc=false`** confirm HotSpot accepted the ZGC selection flag.
2. Names containing `ZGC Minor/Major Cycles` reflect the current generational collector in the tested runtime.
3. With `-XX:+UseG1GC`, flags and bean names switch to G1 in the same environment.
4. The program compiled against a Java **11 source/API baseline** yet runs on **JDK 24**; GC mode is determined by the JVM runtime.
5. `checksum=4700` only proves the allocation loop was executed and consumed; it does **not** measure p99 GC pause, throughput, or server memory footprint.
6. Bean names **are not stable Java SE strings**; do not parse them verbatim across all JDKs. In production, rely on official VM flags and logs/JFR as primary evidence.

### Limitations to Note

- `HotSpotDiagnosticMXBean.getVMOption("UseZGC")` may report unsupported on JVMs that do not provide that flag; do not assume every Java runtime supports ZGC.
- JVM vendors/ports may change the count and names of GC beans.
- `getHeapMemoryUsage().getMax()` can be negative if a runtime leaves max undefined; this example sets `-Xmx256m`, so `maxHeapPositive=true` in the test.
- `java -XX:+UseZGC` on a JVM/platform without ZGC support can **fail immediately at startup**; never silently fall back to another collector in production without realizing SLAs will change.

## 9. Verified Rotating Log Configuration Example

On JDK 24.0.2, the following command succeeds and creates a `zgc-<pid>.log` file in the working directory:

```bash
java -XX:+UseZGC \
  -Xms64m \
  -Xmx256m \
  -XX:SoftMaxHeapSize=192m \
  -Xlog:gc*,safepoint:file=zgc-%p.log:time,uptime,level,tags:filecount=3,filesize=4M \
  -version
```

Tokens in the filename like `%p` are replaced by HotSpot with the process ID. Log formatting is configured with decorators `time,uptime,level,tags`, rotating by `filecount` and `filesize`.

Part of the file output recorded in the test environment:

```text
[...][info][gc,init] Initializing The Z Garbage Collector
[...][info][gc,init] Version: 24.0.2+12 (release)
[...][info][gc,init] NUMA Support: Disabled
[...][info][gc,init] CPUs: 28 total, 28 available
```

**The `...` are abbreviations for timestamp/uptime, not literal bytes from the log.** CPU, memory, and NUMA values depend on machine and container. Running `-version` to generate a log only verifies the configuration is accepted; analyzing GC cycles/pauses requires running a real workload with allocations.

### PowerShell Note

The `\` line continuations above are for Unix shells. In PowerShell, put it on **one line** or carefully use PowerShell's backtick continuation:

```powershell
java -XX:+UseZGC -Xms64m -Xmx256m -XX:SoftMaxHeapSize=192m -Xlog:gc*,safepoint:file=zgc-%p.log:time,uptime,level,tags:filecount=3,filesize=4M -version
```

Do not direct logs to a path the JVM cannot create or write to. In containers, writing logs to ephemeral filesystems risks losing them on pod restart; consider stdout/stderr collection and platform-managed rotation.

## 10. Heap Sizing with ZGC: `-Xmx` Is the Most Important Tuning Knob

### 10.1. `-Xmx` Is the Hard Java Heap Limit

```bash
java -XX:+UseZGC -Xmx4g -jar app.jar
```

The collector may use up to roughly **4 GiB of Java heap** (subject to implementation rules). `-Xmx` does **not** cap total JVM process memory.

For example, a service has:

- Java heap;
- metaspace and class metadata;
- thread stacks and native thread state;
- JIT code cache;
- direct/off-heap buffers;
- GC metadata and native allocations;
- mmap regions and other native libraries.

If a container limit equals `-Xmx`, the process can be **OOMKilled** by off-heap regions. Always budget for total process RSS and peak overhead.

### 10.2. Headroom Is Needed for Concurrent Allocation

While ZGC collects concurrently, the application keeps creating objects. Without enough free space for allocation spikes, **allocation stalls** can occur. When encountering stalls, busy GC, or OOM:

1. Inspect live-set and allocation rate.
2. Check whether `-Xmx` covers live data **plus** allocation headroom.
3. Check the node/container total memory limit.
4. Watch for leaks, cache growth, or burst allocations.
5. Measure GC CPU and application CPU, not merely collection counts.
6. Raise `-Xmx` only when budget allows and unbounded reference retention has been ruled out.

**Do not prescribe one fixed headroom percentage for all apps.** The right margin depends on workload, allocation bursts, CPU count, and object lifetime distributions.

### 10.3. `-Xms` Governs Initial/Minimum Heap

```bash
java -XX:+UseZGC -Xms512m -Xmx4g -jar app.jar
```

`-Xms` sets the initial/minimum heap for HotSpot; `-Xmx` sets the maximum. Setting `-Xms < -Xmx` generally gives ZGC room to adjust committed memory with demand; uncommit policies and other flags also interact.

If **`-Xms == -Xmx`**, the JVM will not uncommit heap below that floor. This can reduce page commit/uncommit churn, but also keeps a larger committed footprint; do not assume it is always optimal for cloud cost or container density.

### 10.4. `-XX:SoftMaxHeapSize` Is a Soft Goal, Not a Hard Limit

```bash
java -XX:+UseZGC -Xms512m -Xmx4g -XX:SoftMaxHeapSize=3g -jar app.jar
```

Read this accurately:

- `-Xmx4g`: hard Java heap ceiling.
- `SoftMaxHeapSize=3g`: ZGC strives to operate within a soft target around 3 GiB.
- When allocation pressure demands it, ZGC **is allowed to exceed the soft max** to avoid stalls, as long as it stays within `-Xmx`.

**Do not treat soft max as a Kubernetes quota** or a guarantee that “the JVM will never use more than 3 GiB”. Monitor heap used/committed and process RSS separately.

### 10.5. Memory Uncommit: Shrinking Footprint When Idle

ZGC can return unneeded heap pages to the OS. Per documentation and HotSpot flags:

```text
-XX:+ZUncommit
-XX:ZUncommitDelay=300
```

In recent HotSpot builds tested, `ZUncommit` is enabled by default with a default delay of **300 seconds**. This is a **version-dependent tunable**; do not hardcode that default across all JVM vendors without checking.

Lowering `-XX:ZUncommitDelay=...` shortens the wait before returning unused pages, yet frequent commit/uncommit cycles incur CPU and memory latency overhead. On bursty workloads, setting the delay too low can cause churn.

**Two easy mistakes:**

1. **Java heap used dropping** after GC does not mean **process RSS drops immediately**.
2. **`-Xms = -Xmx`** prevents uncommitting below the set floor; if returning memory during idle is a goal, revisit `-Xms` and uncommit settings.

## 11. Sizing Heap in Containers / Kubernetes

### 11.1. Why Does Container Memory Limit Differ from `-Xmx`?

Suppose a pod container has a **6 GiB** memory limit; setting `-Xmx6g` leaves no explicit budget for native allocations. Even if the Java heap is not full, RSS can exceed the container limit.

Budget model:

```text
Container memory limit
  = Peak Java heap
  + metaspace / code cache
  + thread / native stacks
  + direct / off-heap buffers
  + GC / JIT / native runtime overhead
  + other native allocations
  + safety margin
```

This is a resource allocation model, not an exact additive formula for every kernel/cgroup accounting detail. Measure directly using JFR/JMX, NMT when suitable, container metrics, and OS stats.

### 11.2. CPU Limits Matter Too

ZGC uses concurrent GC workers. If a container gets very little CPU while allocation rate is high, concurrent work can compete with the application for CPU and fail to reclaim fast enough. Switching collectors **does not replace** CPU capacity planning.

When comparing ZGC vs. G1 in Kubernetes:

- match CPU requests/limits and memory limits identically;
- monitor CPU throttling;
- use the exact same base image and JDK version;
- evaluate throughput and p99.9;
- never select purely from GC pause durations.

### 11.3. `-XX:MaxRAMPercentage` vs. `-Xmx`

HotSpot can compute heap ergonomics as a percentage of available RAM/container memory if `-Xmx` is omitted; however, exact defaults depend on JDK/runtime and container awareness.

Two practical budgeting styles:

```bash
# Approach A: set explicitly, easy to audit
java -XX:+UseZGC -Xmx2g -jar app.jar

# Approach B: let the JVM compute by RAM percentage (test on target runtime)
java -XX:+UseZGC -XX:MaxRAMPercentage=60 -jar app.jar
```

**Do not accidentally combine both and expect simple proportional blending.** When `-Xmx` is explicitly set, check the effective runtime value with `-XX:+PrintFlagsFinal`. Do not pick 60% just because it is a round number; allocation headroom and off-heap overhead can shift the right ratio considerably.

## 12. Choosing the Mode Is Not Manually Tuning Young/Old Generations

From JDK 24 onward, Generational ZGC **automatically** manages young/old generations and heuristics within the collector. Users neither have to (nor are allowed to) toggle generational mode via `ZGenerational`.

Flag names familiar from G1/Parallel GC **do not map identically** to ZGC; for instance, do not look for a “G1NewSizePercent” equivalent assuming it sets ZGC young size. Check collector-specific options via `java -XX:+PrintFlagsFinal` and documentation for your exact JDK.

### Prioritized Tuning Order

1. **Confirm the active ZGC mode.**
2. **Measure latency, throughput, and CPU/RSS** on representative workloads.
3. **Set `-Xmx` large enough for live set + concurrent allocation headroom**.
4. Depending on memory goals, evaluate `-Xms`, `SoftMaxHeapSize`, and uncommit.
5. If bottlenecks remain, inspect GC logs/JFR alongside CPU throttling and allocation hotspots.
6. Consider advanced tuning options only with concrete evidence; leave adaptive heuristics alone when they work well.

This avoids “tuning by flipping as many flags as possible”. ZGC is engineered to self-tune generation sizes, GC thread counts, and tenuring within runtime-supported bounds.

## 13. When Is ZGC the Right Fit?

### 13.1. Benchmark ZGC If

- The service has strict tail-latency requirements.
- GC pauses contribute significantly to p99/p99.9.
- Large heaps make pauses under the current configuration unacceptable.
- The system has CPU/memory headroom for concurrent GC.
- Workloads run long enough with warm-up to measure differences reliably.
- The deployment uses a HotSpot JDK/platform compatible with ZGC.

### 13.2. Keep G1 If

- G1 already meets SLAs with good throughput, CPU, and memory usage.
- The application is primarily batch/throughput-oriented.
- Heap/workload is small and ZGC overhead offers no clear gain.
- Latency is dominated by DB, network, or lock contention.
- Container CPU/memory are tightly constrained and ZGC shows no advantage.
- Operations has limited observability or readiness to maintain another collector.

**There is no rule saying “heaps over X GiB require ZGC”.** Choose the collector based on actual SLAs, not a simple heap-size threshold.

### 13.3. Do Not Equate a Newer JDK with a New Collector

JDK 27 can still keep **G1 as its default**. Upgrading the JDK does not automatically switch the system to ZGC. To verify ZGC is active, look for `UseZGC=true` or equivalent confirmation in startup logs.

## 14. Fair G1 vs. ZGC Benchmarking Methodology

This is a collector comparison process, **not a formula dictating the outcome in advance**.

### 14.1. Hold Conditions Constant

- Same source commit, JAR, and container image (except VM flags).
- Same JDK major/update/vendor where possible.
- Same CPU/RAM/container limits, NUMA config, and OS.
- Same client count, request mix, payload sizes, and concurrency.
- Same warm-up, measurement duration, and background load.
- Same observability overhead.
- Multiple runs to reduce measurement noise.

### 14.2. Two Equivalent Configurations

```bash
# G1 baseline
java -XX:+UseG1GC -Xms1g -Xmx4g -Xlog:gc*:file=g1.log -jar app.jar

# ZGC experiment
java -XX:+UseZGC -Xms1g -Xmx4g -Xlog:gc*:file=zgc.log -jar app.jar
```

The example assumes a writable working directory and sufficient memory. **`-Xms1g -Xmx4g` is purely illustrative**, not a universal production recommendation. Also compare under equal total memory constraints rather than matching `-Xmx` while ignoring native footprint.

### 14.3. Required Metrics

| Group | Metric | Why |
| --- | --- | --- |
| **Application** | p50/p95/p99/p99.9 response latency | User-facing goal |
| **Throughput** | requests/s or jobs/s completed | Shows latency-vs-throughput price |
| **GC** | GC pause distribution, total/max pauses | Verifies the reason for considering ZGC |
| **ZGC** | Major/minor activity, allocation stalls, concurrent CPU | Detects headroom shortfalls |
| **Memory** | heap used/committed, live-set trend, process RSS | Prevents memory regressions |
| **CPU** | process CPU, GC threads CPU, container throttling | Concurrent GC consumes CPU |
| **Reliability** | OOM, restarts, error rate, timeouts | Collector must support stable operation |
| **Workload** | allocation rate, object lifetime, active sessions | Explains observed differences |

### 14.4. Interpreting Results

Hypothetical example:

```text
G1: p99.9 request latency = 120ms, throughput = 20k req/s
ZGC: p99.9 request latency = 75ms, throughput = 18k req/s
```

**These are hypothetical numbers illustrating a trade-off, not an actual benchmark.** If the SLA requires p99.9 under 80 ms and 18k req/s covers capacity, ZGC may fit. If minimum throughput is 19k req/s, this setup **fails** despite better tail latency.

Never celebrate lower total GC pauses while ignoring ZGC pushing CPU or throughput past limits.

### 14.5. Do Not Microbenchmark with `System.gc()`

A loop repeatedly calling `System.gc()` does not resemble a REST service's allocation profile. Collector behavior on explicit GC varies and flags like `-XX:+DisableExplicitGC` can disable it.

Better: run a load test whose object-lifetime distribution resembles production, measuring app latency and logs/JFR under realistic load.

## 15. Observing ZGC via JFR and JMX

### 15.1. Unified GC Logging Is JVM-Level Evidence

```bash
java -XX:+UseZGC -Xlog:gc*,safepoint -jar app.jar
```

When analyzing specifically:

- When do minor/major GC cycles occur?
- In which phases does GC stop application threads?
- Are there allocation stalls?
- Is CPU throttled while concurrent GC runs?
- After collection, how much heap used remains relative to max?
- Does `gc*` produce excessive log volume?

Log format and phase names vary by JVM version. **Do not promise every ZGC log contains the exact string “Minor Collection (Allocation Rate)”.** Parsers must match the target runtime.

### 15.2. JFR Adds Application-Level Timelines

JFR helps correlate GC events with:

- thread scheduling and CPU usage;
- allocation hotspots;
- custom application events;
- application-recorded latency spans;
- safepoint events when enabled/applicable.

**JFR does not replace application response-time histograms.** To select a collector, combine tail latency from load generators/metrics with the GC timeline.

### 15.3. JMX/MXBeans Reflect the Actual JVM

`GarbageCollectorMXBean` provides GC names and collection counts/times when supported by the runtime. Do not directly compare ZGC's “minor cycles” against G1's “young GC count” as identical units of work.

With generational ZGC, MXBeans named `Minor/Major Cycles` and `Pauses` can coexist. **Do not sum every bean count and claim it is the total number of physical GC cycles**, since multiple views/phases may report the same underlying event.

### 15.4. GC Logs and JFR Can Lack Business Context

A 2 GiB allocation burst might come from a legitimate batch job or an anomaly; GC only reports allocation pressure. To identify root causes, add metrics like queue depth, active sessions, request classes, cache entry counts, and workload phase.

## 16. Common Configuration Mistakes That Break Deployments

### Mistake 1 — Using `ZGenerational` on JDK 24+

```text
-XX:+UseZGC -XX:+ZGenerational
```

This is a **pattern to remove from configurations**, not a recommended command. Current ZGC has no such mode switch. On JDK 24 it may warn and be ignored; on newer JDKs it may cause startup failure.

**Fix:**

```bash
java -XX:+UseZGC -jar app.jar
```

### Mistake 2 — Assuming ZGC Is Selected Just Because the JDK Is New Enough

```bash
java -jar app.jar
```

Per JDK 27 HotSpot docs, the default collector is **G1**, unless specific flags/settings dictate otherwise. To use ZGC, select it explicitly.

### Mistake 3 — Placing `-XX:+UseZGC` After `-jar app.jar`

JVM flags in the wrong position do not take effect as intended. Place flags before `-jar` or the main class.

### Mistake 4 — Using Old Experimental Flags

`-XX:+UnlockExperimentalVMOptions` **is unnecessary** to enable ZGC since JDK 15. It is not a way to select modern generational behavior; do not add it merely because early Java 11 tutorials mentioned unlocking experimental features.

### Mistake 5 — Treating `SoftMaxHeapSize` as a Hard Ceiling

ZGC can exceed the soft max up to `-Xmx`. To protect containers, size both the container memory limit and `-Xmx` appropriately, leaving margin for native memory.

### Mistake 6 — Setting `-Xmx` Equal to the Container Memory Limit

The JVM has many regions outside the Java heap. This configuration risks an OOMKill even before the heap fills.

### Mistake 7 — Forcing `-Xms=-Xmx` to “Save RAM”

Pinning a high floor can **keep more heap committed**, rather than reducing footprint. If you want latency stability and accept the RAM footprint, evaluate it; if you want density and returning unused memory, consider a lower floor and uncommit.

### Mistake 8 — Comparing ZGC vs. G1 Across Different JDKs

Running G1 on Java 11 and ZGC on Java 27 and concluding the new collector is faster is a **confounded experiment**, because JIT, libraries, GC implementations, and container ergonomics all changed. Compare within the same JDK first, then run a migration matrix.

### Mistake 9 — Deciding Solely from Low GC Pauses

ZGC can lower pauses while reducing throughput or raising CPU overhead. Decide using end-to-end SLAs.

### Mistake 10 — Keeping Parsers Tied to Fixed GC Bean Names

JMX bean names and log formats evolve. For automated tooling, test against supported JDK versions and rely on flags/metadata rather than assuming every ZGC runtime emits one fixed string.

## 17. Real-World Scenarios and How to Choose

### A. Payment API Whose p99.9 Spikes During GC Pauses

1. Verify the app is currently using G1, not ZGC.
2. Check correlation between GC pauses and request spikes.
3. Run the same JDK/app with ZGC under the same memory limit.
4. Set `-Xmx` with sufficient headroom and evaluate CPU.
5. Re-measure p99.9, timeouts, error rate, and throughput.
6. If clearly improved, plan a canary/staged rollout.

**Never promise “ZGC guarantees every payment completes under 10 ms”** — transactions also involve network, databases, and locks.

### B. Batch ETL Allocating Many Temporary Objects Without Strict Pause SLAs

G1 or Parallel GC may achieve higher throughput; ZGC is only worthwhile if the workload genuinely hits a latency bottleneck. Avoid enabling ZGC merely because of “high allocations” without measuring cost.

### C. Service Needing Minimal RAM in Small Containers

First inspect live set, direct memory, thread count, and memory limits. ZGC needs headroom for concurrent GC and has collector overhead. For pure cost/density goals, compare against G1 before deciding.

### D. Existing App Upgrading from JDK 21 to JDK 25

The old configuration might contain:

```text
-XX:+UseZGC
-XX:+ZGenerational
```

On JDK 25, remove the second line. Use `-XX:+UseZGC`, run integration/load tests, and verify startup flags, GC logs, and latency. **Never use `-XX:-ZGenerational` trying to revert to the removed collector.**

### E. JDK 27 Startup Reports Unrecognized `ZGenerational`

Audit every source of JVM args, including service scripts, `JAVA_TOOL_OPTIONS`, Docker/Kubernetes manifests, and launcher configs. Delete that option from the **actual launch command**, then confirm `java -XX:+UseZGC -Xlog:gc -version` works.

### F. ZGC Is Active Yet Latency Remains High

Separate the causes:

- Are GC pauses actually high?
- Are allocation stalls occurring from insufficient headroom?
- Is CPU throttling happening while concurrent GC runs?
- Are network or DB calls the primary source of p99?
- Is there thread-pool queueing/backpressure, lock contention, or I/O trouble?
- Is heap used / live set growing unboundedly due to retention?

Do not blindly raise `-Xmx` if the root cause is a deadlock, thread starvation, or a slow query.

## 18. Current ZGC Deployment Checklist

Before finalizing a production configuration, verify:

- [ ] Runtime is a HotSpot/OpenJDK build supporting ZGC on the target OS/architecture.
- [ ] JDK version is explicit; on JDK 24+, ZGC is understood to be **generational-only**.
- [ ] Only `-XX:+UseZGC` is used to select ZGC, without legacy `ZGenerational`.
- [ ] Collector flags appear before `-jar`.
- [ ] `-Xmx` covers live set plus concurrent allocation headroom.
- [ ] Container memory limit leaves margin for non-heap memory.
- [ ] `-Xms`/`SoftMaxHeapSize`/uncommit align with latency and footprint goals.
- [ ] GC logs are captured, size-bounded, and do not expose sensitive data.
- [ ] `UseZGC=true` or `Using The Z Garbage Collector` is verified.
- [ ] Measured p50/p95/p99/p99.9, throughput, CPU, RSS, heap used/committed, and allocation stalls.
- [ ] G1 vs. ZGC benchmarked on the same JDK, workload, and infrastructure.
- [ ] Canary/rollback plan exists, startup errors are tested, and post-deploy monitoring is active.
- [ ] Root causes of memory leaks or allocation hotspots are fixed rather than masked by switching collectors.

This checklist is an **operational process recommendation**, not a list of prerequisites the JVM enforces before starting.

## 19. Self-Check Questions — With Answers

**1.** On JDK 27, which option runs generational ZGC?

**Answer:** `-XX:+UseZGC`. ZGC in the JDK 24+ line runs only in generational mode.

**2.** Do you need to add `-XX:+ZGenerational`?

**Answer:** No. `ZGenerational` was removed as a mode switch in JDK 24; on newer JDKs it may be ignored or trigger an unrecognized-option error.

**3.** If no GC flags are specified, what does JDK 27 HotSpot use by default?

**Answer:** G1, per the Oracle HotSpot JDK 27 tuning guide.

**4.** Is ZGC still experimental?

**Answer:** No. ZGC became a production feature in JDK 15.

**5.** Is `-XX:+UnlockExperimentalVMOptions` required to enable ZGC on JDK 25?

**Answer:** No; it is unnecessary for selecting current ZGC.

**6.** If Java source is compiled with `--release 11` and run on JDK 27, does ZGC behavior follow Java 11 or 27?

**Answer:** It follows the **JDK 27 JVM runtime** and JVM startup flags, not the source compatibility target.

**7.** On what idea does Generational ZGC divide the heap?

**Answer:** Separating short-lived/young objects from long-lived/old objects, leveraging the fact that most allocations die quickly to optimize GC work.

**8.** Does ZGC guarantee sub-millisecond p99.9 request latency?

**Answer:** No. GC pauses are only one component of latency; network, DB, locks, OS, JIT, and CPU saturation still contribute.

**9.** Why does ZGC need heap headroom?

**Answer:** Because the application continues allocating while the collector runs concurrently, requiring free space to serve allocations during collection.

**10.** Does `SoftMaxHeapSize=3g -Xmx4g` forbid ZGC from exceeding 3 GiB of heap?

**Answer:** No. 3 GiB is a soft target; ZGC can grow up to 4 GiB when needed to prevent stalls.

**11.** Does `-Xmx4g` mean the JVM process will never exceed 4 GiB RSS?

**Answer:** No. Native threads, metaspace, code cache, direct buffers, GC metadata, etc. sit outside the Java heap.

**12.** Does `-Xms=-Xmx` make ZGC return more memory to the OS when idle?

**Answer:** No. It pins a high minimum heap and can prevent uncommitting.

**13.** How can you quickly verify whether the JVM selected ZGC?

**Answer:** `java -XX:+UseZGC -Xlog:gc -version`, looking for `Using The Z Garbage Collector`; you can also inspect `UseZGC` with `PrintFlagsFinal`/`jcmd` or a HotSpot MXBean.

**14.** Is a program using `HotSpotDiagnosticMXBean` portable across all JVMs?

**Answer:** No. It is a HotSpot/JDK-specific API, usable only when the runtime provides the `jdk.management` module and supports it.

**15.** Does seeing the `ZGC Minor Cycles` bean prove all GC pauses are minor GCs?

**Answer:** No. Bean names are implementation-specific metadata; inspect logs, JFR, and collection types rather than summing counters blindly.

**16.** Why must ZGC and G1 be compared on the same JDK?

**Answer:** To prevent results from being skewed by changes in JIT, runtime libraries, or GC implementations across JDK versions.

**17.** If ZGC lowers GC pauses yet throughput drops below SLA, should it be deployed?

**Answer:** Not necessarily. Evaluate latency, throughput, CPU, RSS, and reliability budgets together.

**18.** Can you switch collectors after the JVM has started using `System.setProperty("UseZGC", "true")`?

**Answer:** No. The collector is selected at JVM startup via VM options; Java system properties do not switch the collector of a running process.

**19.** With a 2 GiB container limit, should you set `-Xmx2g`?

**Answer:** Not by default. Reserve memory for native/non-heap allocations and overhead, and measure in practice.

**20.** When an app has a leak holding unbounded references, does switching from G1 to ZGC fix the leak?

**Answer:** No. Collectors only reclaim unreachable objects; if the app retains strong references, memory can still grow until OOM.

**21.** Why does `-XX:+UseZGC` placed after `-jar app.jar` fail to enable ZGC?

**Answer:** Because it becomes an application argument, not a JVM startup option parsed before `-jar`.

**22.** Does lowering `-XX:ZUncommitDelay` always improve latency?

**Answer:** No. Uncommitting sooner can cut idle footprint but increase commit/uncommit churn on bursty workloads.

**23.** If `ZGenerational` on JDK 24 only warns and is ignored, why remove it anyway?

**Answer:** It no longer selects any mode, and newer JDKs may reject it outright. Clean configurations use `-XX:+UseZGC` and avoid depending on obsolete option behavior.

**24.** Does current ZGC automatically size its generations?

**Answer:** Yes, per Generational ZGC's adaptive design; there is no need to split young/old manually with a `ZGenerational` flag.

**25.** What is the most important KPI when choosing ZGC for a web service?

**Answer:** System-goal KPIs: end-to-end tail latency alongside throughput, CPU, memory, and reliability budgets. GC pause distribution is diagnostic data, not a substitute for application SLAs.

## 20. Official and Current References

1. [Oracle JDK 27 — HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): current guide (09/2026), confirming collector selection and benchmarking guidance.
2. [Oracle JDK 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html): G1 default, using `-XX:+UseZGC` for ZGC, latency-driven selection.
3. [Oracle JDK 27 — java command options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `UseZGC`, `-Xms`/`-Xmx`, unified logging, JVM flags.
4. [Oracle JDK 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): generational-only since JDK 24, `SoftMaxHeapSize`, uncommit, and heap sizing.
5. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms removal of non-generational ZGC under JEP 490.
6. [OpenJDK JEP 490 — Remove the Non-Generational Mode](https://openjdk.org/jeps/490): move to generational-only in JDK 24.
7. [OpenJDK JEP 474 — Generational Mode by Default](https://openjdk.org/jeps/474): JDK 23 making generational the default.
8. [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): design basis for the generational collector.
9. [OpenJDK JEP 377 — ZGC Production](https://openjdk.org/jeps/377): ZGC promoted to production in JDK 15.
10. [Oracle JDK 15 release notes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html): `-XX:+UseZGC` no longer requires experimental unlock.
11. [Oracle Java SE 11 — java tool](https://docs.oracle.com/en/java/javase/11/tools/java.html): unified GC logging syntax still valid on modern JDKs.
12. [Oracle Java SE 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): inspecting collector metadata with JMX.
13. [Oracle Java SE 11 — HotSpotDiagnosticMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html): reading VM options and HotSpot diagnostics.
14. [Oracle JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirming JDK 27 released 2026-09-15, avoiding draft or future specs.

### Lesson Takeaways

**JDK 24–27: select ZGC with `-XX:+UseZGC`, and the collector runs exclusively as _Generational ZGC_.** Do not add removed `ZGenerational` flags. Keep G1 as the baseline, verify the collector via logs/VM flags, size `-Xmx` for live set plus headroom, distinguish `SoftMaxHeapSize` from hard limits, measure p99/p99.9 alongside throughput/CPU/RSS, and decide strictly on realistic workloads.