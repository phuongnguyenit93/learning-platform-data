# Verifying Features Against the Deployed JDK Distribution — Low-Latency GC (Java 15+)

## 1. Why Must You Verify Against the JDK Distribution?

Under **Low-latency GC**, Java 15 marked **ZGC** and **Shenandoah** becoming production features in OpenJDK (JEP 377 and JEP 379). However, a feature appearing in OpenJDK **does not mean every JDK binary packages, enables, or supports it on every platform**.

When operating an application, the right question is:

> Does the service's actual runtime (vendor, JVM, build version, OS, and architecture) include the needed GC collector/mode, is it supported by the vendor, and does it meet SLOs under real workloads?

For instance, a developer laptop might run Azul Zulu, CI uses Eclipse Temurin, and production containers use another runtime. Even with the same Java SE version, VM flag names, available collectors, and support policies can differ, especially on **non-HotSpot** JVMs like OpenJ9.

This lesson walks through verifying **evidence from the actual runtime** rather than guessing from a Java version name or benchmarking an unrelated machine. It uses only APIs, flags, and GC modes applicable in modern JDKs, and avoids removed legacy GC configurations.

## 2. Data to Record Before Comparing GCs

| Property | What to Check | Purpose |
| --- | --- | --- |
| Java major/update/build | `java.version`, `java.runtime.version`, `java.vm.version` | Identify exact runtime version |
| Distribution/vendor | `java.vendor`, package, or Docker image | Identify provider and support policy |
| JVM implementation | `java.vm.name`, `java.vm.vendor` | Distinguish HotSpot from OpenJ9/other VMs |
| OS/CPU | `os.name`, `os.arch` | Features can be platform-dependent |
| Runtime path | Actual `java` binary starting the service | Avoid confusing dev laptop JDK with production |
| Image identity | Container image digest / base image | Ensure benchmarks test the exact artifact |
| GC flags | `-XX`, `-Xms`, `-Xmx` parameters | Confirm how GC is configured |
| Vendor support | Release notes, support matrix, lifecycle | Confirm the feature is operationally supported |
| Measurements | p99/p99.9 latency, GC pause, CPU, RSS, throughput | Decide whether the collector is effective |

Two levels of conclusion must be **kept separate**:

- **Available:** the runtime accepts the flag and starts up with that collector.
- **Supported:** the vendor confirms support for the collector/mode/platform in that build.

And a third level is required: **Meets SLO**, meaning the system has been measured on real workloads. A GC present in a binary is not necessarily commercially supported or sufficient for operational goals.

## 3. Collectors to Know When Evaluating Latency

| Collector | Role | Flag on Modern HotSpot | What to Watch |
| --- | --- | --- | --- |
| **G1** | Balances performance and pauses; key baseline | `-XX:+UseG1GC` | Usually default on HotSpot Server VM |
| **ZGC** | Concurrent collector prioritizing reduced pause times | `-XX:+UseZGC` | Check GC worker CPU, memory headroom, allocation stalls |
| **Shenandoah** | Concurrent collector prioritizing low pauses | `-XX:+UseShenandoahGC` | Do not assume every JDK build packages Shenandoah |
| **Generational Shenandoah** | Shenandoah managing objects by generation | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Production feature from JDK 25, if supported by build |
| **Parallel GC** | Throughput-oriented | `-XX:+UseParallelGC` | Measure carefully if latency SLOs are very strict |
| **Serial GC** | Simple, can fit small heaps | `-XX:+UseSerialGC` | Not a preferred default for high-load, low-tail-latency services |

**Do not switch GCs just because you hear "low latency".** If G1 meets p99 with better CPU/memory efficiency, keep G1. ZGC/Shenandoah help most when GC pauses visibly drive tail latency, though they carry different concurrency and memory costs. Benchmarking reveals the right choice.

### 3.1. ZGC and Shenandoah Roadmap Affecting Configuration

| Release Milestone | Change | Practical Action |
| --- | --- | --- |
| Java 15 — JEP 377 | ZGC becomes production | Can be considered on supporting binaries |
| Java 15 — JEP 379 | Shenandoah becomes production in OpenJDK | Still verify distribution and platform |
| Java 21 — JEP 439 | Generational ZGC introduced | Basis of modern ZGC |
| Java 23 — JEP 474 | Generational ZGC becomes default | Do not assume ZGC is non-generational |
| **Java 24 — JEP 490** | **Non-generational ZGC mode removed** | Do not use old flags to re-enable the removed mode |
| Java 25 — JEP 521 | Generational Shenandoah becomes production | Can be selected explicitly if runtime supports it |

