# Verifying Collector Capabilities Against the Deployed JDK Documentation (Java 11+)

## 1. Why Must You Verify Collectors Against the Exact Running JDK?

In **Low-Latency GC**, you cannot choose a garbage collector purely from a statement like “Java supports ZGC/Shenandoah” in a blog post, a JEP page, or documentation for a different JDK release. You must verify the **actual deployed JDK binary**, including major/update version, vendor/build, OS/CPU, production vs. experimental status, accepted JVM flags, which collector is **actually running**, and its **effectiveness on your workload**.

For example, two applications both written for **Java 11** might be deployed on two different vendors' JDK 11u binaries. One build may bundle Shenandoah; the other may not. Meanwhile, JDK 25 ships Generational ZGC and Generational Shenandoah as product features, yet that **does not mean** an earlier Java 11 binary possesses those modes.

Principle:

> **JEPs and docs establish version-level design capability; startup probes verify whether the binary can enable a collector; runtime logs and MXBeans verify which collector is active; benchmarks verify whether the SLO is met.** Never substitute one layer for another.

Five-layer verification flow:

```text
[1] Runtime identity
    JDK major/update, vendor/build, VM, OS/architecture, container
        |
[2] Documentation
    GC Tuning Guide + release notes + vendor support matrix
        |
[3] Capability probe
    Launch a fresh JVM with collector flags; inspect exit code / stderr
        |
[4] Active collector
    GC logs, jcmd VM.flags, GarbageCollectorMXBean
        |
[5] Load test
    GC pause p99, request tail latency, throughput, CPU, heap, RSS
        |
        v
    Evidence-backed deployment / canary decision
```

The question “**can it be enabled**” differs from “**should it be enabled**”. A VM accepting `-XX:+UseZGC` does not mean ZGC handles your workload better than G1 under your CPU, memory, and latency constraints.

## 2. Collectors to Know When Targeting Low Latency

| Collector | Characteristics | When to Evaluate | Trade-Offs to Measure |
| --- | --- | --- | --- |
| **G1** | Region-based collector, mostly concurrent with stop-the-world phases; pause-time goal | Default baseline across many server-class HotSpot JDK 11+ builds | `MaxGCPauseMillis` is soft; tail pauses can still exceed target |
| **ZGC** | Concurrent low-pause GC; **generational** on modern JDKs | Very tight P99/p99.9 latency, large heaps, or G1 pause tails hard to meet | CPU for concurrent GC, heap/headroom, allocation stalls, throughput, and footprint |
| **Shenandoah** | Concurrent mark/evacuation/compaction to cut pauses | When the vendor binary **supports it** and low-pause goals align | Vendor/build support, `satb`/`generational` mode, concurrent CPU/memory overhead |
| **Parallel** | High throughput with parallel collection, still stop-the-world | Batch/offline or systems without strict pause SLAs | Pauses can be substantial |
| **Serial** | Simple collector with minimal auxiliary overhead | Very small machines / few CPUs once load-tested | Unsuitable for strict pause targets on large heaps |

**G1** is chosen by default across many HotSpot configurations in modern JDKs. Yet “default” depends on ergonomics: CPU, RAM, container limits, VM implementation, and flags passed by launch scripts. Always **observe directly** rather than relying on assumptions.

**ZGC and Shenandoah** execute most work concurrently with the application; this lowers pauses without eliminating GC cost. Concurrent GC CPU still competes with business threads, and tight heap headroom can still trigger stalls, fallback collections, or OOM. There is no promise of “every pause under 1 ms” across all conditions.

**Do not recommend CMS for new deployments.** Concurrent Mark-Sweep was deprecated in JDK 9 and **removed in JDK 14**. Historical JDK 11 documentation may still mention `UseConcMarkSweepGC`, but it is not a current option for designing new deployments. The existence of old documentation does not bring back a removed collector.

## 3. Feature Timeline — OpenJDK Milestones Do Not Replace Vendor Support Matrices

