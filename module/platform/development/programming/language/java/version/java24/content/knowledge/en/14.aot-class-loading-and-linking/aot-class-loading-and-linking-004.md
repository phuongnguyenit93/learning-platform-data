# Creating an AOT Cache with `-XX:AOTMode=create` and `-XX:AOTCache`

> **Chapter:** AOT Class Loading and Linking  
> **Learning module:** `JAVA_VERSION_JAVA24` — examining Java 24 capabilities still useful on newer JDKs, distinguishing standard features from version-dependent mechanisms, and choosing appropriate build, test, and upgrade paths.  
> **Update milestone:** 2026-11-29. JEP 483 introduces **Ahead-of-Time Class Loading & Linking** into JDK 24 as a standard JVM capability, **not a Java preview language/API feature**. The `record → create → use cache` sequence still applies in JDK 27; starting in JDK 25, [JEP 514](https://openjdk.org/jeps/514) also provides a more convenient way to build caches using `-XX:AOTCacheOutput`. This lesson focuses on explaining **`-XX:AOTMode=create` and `-XX:AOTCache`** accurately, while updating the operational path recommended on current JDKs.

## 1. Why Does the JVM Need an AOT Cache?

When a Java application starts, the JVM typically has to locate classes on the JAR/module path, read and parse bytecode, verify, load, link, and perform initial setup steps. For applications with many libraries, frameworks, proxies, or dependency injection, this work can account for a significant share of **startup** and **warm-up**.

HotSpot's **AOT cache** shifts part of the work that can be done beforehand into an artifact preparation phase. After a **training** run, the JVM generates a cache containing data reusable when running the **same application again in a compatible environment**. JEP 483 extends the Class Data Sharing (CDS) foundation to store classes that have already been loaded and linked; in subsequent JDKs, the AOT cache is further expanded in method optimization data and cached object formats.

Points to remember:

- **Not** a tool that turns Java into a standalone native executable; the application still runs on the JVM with its required classes, libraries, and configuration.
- **Not** a mechanism that "automatically caches every class on the classpath." Training must traverse representative execution paths; unseen classes may still need normal runtime processing.
- **Not** a substitute for performance or correctness testing. Speedups, cache size, and memory consumption depend on the application, JDK, GC, and operating system.
- **Does not** require `--enable-preview` to use AOT flags on JDK 24+ releases that support the feature.

### 1.1. Three Phases with Distinct Meanings

```mermaid
flowchart LR
    A["Training / record
Runs real application"] -->|"app.aotconfig"| B["Assembly / create
Does not run main"]
    B -->|"app.aot"| C["Production / run
JVM uses cache"]
    D["Compatible classpath, module path,
JDK, OS/CPU"] -.-> B
    D -.-> C
```

| Phase | Does it execute `main` business code? | Primary inputs | Output or effect |
|---|---|---|---|
| **Training / record** | **Yes.** Runs a representative workload. | Same application, JVM options, and environment close to production. | `.aotconfig` recording data for cache creation. |
| **Assembly / create** | **No.** JVM assembles the AOT artifact. | Training configuration file, matching app/classpath, and matching JVM. | `.aot` cache file. |
| **Production / consume** | **Yes.** Runs the application to do its work. | Application artifacts, matching JVM/OS, `.aot` file. | JVM attempts to load the AOT cache to reduce startup/warm-up cost. |

Do not think of `AOTMode=create` as a command that "runs the application and caches on exit." **`create` is a dedicated assembly step**; the run that collects information happens in `record`. Starting in JDK 25, `AOTCacheOutput` combines the two post-training steps automatically, yet the distinct semantics of training and assembly remain.

## 2. From JDK 24 to JDK 27: Which Features Should Still Be Used?

| JDK | Relevant changes | How to operate today |
|---|---|---|
| **24** | [JEP 483](https://openjdk.org/jeps/483) — AOT Class Loading & Linking, cache format, and flags `AOTMode=record/create`, `AOTConfiguration`, `AOTCache`. | The **three-phase** workflow is the baseline for understanding and verification. |
| **25** | [JEP 514](https://openjdk.org/jeps/514) — Ahead-of-Time Command-Line Ergonomics; [JEP 515](https://openjdk.org/jeps/515) — Ahead-of-Time Method Profiling. | Can create the cache with a **single training command** `-XX:AOTCacheOutput=file.aot`; cache helps the JVM leverage recorded profiles for better warm-up. |
| **26** | [JEP 516](https://openjdk.org/jeps/516) — AOT Object Caching with Any GC. | Object caching is extended to all GCs, including ZGC; still needs testing on the target runtime/GC. |
| **27** | AOT cache remains supported; `-XX:AOTMode=required` is the clear name for fail-fast mode. | **`auto`** fits production since execution can continue if the cache is unusable; **`required`** fits compatibility checks and strict pipelines. The alias `on` is discouraged for new configs. |

**Version note:** A cache file is built for a **specific JDK release**, OS/architecture, and application; **do not copy `app.aot` from JDK 24 to JDK 27 for reuse**. Continuing support for the feature in newer JDKs does not make `.aot` a JVM-independent portable format.

## 3. Exact Meaning of Four Key Flags

| Flag | Used in which step? | Meaning |
|---|---|---|
| `-XX:AOTMode=record` | Training | JVM **runs the application**, recording characteristics needed for the cache. On JDK 24 must be paired with `AOTConfiguration`; on JDK 25+ can use `AOTCacheOutput`. |
| `-XX:AOTConfiguration=app.aotconfig` | `record` and `create` | In `record`: path to **write** the training data file; in `create`: path to **read** that file. |
| **`-XX:AOTMode=create`** | **Assembly** | Instructs the JVM to **assemble the cache** from recorded info. Does not run the main application. |
| **`-XX:AOTCache=app.aot`** | **Assembly or production** | In `create`: location to **write** the cache. In `auto/required`: location to **read** the cache. |
| `-XX:AOTCacheOutput=app.aot` | Training on JDK 25+ | Location to **write** the cache in the combined workflow: the JVM records and launches a **second JVM** for assembly. |
| `-XX:AOTMode=auto` | Production | Attempts to load a compatible cache; if unusable, the JVM **continues running without the cache**. Default when `AOTMode` is omitted. |
| `-XX:AOTMode=required` | Verification/fail-fast on JDK 27 | Requires a valid cache; if missing or incompatible, **stops startup**. |
| `-XX:AOTMode=off` | Baseline testing | Runs without using an AOT cache; related AOT options are ignored. |

### 3.1. Why Does `AOTCache` Differ Between Creation and Execution?

The same flag `-XX:AOTCache=app.aot` has a **mode-dependent role**:

```text
record:  -XX:AOTConfiguration=app.aotconfig   → writes training data
create:  -XX:AOTConfiguration=app.aotconfig
         -XX:AOTCache=app.aot                  → reads config, writes cache
run:     -XX:AOTCache=app.aot                  → reads cache to optimize
```

If you immediately run `-XX:AOTMode=create -XX:AOTCache=app.aot` **without an already recorded `AOTConfiguration`**, the JVM lacks the required input for assembly. Likewise, an `.aotconfig` file is **not** a ready-made cache to pass to `-XX:AOTCache` in production.

### 3.2. Do Not Combine Write and Read Cache Options Improperly

On JDK 25–27, **`-XX:AOTCacheOutput` and `-XX:AOTCache` must not be used simultaneously** in the same invocation. They serve different purposes: one asks to produce an artifact after training, while the other specifies an artifact to use or to write in manual `create`. Choose one workflow:

- **Three-phase:** use `AOTConfiguration` for record, `AOTConfiguration + AOTCache + AOTMode=create` for assembly, and `AOTCache` at runtime.
- **Two-phase from JDK 25:** use `AOTCacheOutput` to record and auto-assemble, then `AOTCache` at runtime.

Never put `-XX:AOTMode=create` in a production server startup command: that step **does not launch the application**.

## 4. Full Hands-On Lab: Creating a Three-Phase Cache

The example below uses a Java program with no external frameworks, packages, or third-party libraries. It performs enough work to observe the startup/training flow; performance of a tiny app may not improve noticeably because process/JVM overhead and measurement noise can outweigh AOT gains.

### 4.1. Preparing the Program

File `AotCacheDemo.java`:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class AotCacheDemo {
    static Map<Integer, Long> countByLength(List<String> names) {
        return names.stream()
                .collect(Collectors.groupingBy(
                        String::length, Collectors.counting()));
    }

    public static void main(String[] args) {
        var names = List.of("java", "aot", "cache", "class", "linking");
        var counts = countByLength(names);
        System.out.println("today=" + LocalDate.now());
        System.out.println("lengths=" + counts);
    }
}
```

Compile with JDK 24+:

```bash
java --version
javac --version
javac --release 24 -d classes AotCacheDemo.java
```

Run a baseline **without using an AOT cache**:

```bash
java -XX:AOTMode=off -cp classes AotCacheDemo
```

Illustrative output shows the current run date and counts of names by length; the date and `Map` entry display order should not be used as correctness metrics for AOT:

```text
today=2026-11-29
lengths={3=1, 4=1, 5=2, 7=1}
```

**Note:** The date value depends on the actual system clock/time; the numbers in the example come from the strings in code. `--release 24` produces bytecode targeting Java 24; it is not appropriate if the product must run on JVM 21. `--enable-preview` is unnecessary because neither the example code nor the AOT flags use preview features.

### 4.2. Step 1 — `record`: Collecting the Configuration

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=demo.aotconfig -cp classes AotCacheDemo
```

**What happens:** The JVM runs `AotCacheDemo.main(...)`, gathering info from loaded classes, linking operations, and AOT-eligible activities. When training finishes normally and writes data successfully, `demo.aotconfig` is created.

For web services, *record* should not merely run an empty request or boot the container and exit. Run a representative workload (API endpoints, dependency injection, JSON serialization, JDBC startup, hot branches), then shut the application down cleanly. For a non-exiting service, have a controlled training shutdown procedure rather than killing the process before flushing finishes.

### 4.3. Step 2 — **`create`: Building `demo.aot` from the Configuration**

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=demo.aotconfig -XX:AOTCache=demo.aot -cp classes
```

**This step is the core of the lesson.** It reads `demo.aotconfig` from step 1 and uses class definitions on the current classpath to **build the `demo.aot` artifact**, **without invoking `main()`**. That is why the sample command ends at `-cp classes`; `AotCacheDemo` does not need to be supplied as the main class in the `create` step.

Essential requirements:

1. `demo.aotconfig` **already exists and is readable**, containing valid data from the trained application build.
2. The same JDK release, OS/CPU architecture, packaging format, and related dependencies must be maintained.
3. The `classes` path must refer to the same classfiles used during the `record` phase; **do not recompile or swap JARs between the two steps** without re-evaluating.
4. You have permission to **write** `demo.aot` and sufficient disk space and resources for JVM assembly.
5. If the application uses `-jar`, `--module-path`, or JVM flags affecting the module graph/class linking, keep the command line consistent across `record`, `create`, and runtime.

The expected result is the binary file `demo.aot`. **Do not open or edit this file manually**; it is neither a text config file nor a JAR file.

### 4.4. Step 3 — Running the Application with the Cache

```bash
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

In JDK 24 and 27, when `-XX:AOTCache` is given without `-XX:AOTMode`, the effective mode is **`auto`**. The JVM tries to use the cache; if the cache is unsuitable, `auto` lets execution proceed without relying on that artifact. To verify that the cache was actually accepted, use logging or required-mode checks described in the next section.

**Do not compare output alone to prove AOT was used:** business results of the application must be identical **both with and without the cache**. The way to verify cache usage is through AOT logs and startup/warm-up measurements.

## 5. Streamlined Workflow for JDK 25–27: `-XX:AOTCacheOutput`

JEP 514 introduces a more convenient way to create a cache. One invocation runs **training**, and on exit the JVM spawns **a second JVM** to complete assembly:

```bash
# Run with an actual JDK 25+, replacing "classes" with real application artifacts:
java -XX:AOTCacheOutput=demo.aot -cp classes AotCacheDemo

# Once training + assembly complete, use the cache at runtime:
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

With this approach you do not have to manage the intermediate `.aotconfig` file yourself. **Even so, `AOTMode=create` has not vanished**: it remains the assembly phase functionally, simply orchestrated for you by the JVM.

| Workflow | Invocations triggered by operator | Advantages | When to choose? |
|---|---:|---|---|
| **Three-phase `record → create → run`** | 3 | Separates training and assembly, preserves `.aotconfig` for inspection, allocates dedicated resources to `create`. | When CI needs distinct steps, memory tuning, artifact reproducibility, or training on resource-constrained hosts. |
| **Two-phase `AOTCacheOutput → run`** | 2 | Simpler, fewer files, and fewer manual steps. | Suitable for JDK 25–27 compatible apps where the training environment has enough resources for the assembly JVM. |

### 5.1. Cost of the Child JVM When Using `AOTCacheOutput`

The combined command **does not mean one JVM's worth of resources is enough**. During assembly, the JDK can start a secondary JVM with related heap settings; per Java team guidance, on RAM-constrained machines or containers, total required memory can be much larger than running a single application JVM. Especially with large `-Xms/-Xmx`, account for peak memory during cache creation.

Practical consequence: if training runs in a small container while assembly needs substantial RAM/CPU, the **three-phase workflow** remains valuable on current JDKs. You can use `JDK_AOT_VM_OPTIONS` to pass options to the secondary assembly JVM per your JDK's `java` documentation; do not arbitrarily alter options that affect compatibility.

## 6. `auto` and `required` Modes: How Strict Is Cache Loading?

### 6.1. Production: Prefer `auto` with Logging

```bash
# JDK 27: application still runs when the cache cannot be used:
java -XX:AOTMode=auto -XX:AOTCache=demo.aot -Xlog:aot -cp classes AotCacheDemo
```

If the cache is missing, corrupted, or incompatible, **`auto` continues running without the cache**. This is operationally sound because JVM flags may be modified by launchers, containers, monitoring agents, or deployment environments. However, silent fallback **loses the performance benefit**, so logging/metrics should detect it early.

### 6.2. CI/Debug on JDK 27: Use `required` to Fail Fast

```bash
# If the cache cannot be loaded, the JVM stops instead of silently ignoring it:
java -XX:AOTMode=required -XX:AOTCache=demo.aot -Xlog:aot -cp classes AotCacheDemo
```

In JDK 27, `required` is the recommended name replacing the old **`on`** alias. **Do not use `AOTMode=on` in new configurations** as this alias may be deprecated or removed in future releases. When testing a **JDK 24** environment, JDK 24 docs use `AOTMode=on` for fail-fast—keep that name only when reading or migrating historical launchers.

**Do not set `required` in production by default:** a monitoring/JVMTI flag injected at runtime or a classpath change could keep the application from **starting up**. Use `required` as a CI compatibility gate or in tightly controlled environments, while production generally prefers `auto` paired with alerts when the cache is skipped.

### 6.3. Diagnostic Commands by JDK

```bash
# JDK 27: inspect AOT logs
java -XX:AOTMode=auto -XX:AOTCache=demo.aot -Xlog:aot -cp classes AotCacheDemo

# Measure baseline without cache
java -XX:AOTMode=off -cp classes AotCacheDemo
```

JDK 24 documents `-Xlog:cds` as a way to see details when an AOT cache cannot be used, whereas JDK 27 documentation recommends `-Xlog:aot`. **Do not copy logging tags verbatim between JDKs without verifying support**; check `java -Xlog:help` on the exact JVM when deeper `debug/trace` levels are needed.

## 7. Compatibility: The Cache Is Tied to Artifacts and Environment

According to the JDK 24–27 `java` manuals, an AOT cache is **specific to one application**, **one JDK release**, and **one OS/CPU architecture**. Beyond those conditions, certain JVM flags and operations that modify classes/linking can make the cache unusable.

### 7.1. Change Matrix and Regeneration Decisions

| Change | Recommended action | Explanation |
|---|---|---|
| Upgrading JDK 24 to 25, 26, or 27 | **Build a new cache** with the target JDK. | Caches are not artifacts shared across JDK releases. |
| Changing build JAR/classfiles or dependencies | **Re-record and re-create**. | Classpath, class contents, and linking graph have changed. |
| Changing `-cp`, `-jar`, or `--module-path` | **Re-evaluate and rebuild the cache**. | The cache depends on application representation and class search paths. |
| Moving Windows to Linux, x64 to AArch64 | **Build on a compatible environment**. | Depends on OS and CPU architecture. |
| Changing the module graph (e.g., `--add-modules`) | **Test cache and regenerate if needed**. | Class/linking state depends on module state. |
| Adding an agent with JVMTI class-file-load hook or bytecode rewriting | **Verify strictly**; may have to skip AOT or adjust design. | Some agents/options interact incompatibly with AOT class linking. |
| Switching GC in JDK 24/25 to ZGC | **Benchmark and check object-cache support**; see JDK 26 improvements. | JEP 516 extends object caching to all GCs starting in JDK 26. |
| Changing database URL or runtime secret | Not by itself a reason to rebuild a class cache, but **check initialization/configuration**. | Must not depend on sensitive env data or training side effects. |
| Changing only external log level or request data | Usually does not alter classpath; still test startup. | Impact depends on libraries, agents, and actual startup paths. |

Do not share one `.aot` as a "common library" across different microservices, even if they use the same set of framework JARs. A cache built for app A working on app B is not guaranteed by the API.

### 7.2. `-XX:+AOTClassLinking` and JPMS Flags

`-XX:+AOTClassLinking` enables deeper pre-linking optimizations such as pre-resolving certain `invokedynamic` links, but AOT-linked caches have **stricter compatibility constraints**. When `-XX:AOTMode=...` is specified, the JDK enables AOT class linking by default; if disabling is truly needed for testing, `-XX:-AOTClassLinking` is available.

Cases requiring caution include `--patch-module`, `--upgrade-module-path`, `--limit-modules`, changing module roots, JVMTI, and agents that intercept class loading. Many of these options can disable CDS/AOT or reduce optimization levels. Inspect **actual logs** instead of trying to force AOT with extra JVM flags until errors vanish.

Do not add `--add-exports`/`--add-opens` or rely on internal APIs merely to "make the cache work": opening package encapsulation is a security and packaging decision independent of AOT.

## 8. Representative Training: What Data Makes a Useful Cache?

An AOT cache delivers strong value only when training **exercises classes genuinely loaded early** in production. For a web service, an overly brief training run or running a separate "Hello World" CLI and applying its cache to an HTTP server usually yields limited benefit or incompatibility.

### 8.1. Training Session Checklist

1. **Match deployment artifacts:** JARs, dependencies, packaging (especially nested/fat JAR apps), module path, and JDK version.
2. **Start the proper entrypoint** of the application or a framework-supported training entrypoint; avoid inventing a custom classloader unrepresentative of production.
3. **Exercise main startup activities:** DI/container initialization, JSON codecs, security filters, reflection, routing, serialization, and early-loaded libraries.
4. **Terminate the application cleanly** once enough data is collected to ensure `.aotconfig`/cache is completely written. For long-lived services, use a shutdown signal or supported training-exit mechanism.
5. **Do not leak sensitive data** (tokens, passwords, private keys) into build pipeline workloads, logs, or metadata; treat the cache as an internal artifact requiring access control.
6. **Verify the cache was actually produced** and starts cleanly in required/logging mode on the target JVM.
7. **Re-test with varied workloads** when startup paths are conditional (feature flags, tenant, region, configuration).

**Important:** The training phase **runs real code**. If the code reads databases, sends emails, runs migrations, or calls mutating APIs, side effects can happen. Use a sandbox/staging environment and safe configuration rather than simply "turning on AOT and testing on production."

### 8.2. Framework Packaging Can Affect Class Loading

Applications packaged with a special launcher (such as an executable/fat JAR containing nested JARs) can differ from ordinary classpath apps in class loaders and class lookup. When a framework provides official AOT/cache guidance, follow its extract/packaging instructions. **Keep the launch mechanism identical across training and production**; do not automatically assume `java -cp classes ...` from a practice lab is the template for every Spring Boot executable JAR.

## 9. Evaluating Performance Properly

The goal of the AOT cache is typically reducing **startup time** and improving **warm-up**, not increasing steady-state throughput for every problem.

### 9.1. What Should Be Measured?

| Metric | How to evaluate | Notes |
|---|---|---|
| **Time to main / first response** | Compare startup time to a meaningful service milestone. | Avoid relying solely on a log line in `main()` if the framework initializes afterward. |
| **Readiness latency** | Measure time until the readiness endpoint serves requests across multiple runs. | A health endpoint returning early might not reflect a warmed-up service. |
| **Warm-up latency** | Measure p50/p95/p99 of the initial requests or early throughput. | JEP 515 (JDK 25) lets the JVM leverage recorded method profiles; gains depend on workload. |
| **Peak RSS/heap and disk** | Measure during cache creation and usage, plus `.aot` and `.aotconfig` sizes. | Caches also consume disk/memory; the combined workflow can need an extra assembly JVM. |
| **Functional equivalence** | Run identical smoke/integration tests with and without the cache. | Differing output is a bug to investigate, not "AOT running faster." |
| **Cache hit / fallback** | Check `-Xlog:aot` or `required` mode in a controlled environment. | An application running successfully does not prove the cache was loaded. |

### 9.2. Minimum Benchmark Procedure

1. Use **one set of artifacts** and identical environment configuration, JVM vendor, container limits, GC, and classpath/module path.
2. Run multiple iterations **without cache** using `-XX:AOTMode=off`, collecting startup/readiness, p95 latency, and memory.
3. Build the cache from representative training and verify usability on the target runtime.
4. Run multiple iterations **with cache** using `-XX:AOTCache=...`, checking AOT logs to confirm no fallback occurred.
5. Compare measurement distributions rather than taking a single fastest run or numbers from a different machine as the system SLA.
6. Re-run when upgrading the JDK, dependencies, OS/architecture, or GC; JVM optimizations can vary across releases.

Do not equate the AOT cache with **GraalVM Native Image** or a tool that compiles all bytecode into a native executable. The two approaches have different trade-offs, packaging, and lifecycles; JEP 483 mainly shifts class loading/linking work to preparation, while JIT on the JVM remains part of runtime execution.

## 10. Deploying in CI/CD and Containers

### 10.1. Illustrative Pipeline (Three Phases)

```mermaid
flowchart TD
    A["Build and test application JAR"] --> B["Run training / record on fixed artifact"]
    B --> C["Save app.aotconfig"]
    C --> D["Assembly create → app.aot"]
    D --> E["Smoke test: required + target JVM"]
    E --> F{"Pass?"}
    F -->|"No"| X["Fail build / investigate / rebuild"]
    F -->|"Yes"| G["Package app + app.aot"]
    G --> H["Production: auto + AOT logs"]
    H --> I["Monitor startup and cache fallback"]
```

Example when the build produces `app.jar` with a valid `Main-Class`:

```bash
# 1. Training
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar

# 2. Assembly: does not execute the application
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar

# 3. Smoke test and deployment; JDK 27+:
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
```

**Note:** These commands are templates for a conventionally packaged application. If the application is a server that does not exit on its own, the training step needs a shutdown mechanism to flush the configuration; do not replay production requests in a build pipeline if they cause side effects. Some frameworks require dedicated layouts/launchers for AOT to handle the classpath properly.

### 10.2. Packaging the Cache as a Companion Artifact

- Version/tag `app.aot` by build artifact, JDK release, architecture, OS (and GC/options when applicable). Do not reuse a fixed filename without guaranteeing the cache came from the latest source/package.
- Build the artifact inside the CI pipeline or a protected training environment; verify checksums and file permissions, and preserve the ability to roll back to **running without a cache**.
- Ensure the container image contains `app.jar`, dependencies, and `app.aot` at stable paths with proper read permissions; the JVM runtime inside the image must match the JVM used to create the cache.
- Use `auto` so serving is not blocked by an unexpected cache mismatch, paired with alerts on AOT fallback so lost optimizations are noticed.
- Separate caches by CPU architecture for multi-arch Docker images; never copy an x64 cache into an arm64 image.
- Watch resource limits when using `AOTCacheOutput`; the auxiliary assembly JVM can push a build over its container memory limit even when standalone training succeeds.

## 11. Analyzing Common Scenarios

### Scenario A — Cache Creation Fails Immediately at the `create` Step

**Symptom:** `record` finishes, but `create` reports an error regarding `.aotconfig`, classpath, or write permissions.

**Check in order:** Confirm the training file finished writing and the config path is right; use the **exact same JVM release**, application artifacts, classpath, and module settings as `record`; verify write permissions and disk space. **Do not** re-run `create` using a rebuilt application JAR paired with an old config.

### Scenario B — Application Runs but Does Not Speed Up

**Symptom:** `java -XX:AOTCache=app.aot -jar app.jar` runs successfully, yet startup is unchanged.

**Investigation:** Use AOT logging to check for `auto` fallback; measure actual application overhead, training coverage, ratio of loaded/linked classes, and I/O resources. A small app or startup bottlenecked by network/DNS/database or external I/O waits may see little benefit from AOT.

### Scenario C — Observability Agent Prevents Cache Usage

**Symptom:** Staging without the agent uses the cache cleanly, but production with an APM agent rejects AOT or falls back.

**Investigation:** Check the `javaagent`/JVMTI class-file-load hooks, options, and class loaders. Build and verify the cache under the **exact target runtime conditions** if the agent is compatible; otherwise, accept running without cache or adjust instrumentation. Never disable essential monitoring just to force AOT.

### Scenario D — Container Changes Platform or Upgrades JDK

**Symptom:** A cache built on an x64/JDK 25 builder cannot be used by an arm64/JDK 27 image.

**Solution:** Rebuild caches for each JDK release and each target platform; bind the cache to the corresponding manifest/artifact. Never reuse `.aot` merely because the application name or Java source is unchanged.

### Scenario E — Training Too Short or Causing Side Effects

**Symptom:** Cache is small with little improvement, or `record` sends unwanted notifications or database writes.

**Solution:** Use a representative workload in staging, triggering key startup paths without dangerous side effects. For frameworks with startup hooks, use the official training-exit mechanism and test clean shutdown; never attach training directly to live production traffic.

## 12. Error and Troubleshooting Table

| Message / symptom | Likely cause | Resolution |
|---|---|---|
| `AOTMode=create` creates no cache | Missing valid `AOTConfiguration` or cache output path. | Record first, then run `create` with both `-XX:AOTConfiguration` and `-XX:AOTCache` (or equivalent option on newer JDKs). |
| `AOTConfiguration file not found` or unreadable | Wrong working directory, file not flushed, permission error. | Use explicit paths, verify the file after training, check permissions. |
| `.aot` missing after Java 24 `record` | `record` only writes `.aotconfig`; assembly has not run yet. | Run `-XX:AOTMode=create`. On JDK 25+, you can choose `AOTCacheOutput`. |
| JVM starts successfully without using the cache | `auto` fell back because the cache is missing/incompatible. | Check `-Xlog:aot` (JDK 27); use `required` during controlled testing. |
| `required` halts the JVM | Cache does not exist, mismatches, or JVM flags are incompatible. | Regenerate cache for the target environment, inspect logs, switch production back to `auto` if needed. |
| `AOTMode=on` appears in a Java 27 config | Legacy alias, recommended to migrate to `required`. | Change to `required` for fail-fast or `auto` for production. |
| JVM rejects `AOTCacheOutput` together with `AOTCache` | Both artifact write and read options used in a single invocation. | Choose the combined workflow **or** the three-phase workflow; do not mix flags. |
| Cache unused after JDK upgrade or OS/CPU change | Artifact does not work across releases/platforms. | Re-record and re-create using the target JDK/environment. |
| `javaagent` breaks cache usability | JVMTI / class file transformation causes incompatibility. | Inspect JVM/agent options; test under real monitoring configuration. |
| Startup does not improve | Unrepresentative training workload, small app, or bottleneck outside class loading. | Measure startup stages, make training representative, do not expect guaranteed speedups. |
| One-command `AOTCacheOutput` runs out of RAM | Auxiliary assembly JVM adds extra heap/CPU demand. | Use three phases and allocate dedicated resources to assembly, or adjust build host sizing. |
| Training never exits | Server runs indefinitely; no stop-recording procedure. | Use a clean shutdown hook or JDK management mechanism; wait for file flush to complete. |
| Cache incompatible when module flags change | Module graph, class linking, or packaging differs from training. | Align launcher, regenerate cache, inspect JPMS flags and CDS restrictions. |

## 13. Verification Commands and Self-Practice Questions

### Exercise 1 — Three-Phase Workflow

Given `AotCacheDemo.java` in Section 4, explain the role of:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=demo.aotconfig -cp classes AotCacheDemo
java -XX:AOTMode=create -XX:AOTConfiguration=demo.aotconfig -XX:AOTCache=demo.aot -cp classes
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

**Hint:** The first command runs the app and writes config; the second **does not run `main`** and builds the cache; the third uses the cache when running the app.

### Exercise 2 — Wrong Order and Missing Input

Deduce what happens when calling `-XX:AOTMode=create -XX:AOTCache=demo.aot` before recording, or changing the classpath to a directory that no longer contains the trained classes. **Hint:** `create` requires valid config data and the matching application; it cannot build from an empty cache filename alone.

### Exercise 3 — Cache Fallback

On JDK 27, run the same application with `-XX:AOTMode=auto` and then `-XX:AOTMode=required` while intentionally supplying a nonexistent cache path **in a test environment**. Describe the difference. **Hint:** `auto` proceeds without cache; `required` halts to catch misconfiguration.

### Exercise 4 — Changing JDK Version

A cache was built with JDK 24, but the application has upgraded to JDK 27. Should the `.aot` file be kept or regenerated? **Hint:** Build a new cache from the target artifacts and JVM; cache data depends on JDK release and platform.

### Exercise 5 — JDK 25+ Workflow

Replace the three phases with:

```bash
java -XX:AOTCacheOutput=demo.aot -cp classes AotCacheDemo
java -XX:AOTCache=demo.aot -cp classes AotCacheDemo
```

Explain the difference in managing intermediate files and why the combined workflow still involves an auxiliary assembly JVM. **Hint:** See JEP 514 and Section 5 of this lesson.

### Exercise 6 — Deploying with an Agent

An application uses `-javaagent` to observe class loading. CI builds the cache without the agent, while production runs with the agent. Draft a checklist covering compatibility, logging, smoke tests, and fallback strategy. **Hint:** Do not allow `required` to block a production service unless compatibility is guaranteed.

### Exercise 7 — Benchmarking

Measure at least 20 startups of a framework-based application with and without the cache; record p50/p95 time to readiness, cache size, and peak RSS. Document JDK version, CPU, OS, heap, GC, and training method. **Hint:** A benchmark missing these details is hard to justify for rollout decisions.

## 14. Conclusions Applicable Through JDK 27

To **create an AOT cache with `-XX:AOTMode=create`**, you must first **run training** with `-XX:AOTMode=record -XX:AOTConfiguration=...`. Next, invoke **`-XX:AOTMode=create -XX:AOTConfiguration=... -XX:AOTCache=...`**; the JVM reads the configuration and assembles the `.aot` file **without running the application**. Finally, run with **`-XX:AOTCache=...`** so the JVM attempts to reuse the cache and reduce startup/warm-up work.

In JDK 25–27, `-XX:AOTCacheOutput=...` offers a streamlined workflow suited to many projects, while the three-phase workflow remains valuable when separating training/assembly resources or investigating caches. JDK 27 favors `auto` in production (with fallback and monitoring) and `required` for strict verification in CI; avoid recommending the superseded `on` alias in new configs.

The cache is valid only for the **exact application, JVM release, and compatible platform**, with consistent class loading/linking configuration. Do not carry old caches across an upgrade from JDK 24 to 27; regenerate, test correctness, benchmark performance, check JVMTI/agent interactions, and keep rollback intact. This mechanism remains a valuable piece of Project Leyden, but does not replace native images, does not remove the need for startup/warm-up testing, and does not guarantee a fixed percentage speedup.

## 15. Official Sources and Further Reading

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — AOT cache foundation from JDK 24, cache consistency, and AOT class linking limits.
2. [Oracle JDK 24 — `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `AOTMode=record/create`, `AOTConfiguration`, `AOTCache`, and the original three-phase path.
3. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — combined `AOTCacheOutput` workflow in JDK 25.
4. [Oracle JDK 25 — `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — flag updates and automated record/assembly capabilities.
5. [OpenJDK — JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — expanding AOT to improve warm-up in JDK 25.
6. [OpenJDK — JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — improvements for GCs (including ZGC) starting in JDK 26.
7. [Oracle JDK 26 — Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — confirmation of JEP 516 scope and GC environment changes.
8. [Oracle JDK 27 — `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `AOTMode=auto/required`, `AOTCacheOutput`, assembly, and logging.
9. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `AOTMode=required` as the clearer alias for `on`, and guidance not to use `on` in new configurations.
10. [Inside.java — Run Into the New Year with Java's AOT Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/) — three-phase example, combined workflow, and notes on auxiliary assembly JVM memory cost.
11. [Oracle JDK 27 — `HotSpotAOTCacheMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html) — option to end active training via JVM management in supported releases.
12. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html) — packaging notes and how to apply caches to framework applications.

> **Lesson scope note:** Sample commands must be run on a supporting JDK; JVM options, paths, package layout, and compatibility across training/assembly/runtime must be verified against actual artifacts. This lesson is completed at content-authoring STEP 4 and has not undergone STEP 6 expert verification or benchmarking on a production system.
