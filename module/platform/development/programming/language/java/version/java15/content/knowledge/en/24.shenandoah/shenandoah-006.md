# Shenandoah Modes and Options Still Supported by the Current JDK (Java 15+)

## 1. Practical problem to solve

**Shenandoah GC** is HotSpot/OpenJDK's concurrent garbage collector targeting low application pause times (*GC pauses*) even with large heaps. The feature reached **production status in OpenJDK 15** via [JEP 379](https://openjdk.org/jeps/379). Yet an article or command for “Shenandoah” may fail to run on the **deployed JDK binary**.

For example: a developer laptop has Shenandoah, while the production Docker image uses a JDK build that omits this collector; or newer documentation introduces **generational Shenandoah** while the service still runs JDK 21/24. Some options are valid only in **single-generation mode** and invalid when switching to **generational mode**.

Therefore, three distinct questions must be answered:

1. **Which JDK/HotSpot documentation covers the feature?** Distinguish release versions and production status.
2. **Is the feature present in the exact running runtime?** Inspect vendor, VM implementation, OS/CPU architecture, build, and test the flag.
3. **Does the feature meet SLOs on real workloads?** Successful startup is not proof of meeting latency, throughput, and memory budgets.

This lesson focuses on **Shenandoah modes, heuristics, and options still supported by modern JDKs**. Obsolete or build-dependent options are mentioned only to prevent misuse; legacy/experimental modes are not taught as production configurations.

## 2. Distinguishing collector, mode, and heuristic

These three concepts **are not interchangeable**:

| Configuration layer | Example | Meaning |
| --- | --- | --- |
| Select **collector** | `-XX:+UseShenandoahGC` | Instructs HotSpot to use Shenandoah instead of the default GC |
| Select **mode** | `-XX:ShenandoahGCMode=satb` or `generational` | Defines the region-organization and barrier algorithm/strategy |
| Select **heuristic** | `-XX:ShenandoahGCHeuristics=adaptive` | Adjusts when and how aggressively GC cycles start within the chosen mode |

Crucial distinction: **`ShenandoahGCHeuristics=generational` is wrong**, because `generational` is a **mode**, not a heuristic. Likewise, `adaptive` is not a collector and does not switch Shenandoah to generational.

Deliberate syntax on a **supporting HotSpot JDK 25+**:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -XX:ShenandoahGCHeuristics=adaptive -jar app.jar
```

Until availability on the target build is verified, that is **only a candidate configuration**, not a default command to copy onto every host.

## 3. Current Shenandoah modes per JDK 27 documentation

At the time of writing, **Oracle JDK 27 — The java Command** lists two main modes:

| Mode | Flag | Mechanism | Status / usage |
| --- | --- | --- | --- |
| **SATB (single-generation)** | `-XX:ShenandoahGCMode=satb` | Snapshot-at-the-beginning; concurrent mark–evacuate–update, **single generation** | Supported; **Shenandoah's default mode in JDK 27 documentation** |
| **Generational Shenandoah** | `-XX:ShenandoahGCMode=generational` | Concurrent GC with **young/old generations**, aiming to optimize high-allocation workloads | **Production feature since JDK 25** (JEP 521), provided the distribution/CPU/OS includes the feature |

**SATB is not “removed legacy.”** Even though its name corresponds to the traditional single-generation model, JDK 27 documentation still lists `satb` as a supported mode and the default in that release.

**Generational does not enable automatically upon upgrading to JDK 25/26/27**: per JDK 27 docs, the default `ShenandoahGCMode` remains `satb`. To use generational, specify the mode explicitly while verifying both the binary and provider.

### 3.1. Release milestones to remember

- **Java 15 / JEP 379:** Shenandoah reached production status in OpenJDK, though not every JDK distribution/build bundles it.
- **JDK 24:** included generational Shenandoah development work in certain builds, yet **do not treat this mode as a general production baseline** on JDK 24.
- **JDK 25 / JEP 521:** Generational Shenandoah was finalized and brought to **production**.
- **JDK 27:** the man page documents `satb` and `generational`, with `satb` as default. Do not infer default modes for future JDKs without checking that version's docs.

**Production takeaway:** If running JDK 17 or 21 and wanting `generational` mode, do not merely copy flags from JDK 25+ articles. Determine which JDK line your organization supports, upgrade, and test on an approved artifact first.

## 4. Which heuristics are supported?

In JDK 27, `-XX:ShenandoahGCHeuristics=` has three published values:

| Heuristic | Meaning | Valid with which mode? |
| --- | --- | --- |
| **`adaptive`** | Adjusts when GC runs, trying to preserve enough free heap regions for app allocations | **SATB and generational**; default |
| **`static`** | Triggers collection based on a configured free-heap threshold | **SATB**, not used with generational per JDK 27 contract |
| **`compact`** | Tends to run GC more often aiming to reclaim heap space more aggressively | **SATB**, not used with generational per JDK 27 contract |

**Important constraint:** When `ShenandoahGCMode=generational`, JDK 27 documentation specifies **only the `adaptive` heuristic is supported**. Thus the following example **is not a valid production configuration** under that contract:

```text
-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -XX:ShenandoahGCHeuristics=static
```

Never try arbitrary flags to bypass checks; switch back to `adaptive` or choose SATB if benchmarks and policy allow.

### 4.1. Choose `adaptive` before fine-tuning

If you only need to enable the collector:

```bash
java -XX:+UseShenandoahGC -Xlog:gc=info -jar app.jar
```

When the deployed binary defaults to `satb` and `adaptive` as in JDK 27, that command selects Shenandoah with those defaults. If the application prefers explicit configuration:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -XX:ShenandoahGCHeuristics=adaptive -Xlog:gc=info -jar app.jar
```