| Version / Milestone | G1 | ZGC | Shenandoah |
| --- | --- | --- | --- |
| **JDK 11** | G1 built-in, default on many servers | **Experimental**, JEP 333; platform/build limits | **Not automatically present in every binary**. Some JDK 11u vendors backport it as a build opt-in |
| **JDK 12** | Present | Continuing development | Shenandoah integrated into mainline under JEP 189, experimental |
| **JDK 15** | Present | **Production feature**, JEP 377 | Present in builds/vendors that ship it |
| **JDK 17 (LTS)** | Present | Non-generational ZGC at this milestone | Support depends on build/vendor; many OpenJDK builds include it |
| **JDK 21 (LTS)** | Present | **Generational ZGC opt-in** under JEP 439: `-XX:+ZGenerational` with `-XX:+UseZGC` | Do not treat generational Shenandoah as a standard mode here |
| **JDK 23** | Present | **Generational ZGC becomes default** when ZGC is chosen; non-generational deprecated, JEP 474 | Build-specific |
| **JDK 24** | Present | **Non-generational mode removed**, JEP 490 | Generational Shenandoah **experimental**, JEP 404, if vendor build includes it |
| **JDK 25 (LTS)** | Present | Generational ZGC only | Generational Shenandoah becomes a **product feature** under JEP 521, yet **not in every binary** |
| **JDK 27** | Present in current Oracle HotSpot GC guide | Present in Oracle guide, generational | Must check vendor build and JDK release notes; do not assume Oracle and every OpenJDK distro match |

This is an **evolutionary reference table**, not a production support guarantee for any specific environment. Only **exact version + update + vendor/build + OS/architecture + running binary** is authoritative.

### Transitions That Commonly Break Old Scripts

1. **JDK 11 ZGC** was experimental: typically needed `-XX:+UnlockExperimentalVMOptions -XX:+UseZGC`, and not all CPUs/OSes/builds supported it.
2. **JDK 15 ZGC** became a production feature: consult the docs for the running JDK version for flags and limits.
3. **JDK 21 Generational ZGC** was opt-in via `-XX:+ZGenerational`; using `-XX:+UseZGC` alone on JDK 21 selected different default behavior than JDK 25.
4. **JDK 23** made generational mode the default when ZGC is selected.
5. **JDK 24+** completely removed non-generational ZGC. The JDK 21 `ZGenerational` flag is **no longer needed** and may become obsolete/ignored; a successful startup does not prove the flag still has an effect.
6. **Generational Shenandoah**: JDK 24 experimental (JEP 404), JDK 25 product feature (JEP 521), yet **Shenandoah must be present in the binary** and the proper mode selected.
7. For **JDK 11u Shenandoah backports**, support varies by vendor and update release; never say “every Java 11 has it” simply because the Shenandoah project maintained Java 11u support.

Upgrading the major JDK while keeping identical launch flags **does not guarantee identical GC behavior**, since defaults and collector algorithms can change even under the same flags.

## 4. Capturing Runtime Identity: The Exact Binary Inside the Container/Service

Before changing GC settings, record:

```bash
java -version
java -XshowSettings:properties -version
```

The second command prints many properties and paths, so **do not paste raw stdout into public channels** without reviewing for sensitive information.

Checklist:

```text
Runtime inventory (replace with real values):
  java.runtime.version / patch level:
  java.vendor:
  java.vm.name / java.vm.version:
  java.home (actual runtime path):
  OS name, architecture:
  Container image digest:
  CPU quota, memory limit:
  -Xms / -Xmx / GC options:
  Security/patch support status:
```

**Crucial for containers/Kubernetes:** `java` on a laptop, build agent, or host can differ from `java` inside the running image. A service may invoke `$JAVA_HOME/bin/java`, a custom launcher, or a `jlink` runtime image. Never read “Java 11” from `pom.xml`/`build.gradle` and claim production has the same GC capabilities.

Also check OS, architecture, and cgroup limits, because collector support and effectiveness depend on platform. Even with the same major JDK version, x86_64/Linux, Windows, and AArch64 builds may differ in flags, modes, and maturity.

## 5. Cross-Checking Documentation: Three Non-Interchangeable Types of Evidence

