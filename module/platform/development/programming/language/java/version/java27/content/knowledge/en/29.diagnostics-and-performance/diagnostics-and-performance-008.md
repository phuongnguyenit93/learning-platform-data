# CDS and AOT Mechanisms Supported by Selected JDK Builds

When a Java application starts, the Java Virtual Machine (JVM) must prepare the runtime environment, locate and load classes, link required references, initialize application components, and, once enough runtime information is gathered, optimize frequently executed code. For short-lived applications, command-line tools, serverless functions, or services that must scale rapidly, **startup time** and **time to reach steady performance (warm-up)** can matter just as much as long-term throughput.

In the Java 27 ecosystem, two groups of mechanisms merit attention:

- **Class Data Sharing (CDS) and Application Class Data Sharing (AppCDS):** store selected class metadata in an archive format so the JVM can reuse it faster and share eligible memory pages across multiple processes.
- **HotSpot Ahead-of-Time (AOT) cache:** records what an application actually does during a *training* run, then prepares artifacts before subsequent launches to reduce part of startup and warm-up work. The AOT cache builds on CDS while expanding optimization scope depending on version and implementation.

The phrase **"supported by selected JDK builds"** is an important constraint. Options such as `-XX:AOTCache`, `-XX:AOTMode`, and `-XX:ArchiveClassesAtExit` are documented for **HotSpot in corresponding JDK releases**; do not assume every Java Virtual Machine, JDK vendor, or GraalVM Native Image shares identical features and flags.

This lesson belongs to the **Diagnostics and Performance** chapter of **Java 27 and Related Knowledge**. It prioritizes mechanisms **still applicable in Java SE 27**; older CDS approaches are mentioned only where they remain current and purposeful, rather than treating experimental flags or Java 8-era instructions as the default path for JDK 27.

## 1. Learning Objectives

After completing this lesson, you can:

1. Explain the differences between **class loading**, **class data sharing**, **AOT cache**, **JIT compilation**, and **native-image**.
2. Understand why archives can improve startup yet cannot replace optimizing SQL, I/O, or application logic.
3. Identify the **default CDS archive** in a supported JDK distribution and avoid recreating archives unnecessarily.
4. Create and use a **dynamic AppCDS archive** with `-XX:ArchiveClassesAtExit` and `-XX:SharedArchiveFile`.
5. Execute the **AOT training → assembly → production** workflow using options documented in Java SE 27.
6. Distinguish `AOTMode=auto`, `record`, `create`, `required`, and `off`, and know when to avoid fail-fast behavior in production.
7. Use `-Xlog:cds`, `-Xlog:aot`, `-Xlog:class+load`, and `jcmd` to verify rather than guess whether a cache took effect.
8. Understand cache sensitivity to **application artifacts, JDK release/build, OS/CPU, classpath/module path, and runtime options**.
9. Design representative training workloads, avoiding bloated or mismatched caches on production launches.
10. Evaluate results with benchmarks measuring **cold/warm runs**, latency, throughput, RSS/PSS, disk footprint, and resource limits.
11. Decide when CDS, HotSpot AOT cache, or another vendor's AOT/native-compiled tooling is the right fit.

## 2. Distinguishing Startup, Warm-Up, and Steady State

### 2.1. Three distinct phases

| Concept | What is happening | Potential impact of CDS/AOT |
|---|---|---|
| **Startup** | VM initializes; classes are found/loaded/linked; config and app components initialize | Eliminates part of class processing and provides reusable prepared artifacts |
| **Warm-up** | JIT observes hot methods, collects profiles, and optimizes | Some AOT optimizations shift preparation work ahead of time |
| **Steady-state** | Application has processed enough workload; JIT and caches stabilize | Not guaranteed to raise peak throughput noticeably; may be nearly identical |

A **100 ms startup improvement** matters greatly for a CLI tool running 300 ms total, yet barely affects a service running for months. Conversely, services scaling from zero to dozens of instances after sudden load spikes benefit substantially from faster readiness.

### 2.2. Do not equate `main` entry with end-to-end startup

Example:

~~~java
public final class StartupTimer {
    public static void main(String[] args) {
        long start = System.nanoTime();
        System.out.println("Inside main: " +
                (System.nanoTime() - start) + " ns");
    }
}
~~~

This timer starts **after** JVM startup has already occurred before `main` is invoked. It does not measure wall time from OS process launch until the application handles its first request.

To measure startup properly, define a clear milestone: process start → `main`, process start → ready log, process start → passing HTTP health check, or startup → first request served within SLA.

### 2.3. AOT does not eliminate the JIT

"Preparing ahead of time" in HotSpot AOT cache **does not mean** every class and method is compiled into a fixed native executable. HotSpot retains its runtime, GC, dynamic class loading, and JIT compilation where appropriate.

Conceptually:

~~~text
No cache:
  Java bytecode -> JVM load/link -> execute -> collect profiles -> JIT optimizes

CDS:
  Java bytecode + shared class metadata archive -> JVM -> execute/JIT