**In HotSpot JDK 24 and later, ZGC runs in generational mode and non-generational mode no longer exists.** The appropriate setting is `-XX:+UseZGC` when the binary includes ZGC. Do not copy non-generational ZGC flags from old docs expecting modern JDKs to accept them.

For Shenandoah, JDK 27 docs still describe the default `ShenandoahGCMode` as `satb` (single-generation). If generational Shenandoah is needed, explicitly configure **`generational`** mode on a JDK 25+ runtime that includes the feature, rather than assuming a JDK upgrade turns it on automatically.

## 4. Step-by-Step Verification Workflow

### Step 1 — Identify the Exact Service Runtime

Run inside the container or host that launches the application:

```bash
java -version
java -XshowSettings:properties -version
```

Record `java.home`, `java.vendor`, `java.version`, `java.vm.name`, `java.vm.version`, `os.name`, and `os.arch`. For Kubernetes/Docker, record the image digest; for systemd/process managers, check the entrypoint plus `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS`.

**The host machine does not necessarily run the same JDK as the container.** Never use `java -version` output from a laptop to prove production contains Shenandoah.

### Step 2 — Check the Exact Vendor and Build

Cross-reference major-JDK GC documentation with **vendor/build-specific release notes**, OS/architecture support status, patch/security update cadence, and container constraints.

An OpenJDK/HotSpot distribution can omit a collector at build time or lack support on a particular platform. A vendor may also backport or customize features. Hence, **upstream documentation only proves a feature was designed**, not what every binary contains.

If `java.vm.name` shows a non-HotSpot JVM, stop copying `-XX:+UseZGC`/`-XX:+UseShenandoahGC` flags and consult that VM's corresponding GC documentation.

### Step 3 — Smoke-Test Collectors on the Exact JVM

For **HotSpot** runtimes potentially supporting these GCs, test three separate processes:

```bash
java -XX:+UseG1GC -Xlog:gc=info -version
java -XX:+UseZGC -Xlog:gc=info -version
java -XX:+UseShenandoahGC -Xlog:gc=info -version
```

Expected results must verify:

1. **Exit code** 0; no `Unrecognized VM option` or `Could not create the Java Virtual Machine` errors.
2. **Startup GC log** confirming `Using G1`, `Using The Z Garbage Collector`, or `Using Shenandoah`.
3. Runtime/build and test conditions documented.

If a flag is rejected, mark **UNAVAILABLE** in the matrix for that artifact. **Never silently strip the flag and claim the collector was enabled.** To smoke-test startup with an explicit heap:

```bash
java -XX:+UseZGC -Xms256m -Xmx256m -Xlog:gc=info -version
```

`256m` is purely for smoke testing, not a production heap recommendation. Succeeding on `-version` does not prove collection speed or latency in a real application.

### Step 4 — If Generational Shenandoah Is Needed

On HotSpot **JDK 25+** with generational Shenandoah:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms256m -Xmx256m -Xlog:gc=info -version
```

Check process startup, logs, and vendor support documentation. On an unsupported binary, report it as unavailable. **Do not use experimental unlock options to bypass missing production support.**

### Step 5 — Confirm GC Inside the Running Application

Inspect the service's own GC logs or use `jcmd` where attach is permitted:

```text
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

Replace `<PID>` with the real process ID. Attaching tools requires specific permissions and namespaces; in containers restricting attach, rely on startup logs, application metrics, or deployed observability, **without casually relaxing security privileges**.

Inside Java, `ManagementFactory.getGarbageCollectorMXBeans()` returns the collector's management beans. Use it for runtime cross-checking, yet do not hardcode bean names as a portable rule: one collector may expose multiple beans, and names vary across JDKs/JVMs.

## 5. Java 17+ Program to Inspect Distribution and Active GC

The program below uses standard Java APIs to print version, vendor, implementation, GC beans, and JVM input arguments.