### Version-Specific Documentation

Read the **GC Tuning Guide** for the **exact major JDK** (such as the Oracle HotSpot guide for Java 11 or Java 25/27). Also read release notes and migration guides to catch changed flags, added/removed modes, bug fixes, and release caveats.

### Vendor/Build Matrix

For GCs not built into every distribution—especially **Shenandoah**—consult vendor documentation, release notes, CPU architecture, OS, and support policy. An OpenJDK mainline JEP **does not force every vendor binary** to ship that feature. For instance, some OpenJDK 11u vendors enable Shenandoah while Oracle JDK does not ship it.

### Runtime Probe

Test flags directly against the actual `java` binary. Only when the JVM starts cleanly and runtime reporting confirms the active GC do you have proof the collector is available in that environment. Even then, that **does not prove** pause or throughput SLAs.

**Recommended order:** Read the right docs → probe the binary → confirm the active collector → benchmark. If the three sources disagree, check whether you compared the exact same binary/major/vendor/OS before assuming the docs are wrong.

## 6. Startup Probe: Checking Whether a JDK Accepts a Collector

In a production-like environment, test **three independent JVMs**:

```bash
java -XX:+UseG1GC -version
java -XX:+UseZGC -version
java -XX:+UseShenandoahGC -version
```

**Never combine multiple `Use...GC` flags on a single JVM.** Each line is a separate process; inspect **exit code**, stderr, “flag is obsolete/ignored” warnings, “Unrecognized VM option” errors, “JVM not configured with ... GC”, and platform restrictions.

For **JDK 11 and experimental ZGC**, if the build supports it, test:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseZGC -version
```

On older Shenandoah builds, vendor docs may require `UnlockExperimentalVMOptions`; use it only when documented for that **exact version**. An unlock flag **cannot add a collector omitted when the binary was built**.

On **JDK 25+ with Generational Shenandoah**, test:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
```

For **JDK 24 experimental Generational Shenandoah**, also check `-XX:+UnlockExperimentalVMOptions` and build-specific constraints; do not copy it blindly onto JDK 25 where the experimental gate is no longer required.

**Caution:** Never add `-XX:+IgnoreUnrecognizedVMOptions` to a capability probe. It can silently **ignore** an unsupported GC flag, creating a “false pass”. For serious verification, a startup failure must report its cause rather than be masked.

**One successful `java -version` with a flag proves nothing about benchmark performance:** a JVM that starts cleanly can still suffer allocation stalls, CPU/RAM starvation, OOM, or bad p99 latency under real load.

## 7. Runtime Active Collector: GC Logs, VM Flags, and MXBeans

To inspect the active collector:

```bash
java -Xlog:gc=info -XX:+UseG1GC -version
```

When GC logging is enabled, HotSpot typically prints the selected collector, such as `Using G1`. Log formats vary across collectors and JDKs; do not write one fixed regex for every version.

On a real JVM process where you have diagnostic attach rights:

```bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

Replace `<PID>` with the actual process ID. `VM.command_line` can expose `-Dsecret` properties or sensitive paths; share logs only after scrubbing. `VM.flags` shows effective flags, and `GC.heap_info` prints heap/collector details depending on implementation.

**`java.lang.management.GarbageCollectorMXBean`** is a Java 11 API that lists names of **currently active** collector beans, not a catalog of every collector built into the binary. A single GC may register multiple beans for phases/generations; do not equate the bean count with “number of supported collectors”.

## 8. Runnable Java 11 Example: Detecting the GC Actually Chosen by the JVM

The following program uses only **public Java 11 APIs**, inspects `GarbageCollectorMXBean` names using rules compatible across many HotSpot JVMs, compares the detected family against the argument, and checks for a positive maximum heap. It **uses no internal classes or JDK-specific reflective hacks**.

Save as **`CollectorCapabilityDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Locale;

public class CollectorCapabilityDemo {
    private static String detectFamily() {
        StringBuilder names = new StringBuilder();
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            names.append(' ')
                 .append(bean.getName().toLowerCase(Locale.ROOT));
        }
        String all = names.toString();

