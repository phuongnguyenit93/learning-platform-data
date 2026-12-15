# Recording Workloads with `-XX:AOTMode=record` and `-XX:AOTConfiguration`

## 1. Goal: Training AOT with Actual Application Behavior

In JDK 24, **JEP 483 — Ahead-of-Time Class Loading & Linking** introduces the **AOT cache** into HotSpot to shift part of class loading and linking work from application startup into a **pre-preparation** process. For the JVM to know which classes and execution paths are worth preparing, we run the application with a **representative workload**, recording the information using:

```text
-XX:AOTMode=record
-XX:AOTConfiguration=app.aotconfig
```

This is the subject of **"Recording Workloads with `-XX:AOTMode=record` and `-XX:AOTConfiguration`"** in the **AOT Class Loading and Linking** chapter of module **JAVA_VERSION_JAVA24**. The focus is on designing the training run, using both options properly, understanding the output file, and maintaining consistency for cache creation and consumption.

**Status as of 2026-11-29:**

- **JDK 24 (JEP 483):** the **record → create → production** workflow, where `record` writes the `.aotconfig` configuration and `create` uses it to build `.aot`. This is an **official** HotSpot mechanism, not a preview language feature.
- **JDK 25 (JEP 514):** adds `-XX:AOTCacheOutput=app.aot`, enabling a **single training command** to automatically launch assembly and produce the cache; the three-phase workflow remains valuable when separating training from assembly. **JEP 515** also enables storing **AOT method profiling** data to improve warmup.
- **JDK 26 (JEP 516):** expands the usability of caches containing objects across more garbage collectors, including GC configurations that previously had restrictions. Always consult the documentation for the exact JDK and GC in use.
- **JDK 27:** `-XX:AOTMode=record` along with `-XX:AOTConfiguration` **remains documented and supported**; in new deployments you can choose the simpler `-XX:AOTCacheOutput`. To require cache loading strictly, use `-XX:AOTMode=required`; `on` is a legacy alias discouraged in JDK 27.

**Practical takeaway:** Do not view Java 24's configuration-recording workflow as a removed feature. It **remains useful** when separating the training environment from where the cache is built, controlling resources, or diagnosing mismatches. At the same time, do not assume it is the **only** way to create a cache on current JDKs.

After this lesson, you will be able to:

1. Distinguish **training configuration (`.aotconfig`)** from **AOT cache (`.aot`)**, as well as the responsibilities of the `record`, `create`, and production phases.
2. Execute the three-phase workflow properly on JDK 24, placing JVM flags before the main class or `-jar`.
3. Build representative workloads for startup paths and frequently used classes, avoiding training with irrelevant tests.
4. Explain why the JDK, JARs/classpath, OS, CPU, and JVM options must stay consistent to reuse the cache.
5. Compare current options in JDK 25–27, measure real performance, and troubleshoot when the cache is not loaded.