HotSpot AOT cache:
  Training -> record info -> build cache -> JVM loads eligible artifacts -> execute/JIT
~~~

An AOT cache reduces work the runtime otherwise repeats; it **does not** fix network, database, lock contention, or inefficient algorithm bottlenecks.

## 3. CDS: What Is Class Data Sharing?

### 3.1. Archive sharing class metadata

CDS lets HotSpot save data for selected classes into a VM-ready archive. At startup, the JVM memory-maps those regions, reducing repeated parsing and loading of class bytes from JARs or the runtime image.

For read-only safely shareable regions, multiple Java processes on the same host can share physical memory pages instead of keeping separate copies per process.

~~~mermaid
flowchart TB
    A[CDS archive .jsa] -->|memory map| B[JVM process A]
    A -->|memory map| C[JVM process B]
    A -->|memory map| D[JVM process C]
~~~

**Key point:** shared pages do not merge heaps, thread stacks, JIT code caches, or live objects across processes. Each JVM maintains isolated memory and runtime state.

### 3.2. Default CDS archive

Many current HotSpot JDK distributions, including Oracle JDK, ship a pre-built **default CDS archive** containing common platform classes. Unless disabled, the JVM attempts to use it automatically.

In Oracle JDK distributions, this archive typically sits near VM components, such as `JAVA_HOME/lib/server/classes.jsa` on Unix-like systems; exact paths vary by vendor layout and OS. **Do not hardcode this path** in applications: inspect the target JDK and JVM logs instead.

You can observe it via:

~~~bash
java -Xlog:cds=info -version
~~~

If a JVM does not recognize this log tag or flag, check vendor/VM details with `java -version` and `java -Xlog:help` first rather than assuming it uses HotSpot CDS.

### 3.3. Controlling CDS modes

| Flag | Behavior | Recommendation |
|---|---|---|
| `-Xshare:auto` | Use shared class data if available | Default and generally appropriate |
| `-Xshare:off` | Disable CDS usage | Baselines or diagnostics |
| `-Xshare:on` | Require CDS; fail startup if unusable | Use for testing only, not production default |

If an app succeeds with `-Xshare:off` and fails with `-Xshare:on`, the problem likely lies in archive compatibility rather than Java source code.

### 3.4. Why can CDS reduce memory footprint?

A memory-mapped archive can make **virtual address space** look larger in some tools, yet read-only pages can actually be shared across processes. Do not claim "CDS uses more RAM" from a virtual-memory column alone.

In container environments, measure RSS/PSS or cgroup memory metrics under realistic workloads. Actual physical page sharing varies across OS, container runtimes, and image layers.

## 4. AppCDS: Extending the Archive to Application Classes

### 4.1. How platform CDS differs from AppCDS

The **default CDS archive** focuses on core/platform classes useful to most programs.

**AppCDS** additionally archives eligible classes from your application and its dependencies (e.g., `app.jar` or dependency JARs), improving startup especially for workloads loading many framework classes.

~~~text
Default CDS:
  Common JDK classes

AppCDS:
  Default classes + eligible archived app/framework classes
~~~

Not **every** loaded class can be archived; HotSpot checks class loaders, classpath/module path layout, and compatibility rules.

### 4.2. Dynamic AppCDS via `ArchiveClassesAtExit`

Current pattern in Oracle Java SE 27:

~~~bash
# Training run against the built application JAR.
java -XX:ArchiveClassesAtExit=app.jsa \
     -cp app.jar com.example.Main

# Subsequent run using the generated dynamic archive.
java -XX:SharedArchiveFile=app.jsa \
     -cp app.jar com.example.Main
~~~

These are **command templates**, assuming `app.jar` contains `com.example.Main`. In eligible setups, `app.jsa` records classes loaded during the training run layered over the default static archive.

`ArchiveClassesAtExit` remains supported as the CDS-style workflow; on HotSpot JDK 27 workloads supporting **AOT cache**, evaluate AOT cache first since it can cover broader optimizations.

### 4.3. Dynamic archives and static archives

HotSpot supports up to two CDS archives in the static/dynamic model:

- **Static archive:** provides the base dataset.
- **Dynamic archive:** adds application classes atop a static archive and records a link to its base archive.

When passing only `app.jsa` built atop the default static archive, the JVM locates the base archive from metadata automatically; users do not always have to concatenate paths manually.

When specifying both archives explicitly:

~~~text
-XX:SharedArchiveFile=<static_archive>:<dynamic_archive>
~~~

On **Windows**, use `;` instead of `:` to separate the two paths per this option's syntax. That separator rule is unrelated to `java.class.path` handling in Java code.

### 4.4. When is AppCDS worth considering?

- Server applications loading many framework classes at startup.
- Multiple instances sharing identical class sets.
- Startup time is a real, measured KPI.
- Binaries and classpaths remain consistent from training to production.
- You cannot or do not wish to migrate immediately to the AOT cache workflow.

For tiny utilities loading only a handful of classes, archive management and CI complexity may outweigh any gains.

## 5. HotSpot AOT Cache in Java 27