Create **`GcDistributionProbe.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.List;
import java.util.stream.Collectors;

public class GcDistributionProbe {
    public static void main(String[] args) {
        RuntimeMXBean rt = ManagementFactory.getRuntimeMXBean();
        System.out.println("javaVersion=" + Runtime.version().feature());
        System.out.println("javaVendor=" + System.getProperty("java.vendor"));
        System.out.println("vmName=" + System.getProperty("java.vm.name"));
        System.out.println("vmVersion=" + System.getProperty("java.vm.version"));
        List<String> names = ManagementFactory.getGarbageCollectorMXBeans().stream()
                .map(GarbageCollectorMXBean::getName)
                .sorted()
                .collect(Collectors.toList());
        System.out.println("gcBeans=" + String.join(", ", names));
        System.out.println("jvmArgs=" + rt.getInputArguments());
    }
}
```

Compile with JDK 17 or newer:

```bash
javac --release 17 GcDistributionProbe.java
```

Run each check as a separate process:

```bash
java -cp . GcDistributionProbe
java -XX:+UseG1GC -cp . GcDistributionProbe
java -XX:+UseZGC -cp . GcDistributionProbe
java -XX:+UseShenandoahGC -cp . GcDistributionProbe
```

**This is not dynamic GC switching:** the collector is chosen at JVM startup. To compare two GCs, launch two separate processes and measure under identical conditions.

### 5.1. Output Verified on a Specific Azul Zulu JDK 24 Build

The program was compiled with `javac --release 17` and run on **Azul Zulu JDK 24.0.2+12** with VM `OpenJDK 64-Bit Server VM`. This is actual observed output for that specific binary, **not a constant value across all JDKs**.

**Default:**

```text
javaVersion=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
vmVersion=24.0.2+12
gcBeans=G1 Concurrent GC, G1 Old Generation, G1 Young Generation
jvmArgs=[]
```

**Selecting ZGC:**

```text
javaVersion=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
vmVersion=24.0.2+12
gcBeans=ZGC Major Cycles, ZGC Major Pauses, ZGC Minor Cycles, ZGC Minor Pauses
jvmArgs=[-XX:+UseZGC]
```

**Selecting Shenandoah:**

```text
javaVersion=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
vmVersion=24.0.2+12
gcBeans=Shenandoah Cycles, Shenandoah Pauses
jvmArgs=[-XX:+UseShenandoahGC]
```

**Explicitly selecting G1:**

```text
javaVersion=24
javaVendor=Azul Systems, Inc.
vmName=OpenJDK 64-Bit Server VM
vmVersion=24.0.2+12
gcBeans=G1 Concurrent GC, G1 Old Generation, G1 Young Generation
jvmArgs=[-XX:+UseG1GC]
```

**Reading the results:** On **this verified artifact**, G1, ZGC, and Shenandoah all work; that does not prove every Zulu release, OS, or other JDK includes all GCs. GC bean names vary by collector and implementation, and a single collector can expose multiple beans. In CI, capture actual output rather than asserting this exact text as an immutable constant.

`GcDistributionProbe` is a **runtime identity probe**, not a benchmark. It performs no significant allocations and measures no pause distribution, so it cannot evaluate any GC's performance.

## 6. Building a Distribution × Collector Verification Matrix

Avoid static assertions like "vendor A always ships Shenandoah, vendor B never does", because packaging and support policies evolve. Use a table **populated with verified results**:

| Field | Example Entry |
| --- | --- |
| Service/environment | `orders-api / staging` |
| Distribution/JVM | actual `java.vendor` + `java.vm.name` |
| JDK/build | `24.0.2+12` or current production build |
| OS/CPU/container | `Linux/AArch64`, image digest, cgroup limits |
| Tested GC | G1 / ZGC / Shenandoah / Generational Shenandoah |
| VM flags | Exact `-XX` flags |
| Startup outcome | `PASS` or `FAIL`, exit code |
| GC evidence | `Using ...` log line and GC beans |
| Vendor support | Matching release notes and support policy |
| Benchmark | p99/p99.9, throughput, CPU, RSS, GC pauses/stalls |
| Conclusion | `ACCEPT`, `REJECT`, or `NEED_MORE_TESTS` |

The matrix must be tied to an **immutable artifact**: image digest, JDK build/update, and OS/architecture. Updating the base image, switching vendors, or changing CPU architecture can alter collector availability and behavior; re-run smoke tests and benchmarks whenever those change.