        if (all.contains("shenandoah")) return "Shenandoah";
        if (all.contains("zgc") || all.contains("z garbage")) return "ZGC";
        if (all.contains("g1")) return "G1";
        if (all.contains("parallel") ||
                all.contains("ps scavenge")) return "Parallel";
        if (all.contains("copy") ||
                all.contains("marksweepcompact")) return "Serial";
        return "Unknown";
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Use: CollectorCapabilityDemo <expectedFamily>");
        }

        String detected = detectFamily();
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.println("detectedFamily=" + detected);
        System.out.println("expectedMatches=" + detected.equals(args[0]));
        System.out.println("gcBeansFound=" +
                !ManagementFactory.getGarbageCollectorMXBeans().isEmpty());
        System.out.println("heapMaximumPositive=" + (heap.getMax() > 0));
    }
}
```

Compile (JDK 11 or later):

```bash
javac --release 11 CollectorCapabilityDemo.java
```

**Run with G1:**

```bash
java -Xms64m -Xmx256m -XX:+UseG1GC CollectorCapabilityDemo G1
```

**Stdout on the HotSpot test build with G1:**

```text
detectedFamily=G1
expectedMatches=true
gcBeansFound=true
heapMaximumPositive=true
```

**Test ZGC if supported by the binary:**

```bash
java -Xms64m -Xmx256m -XX:+UseZGC CollectorCapabilityDemo ZGC
```

**Stdout on the tested OpenJDK 24:**

```text
detectedFamily=ZGC
expectedMatches=true
gcBeansFound=true
heapMaximumPositive=true
```

**Test Shenandoah if supported by the binary:**

```bash
java -Xms64m -Xmx256m -XX:+UseShenandoahGC CollectorCapabilityDemo Shenandoah
```

**Stdout on OpenJDK 24 with Shenandoah included:**

```text
detectedFamily=Shenandoah
expectedMatches=true
gcBeansFound=true
heapMaximumPositive=true
```

**Verified in practice:** `javac --release 11` compiled this exact example on OpenJDK 24; running G1, ZGC, and Shenandoah individually all produced the four expected lines above. This is **evidence from the tested OpenJDK 24 build**, not a guarantee that your JDK 11 or JDK 25 binary supports all three options.

### Example Limitations

- MXBean names can change across vendors/JDKs; `detectFamily` logic is a **heuristic** returning `Unknown` if unrecognized. `Unknown` **does not mean the VM performs no GC**.
- `detectedFamily=ZGC` **does not distinguish** generational vs. non-generational ZGC on versions supporting both; inspect **JDK version, flags, and logs**.
- `detectedFamily=Shenandoah` likewise does not indicate `satb` vs. `generational`; check the effective `ShenandoahGCMode`.
- `expectedMatches=true` does not prove lower p99 pauses than G1 or good throughput; it only verifies the **running collector**.
- `heapMaximumPositive=true` does not verify container RAM covers heap + metaspace + thread stacks + direct buffers + native memory, and is not an RSS measurement.

## 9. Configuring G1 According to Exact Version Documentation

G1 is usually a sensible starting baseline, with default ergonomics and an appropriate heap cap. An **illustrative** Unix shell configuration:

```bash
java -Xms256m -Xmx1g -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=100 \
     -Xlog:gc*,safepoint:file=gc-g1.log:time,uptime,level,tags:filecount=5,filesize=10m \
     -jar service.jar
```

`service.jar` is a hypothetical application name, not a file created by this lesson. In Windows PowerShell, use a single line or PowerShell line-continuation syntax rather than Bash-style `\`.

**`-XX:MaxGCPauseMillis=100` is a soft target, not a hard deadline for every GC pause.** Setting it too low can force frequent collections, raise overhead, and still miss the target. Often G1 should be tested **with default settings first**, then tuned from measurements.

Specifically, avoid **pinning young-generation size** via `-Xmn` or ratio flags unless necessary. G1 dynamically sizes the young generation to balance its pause-time target; forcing a fixed size can prevent that mechanism from working properly.

### Do Not Evaluate by Average Pause Alone

G1 can have attractive p50 pauses yet poor p99.9 during traffic bursts or heavy humongous allocations. Use GC logs alongside application traces to understand the **tail** and its causes. If G1 still satisfies SLOs under critical loads, switching to ZGC solely because of the “low latency” name may not pay off.

## 10. Configuring ZGC Across JDK 11, 21, and 24+

**JDK 11 (historical experimental capability check):**

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+UseZGC \
     -Xms512m -Xmx2g -jar service.jar
```