### 5.1. Concept and scope

The HotSpot AOT cache stores ahead-of-time prepared artifacts tailored to a specific application, JDK, and platform. Evolving from CDS under **Project Leyden**, it builds on enhancements such as:

- **JEP 483 (JDK 24):** Ahead-of-Time Class Loading & Linking.
- **JEP 514 (JDK 25):** Ahead-of-Time Command-Line Ergonomics, simplifying cache creation and usage.
- **JEP 515 (JDK 25):** Ahead-of-Time Method Profiling, reducing warm-up cost using profiles captured during training.
- **JEP 516 (JDK 26):** Ahead-of-Time Object Caching with Any GC, extending AOT object caching across garbage collectors including ZGC.

These JEPs are established steps in the evolution of JDK 27's feature set; older experimental preview flags are not required.

### 5.2. What does an AOT cache store?

Depending on the exact JDK/HotSpot build and enabled optimizations, the cache can hold class loading/linking data, cacheable object graphs, and warm-up aids such as method profiling data.

**Do not assume an AOT cache is a standalone native machine-code executable for the entire app.** Check the exact capabilities, supported artifacts, and benefits documented for your **exact JDK build**.

A cache speeds up loading and warming frequently used code, yet cannot precompute runtime-specific inputs like login tokens, live API responses, network timing, or database state.

### 5.3. Training and cache must match the real application

An AOT cache is generally tied to:

1. Application layout defined via `-cp`, `-jar`, or `--module-path` / module graph.
2. Matching JDK release and build.
3. OS and CPU architecture.
4. VM options affecting class loading, module graphs, or AOT mechanics.
5. Exact contents and versions of JARs and dependencies used during training.

Swapping `app.jar`, adding bytecode agents, or changing launch flags can cause cache rejection or partial utilization. Never treat a cache as a universal "build once, run anywhere" artifact.

## 6. Current AOT Workflow: Record, Create, Production

### 6.1. Three logical phases

~~~mermaid
flowchart LR
    T[Training run: record] -->|*.aotconfig| A[Assembly: create]
    A -->|*.aot| P[Production JVM]
    P -->|runtime startup/warm-up| R[Application]
~~~

- **Record/training:** run the application under a representative workload to record data needed for AOT.
- **Create/assembly:** convert recorded training data into an AOT cache artifact; application business logic typically does **not** run during assembly.
- **Production:** load the compatible cache and run the application normally.

### 6.2. Two-command workflow: `AOTCacheOutput` then `AOTCache`

In HotSpot JDK 27, the streamlined workflow is:

~~~bash
# Training. On exit, the JVM coordinates creating app.aot.
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.Main

# Production. Uses the cache if valid.
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
~~~

`-XX:AOTCacheOutput=app.aot` in default `AOTMode=auto` runs a training session and performs assembly afterward. Assembly may spawn a **child JVM process**, temporarily consuming extra CPU and memory while building the cache.

`-XX:AOTCache=app.aot` in `auto` mode is typically right for production: if the cache is incompatible, the JVM falls back to running without the cache rather than failing startup.

### 6.3. Three separate commands

To separate training and assembly explicitly:

~~~bash
# 1. Record: application runs representative workload.
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.Main

# 2. Create: assemble cache; app does not run business logic.
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main

# 3. Production: use the cache.
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
~~~

Keep **identical application artifacts and relevant configuration flags** across phases rather than recording against one set of dependencies and assembling against another.

The three-phase workflow is helpful when cache assembly needs more RAM/CPU than the environment running training, or when CI pipelines inspect intermediate artifacts.

### 6.4. How should training end?

Normally, training ends when the JVM exits cleanly. For long-running web services that do not exit on their own, use a controlled termination mechanism:

- Run representative workloads against the service and shut it down gracefully.
- Invoke diagnostic command `jcmd <pid> AOT.end_recording` when supported by the HotSpot build.
- Call `HotSpotAOTCacheMXBean.endRecording()` in `jdk.management` if programmatic control suits the application.

Avoid scattering training-only branches throughout business code if that skews training away from real production execution. Note that `endRecording()` ends AOT recording without necessarily **shutting down the application**; handle service shutdown separately.

## 7. Meaning of `AOTMode` Options in Java SE 27

### 7.1. Reference table

| Option | Meaning | When to use |
|---|---|---|
| `-XX:AOTMode=auto` | Default: infers record, required, or off from cache/output options; skips unusable caches | Production and standard workflows |
| `-XX:AOTMode=off` | Disables AOT cache | Baselines and diagnostics |
| `-XX:AOTMode=record` | Runs training, writing configuration and/or cache per options | Explicit training phase |
| `-XX:AOTMode=create` | Assembles `.aotconfig` into `.aot` | Separate assembly step |
| `-XX:AOTMode=required` | Requires a valid cache to load; fails startup otherwise | Fail-fast checks in CI |
| `-XX:AOTMode=on` | Equivalent alias for `required` in Java SE 27; deprecated for new scripts | Avoid in new scripts |