This is an easy-to-explain starting point. There is no need to change heuristics before evidence shows the default misses p99 latency or footprint goals.

### 4.2. Are `static` and `compact` new “modes”?

**No.** Those two options are heuristics controlling *when* collection cycles trigger for SATB. They do not convert SATB into generational, do not change application APIs, and do not guarantee SLA compliance.

- `static`: suited for exploring threshold-based triggering policies under highly specific workloads and comparative measurements.
- `compact`: can prioritize stronger memory reclamation at the expense of more GC cycles or higher CPU cost; requires benchmarking.
- `adaptive`: recommended baseline default; if changed, document it in deployment manifests and compare metrics.

**Do not assume “compact” always shrinks heap usage or makes the app faster.** Each heuristic's effectiveness depends on allocation pattern, memory pressure, CPU quota, and concurrency.

## 5. Groups of Shenandoah options worth considering

| Option / command | Role | Notes |
| --- | --- | --- |
| `-XX:+UseShenandoahGC` | Enable collector | Collector must exist in the binary and platform |
| `-XX:ShenandoahGCMode=satb` | Select SATB single-generation | Supported in JDK 27 documentation |
| `-XX:ShenandoahGCMode=generational` | Select generational | Production feature since JDK 25; verify runtime |
| `-XX:ShenandoahGCHeuristics=adaptive` | Default heuristic | Supported choice for generational |
| `-XX:ShenandoahGCHeuristics=static` / `compact` | Tune SATB behavior | **Do not** combine with generational per JDK 27 |
| `-Xms` / `-Xmx` | Initial / maximum heap size | Size per memory budget, allocation rate, headroom |
| `-Xlog:gc=info` | Basic GC logging to verify collector | Check `Using Shenandoah`, then analyze logs |
| `-Xlog:gc+init=info` | Log GC initialization info (when provided by runtime) | Useful to inspect mode/heap/CPU at GC init |
| `-XX:+PrintFlagsFinal` | Print VM flag values processed by HotSpot | Inspect effective mode/heuristic; does not replace startup test |
| `-XX:ConcGCThreads` / `-XX:ParallelGCThreads` | Limit concurrent / stop-the-world GC workers | Advanced tuning; do not change without CPU/latency measurements |
| `jcmd <PID> VM.flags` | View flags of a running JVM | Requires attach permission; not mandatory inside every container |

`-XX` options are **HotSpot-specific**, not Java SE API guarantees. Option names can change across versions/vendors, so treat this table as a **verification checklist**, not a promise that every VM accepts all of them.

### 5.1. Heap and uncommit

Shenandoah needs **memory headroom** to continue concurrent collection while the application allocates. An `-Xmx` too small for the allocation rate/working set can lead to GC pressure, allocation stalls, or cycles failing to keep up.

`-Xms` sets initial heap; `-Xmx` sets the heap cap. Mechanisms that return committed memory (*uncommit*) only operate when the JVM can shrink committed heap: if `-Xms` equals `-Xmx`, do not expect the heap to shrink below that floor.