Foundational sources: [JEP 483](https://openjdk.org/jeps/483), [Oracle JDK 24 — `java` command / Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache), [Inside Java — AOT Cache Optimizations (2026-01-09)](https://inside.java/2026/01/09/run-aot-cache/).

## 2. What Does the AOT Cache Help With, and What Does It Not?

In a traditional Java run, the JVM must read class files, verify/prepare metadata, link classes, and perform initialization work as components are used. **AOT class loading & linking** allows the JVM to reuse pre-prepared results for certain classes in a **cache tied to that specific application**, offering an opportunity to reduce startup and warmup time.

However, these concepts must be distinguished accurately:

| Concept | Role | What not to misunderstand |
| --- | --- | --- |
| `record` / **Training** | Observes the application running a workload and produces a **recorded configuration** | **Does not** immediately create a native executable or a finished cache on JDK 24 |
| `.aotconfig` | Intermediate data describing what the JVM observed and needs to prepare | **Not** a JSON config file for manual editing or passing directly to production |
| `create` / **Assembly** | Reads `.aotconfig` and builds `.aot` | **Does not run business logic** of the application as a user-facing session |
| `.aot` / **AOT cache** | Pre-prepared JVM data to reduce part of runtime work | Not a native executable, does not replace JARs/JVM, and does not guarantee every class is cached |
| **Production run** | JVM attempts to load a matching `.aot` and then runs the application | Still requires code/JARs, dependencies, JVM, configuration, and normal external connections |

```mermaid
flowchart LR
    A[Application JAR + representative workload] -->|java -XX:AOTMode=record| B[Actual training run]
    B --> C[app.aotconfig]
    C -->|java -XX:AOTMode=create| D[Assembly phase]
    D --> E[app.aot]
    E -->|java -XX:AOTCache=app.aot| F[Production JVM]
    G[Matching application and dependency versions] --> F
```

HotSpot's AOT cache is not synonymous with **GraalVM Native Image**. With an AOT cache, the application **still** starts with the `java` command and can use JIT while running. JDK 24 focuses on class loading/linking; starting in JDK 25, method profiling in the cache helps JIT begin optimizing sooner. Never describe JEP 483 as "JDK 24 compiling all Java code into native machine code."

## 3. The `record` Phase: Two Flags Working Together

On **JDK 24**, the command takes the form:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.Main training-args
```

Here `training-args` represents real application arguments. The **trailing `\`** is line continuation in Unix shells; in Windows PowerShell or CMD, put the same options on **one line** or use the shell's own line-continuation syntax.

The two flags have distinct jobs:

- **`-XX:AOTMode=record`:** selects the **training phase**; the JVM actually runs `main` and records data for AOT. If the application traverses a branch during training, the JVM can collect data from that branch's classes and paths.
- **`-XX:AOTConfiguration=app.aotconfig`:** specifies where to write the **AOT configuration file**. The recommended extension is `.aotconfig`, though the path and filename can be chosen by the operations team.

**On JDK 24, `record` requires `-XX:AOTConfiguration`**. Passing only `-XX:AOTMode=record` without a configuration path lacks an output target. Do not pass `-XX:AOTCache=app.aot` expecting a cache file to be generated directly during Java 24's `record` step: that option is for the `create` phase and production runs.

### 3.1. When Is the Configuration Written?

Do not confuse **running the application during training** with **creating a cache for production**. When training finishes via a JVM-supported lifecycle, the statistics are written to `app.aotconfig`. The configuration serves as input to a **separate** JVM invocation in the `create` step. In real systems, let training exit normally and confirm the file exists, has a reasonable size, and suffered no errors before building the cache.

Do not assume a process terminated by `kill -9`, crash, out-of-disk, or abrupt container death produced a complete configuration. Check training errors and exit codes in your CI/CD pipeline.

### 3.2. What Is Recorded?

According to JEP 483 and HotSpot documentation, training records the information the JVM needs to decide **which classes and elements can be pre-prepared**. It reflects **actually observed behavior**—not a static scan of every JAR on the classpath. Consequently:

- **Running code without loading related classes?** Some classes/paths will not appear in training.
- **Does the application use reflection, `ServiceLoader`, dynamic proxies, or a DI framework?** Exercise those critical paths during training if you want them to benefit.
- **Only running "Hello World" instead of real application startup?** An `.aotconfig` file may still be produced, but real service startup gains will be poor.
- **Calling every admin/debug feature never used in production?** The cache can bloat unnecessarily without improving latency.

Recording is an **investment in an optimization profile**, not a guarantee that every class file, bytecode instruction, or hot method is optimized identically across all JDKs.

## 4. Practicing All Three Phases with a Simple Java Application

This self-contained example verifies the exact behavior of `record`, `create`, and production on **JDK 24**. For larger products, replace the simple workload with a more representative sequence of behaviors as described in Section 5.

### 4.1. Creating the Test Application

Create `AotCatalogApp.java`:

```java
import java.util.Locale;
import java.util.Map;

public class AotCatalogApp {
    public static void main(String[] args) {
        String[] requested = args.length == 0
                ? new String[]{"java"} : args;

        for (String sku : requested) {
            System.out.println(CatalogService.quote(sku));
        }
    }
}

final class CatalogService {
    private static final Map<String, Integer> PRICES =
            Map.of("java", 120, "jvm", 90, "aot", 75);

    static String quote(String sku) {
        int price = PRICES.getOrDefault(
                sku.toLowerCase(Locale.ROOT), 50);
        return sku.toUpperCase(Locale.ROOT) + ":" + price;
    }
}
```

Verify with **JDK 24**:

```bash
java --version
javac --version
mkdir classes
javac --release 24 -d classes AotCatalogApp.java
jar --create --file catalog.jar -C classes .
java -cp catalog.jar AotCatalogApp java
```

Output:

```text
JAVA:120
```

**Why package as a JAR?** AOT documentation requires a well-formed and stable classpath; when archiving application classes, use **explicit JARs** rather than `-cp classes`, arbitrary directories, `lib/*` wildcards, or nested JARs with custom loaders. Many frameworks require unpacking the application into an appropriate JAR layout before training. Using `catalog.jar` here avoids the misconception that a raw build directory properly represents AOT production usage.

> `mkdir classes` is initial setup, run in a new directory or after checking the path beforehand. On PowerShell, you can use `New-Item -ItemType Directory -Force classes` if the directory already exists. Do not modify or repack the JAR between `record`, `create`, and production.

### 4.2. Step 1 — Training with `record`

On JDK 24:

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=catalog.aotconfig -cp catalog.jar AotCatalogApp java jvm aot
```

Sample application output:

```text
JAVA:120
JVM:90
AOT:75
```

The application actually runs, and the JVM records classes and behavior from this invocation. After normal exit, verify that **`catalog.aotconfig`** exists. This is a **training artifact**, not `catalog.aot`; do not pass that configuration file to production commands.

In service systems, `record` can run in a dedicated training environment: start the service, send a pre-designed set of requests, hit core endpoints or business scenarios, and shut down the service cleanly to finish collection. Avoid hitting real production data if the training scenario might write data, send emails, or trigger transactions.

### 4.3. Step 2 — Assembly with `create`

On JDK 24:

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=catalog.aotconfig -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp
```

This is a **separate JVM invocation**. It reads `catalog.aotconfig` and constructs **`catalog.aot`** according to the JVM's AOT recipe, **without executing business `main()` like the training run**. Therefore, do not expect `JAVA:120` to be printed during cache creation.

**Distinguish the two outputs:**

| File | Generated in phase | Used in phase | Retention |
| --- | --- | --- | --- |
| `catalog.aotconfig` | `record` | `create` | Can be kept temporarily in the build pipeline; not a production input |
| `catalog.aot` | `create` | production | Must be distributed alongside the exact matching app/JDK/platform |

If assembly fails due to a missing file or app/JAR/JDK mismatch, **stop the pipeline**—never distribute an older `.aot` file left over in the output directory. Build caches at a fresh path/version, check the exit code, and publish only after verification succeeds.

### 4.4. Step 3 — Running Production with the AOT Cache

On the same **JDK 24** and compatible JAR:

```bash
java -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

The business output **is still**:

```text
JAVA:120
```

The cache's goal is to reduce JVM preparation work, **not to change pricing results**. With `-XX:AOTCache=...` and no explicit mode, JDK 24 defaults to `auto`: the JVM **attempts** to use the cache and can **fall back** if the cache cannot be loaded. Program success **does not by itself prove the cache was used**.

To perform a **fail-fast check** confirming the cache is accepted on **JDK 24**:

```bash
java -XX:AOTMode=on -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

In Java 24, `on` makes the JVM error/exit if the cache cannot be used rather than ignoring it. On **JDK 27**, documentation recommends **`-XX:AOTMode=required`** instead of the `on` alias. **Do not** enable fail-fast mode in every production environment without weighing availability: some systems prefer fallback plus metrics rather than failing to start.

## 5. Choosing a Sufficiently Representative Recording Workload

AOT effectiveness depends heavily on the **quality of the training run**. For web services, activities present in training should closely mirror common production activity:

| Area to exercise | Example training workload | Why it matters |
| --- | --- | --- |
| **Framework startup** | Boot Spring/DI, load config, initialize logging, security filters | Many classes and dependencies are loaded immediately at start |
| **Common request paths** | HTTP health/readiness, object reads, list/search, JSON serialization | Exercises routing, validation, Jackson/serializers, business code |
| **Connections and security** | Stub TLS/HTTP calls or test DB, valid authentication | Loads classes and providers used during real request processing |
| **Significant runtime branches** | Queries with/without results, cache hits/misses, common message types | Avoids learning an overly narrow branch set |
| **Proper termination** | Graceful shutdown after requests finish | Ensures the recording is flushed and the pipeline receives an exit code |

**Use harmless data only:** Training can genuinely make network calls, write to databases, send emails, or run scheduled tasks. Isolate endpoints, use appropriate sandboxes/mocks, and set flags disabling unwanted side effects. Never "collect profiles" by triggering real payments or notifying actual customers.

### 5.1. Observed Behavior Should Resemble Production, Not Repeat Every Request

Training does not need to replay every byte of production traffic. What must match are the **application structure, key class groups, and typical execution paths**. A test suite skewed toward rare edge cases can produce a large cache that fails to improve typical P95/P99 startup.

You do not need to keep training running for hours just to accumulate a huge request count. AOT class loading/linking mainly benefits from class-loading paths and initialization. With JDK 25+ AOT method profiling, training length and structure also affect method profile quality. **Measure to decide**, rather than guessing training duration by intuition.

### 5.2. Workloads Differ from `.aotconfig`

A **workload** is the set of activities, arguments, and request flows actually executed. `.aotconfig` is the **artifact generated from observations**. Do not copy an `.aotconfig` from another application and call it "successful training"; nor should you treat the intermediate file as a stable data contract for manual editing.

A useful experiment is running **two different training workloads** and evaluating the resulting cache and **actual latency on the same production-style workload**. Compare outcomes rather than assuming "a bigger file is better."

## 6. Consistency Rules Between `record`, `create`, and Production

An AOT cache **is not an arbitrarily reusable resource** across application versions or multiple JDKs. Per the [Oracle `java` manual for JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache) and the [Inside Java 2026 guide](https://inside.java/2026/01/09/run-aot-cache/), maintain the following conditions:

| Condition | Recommended action |
| --- | --- |
| **Application artifacts** | Keep archived JAR contents, valid names/paths/classpath, and classpath order unchanged; avoid repacking/rebuilding across the three phases |
| **JAR metadata** | Preserve JAR timestamps and entry structure if environment consistency checks require them; do not copy in ways that alter critical metadata |
| **JDK** | Use a supported JDK release/build for the same cache; ideally run record/create/production with the exact same pinned JDK image |
| **OS and CPU architecture** | Create and use the cache on a compatible platform; do not ship a Linux x86_64 cache to Windows or ARM assuming it will work |
| **JVM options** | Options affecting class loading, module graph, or instrumentation must be consistent; avoid incompatible agents or dynamic class-modification features |
| **Classpath** | Prefer an **explicit JAR list**; avoid directories, wildcards, and nested JAR loaders unsupported by AOT caching as expected |
| **Environment/config** | Keep settings that alter which classes load (profiles, feature flags, dependency versions); do not embed secrets in artifacts |
| **Data sources** | Train only production-like paths without side effects or data policy violations |

**If you rebuild the application, update libraries, or upgrade the JDK, create a new AOT cache.** Do not reuse an old cache to "save one training run" when it no longer reflects the application. If using immutable container images, build **`app.jar + app.aot` together** in the pipeline for a specific image/revision.

### 6.1. Classpath Changes: "Superset" Does Not Mean Every Change Is Safe

Under certain conditions, a production classpath can append JARs **after** the ones recorded during training and the JVM can still leverage compatible parts of the cache. However, **changing order, altering contents, or prepending new JARs** can alter class resolution. For complex systems, treat an **unchanged** post-training classpath as the safe baseline; relax that constraint only when JDK documentation and real testing confirm it.

### 6.2. Debugging/Agents and Dynamic Class Loading

JVMTI agents can modify class bytes or search paths after the JVM starts; differing APM/testing instrumentation classpaths between `record` and production can render the cache incompatible. Pay close attention to instrumentation agents, `--patch-module`, `--upgrade-module-path`, `--limit-modules`, dynamic attach, and dynamic class generation mechanisms. Do not conclude all Java agents are forbidden; verify specific options against **JEP 483 / the `java` manual** and the logs of your actual JDK release.

## 7. Troubleshooting: Cache Created but Not Actually Used

Common cases:

| Symptom | Possible cause | How to diagnose/fix |
| --- | --- | --- |
| `catalog.aotconfig` missing | Missing `-XX:AOTConfiguration`, wrong path, lacking write permissions, abnormal training exit | Check exit code/stderr, confirm `record` mode and path |
| `.aotconfig` exists but `.aot` is missing | Ran **record**, did not run **create** | Run a `-XX:AOTMode=create` JVM invocation with both `AOTConfiguration` and `AOTCache` |
| `create` fails | Unreadable config, wrong JAR/JDK/VM options, or insufficient resources | Cross-check the three-phase commands; inspect stderr, file permissions, and disk space |
| Production runs fine even if the cache is deleted | `auto` mode **fell back** | Enable logs; test `AOTMode=on` on JDK 24 or `required` on JDK 27 in a test environment |
| Cache fails to load after JDK upgrade | Different release/build or platform | Regenerate cache on the exact target JDK/OS/CPU |
| Cache exists but most classes still load from JAR | Training too narrow, dynamic class loading, or unsuitable classpath | Redesign workload, inspect class-loading source, verify JAR layout |
| Startup does not improve | Small app, startup dominated by DB/network, cache unused, or unrepresentative training | Measure by phase, compare against baseline, inspect logs |
| Cache passes tests but fails in production | Different libraries, JVM flags, profile configs, instrumentation, or runtime | Lock artifacts, compare environments precisely rather than just checking file existence |
| Cache grows continuously as training expands | Workload touches many rarely used classes | Focus on primary paths; measure benefit rather than maximizing recorded class count |

### 7.1. Logs Are More Useful Than Checking File Existence

On JDK 24:

```bash
java -Xlog:cds=info -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

To inspect where a class is loaded from, you can use:

```bash
java -Xlog:class+load=info -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Look for entries showing classes loaded from an archive/shared objects file matching your JDK version. **Detailed log format and tags change between releases**; run `java -Xlog:help` to see tags supported by the actual JVM. For fail-fast checks in JDK 24 tests, add `-XX:AOTMode=on`. On JDK 27, prefer `-XX:AOTMode=required` instead of teaching `on` as modern syntax.

### 7.2. What Can Be Benchmarked?

A careful comparison plan:

1. **Baseline:** run the same JDK and application **without loading an application cache**.
2. **AOT:** run with `-XX:AOTCache=...`, confirming via logs that the cache was actually used.
3. **Repeat across fresh process startups**, not just repeated calls within the same JVM.
4. Measure **time to first response**, readiness/startup time, **RSS/memory**, startup CPU consumption, and **warmup throughput** (especially on JDK 25+).
5. Hold data, request count, JVM configuration, CPU/RAM limits, network, and dependencies steady; report median/percentiles alongside sample count.
6. If performance degrades, try a different training workload and compare logs to find why. **Do not** assume JEP 483 yields equal benefits across all applications.

`-XX:AOTMode=off` can be useful for testing "AOT off," though it also affects default AOT/CDS usage, so clearly state the baseline configuration. **Never cite improvement percentages without empirical data.**

## 8. Working on JDK 25–27: Keep Three Phases or Use the New Command?

As of writing, modern JVMs still keep `record` and `AOTConfiguration`, while **JEP 514 — Ahead-of-Time Command-Line Ergonomics** adds a simpler option starting in JDK 25:

```bash
# JDK 25+ : one command runs training then launches a second JVM for assembly
java -XX:AOTCacheOutput=catalog.aot -cp catalog.jar AotCatalogApp java jvm aot

# Production run using the newly created cache
java -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

This is **two command invocations** (combined training+assembly, then production); it does **not** mean the application uses only a single JVM during cache creation. The training JVM launches **a second JVM** to perform assembly; therefore, the CI/container environment needs enough CPU/RAM and permission to spawn subprocesses. [Inside Java (2026-01-09)](https://inside.java/2026/01/09/run-aot-cache/) notes that large heaps can demand substantial total memory for the two processes during this workflow.

### When Does the Three-Phase Workflow Still Fit?

- **Training runs in a production-like environment** while assembly runs on a high-RAM/CPU build agent; the two steps hand off via `.aotconfig` with matching JDK/platform.
- **You want to inspect or store the training artifact** before building the cache for build reproducibility and classpath mismatch investigation.
- **The training container lacks resources** for an extra assembly JVM.
- **The pipeline needs to separate permissions** for running workloads from permissions for publishing AOT images/artifacts.

With JDK 27, the `java` manual still documents:

```bash
# Explicit training step
java -XX:AOTMode=record -XX:AOTConfiguration=catalog.aotconfig -cp catalog.jar AotCatalogApp java

# Create cache from recording
java -XX:AOTMode=create -XX:AOTConfiguration=catalog.aotconfig -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp

# Runtime with required cache in compatibility testing
java -XX:AOTMode=required -XX:AOTCache=catalog.aot -cp catalog.jar AotCatalogApp java
```

Do not bring a cache **created by JDK 24** over to a **JDK 27** JVM: it must be regenerated in the matching release environment. JDK 25 adds **AOT method profiling** (JEP 515), and JDK 26 expands object caching across GCs (JEP 516). Those improve optimization opportunities, **without** removing the requirements for representative workloads and artifact consistency.

### Distinguishing `AOTCacheOutput` and `AOTCache`

On JDK 25+:

- `-XX:AOTCacheOutput=target.aot`: **output write path** during AOT creation (automated training+assembly or applicable `create`).
- `-XX:AOTCache=target.aot`: **input read path** in production, or output target in legacy `create`; cannot be combined with `AOTCacheOutput` in the same command.
- `-XX:AOTConfiguration=...`: intermediate data path for the split-phase workflow; **not required** when using the one-step `AOTCacheOutput` command.

Keep the rule that **JVM flags must precede the main class name or `-jar`**. If placed after application arguments, they become args to `main` instead of enabling AOT.

## 9. Designing a Safe and Reproducible AOT Pipeline

A pipeline can include these logical steps:

```text
Build immutable JAR
  ├─ checksum/SBOM/dependency lock
  ├─ Training environment, synthetic workload, no side effects
  │     └─ app.aotconfig
  ├─ Compatible assembly environment
  │     └─ app.aot
  ├─ Validation: matching app/JDK/platform and cache actually loads
  ├─ Benchmark: baseline vs cache, with metrics
  └─ Publish app.jar + app.aot with the same revision
```

**Security requirements:** AOT caches and configuration files are artifacts generated from JVM execution. Do not automatically treat them as harmless files to share publicly: depending on archived data and environment read permissions, they may retain sensitive information related to the training run. Apply access controls, retention, artifact signing, and input provenance checks just as for other build artifacts. Likewise, **never** run side-effecting training workloads against production systems solely to build a cache.

**Operational requirements:** Keep the cache and application **at the same revision**; when rolling back, roll back JAR, configuration, and AOT cache together. Distinguish a cache successfully consumed by the JVM from a cache merely sitting on disk. Default to `auto` where fallback is desired; use `required`/`on` in validation to catch compatibility issues early.

## 10. Adoption and Upgrade Checklist

1. Confirm the **actual JDK** via `java --version`, `javac --version`, container image version, and the JDK/OS/architecture matrix.
2. On **JDK 24**, use `-XX:AOTMode=record -XX:AOTConfiguration=...` for training, then `-XX:AOTMode=create -XX:AOTConfiguration=... -XX:AOTCache=...`, and finally production with `-XX:AOTCache=...`.
3. Run a **representative workload** for startup and main execution paths; ensure training exits normally and `.aotconfig` is created.
4. Use **explicit and consistent** classpath/JARs, avoiding changes to paths, order, timestamps, dependencies, and options across phases.
5. Inspect the assembly exit code, `.aot` file, JVM logs, and cache loadability; use the **release-appropriate** fail-fast mode in testing.
6. Compare **latency/CPU/RSS/warmup** between baseline and cache in matching environments; do not guess gains from `.aot` file size.
7. When upgrading the JDK or updating the application, **regenerate the AOT cache** rather than reusing a cache across mismatched releases/platforms.
8. On **JDK 25–27**, consider `-XX:AOTCacheOutput` for simpler workflows; keep `record + AOTConfiguration` when training and assembly need separation.
9. For specific GCs and JVM options, verify **per-release** limitations; do not copy Java 24 ZGC warnings onto Java 26+ where JEP 516 changed support.
10. Do not confuse the AOT cache with **native image**, and do not pass `--enable-preview` just to run JEP 483; other Java 24 features such as Stream Gatherers, Class-File API, virtual threads, and post-quantum cryptography should be evaluated independently.

## 11. Official Sources and Updated Documentation

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache design in Java 24, consistency conditions between training and production.
2. [Oracle Java 24 — `java` command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): exact definitions of `AOTMode=record/create/auto/on`, `AOTConfiguration`, `AOTCache`, and `AOTClassLinking` in JDK 24.
3. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms AOT class loading/linking among Java 24 HotSpot changes.
4. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` simplifying the workflow from Java 25.
5. [OpenJDK — JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): adds method profiles to the AOT cache starting in Java 25.
6. [OpenJDK — JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): expands AOT caching usability in Java 26.
7. [Oracle Java 27 — `java` command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache): confirms `record`/`AOTConfiguration` remain supported, alongside `AOTCacheOutput` and `AOTMode=required`.
8. [Inside Java, 2026-01-09 — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): guide to the three-phase and streamlined workflows, consistency, memory, and benchmarking on newer JDKs.
9. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): practical experience with JAR/classpath layout, logging, and compatibility verification in framework applications.