**Recommendation:** use `required` for compatibility verification (e.g., CI smoke tests), yet **do not make it the production default** if JVM flags may be modified externally by APM agents or platform tooling.

### 7.2. Option pairs that cannot be combined

`-XX:AOTCache=...` specifies the input cache, or the output file in `create` mode. `-XX:AOTCacheOutput=...` specifies the destination for the combined training + assembly workflow.

Per HotSpot 27 documentation, **do not pass both `-XX:AOTCache` and `-XX:AOTCacheOutput` in the same invocation**. In the two-step flow, use `AOTCacheOutput` for training and `AOTCache` for production.

### 7.3. Fail-fast verification

~~~bash
java -XX:AOTMode=required \
     -XX:AOTCache=app.aot \
     -Xlog:aot=info \
     -cp app.jar com.example.Main
~~~

If the archive is missing or incompatible, `required` fails startup immediately—ideal for catching mismatches in CI.

After verification, production usually runs:

~~~bash
java -XX:AOTMode=auto \
     -XX:AOTCache=app.aot \
     -Xlog:aot=info \
     -cp app.jar com.example.Main
~~~

Do not assume a process starting cleanly proves the cache was accepted, because `auto` silently falls back to running without the AOT cache.

## 8. Standalone Java Example for CDS/AOT

The snippet below runs using only JDK 27 without external frameworks, databases, or services. Save as `AotStartupDemo.java`:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public final class AotStartupDemo {

    public static void main(String[] args) {
        int checksum = IntStream.rangeClosed(1, 1_000)
                .filter(n -> n % 7 == 0)
                .sum();

        List<String> topics = List.of(
                        "cds", "aot", "java-27", "startup")
                .stream()
                .map(String::toUpperCase)
                .sorted()
                .toList();

        System.out.println("Topics: " + topics);
        System.out.println("Checksum: " + checksum);
    }
}
~~~

### 8.1. Compile and package as a JAR

~~~bash
javac AotStartupDemo.java
jar --create --file app.jar AotStartupDemo.class
~~~

No `Main-Class` manifest entry is required here since subsequent commands launch via `-cp app.jar AotStartupDemo`.

### 8.2. Normal run with class-loading logs

~~~bash
java -Xlog:class+load=info \
     -cp app.jar AotStartupDemo
~~~

Logs indicate whether each class loaded from the runtime image, a JAR, or a shared archive. Do not rely on exact class-loading log ordering as a stable API across HotSpot updates.

### 8.3. Create and use dynamic AppCDS

~~~bash
java -XX:ArchiveClassesAtExit=demo.jsa \
     -cp app.jar AotStartupDemo

java -Xlog:cds=info \
     -XX:SharedArchiveFile=demo.jsa \
     -cp app.jar AotStartupDemo
~~~

If the archive is reported invalid, verify matching JDK, classpath, and VM flags before concluding the feature is broken.

### 8.4. Create and use an AOT cache

~~~bash
java -XX:AOTCacheOutput=demo.aot \
     -cp app.jar AotStartupDemo

java -Xlog:aot=info \
     -XX:AOTCache=demo.aot \
     -cp app.jar AotStartupDemo
~~~

`demo.jsa` and `demo.aot` are **two different artifact formats**. Never rename a `.jsa` file to `.aot` and expect them to work interchangeably.

### 8.5. This is an API demo, not a representative benchmark

Because the demo program is tiny, timing differences can be negligible or dominated by OS process launch and filesystem caching. Results from a single demo run do not prove CDS/AOT improves every production service. Evaluate against real workloads and readiness milestones.

## 9. Using `jcmd` with CDS or AOT

### 9.1. `jcmd VM.cds` on a running JVM

Sometimes modifying launch scripts to capture an AppCDS archive is inconvenient. HotSpot provides a diagnostic command:

~~~bash
# List running JVMs to find the PID.
jcmd -l

# Dump a CDS archive for a specific JVM.
jcmd <pid> VM.cds static_dump current-static.jsa

# For a dynamic dump, the target JVM must have enabled
# -XX:+RecordDynamicDumpInfo at startup.
jcmd <pid> VM.cds dynamic_dump current-dynamic.jsa
~~~

Run these commands only on processes you are authorized to inspect, with the exact PID and sufficient attach permissions. `VM.cds` can incur pause overhead depending on loaded class count; do not run it across all production replicas at once.

### 9.2. `AOT.end_recording`

JDK 27 provides the diagnostic command:

~~~bash
jcmd <pid> AOT.end_recording
~~~

This applies when **the target JVM already started an AOT training run** with the appropriate startup flags. If a production JVM launched normally without AOT recording enabled, calling `AOT.end_recording` will not generate an archive from scratch.

End training only after initialization paths, dependencies, and representative code paths have executed sufficiently.

### 9.3. Do not confuse `VM.cds` with `AOT.end_recording`