Do not copy `-Xms`/`-Xmx` constants from the internet as universal settings. **Heap is not total RSS**; there are also native memory, direct buffers, metaspace, thread stacks, and GC overhead.

### 5.2. Thread counts and CPU quota

`-XX:ConcGCThreads` and `-XX:ParallelGCThreads` affect CPU resources spent on GC. These adjustments are sensitive to CPU quotas and service load. Normally start with JVM-computed defaults (*ergonomics*), then measure:

- p99/p99.9 request latency and GC pauses;
- application/GC CPU usage;
- allocation rate and allocation stalls;
- throughput, RSS, and total GC cycles.

Do not raise concurrent threads endlessly expecting pauses to drop automatically; concurrent GC also competes with the application for CPU.

## 6. Verification workflow on the exact target JDK

### Step 1 — identify vendor, JVM, build, OS, and image

Run on the service's exact runtime:

```bash
java -version
java -XshowSettings:properties -version
```

Collect `java.version`, `java.runtime.version`, `java.vendor`, `java.vm.name`, `java.vm.version`, `os.name`, `os.arch`, the real `java` path, and the image digest if containerized.

**A dev machine proves nothing about production:** the same Java version may use a different JDK distribution. On non-HotSpot VMs (such as OpenJ9), do not blindly apply HotSpot's Shenandoah flags.

### Step 2 — run a startup smoke test

On a **HotSpot** expected to support Shenandoah:

```bash
java -XX:+UseShenandoahGC -Xms128m -Xmx256m -Xlog:gc=info -version
```

Verify:

1. **Exit code = 0**.
2. GC startup log contains `Using Shenandoah`.
3. No `Unrecognized VM option`, `Option -XX:+UseShenandoahGC not supported`, or JVM creation errors.

If startup fails, mark **UNAVAILABLE** for that binary. **Never remove the flag and still claim Shenandoah is active.**

`-Xms128m -Xmx256m` is purely a heap size for the smoke test. Production workloads require independent sizing and measurement.

### Step 3 — confirm SATB mode and heuristic

Once Shenandoah is confirmed available and you want SATB:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -XX:ShenandoahGCHeuristics=adaptive -Xms128m -Xmx256m -Xlog:gc=info -version
```

To view HotSpot's processed flags in detail:

```bash
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
```

In the long output, find `UseShenandoahGC`, `ShenandoahGCMode`, and `ShenandoahGCHeuristics`. For example, seeing `UseShenandoahGC = true`, `ShenandoahGCMode = satb`, and `ShenandoahGCHeuristics = adaptive` is helpful evidence that **the JVM resolved the expected configuration**.

Combine **exit code and GC logs**, because a flag name appearing in the VM flag list alone does not prove the collector was chosen or started cleanly.

### Step 4 — confirm generational only on supporting builds

On a **JDK 25+ with production generational Shenandoah**, test:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -XX:ShenandoahGCHeuristics=adaptive -Xms128m -Xmx256m -Xlog:gc=info -version
```

Results apply only to the **verified JDK binary**. Older runtimes or vendors omitting the mode may report unsupported. **Do not automatically add `-XX:+UnlockExperimentalVMOptions` to force a non-production configuration**, especially when guidelines require using only currently valid practices.

**The test run below used Zulu JDK 24 and verified SATB only**; it does not claim to have verified generational Shenandoah on JDK 25+.

### Step 5 — inspect the service after startup

Inspect service GC logs or use `jcmd` where permitted:

```text
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

This is illustrative syntax; replace `<PID>` with the actual process ID. In containers, namespaces and security policies may block attach; rely on startup logs, metrics, and JFR as permitted by infrastructure.

**Do not use GC MXBean names as the sole check for mode.** Multiple modes can expose similar bean names; combine VM flags, init logs, and documentation.

## 7. Runnable Java 17+ example: observing the collector and runtime flags

This program requires no external libraries and makes no prior assumptions about vendor or GC bean names. It prints the active **Java version, JDK vendor, VM implementation, GC MXBeans, and JVM arguments**.

Create **`ShenandoahSupportProbe.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.stream.Collectors;