A **PASS** on startup with request p99 violating the SLO is still **not approved for deployment**. Conversely, a vendor-supported GC missing from the current binary image must also be marked **unavailable for that artifact**.

## 7. Proper Latency Benchmarking

Keep a **G1 baseline** configuration and compare ZGC/Shenandoah against it using the **same application, load, and resource budget**.

Key measurements:

| Category | Values to Inspect |
| --- | --- |
| Application latency | p95, p99, p99.9 request latency and error rate |
| GC pauses | Pause count, max pause, pause distribution, safepoint durations |
| Throughput | Requests/second or operations/second |
| CPU | Application CPU and concurrent GC threads |
| Memory | Heap used/committed, native memory, process RSS |
| Allocation | Allocation rate, allocation stalls, long-lived object ratio |
| Resilience | Peak load, startup/warmup, GC pressure, OOMKilled |

**Why not measure GC pauses alone?** ZGC/Shenandoah can shrink stop-the-world pauses yet consume concurrent CPU, heap headroom, or encounter allocation stalls under certain conditions. Some services achieve better p99 with G1 due to better throughput/CPU balance.

**Why not set `-Xmx` equal to total container RAM?** The JVM still uses native memory, metaspace, direct buffers, thread stacks, code cache, and collector overhead. Keep headroom and monitor RSS to prevent container OOMKills even when GC pauses are tiny.

### 7.1. Supported GC Logs and JFR

On HotSpot, example of enabling unified GC logging:

```bash
java -XX:+UseZGC -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

To capture Java Flight Recorder on a JFR-capable runtime:

```bash
java -XX:StartFlightRecording=duration=120s,filename=gc-review.jfr,settings=profile -jar app.jar
```

These commands are **measurement examples**. Control log size, rotation/retention, recording overhead, and file permissions in production. Analyze GC logs together with application metrics to explain p99 rather than staring at one "1 ms pause" line.

Do not repeatedly force `System.gc()` in benchmarks: that does not reflect natural workload GC cadence, and explicit GC handling varies by collector/flags.

## 8. Containers and Rollout Policy

For Docker/Kubernetes, verify the runtime **inside the exact image** to be deployed. `java -version` on the host does not prove what JDK the container runs. Record image digests alongside cgroups, CPU quotas, memory limits, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and entrypoints.

An **experimental** HotSpot ZGC configuration might look like:

```bash
java -XX:+UseZGC -Xms512m -Xmx512m -Xlog:gc=info -jar app.jar
```

For **generational Shenandoah** on a supporting JDK 25+ build:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms512m -Xmx512m -Xlog:gc=info -jar app.jar
```

**512 MB is only an example**, not a recommended heap for every service. Size according to real SLOs, allocations, RAM, and container limits.

A sound rollout process includes smoke-testing GC flags in CI, staging benchmarks, canary deployments, monitoring CPU/memory/p99, and only then broad rollout. If a runtime rejects a flag, the deployment must **FAIL**; never strip flags silently and let the JVM fall back to another collector. Maintain rollback capability to a verified artifact and configuration.

## 9. Typical Scenarios

### 9.1. Dev Laptop Has Shenandoah, Production Does Not

The dev JDK accepts `-XX:+UseShenandoahGC`, yet a container using another vendor/build rejects the option.

**Remediation:** check image digest, `java.vm.name`, vendor, release notes, and container support status; pick a supported binary or another benchmarked collector. Never assume "Java 15 has Shenandoah, so production must have it too."

### 9.2. Upgrading to JDK 24+ with Legacy Non-Generational ZGC Flags

An older startup script contains flags for non-generational ZGC, which **was removed** in JDK 24 (JEP 490).

**Remediation:** remove the obsolete/removed flags per the migration guide and test `-XX:+UseZGC` in current generational mode. Re-benchmark rather than trying to re-enable a removed mode.

### 9.3. JDK 25 Includes Shenandoah, Yet App Still Runs G1

Upgrading the JDK alone without selecting a GC leaves the JVM on G1. Generational Shenandoah does not automatically become the default GC either.

**Remediation:** test `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` on the exact build, inspecting logs and support matrices. Deploy only after verified startup and performance results.

### 9.4. Short ZGC Pauses, Yet Container Is OOMKilled

`-Xmx` and concurrent collection can increase CPU or memory pressure beyond expectations; process RSS exceeds the container limit even while the heap looks healthy.