| Tool | Target | Output |
|---|---|---|
| `-XX:ArchiveClassesAtExit=...` | Dynamic CDS | `.jsa` upon clean JVM exit |
| `jcmd <pid> VM.cds ...` | CDS | `.jsa` archive |
| `-XX:AOTCacheOutput=...` | AOT workflow | `.aot` artifact after training/assembly |
| `jcmd <pid> AOT.end_recording` | Active AOT recording | Stops active AOT recording |
| `-XX:AOTCache=...` | AOT production | Loads `.aot` if compatible |

Do not use `jcmd VM.cds` expecting to create a full HotSpot AOT cache or vice versa.

## 10. Cache Compatibility: Why Does a Cache Get Rejected?

### 10.1. Application identity and classpath

An application archive depends on the exact set of classes expected at runtime. For example:

~~~text
Training:
  -cp app.jar:lib/a.jar:lib/b.jar

Production:
  -cp app.jar:lib/b.jar:lib/a.jar
~~~

Reordering the classpath can alter class resolution, identity, or archive assumptions. Never assume two classpaths that "look the same" share a cache.

Differences between exploded class directories, packaged JARs, nested JARs, and fat-JAR/boot loaders can also affect archiving; check how your launcher/framework constructs the actual classpath.

### 10.2. JDK release/build and OS/architecture

Never reuse `app.aot` across:

- JDK 26 to JDK 27 as an invariant binary artifact.
- Linux x86_64 to Windows or macOS.
- Linux x86_64 to Linux aarch64.
- A different runtime vendor/implementation lacking documented compatibility.

Even JDK patch builds or altered runtime flags can invalidate compatibility. **A reliable workflow builds archives in a matrix matching deployment targets** and verifies with fail-fast smoke tests.

### 10.3. Module graphs and instrumentation agents

Options altering the module path or class loading can invalidate archives. HotSpot documentation notes restrictions on `--upgrade-module-path`, `--patch-module`, and `--limit-modules` with CDS, while certain JVMTI instrumentation or class-file transformations can prevent loading an AOT cache.

APM/tracing Java agents often rewrite bytecode at startup. Training **without an agent** and running production **with a bytecode-transforming agent** can cause the cache to be ignored.

Do not disable observability or security agents merely to "force" a cache to load. Weigh priorities, vendor agent compatibility, and measured gains.

### 10.4. Differences in properties, environment, and framework modes

If startup logic branches on properties to load different modules or classes, mismatched training fails to capture production paths:

~~~text
Training:   -Dapp.profile=dev
Production: -Dapp.profile=prod
~~~

Even if the archive still loads, it may miss classes production actually uses. Use **training workloads and configurations close to production**, while keeping secrets out of archives and logs.

### 10.5. Caches are security-sensitive build artifacts

Archives sit on the JVM's class-loading path. Therefore:

- Store caches in directories writable only by the build/release pipeline.
- Protect distributed caches with checksums, signatures, and provenance metadata.
- Key caches by application version, JDK build, OS, and CPU architecture.
- Never load an `app.aot` uploaded by an untrusted party.
- Rebuild caches whenever classes or dependencies change; never force mismatched archives.
- Keep sensitive data out of training runs and inspect artifacts before publishing broadly.

`-XX:+VerifySharedSpaces` performs CRC32 checks to detect accidental CDS archive corruption; **CRC32 is not a cryptographic tamper-proof signature**. Artifact provenance controls are still essential.

## 11. Observing Behavior with Unified Logging

### 11.1. Useful log tags

~~~bash
# Diagnose Class Data Sharing.
java -Xlog:cds=info -cp app.jar AotStartupDemo

# Diagnose AOT cache.
java -Xlog:aot=info \
     -XX:AOTCache=demo.aot \
     -cp app.jar AotStartupDemo

# Class loading sources; output can be verbose.
java -Xlog:class+load=info -cp app.jar AotStartupDemo
~~~

Inspect tags and levels supported by **the running VM**:

~~~bash
java -Xlog:help
~~~

Do not assume a non-HotSpot JVM emits identical tags or messages. Record **JDK vendor, build number, VM name, and flags** alongside logs when comparing deployments.

### 11.2. Reading `auto` mode logs

If `AOTMode=auto` rejects an archive, the JVM proceeds normally. Clean startup **is not** proof that the cache helped.

Check logs for explicit acceptance/rejection messages and standardize pipeline checks. A smoke test with `-XX:AOTMode=required` catches **unusable archives early**, without forcing brittle fail-fast behavior across dynamic production hosts.

### 11.3. More logging does not make startup faster

`-Xlog:class+load=info` emits heavy output that distorts startup timings, especially when written synchronously to terminals or log collectors. Benchmarks should:

1. Use logging in a separate verification pass to confirm cache acceptance.
2. Disable or minimize logging during performance measurement passes.
3. Document any flag differences between passes.

Enable verbose logging only during diagnostics; never include logging overhead inside "CDS/AOT cost."

## 12. Evaluating Performance Methodically

### 12.1. Comparing three variants

To measure actual value, compare:

- **Baseline:** JDK and application without custom AOT cache (optionally add a `-Xshare:off` run to isolate default CDS impact).
- **CDS/AppCDS:** default archive or `SharedArchiveFile=demo.jsa`.
- **AOT cache:** `AOTCache=demo.aot`, verified to have actually loaded.