public class ShenandoahSupportProbe {
    public static void main(String[] args) {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        System.out.println("javaFeature=" + Runtime.version().feature());
        System.out.println("javaVendor=" + System.getProperty("java.vendor"));
        System.out.println("vmName=" + System.getProperty("java.vm.name"));
        System.out.println("gcBeans=" + ManagementFactory.getGarbageCollectorMXBeans()
                .stream()
                .map(GarbageCollectorMXBean::getName)
                .sorted()
                .collect(Collectors.joining(", ")));
        System.out.println("jvmArgs=" + runtime.getInputArguments());
    }
}
```

Compile on JDK 17 or newer:

```bash
javac --release 17 ShenandoahSupportProbe.java
```

Run each configuration in **a fresh process**:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -XX:ShenandoahGCHeuristics=adaptive -Xms128m -Xmx256m -Xlog:gc=info -cp . ShenandoahSupportProbe
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -XX:ShenandoahGCHeuristics=static -Xms128m -Xmx256m -Xlog:gc=info -cp . ShenandoahSupportProbe
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb -XX:ShenandoahGCHeuristics=compact -Xms128m -Xmx256m -Xlog:gc=info -cp . ShenandoahSupportProbe
```

**These commands target SATB** and run only if the build includes Shenandoah. To test generational, use the separate command from Step 4 after confirming JDK 25+ and vendor support. The program's Java bytecode does not need recompiling when changing collectors; **GC is selected via JVM startup flags**.

### 7.1. Verified stdout observed on Azul Zulu JDK 24

The program compiled cleanly with `javac --release 17` and ran on **Azul Zulu OpenJDK 24.0.2+12**. These are **observed results on one specific build**, not mandatory output on every JVM.

**SATB + adaptive**, program stdout (excluding timestamped GC log lines):

```text
javaFeature=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
gcBeans=Shenandoah Cycles, Shenandoah Pauses
jvmArgs=[-XX:+UseShenandoahGC, -XX:ShenandoahGCMode=satb, -XX:ShenandoahGCHeuristics=adaptive, -Xms128m, -Xmx256m, -Xlog:gc=info]
```

**SATB + static**:

```text
javaFeature=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
gcBeans=Shenandoah Cycles, Shenandoah Pauses
jvmArgs=[-XX:+UseShenandoahGC, -XX:ShenandoahGCMode=satb, -XX:ShenandoahGCHeuristics=static, -Xms128m, -Xmx256m, -Xlog:gc=info]
```

**SATB + compact**:

```text
javaFeature=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
gcBeans=Shenandoah Cycles, Shenandoah Pauses
jvmArgs=[-XX:+UseShenandoahGC, -XX:ShenandoahGCMode=satb, -XX:ShenandoahGCHeuristics=compact, -Xms128m, -Xmx256m, -Xlog:gc=info]
```

In all three runs, the GC startup log printed **`Using Shenandoah`** and the process completed with **exit code 0** on the tested binary.

**Without `-XX:+UseShenandoahGC`**, the same tested JDK picked G1 with GC beans `G1 Concurrent GC, G1 Old Generation, G1 Young Generation`. This serves as a reminder that **a JDK having Shenandoah does not mean Shenandoah is enabled by default**.

These outputs do not prove **JDK 24 has production generational Shenandoah**; the program only tested SATB. Passing `static`/`compact` with SATB also does not mean they work with generational mode.

## 8. Comparing which configurations are valid

| Runtime condition | Candidate configuration | Conclusion |
| --- | --- | --- |
| HotSpot with Shenandoah, want default | `-XX:+UseShenandoahGC` | PASS if JVM starts and GC log confirms |
| HotSpot with Shenandoah SATB | `ShenandoahGCMode=satb` + heuristic `adaptive` | Documented in JDK 27; still test on binary |
| SATB testing another heuristic | `ShenandoahGCHeuristics=static` or `compact` | Use only after testing on runtime and benchmarking |
| JDK 25+ build with generational | `ShenandoahGCMode=generational` + `adaptive` | PASS when startup succeeds, mode/log match, and vendor supports |
| Generational + `static`/`compact` | Not a documented supported combination in JDK 27 | Do not deploy; use `adaptive` |
| Runtime does not package Shenandoah | Any `UseShenandoahGC` | UNAVAILABLE; choose another JDK build or collector per policy |
| Non-HotSpot VM implementation | HotSpot `-XX` Shenandoah flags | Do not assume portable; check that VM's docs |
| Flag accepted yet poor p99/SLO | Any mode/heuristic | Do not accept just because startup PASSED; re-benchmark |

