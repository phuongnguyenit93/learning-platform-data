# JEP 483: Ahead-of-Time Class Loading and Linking

> **Feature status (2026-11-29):** [JEP 483](https://openjdk.org/jeps/483) was **officially released in JDK 24**, not as a preview or incubator feature. It introduces **ahead-of-time class loading and linking** into HotSpot through the **AOT cache**. The feature continues to be available in newer JDKs. Starting in **JDK 25**, [JEP 514](https://openjdk.org/jeps/514) enables creating an AOT cache with a single command; **JDK 26** adds compatibility across more garbage collectors ([JEP 516](https://openjdk.org/jeps/516)). This lesson prioritizes **JDK 25 LTS and later** for hands-on commands, keeping the JDK 24 workflow only as historical reference. `--enable-preview` is not required to use the AOT cache.

## 1. What Problem Does JEP 483 Solve?

When a Java application starts up, the JVM must perform several steps before it can handle the first request:

1. **Finding and loading classes:** locating the corresponding `.class` files from the JDK, classpath, JARs, or module path, then reading and parsing the class file structure.
2. **Linking:** verifying bytecode (`verification`), preparing runtime metadata (`preparation`), and resolving some symbolic references (`resolution`, which can occur lazily on demand).
3. **Initialization:** running static initializers and initializing static fields as required by Java.
4. **Starting application work:** creating objects, invoking frameworks, opening I/O connections, and handling requests. HotSpot continues performing JIT compilation as appropriate.

For applications with thousands of classes, especially services that restart frequently, repeating steps 1–2 consumes CPU and increases latency until the system is ready (*startup time*, *time to first request*).

**JEP 483** builds on the observation that multiple runs of the same application **load largely the same set of classes**. Instead of repeating all loading and linking work every time, the JVM can **record the classes actually used during a training run**, build an AOT cache containing classes in a preprocessed state, and **reuse that information** on subsequent startups.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **AOT Class Loading & Linking** from **Class Data Sharing (CDS)**, **AOT compilation to a native executable**, **JIT**, and **class initialization**.
- Explain the three phases **training → assembly → production**, the conditions for a valid cache, and when the cache must be regenerated.
- Create and use an AOT cache with **JDK 25+** using `-XX:AOTCacheOutput`, `-XX:AOTCache`, and `-XX:AOTMode`.
- Identify the differences between **JDK 24 usage and JDK 25–27**, especially the simplification in JEP 514 and the `required` mode in JDK 27.
- Evaluate cold start, compatibility, and production risks without treating the cache as a guaranteed speedup in every scenario.

## 2. What Is Actually Done AOT?

**AOT** here means **preparing part of the JVM's work ahead of time**; it does not mean the entire application is compiled into a standalone machine-code executable.

| Concept | Work performed | Is this a result of JEP 483? |
|---|---|---|
| **Class loading** | Locating/reading class files and creating runtime structures representing classes. | **Yes**: part of the work is done ahead of time and stored in the AOT cache. |
| **Class linking** | Verifying, preparing, and potentially pre-resolving certain key references. | **Yes**: classes can be used in an already linked state instead of starting from scratch. |
| **Class initialization** | Running `<clinit>` / static initializers, which may produce side effects. | **Not to be conflated** with the entire linking process. Do not rely on the cache to skip initialization side effects that the application must execute at the proper time. |
| **JIT compilation** | Compiling and optimizing Java code into machine code at runtime. | **Not replaced**; the JVM continues executing via the standard HotSpot mechanism. |
| **AOT native image** | Producing a native binary that runs independently of the standard Java launcher/JVM process. | **No**: `.aot` is cache data consumed by HotSpot, **not** an executable file. |

JEP 483 is an evolution of **Class Data Sharing (CDS)**. CDS could already share parsed class data; the AOT cache extends this direction to **loaded and linked class state**, shifting more work off the hot startup path. In subsequent JDKs, this foundation is used for further improvements, such as JEP 515 for **AOT Method Profiling** in JDK 25; do not confuse improvements from later releases with the scope of JEP 483 itself.

### Not Every Class Is Present in the Cache

The AOT cache is built from the **execution paths actually observed** during training; it does not perfectly predict every program branch, plugin, or dynamically loaded class in production. Classes **not** present in the cache can still be loaded and linked **normally by the JVM when needed**.

Therefore:

- The cache may **only speed up part** of startup.
- Effectiveness depends on the application, framework, classpath, workload, and the number of classes encountered during the period being optimized.
- Do not treat the cache as an allowlist or blocklist for classes. **AOT is a performance optimization**, not an authorization mechanism, sandbox, or replacement for the JVM verifier.

## 3. Three-Phase Architecture: Training, Assembly, and Production

Right from JDK 24, the AOT cache model was designed around three phases:

```text
                     (1) TRAINING
       Run the application with a representative workload
                         │
                         ▼
              app.aotconfig
           training data / configuration
                         │
                         ▼
                    (2) ASSEMBLY
           JVM builds the AOT artifacts
                         │
                         ▼
                   app.aot
             AOT cache for deployment
                         │
                         ▼
                   (3) PRODUCTION
       JVM uses the cache; faster class loading/linking
```

| Phase | What does the JVM do? | Artifacts to observe |
|---|---|---|
| **Training / record** | **Actually runs the application** with a representative workload; records information about classes and activities to include in the cache. | A temporary configuration file, or an `.aotconfig` file when running separate phases. |
| **Assembly / create** | Uses the training data to construct the AOT cache. **Does not run application business logic as a production invocation.** | An `.aot` file matching the application and environment. |
| **Production / consume cache** | Runs the application with the generated cache; HotSpot leverages compatible AOT artifacts to reduce startup cost. | The application still returns correct results; startup/warm-up may be reduced based on measurements. |

**JEP 514 in JDK 25** does not eliminate the three-phase model, but **hides the separate assembly step** behind the convenient option `-XX:AOTCacheOutput=...`: that command runs training, after which the JVM performs assembly (potentially using a second JVM process) to produce `.aot`. This is why a single `java` invocation can produce a cache, while the preparation work still exists and carries **CPU, memory, and time costs**.

### Distinguishing the Data Files

- `app.aotconfig`: training data used by the JVM during assembly when choosing the separate three-phase workflow; **not** a complete production cache.
- `app.aot`: the assembly output; the file shipped alongside the application for the JVM to read in subsequent runs.
- `app.jar` or `classes/`: the built application code; **must remain compatible** with the cache. The cache does not replace application code and should not be placed on the classpath like a JAR.

## 4. Release Milestones: JEP 483 and Still-Applicable Improvements

| JDK | Milestone change | Current practical guidance |
|---|---|---|
| **JDK 24** | **JEP 483**: AOT class loading and linking; explicit `record → create → use cache` workflow. | Learn the historical mechanism; do not treat this as the preferred command template for new applications. |
| **JDK 25 LTS** | **JEP 514**: creates the cache with **a single training + automatic assembly command**. **JEP 515**: AOT Method Profiling adds warm-up/JIT optimizations. | **Baseline for the main examples in this lesson**; use `AOTCacheOutput` and then `AOTCache`. |
| **JDK 26** | **JEP 516**: AOT object caching works with more GCs, including ZGC, via improved storage/restoration. | Check release notes and GC options for the target runtime; cache testing is still required. |
| **JDK 27** | Maintains the AOT cache and main flags. `AOTMode=required` is the clear fail-fast name; `on` is an alias **no longer recommended for continued use**. | Prefer `auto` for fallback in production; use `required` intentionally for diagnostics. |

**No `--enable-preview` flag:** this is a capability of the **HotSpot runtime**, not a preview API like Structured Concurrency. Compiling classes with `javac --release 25` and optimizing at runtime with `java -XX:...` are **two independent decisions**.

## 5. Hands-On with JDK 25+: Creating an AOT Cache in One Command

The illustrative example is a plain Java application so learners can focus on the cache creation workflow without needing Spring or Gradle. Run **all commands** from a dedicated practice directory on a machine with **JDK 25 LTS or later**.

### 5.1. Creating the Sample Application

Directory layout after preparation:

```text
aot-lab/
├── src/
│   └── demo/
│       └── AotDemo.java
├── out/                 # created during compilation
├── app.jar              # created during packaging
└── app.aot              # created during training
```

Create **`src/demo/AotDemo.java`**:

```java
package demo;

import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class AotDemo {
    record Sale(String region, int amount) { }

    static Map<String, Integer> byRegion(List<Sale> sales) {
        return sales.stream().collect(Collectors.groupingBy(
                Sale::region,
                TreeMap::new,
                Collectors.summingInt(Sale::amount)));
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("HCM", 40),
                new Sale("HN", 25),
                new Sale("HCM", 15));

        System.out.println(byRegion(sales));
    }
}
```

The program **does not depend on random data**, makes no network connections, and has easily verifiable output:

```text
{HCM=55, HN=25}
```

For real services, training should exercise startup logic, container/framework initialization, and several representative request paths. **Do not** add logic "just to warm up the JVM" that mutates production systems, such as writing real data to a database during training.

### 5.2. Compiling and Creating the JAR

**Bash (Linux/macOS):**

```bash
mkdir -p out
javac --release 25 -d out src/demo/AotDemo.java
jar --create --file app.jar --main-class demo.AotDemo -C out .
java -jar app.jar
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 25 -d out src/demo/AotDemo.java
jar --create --file app.jar --main-class demo.AotDemo -C out .
java -jar app.jar
```

The output from `java -jar app.jar` must be `{HCM=55, HN=25}`. Using a **JAR with a stable path** (instead of running `.java` source files directly) keeps the training/production workflow clear; classpath or `-jar` consistency is a key part of cache validity.

### 5.3. Single-Command Training and Assembly on JDK 25+

```bash
java -XX:AOTMode=auto -XX:AOTCacheOutput=app.aot -jar app.jar
```

This command **runs the application as a training run**, prints `{HCM=55, HN=25}`, and prepares the cache at `app.aot`. Once the JVM finishes shutdown/assembly successfully, `app.aot` appears. **Do not assume the command is done just because the application printed a line**; verify that the cache file exists and that creation exited without error.

`-XX:AOTMode=auto` is the default mode. Writing it **explicitly** makes the workflow easier to observe and consistent across environments; according to HotSpot JDK 25–27 documentation, when `AOTMode` is specified on the command line, **AOT class linking** is enabled by default unless explicitly disabled with `-XX:-AOTClassLinking`.

### 5.4. Running in Production with the Cache

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

The business output remains:

```text
{HCM=55, HN=25}
```

**The difference:** classes recorded in a compatible cache can be available in a loaded/linked state, reducing startup work. The application **still runs on the HotSpot JVM**, still requires `app.jar`, and can still load new classes that were not exercised during training.

To verify that the cache was used, enable Unified Logging:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
```

The AOT log reports cache lookup/loading and reasons why the cache was used or rejected. **Do not** conclude "it sped up" merely because the command reported no errors; measure execution time and compare against a run without the cache.

### 5.5. Why Might a Small Example Show No Speedup?

The sample application only creates a few records and runs a single stream, so the startup overhead of the OS, JDK, or Java launcher can dwarf the application's own class count. The cache can also incur extra I/O to open and map, and any gain may be tiny or lost in measurement noise.

**The goal of the example is to verify workflow and semantics**, not to promise a fixed improvement ratio. For a service with many dependencies/frameworks, measure cold start and time-to-ready under a representative workload before making a deployment decision.

## 6. When the Three-Phase Workflow Is Still Useful: Separate `record` and `create`

The single-step command in Section 5 works well for experimentation and many simple build pipelines. When you need **separate control over training and assembly**—for instance, training in an environment with simulated data and assembling on a high-RAM build machine—the three-phase workflow of JEP 483 **is still supported in JDK 25–27**.

Using the same built `app.jar`:

**Phase 1 — record:**

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
```

Runs the real application workload; on exit, the JVM writes configuration data to `app.aotconfig`.

**Phase 2 — create:**

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar
```

The JVM reads the configuration and **builds `app.aot`**, **without re-running the application's main logic** as a production session. In `create` mode, `-XX:AOTCache=app.aot` merely **specifies the output file name**—it does not ask to load an existing cache.

**Phase 3 — use:**

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

This model works across versions; only the **command syntax and ergonomic options** have evolved over time. **Do not combine** `-XX:AOTCache` with `-XX:AOTCacheOutput` in **the same command**: they serve different roles and are documented by the launcher as mutually exclusive.

### JDK 24: Historical Syntax of JEP 483

Specifically on JDK 24, the typical workflow is:

```bash
# Only to understand how JEP 483 was introduced on JDK 24:
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

That syntax is **not wrong in principle**, but when deploying on **JDK 25+**, prefer the single-step `AOTCacheOutput` unless there is a reason to split the build. JEP 483 is **not a preview feature**, even though Java 24 includes many other preview language/API features.

> **Important:** `app.jar` built with `--release 25` in Section 5 **cannot run on JDK 24** because the bytecode targets Java 25. To verify JDK 24 specifically, build the application with an appropriate JDK using `--release 24` and create a **new AOT cache on JDK 24 itself**. Do not copy an `.aot` file created on JDK 25/27 back to JDK 24 for reuse.

## 7. JVM Options: Understanding Their Exact Functions

The flags below belong to **HotSpot**, not `javac`, and do not change the public API of Java code:

| Flag | Current meaning | Notes |
|---|---|---|
| `-XX:AOTCacheOutput=app.aot` | In JDK 25+, creates an AOT cache from a training run with an automated assembly step. | Creates a **new** cache, not a path for loading a production cache. |
| `-XX:AOTCache=app.aot` | Specifies the cache to use at runtime; with `AOTMode=create`, acts as the output target instead. | Do not combine with `AOTCacheOutput` in a single invocation. |
| `-XX:AOTConfiguration=app.aotconfig` | Training configuration file, used with `record` and `create`. | Usually does not need to be specified directly in one-step mode. |
| `-XX:AOTMode=auto` | Automatically switches to record when `AOTCacheOutput` is present, or uses the cache if valid; if invalid, **falls back** to running normally. | **Preferred in production** when availability matters more than requiring the cache. |
| `-XX:AOTMode=record` | Runs the application to record training data. | Must supply `AOTConfiguration` or `AOTCacheOutput`. |
| `-XX:AOTMode=create` | Builds the cache from recorded training data. | Does not run main business logic; requires `AOTConfiguration`. |
| `-XX:AOTMode=off` | Does not use an AOT cache. | Used for baseline measurements or diagnostics, but distinguish it from the JDK's default built-in CDS/AOT state. |
| `-XX:AOTMode=required` | **JDK 27:** requires a valid cache; if it cannot be loaded, **terminates the JVM with an error**. | Suitable for fail-fast checks, not the default choice for production where flags may vary. |
| `-XX:AOTMode=on` | Fail-fast name available in JDK 24/25; **JDK 27 retains it only as an alias for `required` and discourages continued use**. | Do not use `on` as the standard modern JDK example when `required` is available. |
| `-XX:+AOTClassLinking` | Enables advanced ahead-of-time class linking optimizations (e.g., pre-resolving certain `invokedynamic` sites). | Has compatibility constraints with certain JVM/module/agent options. |
| `-XX:-AOTClassLinking` | Disables advanced class linking when compatibility requires it. | May reduce benefits; should not be used to mask an uninvestigated configuration error. |
| `-Xlog:aot` | Prints Unified Logging about AOT cache processing/loading. | Useful for confirming why a cache was accepted or rejected. |

According to the JDK 25–27 `java` documentation, when **`-XX:AOTMode=...` is explicitly passed on the command line**, `AOTClassLinking` is enabled by default unless `-XX:-AOTClassLinking` is present. That is why this article uses `-XX:AOTMode=auto` in both training and production phases to keep behavior explicit. If you only pass `AOTCacheOutput` and expect all advanced optimizations, inspect and verify the actual flags in the runtime being used.

### Verifying Cache Loading with `required`

On **JDK 27**:

```bash
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
```

This command intentionally **fails** if the cache is invalid, helping diagnose the difference between "the application still runs" and "the JVM actually used the cache." With `AOTMode=auto`, the same compatibility error could cause the JVM to **ignore the cache and continue running**—which is the desired behavior for serving production traffic.

On **JDK 25**, the fail-fast mode is also documented as `-XX:AOTMode=on`. Do not assume the exact same flag string behaves identically across every JDK; to avoid confusion, **the main program uses `auto`**, while `required` is illustrated specifically for JDK 27.

## 8. Compatibility Conditions: When Must the Cache Be Regenerated?

An AOT cache is **not a standalone file that works on any machine**. According to the JDK 25–27 launcher documentation, the cache depends at a minimum on:

1. **Application / launch path:** classpath, `-jar`, or module path; consistency of JARs and loaded contents.
2. **JDK release** used to build the cache and run the application.
3. **Operating system and CPU architecture** (platform).
4. **Certain JVM options and module/agent settings** that affect class loading/linking.

| Change between training and production | Risk | Recommended action |
|---|---|---|
| Changing JDK version, build, or JDK image | Runtime no longer matches the cache. | **Regenerate the cache** using the target JDK and environment. |
| Upgrading dependency JARs / changing classpath or module path | Class model, module graph, or paths no longer match. | **Regenerate the cache**; test classpath and framework packaging. |
| Running on a different OS/CPU, e.g., another architecture | Cache does not support cross-platform execution. | Build separate caches for each environment group. |
| Adding a Java agent / JVMTI hook that modifies classes at load time | Classes may no longer match training time; JEP 483 has restrictions when classes are transformed. | Check agent compatibility; test `auto` mode and inspect `-Xlog:aot`. |
| Using `--patch-module`, `--upgrade-module-path`, `--limit-modules`, or differing module options | May alter the module graph or impede CDS/AOT linking. | Avoid inconsistent configurations; regenerate or drop the cache if needed. |
| Production workload triggers classes absent from training | Cache **is missing those classes**, though the application can still load them normally. | Expand training with representative workloads; do not treat as a correctness bug by default. |
| Changing business arguments while keeping build and classpath identical | May shift which class branches are exercised, reducing cache effectiveness. | Test semantics and training coverage; do not rebuild by default just for a single argument change. |

Operationally, treat `app.aot` as an **artifact bound to the exact `(application, runtime, platform)` tuple**. Tie it to the build's tag/version or digest rather than creating a single global cache shared by every service. When releasing a new image/container, it is best to **package the compatible cache together with the JDK and application artifact**, or build the appropriate cache in the target deployment environment.

### Classpath Paths Can Make the Cache Less Effective

During training, it is easy to accidentally run with a classpath containing **test libraries, agents, or classes that production never uses**. The cache then holds unnecessary data, increasing size and loading overhead; conversely, if training misses initialization classes commonly used in production, the benefit will be low.

For frameworks packaged with **nested JARs** or custom class loaders (such as some executable Spring Boot JARs), consult the framework's own **JVM AOT Cache** documentation and supported packaging workflow (which may require an unpacked archive) before applying the simple `-jar` command from an academic example verbatim. Never assume every packaging style or plugin is fully compatible.

## 9. Training Effectively and Avoiding Side Effects

An AOT cache only truly helps when training **represents production's class-loading patterns**:

| Requirement | How to implement |
|---|---|
| **Representativeness** | Start the actual framework/components, simulate common request paths, and enable the feature flags actually used. |
| **No dangerous side effects** | Use **test/sandbox** databases, queues, secrets, and endpoints; avoid sending emails, charging payments, or writing production data during training. |
| **Preserve the execution path** | Use the same packaging and compatible runtime options; do not include `test-classpath`, debuggers, or agents absent in production during cache recording. |
| **Defined training termination** | Training is a real **application run**; a long-lived service will not create a cache on its own unless told to exit. Use a clean shutdown mechanism or external orchestration. |
| **Cache security** | Protect `.aot` as a trusted build artifact; consider what data or heap objects may be archived, and do not train with real secrets unless necessary. |
| **Observable effectiveness** | Collect AOT logs, counts of cached vs. additionally loaded classes where possible, and measure before/after startup using business metrics. |

### Training Long-Running Services

A web server does not exit on its own after serving one request. With `-XX:AOTCacheOutput=...`, the cache is assembled only after the training phase reaches shutdown/orchestration completion. Do not assume that "sending one HTTP request means `app.aot` is ready."

Suggested controlled sequence:

1. Start a **training instance** of the service with AOT options on the same deployment type.
2. Wait until the service is **ready**, then send representative requests (covering hot paths and relevant configuration).
3. Send a **controlled shutdown** signal to the service and wait for training + assembly to finish.
4. Check the exit code, logs, and existence of `app.aot`; only then package the cache for production.

JDK 25+ also provides `jdk.management.HotSpotAOTCacheMXBean.endRecording()` if you want to stop recording at a controlled point, though **there is no need** to add management APIs to business logic just to use JEP 483. Adding training-specific logic into application code can skew the workload relative to production; if used, evaluate it carefully or prefer external orchestration.

### Cost of One-Step Assembly

On JDK 25+, `AOTCacheOutput` can spawn a **second JVM process** during the assembly phase. Build machines running with large heaps may temporarily require more memory than a single production instance; available memory, container limits, and `-Xms/-Xmx` must be accounted for. If one-step assembly causes resource pressure, **split `record` and `create`** as shown in Section 6 so assembly runs on a machine with sufficient CPU and RAM.

## 10. Measuring Performance Properly: Cold Start Matters More Than a Single Run

**The AOT cache is a performance optimization, not a change to application semantics.** Start with three scenarios, holding `app.jar`, JDK, hardware, and runtime arguments constant:

| Scenario | Example | Meaning |
|---|---|---|
| **Without AOT cache** | `java -XX:AOTMode=off -jar app.jar` | Baseline with AOT disabled, though it may differ from the default mode with JDK CDS; record the configuration. |
| **Default, without app-specific cache** | `java -XX:AOTMode=auto -jar app.jar` | Shows JVM/JDK behavior when no `app.aot` is supplied. |
| **With application cache** | `java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar` | Target result to compare; verify the cache actually loads via `-Xlog:aot`. |

Measure multiple runs in each scenario; test both **warm filesystem** and **cold filesystem/container** states if real startup workloads require them. When evaluating a service, metrics more valuable than printing one line are:

- **Time to ready:** from process/container start until the readiness probe succeeds.
- **Time to first successful request** and **p50/p95** latency of the initial requests.
- **CPU time during startup**, **RSS/heap footprint**, and thread count.
- **JIT warm-up time** and first-minute throughput; JDK 25's AOT Method Profiling can influence this part, so do not attribute all improvements solely to JEP 483.
- **Time, storage size, and resource cost of cache creation** in the build pipeline.

Quick reference for manually timing a single invocation:

**Bash (Linux/macOS):**

```bash
/usr/bin/time -p java -XX:AOTMode=auto -jar app.jar
/usr/bin/time -p java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

**PowerShell (Windows):**

```powershell
Measure-Command { java -XX:AOTMode=auto -jar app.jar | Out-Null }
Measure-Command { java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar | Out-Null }
```

These are **only quick smoke-measurement examples**, **not** statistically reliable benchmarks for drawing conclusions. Repeat runs, compute medians/variance, and control for filesystem cache, JIT warm-up, and shell overhead. For services, measuring via readiness probes and a load generator reflects business behavior better.

## 11. Troubleshooting and Deployment Verification

| Symptom | Possible cause | How to handle |
|---|---|---|
| `app.aot` missing after training command | Application has not exited; assembly did not run or lacked resources; wrong path; non-zero exit code. | Check logs, whether the process is still running, write permissions, and assembly completion. |
| Command with `-XX:AOTCache` runs but shows no speedup | `auto` mode fell back; cache contains few useful classes; different workload or tiny app. | Enable `-Xlog:aot`, verify validity, and measure multiple runs. |
| `AOTMode=required` fails to start | Cache does not exist or is incompatible with runtime/flags. | Use `auto` for serving, inspect logs to identify the cause, and regenerate the cache. |
| `Unrecognized VM option 'AOTCacheOutput'` | Running on a JDK older than one-step support, e.g., JDK 24. | Check `java -version`; use JDK 25+ or the JDK 24 `record/create` workflow. |
| Cache rejected after Java or dependency upgrade | JDK/app/classpath/JAR no longer matches. | **Regenerate the cache** on the new artifacts and target platform. |
| Agent/monitoring prevents cache loading | JVMTI class-file load hook or runtime option alters classes. | Test agent configuration, check AOT logs, consider fallback. |
| Startup improves but throughput or RSS degrades | Effectiveness varies by workload, cache size, and I/O/GC. | Evaluate holistically rather than on a single metric; disable AOT if gains do not outweigh costs. |
| Training loaded classes that production does not use | Unrepresentative training workload; cache may bloat. | Trim test dependencies and model actual production execution paths. |

### Pre-Release Checklist

1. **Artifact consistency**: verify checksum/digest of JARs, JDK build, and platform architecture; generate a cache tied to the corresponding release.
2. **Training hygiene**: no sensitive real data, unintended transactions, incompatible agents, or artificial paths far from reality.
3. **Effective cache**: `.aot` file is present, and `-Xlog:aot` confirms HotSpot uses it on the target runtime.
4. **Correctness**: responses, error handling, module loading, reflection, and dynamic class loading match running without the cache.
5. **Rollback**: production command can revert to `AOTMode=auto` (fallback) or `AOTMode=off` if a cache is invalid without forcing downtime.
6. **Performance measurement**: sufficient iterations under realistic load; record startup/ready, CPU, memory, throughput, and cache-build overhead.
7. **Access control**: caches and JARs are produced by a trusted pipeline; prevent unauthorized actors from overwriting AOT artifacts on production hosts.

## 12. Questions and Exercises

1. Which work does **JEP 483** shift from application startup to ahead of time? Explain why `.aot` is not a native executable.
2. Redraw the three phases `record → create → production` and explain the meaning of `.aotconfig` compared to `.aot`.
3. On JDK 25, why does `-XX:AOTCacheOutput=app.aot` suffice for single-step training/assembly, whereas JDK 24 typically requires two separate commands?
4. If the same service builds its cache on JDK 25 but runs on JDK 27, should that cache be reused? How must the pipeline change?
5. Distinguish `-XX:AOTMode=auto` and `-XX:AOTMode=required` in JDK 27 when a cache is rejected. Why should production defaults choose a mode that allows fallback?
6. If a framework initializes a feature only when the first request arrives, how should the training workload be adjusted so the cache helps that feature's cold start?
7. Why does `java -Xlog:aot ...` confirm cache loading yet is **not enough** to prove statistically significant startup speedup?
8. If a tracing Java agent is enabled in production while training ran without that agent, what conditions could make the cache incompatible?
9. In an application with a tight container memory limit, when should you separate `record` and `create` instead of using one-step `AOTCacheOutput`?
10. Why is JEP 515 on AOT Method Profiling (JDK 25) not "the exact same feature as JEP 483 plus a preview flag"? Distinguish the optimization scope of the two JEPs.

## 13. Official Documentation

- [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): goals, architecture, and official optimization scope since Java 24.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): confirms JEP 483 among performance/runtime improvements in JDK 24.
- [Oracle — `java` launcher, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): initial usage of `AOTMode=record/create` and `AOTConfiguration`.
- [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): single-command cache creation mechanism starting in JDK 25.
- [Oracle — `java` launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCacheOutput`, `AOTCache`, `AOTMode`, `AOTClassLinking`, and compatibility considerations.
- [Oracle — `java` launcher, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): current behavior of `auto`/`required`, checking with `-Xlog:aot`, and compatibility constraints.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): JEP 514 and [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515), additional startup/warm-up work.
- [Oracle — Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516), enabling AOT cache use across more garbage collectors.
- [Oracle — `HotSpotAOTCacheMXBean`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): optional management control to end recording; not required to use the AOT cache.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): practical notes on executable JARs / unpacked archives and framework integration.

**Key takeaway:** **JEP 483 shifts part of class loading and linking cost ahead of time** via an AOT cache built from a training run; the application still runs on HotSpot and does not turn into a native executable. On **JDK 25+**, use `AOTCacheOutput` to create the cache conveniently and `AOTCache` to run with it; **JDK 27** recommends `AOTMode=auto` for fallback and `required` for fail-fast checks when needed. The cache must match the **application, JDK, OS/CPU, and JVM options**; always verify via logs, test correctness, and measure startup on realistic workloads before release.