Use only if the JDK 11 binary actually supports it and you understand its experimental status and vendor policy. Do not treat this as a modern production recommendation: ZGC gained production status in later JDKs (JEP 377), and modern JDKs have different modes.

**JDK 21 Generational ZGC opt-in:**

```bash
java -Xms512m -Xmx2g \
     -XX:+UseZGC -XX:+ZGenerational \
     -Xlog:gc*:file=gc-zgc.log:time,uptime,level,tags:filecount=5,filesize=10m \
     -jar service.jar
```

**JDK 24+ Generational ZGC:**

```bash
java -Xms512m -Xmx2g -XX:+UseZGC \
     -Xlog:gc*:file=gc-zgc.log:time,uptime,level,tags:filecount=5,filesize=10m \
     -jar service.jar
```

`ZGenerational` is no longer a needed flag on JDK 24+; non-generational mode was removed. If upgrade scripts from JDK 21 retain the old flag, remove it, watch for warnings, and compare GC logs post-upgrade.

**Tuning ZGC differs from G1.** Evaluate heap headroom, concurrent CPU, allocation stalls, native/RSS usage, and container limits. Do not carry G1's `MaxGCPauseMillis` or young-gen flags over to ZGC just because you want shorter pauses.

## 11. Configuring Shenandoah: First Confirm the Binary Includes the Collector

A HotSpot binary with Shenandoah can run:

```bash
java -Xms512m -Xmx2g -XX:+UseShenandoahGC \
     -Xlog:gc*:file=gc-shenandoah.log:time,uptime,level,tags:filecount=5,filesize=10m \
     -jar service.jar
```

**Generational Shenandoah on JDK 25+ if provided by the binary:**

```bash
java -Xms512m -Xmx2g -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -jar service.jar
```

Only include `-XX:ShenandoahGCMode=generational` when vendor docs for that exact JDK confirm support. In JDK 24 this mode was **experimental** under JEP 404, while JDK 25 made it a **product** feature under JEP 521; changing status does **not** make generational the **default**. On JDK 11u, even Shenandoah's existence depends on build-time opt-in and vendor.

For instance, if Oracle JDK 25 or a packaged runtime omits `UseShenandoahGC`, adding `-XX:+UnlockExperimentalVMOptions` **does not install the missing GC into the VM**. Pick a supported distribution, or use available G1/ZGC and benchmark; never patch production JDK vendors without proper security and support processes.

## 12. Reading GC Logs and Distinguishing Pause Time from End-to-End Latency

Java 11 includes **Unified JVM Logging** introduced in Java 9. It can be configured as:

```bash
java -Xms256m -Xmx1g -XX:+UseG1GC \
     -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10m \
     -jar service.jar
```

The lines below are only a **schematic of how logs describe events**, not measured stdout or an invariant format:

```text
[...][info][gc] Using G1
[...][info][gc] GC(...) Pause Young (...) ...ms
[...][info][safepoint] Safepoint "...", ...ms
```

ZGC and Shenandoah logs can report concurrent cycles, pause phases, allocation stalls, or fallbacks differently from G1. **Do not apply a G1 regex parser across every collector**; pick logging tags, metrics, and parsers per version.

Distinguish four metrics:

1. **GC pause**: time application execution stops for a GC phase.
2. **Safepoint latency**: time to bring threads to a safepoint and perform an operation; not all safepoints originate from GC.
3. **Application request latency**: the full request path, including locks, queues, network, database, scheduler, OS, and GC.
4. **GC concurrent CPU**: resources used by the collector even when pauses are short; can contend with application threads under CPU quotas.