**Remediation:** inspect heap used/committed, native memory, direct buffers, thread stacks, allocation stalls, CPU quota, and GC worker counts. Never treat low pauses as proof of total system health.

### 9.5. Application Runs on a Non-HotSpot JVM

Flags like `-XX:+UseZGC` and `-XX:+UseShenandoahGC` are HotSpot-specific options and **not portable across all JVMs**.

**Remediation:** identify the JVM implementation from the runtime first, consult official documentation for that implementation, and build separate configurations and benchmarks.

## 10. Misconceptions to Avoid

1. **"OpenJDK 15 has two production GCs, so every JDK 15+ has them."** False: the binary and OS/architecture determine availability.
2. **"Same Java version means same JVM and GC flags."** False: vendors, builds, and VM implementations differ.
3. **"A flag in the docs means the running image supports it."** False: test startup on the real image.
4. **"Non-generational ZGC is still a current option."** False: JDK 24 removed that mode.
5. **"JDK 25 automatically enables generational Shenandoah."** False: select the mode/collector explicitly and check the build.
6. **"`java -version` accepting the flag means p99 SLO is met."** False: that only checks startup capability.
7. **"Low GC pauses mean request latency is guaranteed low."** False: CPU, stalls, and other bottlenecks still apply.
8. **"`gcBeans` always returns the same fixed strings."** False: bean names can vary across JVMs/versions.
9. **"Setting `-Xmx` equal to the container limit is fine."** False: native allocations and overhead remain.
10. **"You can switch the active GC via a Java API call."** False: changing collectors normally requires restarting the process.
11. **"When an option errors out, just drop the flag and ship to production."** False: that is configuration drift and must fail loudly.
12. **"Enabling experimental flags unlocks missing features."** False: rely on production features genuinely supported by your vendor.
13. **"One benchmark run suffices to pick a collector."** False: representative load, multiple runs, warmup, and full metrics are required.

## 11. Pre-Deployment Evaluation Checklist

- [ ] Identified exact **vendor, JVM implementation, JDK build, OS/arch, and image digest**?
- [ ] Tested the **service/container** runtime, not just a developer laptop?
- [ ] Checked vendor release notes and support matrices for that build/platform?
- [ ] Startup-tested each GC flag, recording exit codes and `Using ...` log lines?
- [ ] Omitted non-generational ZGC mode removed in JDK 24?
- [ ] If using Generational Shenandoah, confirmed JDK 25+ and build support for that mode?
- [ ] Confirmed the active GC via startup logs and/or MXBeans?
- [ ] Kept G1 as a baseline and compared under identical load and resource budgets?
- [ ] Measured p99/p99.9, pause time, CPU, throughput, allocation stalls, and RSS?
- [ ] Left sufficient heap/native headroom below the container limit?
- [ ] Set up logs/JFR, canary, rollback, and regression testing across JDK image updates?
- [ ] Reported separate **Available / Vendor Supported / Meets SLO** statuses?

**Conclusion:** Verifying low-latency GC must be anchored to the **deployed JDK distribution**, not merely a JEP or Java release number. A collector is only worth choosing when **the binary contains it, the vendor supports it in that environment, the JVM actually enables it, and real workloads meet SLOs**. This approach is safe and remains applicable to Java 15+ as well as modern JDKs.

## 12. Valid Official Sources

- [Oracle JDK 27 — HotSpot GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): GC selection, limits, and tuning.
- [Oracle JDK 27 — Java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): G1, ZGC, Shenandoah, generational mode, `-Xlog` flags.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): removal of non-generational ZGC (JEP 490).
- [JEP 377 — ZGC Production](https://openjdk.org/jeps/377) and [JEP 379 — Shenandoah Production](https://openjdk.org/jeps/379): Java 15 milestones.
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439), [JEP 474 — Generational Mode by Default](https://openjdk.org/jeps/474), [JEP 490 — Remove Non-Generational Mode](https://openjdk.org/jeps/490).
- [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): production mode since JDK 25.
- [Java SE 27 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): observing GC via management APIs.
- [Java SE 27 — ManagementFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ManagementFactory.html): retrieving GC beans and runtime bean.

All APIs and methods above remain supported today; do not instruct deploying legacy GC features or flags removed from modern JDKs.