**Every verdict must be tied to JDK version + vendor + build + OS/architecture + container image digest.** Changing images or CPU architectures requires re-running the availability probe rather than keeping old conclusions.

### 8.1. When a flag is rejected

If the command fails with `Unrecognized VM option`, `Option ... not supported`, or `Could not create the Java Virtual Machine`:

1. Check `java -version`, `java.vm.name`, and runtime path.
2. Cross-check flags against the **JDK man page for that exact version**.
3. Verify mode/heuristic combinations are valid.
4. Confirm the binary contains Shenandoah and the platform is supported.
5. Record exit code, stderr/GC init logs, and status **UNAVAILABLE**.
6. Never let deployment silently drop the flag while claiming Shenandoah is active.

Do not try random undocumented flags just to bypass checks. If an application must run on a JDK lacking Shenandoah, pick another supported collector and benchmark clearly—never claim it is the same configuration.

## 9. Benchmarking and operations: an accepted mode may not fit the workload

Shenandoah aims to cut **stop-the-world GC pauses**, yet the concurrent collector still consumes CPU and memory. A `java -version` check proves feature availability; it **cannot prove** production load will enjoy good tail latency.

When comparing SATB, generational Shenandoah, and baseline G1, inspect:

| Metric group | What to observe |
| --- | --- |
| **p99/p99.9 request latency** | Does the service's end-to-end SLO pass? |
| **GC pause distribution** | Max/p99 GC pauses, safepoint durations |
| **CPU** | How background GC workers compete with application threads |
| **Allocation rate / allocation stalls** | Does GC keep pace with allocations? |
| **Throughput / error rate** | Is requests/sec dropping or are errors rising? |
| **Heap used/committed, RSS** | Does actual memory fit inside the container limit? |
| **Concurrent, degenerated, full cycles** | Is there GC pressure or fallback to unfavorable cycles? |
| **Startup/warmup and peak load** | Is the collector stable during rollouts and traffic spikes? |

Use **GC unified logging** and, when appropriate, **Java Flight Recorder (JFR)**:

```bash
java -XX:+UseShenandoahGC -Xlog:gc*,safepoint=info -jar app.jar
```

```bash
java -XX:+UseShenandoahGC -XX:StartFlightRecording=duration=120s,filename=shenandoah-review.jfr,settings=profile -jar app.jar
```

`gc*` logs can become large; in production configure level, retention, rotation, and access controls. JFR has overhead and can capture sensitive data depending on events; record only per policy. Never call `System.gc()` repeatedly to evaluate GC quality under natural app load.

### 9.1. Variables that must remain constant during comparisons

- Same application and dependencies.
- Same request mix, payloads, concurrency, and allocation profile.
- Same CPU quota, memory limit, workload duration, and warm-up.
- Same JDK build/vendor when the goal is **comparing heuristics or modes**.
- Multiple measurement runs to avoid judging from a lucky single trial.
- A **G1 baseline** before concluding Shenandoah brings net gains.

If comparing different JDK distributions, document all VM/patch/JIT differences instead of blaming all performance variance on GC.

## 10. Example application in containers and CI/CD

A sound CI pipeline before migrating a service to Shenandoah:

```text
1. Verify java -version inside the exact image.
2. Confirm HotSpot and Shenandoah exist in the binary.
3. Start JVM with the exact GC mode and heuristic planned for deployment.
4. Archive exit code, flags, GC init log, runtime/vendor/build.
5. Run application smoke tests; if failed, block deployment.
6. Run load/stress tests against SLOs (p99/p99.9, CPU, RSS, throughput).
7. Canary rollout and monitor metrics with rollback ready.
```