Keep application release, JDK build, machine resources, unrelated flags, DB/mock setup, and system state constant across variants.

### 12.2. KPIs worth measuring

| Metric | Observation target |
|---|---|
| Process start → `main` | JVM startup prior to application logic |
| Process start → ready | Readiness experience for CLI/service |
| First-request latency | Responsiveness right after startup |
| p50/p95 latency during warm-up | Latency over the first few minutes |
| Steady-state throughput | Performance once warmed up |
| RSS/PSS/cgroup memory | Real physical memory and cross-process page sharing |
| Archive file size | Disk image footprint, transfer, and read cost |
| Startup CPU cycles / I/O | Whether bottlenecks shifted elsewhere |
| Build/training time and CI cost | Resources spent generating AOT artifacts |
| Cache acceptance rate | Percentage of instances actually using the cache |
| Error rate / correctness | Never sacrifice correctness for startup speed |

### 12.3. Cold vs. warm filesystem cache

The first launch after deployment reads uncached files from storage, whereas subsequent launches hit the OS page cache. Measuring CDS/AOT without separating **filesystem cache effects** from JVM optimization leads to flawed conclusions.

You do not need to drop OS caches in production; instead, establish repeatable measurement protocols, label cold vs. warm runs explicitly, and measure baseline and cached variants identically.

### 12.4. Multi-process JVM density

When 10 JVM processes share an archive on one host, shared mapped pages can save physical RAM. However, container isolation or overlay image layers can determine whether pages actually share one backing file.

Never multiply "archive byte size" by "instance count" and claim that exact RAM savings. Measure PSS or equivalent physical memory metrics directly in your target runtime infrastructure.

### 12.5. Do not extrapolate speedups from tiny demos

Vendor JEP benchmarks report gains on specific test suites, not a universal guarantee of "30% faster startup for every app."

If an application waits 10 seconds on database migrations or remote config fetches, shaving 200 ms off class loading will barely move total readiness time.

## 13. Representative Training Workloads: The Key to AOT Cache

### 13.1. Why not just invoke `main` and exit immediately?

In large frameworks, many classes only load when:

- The HTTP server receives its first request.
- A module begins serialization or data processing.
- A JDBC driver/database adapter initializes.
- A rare endpoint is invoked.
- A scheduler runs periodic jobs or batches.

A trivial startup-only run leaves important classes and profiles out of the cache. Useful training runs exercise the startup and warm-up code paths of your target workload under representative settings.

### 13.2. Service training plan

~~~mermaid
flowchart TD
    S[Start training JVM with AOTCacheOutput] --> H[Wait for service ready]
    H --> W[Execute representative workload]
    W --> E[End recording cleanly]
    E --> A[Assemble .aot artifact]
    A --> V[Smoke test in required mode]
    V --> P[Publish cache with matching app and JDK]
~~~

Existing integration tests can drive training requests, provided unsafe side effects are avoided. Use test/synthetic databases—never trigger real payments or customer emails solely to warm up an AOT cache.

### 13.3. Handling secrets during training

Never feed production credentials, PII, or sensitive customer records into a widely shared CI cache-building pipeline. Treat caches as **build artifacts requiring access controls**.

Depending on your threat model, use synthetic data matching real schemas and structures so required code paths still execute.

### 13.4. Do not blindly "preload every class"

Forcing the JVM to load every class inside massive dependencies bloats training time, disk usage, and archive size with classes never executed on meaningful paths.

Aim for **representative workloads**, not maximum archived class counts. Evaluate archive size vs. measured gains quantitatively.

## 14. CI/CD and Container Deployment

### 14.1. AOT artifacts belong to the release

Illustrative release layout:

~~~text
release/
  app.jar
  lib/
    dependency-a.jar
    dependency-b.jar
  aot/
    app-jdk27-linux-x86_64.aot
  run-app.sh
  manifest.json
~~~

`manifest.json` here represents release metadata managed by your pipeline, **not a JDK-required file**. Store application checksums, JDK vendor/build, OS/arch, cache checksum, flags, and training metadata.

Do not ship a single cache across heterogeneous targets. Build per-target artifacts in your release matrix.

### 14.2. Containers and absolute vs. relative paths

A production container might run:

~~~bash
java -XX:AOTCache=/opt/app/aot/app.aot \
     -cp /opt/app/app.jar com.example.Main
~~~

If production uses `/opt/app` while training ran from a different path or directory layout, check AOT compatibility constraints. Do not simply copy `app.aot` into a container image and assume the VM will accept it.

Train and assemble inside an environment matching the runtime image layout, or verify path/layout options per HotSpot documentation.

### 14.3. Training + assembly can require extra temporary RAM

`-XX:AOTCacheOutput` may launch a second JVM for assembly when training exits. On memory-constrained runners, a large heap setting can cause assembly to run out of memory even though the app runs fine normally.

Mitigations include:

- Split into the three-phase `record`/`create`/`production` flow.
- Allocate higher-RAM CI runners for assembly.
- Size per-phase memory budgets per vendor guidance.
- Never run cache generation inside tight production pods.

### 14.4. Rollbacks and cache mismatches

Rolling back from version B to version A while still pointing at B's cache will cause the JVM to reject the archive. Tie caches strictly to release versions and keep matching artifacts for rollback.

Under `AOTMode=auto`, the service still boots without the cache—preserving availability at the cost of slower startup. Monitor cache acceptance rates in production to catch silent performance regressions.

## 15. Comparing CDS, HotSpot AOT Cache, and Native-Image

### 15.1. They solve different goals

| Criterion | HotSpot CDS/AppCDS | HotSpot AOT cache | Other native-image toolchains |
|---|---|---|---|
| Output | `.jsa` archive | `.aot` cache | Usually native executable or shared library |
| Runtime | Standard JVM/HotSpot | Standard JVM/HotSpot | Toolchain-specific runtime/AOT model |
| Class linking/runtime | Optimizes class metadata | Can also cache linking/objects/profiling | Ahead-of-time static analysis and compilation |
| JIT | Remains active normally | Remains active normally | Depends on toolchain/native-image model |
| Dynamic features | Full JVM compatibility within archive rules | HotSpot compatibility within cache constraints | May require explicit reflection/resource/proxy config |
| Portability | Tied to JDK/arch/runtime | Tied to app/JDK/OS/CPU | Native binary tied to OS/CPU/toolchain |
| Typical focus | Startup and footprint | Startup and warm-up | Fast startup, low memory, native distribution |
| Operational cost | Archive generation/caching | Training, assembly, release alignment | Native builds and metadata maintenance |

**HotSpot AOT is not "GraalVM Native Image."** Do not expect `-XX:AOTCacheOutput` to emit `app.exe` or a native OS binary.

### 15.2. Non-HotSpot JDKs

Alternative JVM implementations (such as OpenJ9) provide their own class-sharing mechanisms. HotSpot `-XX:...` flags shown here may be rejected or behave differently.

Before advising others to enable CDS/AOT, document:

~~~text
JDK vendor:
JDK full version/build:
JVM implementation:
OS / architecture:
Deployment packaging:
Supported CDS/AOT features:
~~~

If `java -version` shows a non-HotSpot VM, consult **that VM's documentation** instead of copying HotSpot flags.

### 15.3. When should you skip CDS/AOT?

- Long-running services where startup time is negligible.
- Startup is dominated by external I/O rather than class loading or warm-up.
- Classpaths shift unpredictably across deployments.
- Incompatible instrumentation agents transform classes at startup.
- You lack budget to build and test caches across your JDK + OS + CPU matrix.
- Measured benefits are smaller than training, storage, cache-read, and maintenance costs.

Do not adopt AOT as a "free optimization" without measured evidence of benefit.

## 16. Common Errors and Anti-Patterns

| Issue | Common cause | Resolution |
|---|---|---|
| CDS not used | Default archive missing/disabled or non-HotSpot VM | Check `java -version`, `-Xlog:cds`, and flags |
| `-Xshare:on` prevents app from launching | Incompatible archive | Use only for tests; production usually uses `auto` |
| AppCDS skips app classes | Class/loader layout, classpath, or archive mismatch | Train with final packaged app; inspect class-load logs |
| Passing `app.jsa` to `-XX:AOTCache` | Wrong artifact format | Use `-XX:SharedArchiveFile` for CDS |
| Passing `app.aot` to `-XX:SharedArchiveFile` | Confusing AOT with CDS archive | Use `-XX:AOTCache` |
| App runs with AOT `auto` but isn't faster | Cache rejected silently | Check `-Xlog:aot` and run `required` smoke tests |
| `AOTMode=required` breaks production | Runtime options/agents changed | Avoid `required` as production default; verify compatibility |
| Using `AOTMode=on` in new scripts | Deprecated alias | Use `required` for fail-fast checks |
| Combining `AOTCache` and `AOTCacheOutput` | Conflicting flags | Separate training from production |
| Updating JARs while keeping old archive | Cache tied to classpath/app identity | Rebuild cache per release |
| Copying Linux cache to Windows | Cache is not cross-OS/CPU portable | Build in per-target matrix |
| Running production agent absent in training | Bytecode instrumentation mismatch | Align agent usage and test compatibility |
| Training runs only `main` without workload | Cache misses critical runtime paths | Run representative integration workloads |
| Heavy logging during benchmarks | Logging distorts startup times | Separate verification runs from timing runs |
| Comparing cold runs against warm runs | OS page cache and JIT differ | Standardize protocols and repeat runs |
| Timing inside `main` as full startup | Misses VM startup cost | Measure from process launch to readiness |
| Assuming AOT fixes all latency | Real bottleneck is DB/network | Profile performance and readiness stages |
| Not versioning caches with app releases | Rollback mismatches and silent degradation | Version, checksum, and manifest caches |
| Assuming every JVM supports HotSpot flags | `Unrecognized VM option` | Check JDK implementation and matching docs |