A collector with a 1 ms p99 pause does not imply HTTP p99.9 ≤10 ms. If request latency stays high, check **CPU throttling, locks, thread scheduling, I/O, queue depth, and downstream services** before blaming GC.

## 13. Designing a Fair Enough Benchmark to Decide on GC

Metrics to collect together:

| Metric | Why It Matters |
| --- | --- |
| GC pause p50/p95/**p99/p99.9**, max | Prevents averages from hiding tails |
| HTTP/queue latency p95/**p99/p99.9** | Observes real impact on the service |
| Throughput, successful requests/second | Guards against lowering pauses by sacrificing capacity |
| CPU user/system, GC CPU | Concurrent collectors may need substantial CPU |
| `-Xms/-Xmx`, live set, RSS, native memory | Controls footprint and container OOMs |
| Allocation rate and object lifetimes | Matches collector to short/long-lived profiles |
| GC cycle frequency, stalls, fallback/full GC | Exposes failure modes under stress |
| OS/arch, CPU/memory quotas, kernel/cgroups | Reproducibility and operational feasibility |
| Exact JDK build, flags, image digest | Prevents mixing versions unintentionally |
| Warm-up, multi-trial load tests | Avoids conclusions from spikes or unstabilized runs |

**Hypothetical SLO example** (not a standard JDK guarantee):

```text
Request p99.9 latency <= 80 ms at 10,000 req/s
GC stop-the-world pause p99 <= 10 ms
CPU <= 4 vCPU; container memory <= 4 GiB
No OOM, severe allocation stalls, or excessive throughput drop
```

This is an example of measurement criteria, **not** a guarantee that G1/ZGC/Shenandoah satisfy these figures. Decide only from results on your **application workload** against clear acceptance criteria.

To keep comparisons fair, fix or record **application version, traffic pattern, peak concurrency, heap bounds, CPU quota, memory limit, JDK patch, OS, and warm-up**. Giving ZGC an 8 GiB heap and G1 2 GiB may reflect an intentional trade-off, yet you cannot claim the result proves “a faster algorithm” when resources differ.

## 14. Compatibility Gate in CI and Before Rollout

Checklist suitable for deployment pipelines:

```text
[ ] Record java -version and the service's java binary path
[ ] Verify vendor, build, OS/architecture, image digest, CPU/RAM limits
[ ] Read the GC Tuning Guide for the exact major version and vendor release notes
[ ] Check that required collectors/flags are supported by the binary
[ ] Run startup probes with G1, ZGC, Shenandoah (separate processes)
[ ] Check exit codes, stderr, and obsolete/ignored flag warnings
[ ] Run the app with actual flags; verify active collector/mode via logs/MXBeans
[ ] Run load tests: p99/p99.9 GC pauses and request latency
[ ] Measure throughput, GC CPU, RSS, allocation stalls/OOM under bursts
[ ] Deploy canary, compare against baseline, and prepare rollback
```

**Reports should separate three verdicts:** `AVAILABLE` (the binary accepts the collector), `ACTIVE` (actually running), and `MEETS_SLO` (measured to pass). Never collapse all three into a single word “supported”.

**Do not tolerate silent failures:** if a flag is ignored or triggers an obsolete warning, resolve it; never add `IgnoreUnrecognizedVMOptions` to turn CI green. On JDK upgrades, failures at the compatibility gate signal that launch scripts and documentation need updating.

Some built-in flags appear with different names or defaults across JDKs; `java -XX:+PrintFlagsFinal -version` checks which flags HotSpot exposes, yet appearing in that list **is not enough** to prove the collector runs stably on that platform. Run an actual startup probe and confirm the active collector.

## 15. Three Concrete Migration Examples

### 15.1. From JDK 11 to JDK 17

A JDK 11 application using G1 can continue evaluating a G1 baseline on JDK 17. ZGC became a production feature in JDK 15, so **evaluate it using JDK 17 docs** instead of clinging to JDK 11's “experimental” label. Shenandoah still requires checking vendor/build support.

### 15.2. From JDK 17 to JDK 21

JDK 21 introduces opt-in **Generational ZGC**. Compare the old and new ZGC modes under representative workloads; do not take JDK 17 ZGC numbers and call them “generational” per JDK 21 docs.

### 15.3. From JDK 21 to JDK 25 or 27

JDK 23 made generational ZGC the default, and JDK 24 removed non-generational ZGC. A service keeping `-XX:+UseZGC` from earlier can change behavior after a major JDK upgrade **even without changing flags**. Remove the obsolete `-XX:+ZGenerational` flag and re-measure.

Generational Shenandoah is a **separate** track: experimental in JDK 24, product in JDK 25, **not the default on every build**. Do not infer from “JDK 25” that “Generational Shenandoah is automatically running”.

## 16. Troubleshooting When Shenandoah Is Described in a JEP Yet Rejected by the JVM

A team wants to enable Generational Shenandoah:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
```

Yet the VM reports “Unrecognized VM option” or “JVM not configured to use Shenandoah”.

**How to investigate:**

1. Confirm the **exact binary** via `java -version` and its actual path.
2. Check that production/container runtime is not using a different Java than your shell, IDE, or build tool.
3. Check the vendor support matrix: the JDK version may integrate the JEP while that vendor binary omits Shenandoah.
4. Test `java -XX:+UseShenandoahGC -version` **without the mode flag** to separate missing-collector errors from unsupported-mode errors.
5. Check the `ShenandoahGCMode=generational` flag and version-specific experimental requirements.
6. If the collector is absent, use a supported vendor binary **or** fall back to G1/ZGC on an approved JDK and re-benchmark.

**Do not “fix” it with** `-XX:+IgnoreUnrecognizedVMOptions` or blindly adding `UnlockExperimentalVMOptions`. If a collector was not compiled into the binary, no runtime flag can materialize GC code excluded at build time.

Similarly, on JDK 11 if ZGC only runs after unlocking experimental options, that does not prove production readiness. On JDK 24+, if legacy `ZGenerational` is ignored, remove the flag and re-verify the mode against current docs.

## 17. Common Mistakes When Cross-Checking GCs

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Reading JDK 25 GC guide to configure JDK 11 | Flags/modes may not exist yet | Read docs for exact major/update/vendor |
| Knowing only Maven/Gradle Java target | Runtime process may invoke a different binary | Inspect the JDK inside the container/process |
| A “delivered” JEP means every vendor binary has it | Build options, OS, and arch vary | Probe the exact binary |
| Assuming G1 is always chosen on every machine | Ergonomics may pick Serial or another GC | Check logs, VM flags, and MXBeans |
| Assuming every Oracle JDK ships Shenandoah | Availability varies by vendor | Check vendor matrix + startup probe |
| Running Java 11 `UseZGC` and calling it production-ready | JDK 11 ZGC was experimental | Distinguish historical vs. deployed builds |
| Keeping JDK 21 `ZGenerational` on JDK 24+ | Obsolete flag; new mode is built-in | Remove flag, verify behavior |
| Assuming generational Shenandoah is default on JDK 25 | Mode requires selection and build support | Check `ShenandoahGCMode` and flags |
| Using `IgnoreUnrecognizedVMOptions` in smoke tests | Can produce a “false pass” | Fail fast on invalid flags |
| Treating G1 `MaxGCPauseMillis` as a hard SLA | It is only a soft goal | Measure actual pauses |
| Treating MXBeans as a list of available GCs | MXBeans reflect only active GC(s) | Use startup probes for availability |
| Thinking ZGC needs no CPU because it is concurrent | Concurrent GC still requires resources | Measure headroom, stalls, and throughput |
| Comparing G1/ZGC with differing heap/CPU silently | Unfair benchmark | Control conditions and log all differences |
| Reporting only average pause | Hides the tail | Measure p99, p99.9, max |
| Seeing low GC pause yet high request p99 and switching GC | Bottleneck may be I/O, locks, or CPU | Trace the request path |
| Copying `UseConcMarkSweepGC` from old guides | CMS removed in JDK 14 | Never use in new configurations |

## 18. Self-Check Questions

**Question 1:** A vendor's JDK source repository contains Shenandoah code. Can you conclude `-XX:+UseShenandoahGC` will run?

**Answer:** No. Check whether the feature was actually built and shipped in that specific binary and architecture, then probe and verify the active collector.

**Question 2:** Does `java -XX:+UseZGC -version` exiting 0 prove the request p99.9 SLO is met?

**Answer:** No. That is only a startup probe; run realistic load and measure latency, throughput, CPU, RSS, and failures.

**Question 3:** Why was `ZGenerational` useful in JDK 21 yet unnecessary in JDK 25?

**Answer:** JDK 21 offered opt-in generational mode, JDK 23 made generational the default, and JDK 24 removed non-generational mode. The old flag plays no role in selecting a mode on JDK 25.

**Question 4:** Why does setting `-XX:MaxGCPauseMillis=100` not guarantee every G1 pause stays under 100 ms?

**Answer:** It is a soft pause-time goal; GC must balance it against heap occupancy, throughput, and workload behavior.

**Question 5:** Does `GarbageCollectorMXBean` on a ZGC JVM tell you whether G1 or Shenandoah is compiled into that binary?

**Answer:** No. It lists beans for the active collector; availability of other collectors requires probing and checking documentation.

**Question 6:** How do Generational Shenandoah in JDK 24 and JDK 25 differ?

**Answer:** JDK 24 introduced it as experimental (JEP 404), while JDK 25 made it a product feature (JEP 521)—usable only when the vendor binary includes it.

**Question 7:** If p99 GC pause is 1 ms while request p99.9 is 300 ms, should you conclude GC caused the slowdown?

**Answer:** No. Inspect locks, queueing, CPU throttling, downstream I/O, safepoints, and other latency sources.

**Question 8:** Does upgrading from Java 21 to Java 25 with unchanged launch flags mean collector behavior stays unchanged?

**Answer:** No. Defaults and modes can change even under identical flags, as with generational ZGC.

**Question 9:** Why must benchmarks use the same workload, heap limit, and CPU quota?

**Answer:** If resources or load differ, you cannot separate gains from the GC algorithm from gains due to extra resources.

**Question 10:** When G1 already meets SLOs at reasonable cost, do you need to switch to another collector?

**Answer:** Not necessarily. Keep a stable baseline; test another collector only when targeting specific improvements backed by benchmarked trade-off gains.

**Remember:** Cross-check the **exact JDK, vendor, build, OS, CPU, and container** before enabling a low-pause GC. **G1** is the common baseline; **ZGC** progressed from experimental in Java 11 to production in JDK 15 and generational-only in JDK 24+; **Shenandoah** depends on vendor binaries, with Generational Shenandoah becoming product in JDK 25. Verify availability via **startup probes**, active collector via **GC logs/MXBeans/VM flags**, and effectiveness via **p99/p99.9 latency, throughput, CPU, and RSS**. Never extrapolate from a JEP straight to a binary, and never mistake an accepted flag for a proven SLO.

**Official / still-applicable references:** [Oracle JDK 11 — Available Collectors](https://docs.oracle.com/en/java/javase/11/gctuning/available-collectors1.html); [Oracle JDK 25 — GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html); [Oracle JDK 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html); [Oracle JDK 25 — Java Command Options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html); [OpenJDK JEP 333 — ZGC Experimental](https://openjdk.org/jeps/333); [JEP 377 — ZGC Production](https://openjdk.org/jeps/377); [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439); [JEP 474 — ZGC Generational Default](https://openjdk.org/jeps/474); [JEP 490 — Remove Non-Generational ZGC](https://openjdk.org/jeps/490); [JEP 189 — Shenandoah](https://openjdk.org/jeps/189); [JEP 404 — Generational Shenandoah Experimental](https://openjdk.org/jeps/404); [JEP 521 — Generational Shenandoah Product](https://openjdk.org/jeps/521); [OpenJDK Shenandoah Project](https://wiki.openjdk.org/display/shenandoah/Main).