On a **JDK 25+ build with generational Shenandoah**, manifests might configure:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms512m -Xmx1024m -Xlog:gc=info -jar app.jar
```

`512m` and `1024m` are **purely illustrative numbers**, not recommended settings for every app. Heap sizing must leave native-memory headroom, especially in memory-limited containers.

If the runtime lacks `generational` support, deployment must report **incompatible** so the binary is updated or the mode revised via review. Never add experimental flags to turn a missing production feature into a fake success.

## 11. Common misconceptions

1. **“Java 15 has production Shenandoah so every JDK 15+ has it.”** False: depends on vendor/build/platform.
2. **“Same Java version means same HotSpot flags.”** False when using a different JVM implementation.
3. **“`satb` is removed legacy mode.”** False: JDK 27 still supports it and uses it by default.
4. **“Generational Shenandoah auto-enables in JDK 25.”** False: JDK 27 still defaults to `satb`.
5. **“`ShenandoahGCHeuristics=generational` is valid syntax.”** False: `generational` belongs to `ShenandoahGCMode`.
6. **“Generational + `static` or `compact` is supported like SATB.”** False per JDK 27 documentation: only `adaptive`.
7. **“`static`/`compact` definitely reduce latency.”** False: requires benchmarking.
8. **“If JDK docs list the flag, the build definitely contains the GC.”** False: only a startup test confirms the actual binary.
9. **“GC startup PASS means latency SLOs pass.”** False: measure real workloads.
10. **“`gcBeans` names are identical across all JDKs.”** False: depends on VM/build, often with multiple beans.
11. **“Setting `-Xmx` equal to container RAM is safe.”** False: native memory and GC overhead remain.
12. **“`ShenandoahGCMode` can be switched dynamically in a running JVM.”** False: collector/mode are chosen at JVM startup.
13. **“Just add `UnlockExperimentalVMOptions` to enable missing features.”** False: not how production support is validated.
14. **“One measurement showing small GC pauses is enough.”** False: check p99, CPU, RSS, throughput, and peak load.
15. **“If the option errors, remove the flag and still report using Shenandoah.”** False: that misreports configuration; fail deployment instead.

## 12. Current Shenandoah verification checklist

- [ ] Identified **vendor, build/update, JVM implementation, OS/architecture, image digest** of the deployed runtime.
- [ ] Checked release notes and Java launcher/GC docs for the **exact JDK major version**.
- [ ] Tested `-XX:+UseShenandoahGC`, checking exit code and `Using Shenandoah` in logs.
- [ ] Confirmed `satb` or `generational` mode on the exact binary rather than guessing from version.
- [ ] If choosing generational, verified JDK 25+ and a distribution supporting that production mode.
- [ ] With generational, kept heuristic as `adaptive`.
- [ ] If using `static`/`compact`, verified mode is SATB and benchmarked.
- [ ] Recorded `UseShenandoahGC`, `ShenandoahGCMode`, and `ShenandoahGCHeuristics` from flags/logs.
- [ ] Sized `-Xms`/`-Xmx` for workload and container memory headroom.
- [ ] Measured p99/p99.9, pauses, CPU, RSS, allocation stalls, and throughput.
- [ ] Verified runtime GC via startup logs, MXBeans/`jcmd` where permitted.
- [ ] Maintained CI smoke tests, canary, rollback, and regression tests after every JDK image update.

**Summary:** `-XX:+UseShenandoahGC` selects the collector; `-XX:ShenandoahGCMode=satb|generational` selects the mode; `-XX:ShenandoahGCHeuristics=adaptive|static|compact` tunes the heuristic per mode. In JDK 27, **SATB is default**, while **generational is a production mode on supporting JDK 25+ builds using only the `adaptive` heuristic**. Always verify on the **actual binary** and measure SLOs before rolling out; never mechanically copy flags from another JDK.

## 13. Official, still-valid documentation

- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:+UseShenandoahGC`, `ShenandoahGCMode` (SATB/generational), `ShenandoahGCHeuristics` (adaptive/static/compact), and the generational adaptive-only constraint.
- [Oracle Java SE 27 — HotSpot Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): selecting a GC and measuring performance.
- [OpenJDK JEP 379 — Shenandoah Production](https://openjdk.org/jeps/379): promoting Shenandoah to production in Java 15.
- [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): production generational mode in JDK 25.
- [Java SE 27 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): inspecting collector names and MXBeans.
- [Java SE 27 — ManagementFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ManagementFactory.html): `getRuntimeMXBean()`, `getGarbageCollectorMXBeans()`.
- [Java SE 27 — RuntimeMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/RuntimeMXBean.html): inspecting VM input arguments.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): version milestones, changes, and current notices; also verify vendor release notes for the running binary.

This lesson covers features and practical checks still supported in modern Java, avoiding experimental Shenandoah setups from older JDKs and options unpublished for current modes.