## 17. Pre-Rollout Checklist for CDS/AOT

### 17.1. Technical checklist

1. **Identify JVM:** `java -version`, vendor, HotSpot vs. other VM, OS/arch, and JDK build.
2. **Set KPIs:** is end-to-end startup, warm-up p95, or memory sharing the goal?
3. **Check default CDS:** is the default archive present and loading?
4. **Pick mechanism:** default CDS, dynamic AppCDS, or full AOT cache?
5. **Stabilize packaging:** are classpath/module path and dependency versions locked?
6. **Representative training:** do workload and flags mirror production without unwanted side effects?
7. **Choose cache workflow:** two-step `AOTCacheOutput` or three-step `record`/`create`/`production`?
8. **Run fail-fast smoke test:** verify cache acceptance with `required` in CI?
9. **Production `auto`:** does fallback protect availability while monitoring acceptance?
10. **Sensible logging:** verify `cds`/`aot` in validation, avoid heavy class-load logging routinely?
11. **Align with releases:** bind cache to JDK build, app version, and OS/CPU.
12. **CI resources:** sufficient disk, RAM, and CPU for training and assembly?
13. **Benchmarking:** repeated runs, cold/warm separation, distributions, and true readiness milestones?
14. **Observe memory:** heap, RSS/PSS, cache file size, and cgroup limits.
15. **Ensure integrity:** cache produced by trusted pipeline and protected from tampering.
16. **Rollback:** are old app versions and matching caches deployed/reverted together?
17. **JDK upgrades:** rebuild caches and re-run integration tests on new JDK builds?
18. **Vendor differences:** verify all flags against the documentation of your deployment JDK?

### 17.2. Sensible experimentation sequence

~~~text
Measure baseline -> verify default CDS -> measure AppCDS/AOT on real workload
                 -> confirm cache acceptance -> weigh CI/deployment cost
                 -> decide whether to adopt in production.
~~~

The stopping point is **measurable benefit and operational simplicity**, not how many VM flags you enabled.

## 18. Self-Check Questions

1. How do CDS and AppCDS resemble and differ from each other?
2. Why can a default CDS archive share memory pages across multiple JVMs?
3. What is `-Xshare:off` useful for? Why shouldn't `-Xshare:on` be a production default?
4. What kind of artifact does `-XX:ArchiveClassesAtExit=app.jsa` create?
5. Why can't `app.jsa` simply be renamed to `app.aot` and used as an AOT cache?
6. What are the roles of the training, assembly, and production phases in HotSpot AOT cache?
7. At which steps are `-XX:AOTCacheOutput=app.aot` and `-XX:AOTCache=app.aot` used?
8. When should `record` and `create` be split into two separate JVM invocations?
9. How do `AOTMode=auto` and `required` differ when a cache is rejected?
10. Why is `AOTMode=on` discouraged in new scripts?
11. Does a successful launch under `AOTMode=auto` prove the cache was loaded?
12. What differences between training and production classpaths can cause cache mismatches?
13. Why might an archive built on one JDK release or OS fail on another?
14. How do `jcmd VM.cds` and `jcmd AOT.end_recording` differ in purpose and output?
15. Why is a "hello world" training run insufficient for real Spring/Quarkus services?
16. How can enabling JIT or class-loading logs distort benchmark results?
17. Why does a `System.nanoTime()` timer inside `main` fail to measure full JVM startup?
18. How does a HotSpot AOT cache differ from a GraalVM native executable?
19. If a Java runtime is not HotSpot, what should you check before copying `-XX:AOTCache`?
20. When deploying dozens of containers, how should you measure RSS, PSS, and archive footprint?
21. Why can adding a Java instrumentation agent in production invalidate a cache?
22. What belongs in a cache manifest/versioning record to support clean rollbacks?

## 19. Current References

- [Java SE 27 — The `java` Command, Application Class Data Sharing and Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xshare`, `-XX:SharedArchiveFile`, `-XX:ArchiveClassesAtExit`, `-XX:AOTCacheOutput`, `-XX:AOTCache`, `-XX:AOTConfiguration`, and `-XX:AOTMode`.
- [Java SE 27 — Java Virtual Machine Guide: Class Data Sharing](https://docs.oracle.com/en/java/javase/27/vm/class-data-sharing.html): CDS, AppCDS, default archives, and `-Xshare`.
- [Java SE 27 — `jcmd` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `VM.cds`, `AOT.end_recording`, and diagnostic commands.
- [Java SE 27 API — `HotSpotAOTCacheMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): `endRecording()`, management interface in module `jdk.management`.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): foundation for HotSpot AOT cache.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): streamlined AOT cache workflows and options.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): extending warm-up aids via method profiles.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): AOT object caching across garbage collectors, including ZGC.
- [Oracle — JDK 26 Release Notes, JEP 516](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirming GC support changes for AOT caches prior to Java 27.
- [Inside Java — Run Into the New Year with Java’s AOT Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): workflow guidance, training/assembly resources, and compatibility notes.
