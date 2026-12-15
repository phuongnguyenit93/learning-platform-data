# Measuring Startup Time and Building a Cache Regeneration Pipeline

> **Chapter:** AOT Class Loading and Linking — **JAVA_VERSION_JAVA24**. This lesson builds a repeatable workflow to create an **Ahead-of-Time (AOT) cache**, verify the JVM actually uses it, and measure startup time differences. The focus is **JEP 483: Ahead-of-Time Class Loading & Linking**, released as an official HotSpot capability in **JDK 24**, while incorporating updates from JDK 25–27 to avoid mechanically applying outdated procedures.

**Update principle:** JDK 24 uses two separate invocations to **record** and **create** the cache; starting in **JDK 25, JEP 514** adds `-XX:AOTCacheOutput=...` to simplify cache creation. **JEP 515 (JDK 25)** extends AOT optimization with method profiling; **JEP 516 (JDK 26)** improves AOT object caching across different garbage collectors. On **JDK 27**, `-XX:AOTMode=required` is the clearer name for mandatory cache verification, replacing `on`. Version-dependent parts are separated throughout the lesson.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why class loading and linking impact **startup** and how an AOT cache helps reduce work performed at launch.
2. Distinguish **training**, **assembly/cache creation**, and **production**; avoid confusing an AOT cache with a native image.
3. Create a sample application JAR and run the three phases with exact **JDK 24** commands.
4. Measure full-program **wall-clock time**; distinguish time from process start until a server is **ready-to-serve**.
5. Collect multiple samples, report median/P95, and avoid inferring speedups from a single run.
6. Verify cache usage with `-Xlog:cds` (JDK 24), `-Xlog:aot` (newer JDKs), and the appropriate fail-fast mode.
7. Design a CI/CD pipeline to **regenerate caches** when application code, JARs, JDK, OS/CPU, or runtime options change.
8. Understand limitations, fallback, the impact of training workloads, and differences when upgrading from Java 24 to Java 25+.

**Prerequisites:** JDK 24 or newer with HotSpot AOT support; permission to run `java`, `javac`, and `jar`. Examples use a terminal and a small Java application without Gradle/Maven, networking, or third-party libraries.

## 2. What Work Is the AOT Cache Optimizing?

During a normal startup, the JVM performs many tasks before and as the application becomes ready:

- Initializing the runtime and core modules.
- Locating, reading, verifying, and parsing class contents.
- Loading and linking classes touched by the application.
- Initializing frameworks, configuration, and application resources.
- Only then executing real tasks or handling requests.

**JEP 483** uses a **training** run to observe classes used by the application, then pre-prepares many **loading and linking** results. The cache stores prepared structures so the production JVM can reuse them. Fundamentally, this extends HotSpot's Class Data Sharing (CDS) approach.

~~~mermaid
flowchart LR
    A["JAR + JDK + sample workload"] --> B["Training<br/>AOTMode=record"]
    B --> C["app.aotconf"]
    C --> D["Assembly<br/>AOTMode=create"]
    D --> E["app.aot"]
    E --> F["Production<br/>-XX:AOTCache=app.aot"]
    F --> G["Less load/link work<br/>at startup"]
~~~

**An AOT cache is not a native image:**

| Aspect | HotSpot AOT cache (JEP 483) | Native image (a different mechanism) |
|---|---|---|
| Deployment output | `.aot` used alongside the JVM and application | Program compiled into a native binary by the respective tool |
| How it runs | Still uses `java -jar app.jar` | Runs a standalone executable |
| JDK/runtime dependency | **Yes**: cache is built for a specific JDK and compatible config | Depends on the native-image toolchain |
| Focus in JDK 24 | Loading and linking classes ahead of real execution | Not the goal of JEP 483 |
| Effectiveness | Depends on how much startup work is cacheable | Has a different model and trade-offs |

**There is no fixed speedup guarantee.** An application with only a few classes may see little gain; frameworks loading many classes typically offer higher potential. If startup time is dominated by network calls, database migrations, or waiting on external services, the AOT cache cannot eliminate those waits.

## 3. Defining "Startup Time" Precisely

Before measuring, pick **clear start and end milestones**:

| Metric | Start | End | When to use |
|---|---|---|---|
| **Process elapsed / wall-clock** | Measurement tool starts invoking `java` | Java process exits | Short-lived CLI programs, batch jobs |
| **Time-to-ready (TTR)** | Java process creation begins | Server passes health/readiness and serves requests | Microservices, web services |
| **Time-to-first-successful-request** | Process creation begins | A standard request gets a successful response | Observing end-to-end application behavior |
| **Warm-up** | App has just become ready | Throughput/latency reaches target state | Servers with JIT/profiles under load |
| **Cache creation time** | Training begins | `app.aot` is created and verified | Build/deployment cost, **not** runtime startup |

**Two common measurement mistakes:**

- Putting `long start = System.nanoTime();` inside `main` and reporting that as "JVM startup": this **misses** launcher/JVM initialization time **before `main`**. `nanoTime` is useful for timing a code block, not for measuring startup from process launch.
- Comparing `java -XX:AOTMode=record ...` duration against production duration: **training is designed to collect data**, not to measure normal startup speed.

In the hands-on exercise, the program runs and exits immediately, making **wall-clock duration** a clear metric. For a long-running HTTP server, use an out-of-process tool to measure time until a **health check succeeds**, and measure warm-up/throughput separately.

## 4. Creating a Sample JAR Sufficient for Training and Timing

Do not measure source-file mode (`java StartupProbe.java`), as compiling source code distorts measurements. Nor should you use a **non-empty class directory** as the classpath in an AOT cache lab: CDS/AOT impose restrictions on class locations and classpath stability. Package the code into a **JAR**, keeping the JAR name and path identical across all three phases.

Create **`StartupProbe.java`**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.regex.Pattern;

public class StartupProbe {
    private static final Pattern DIGITS = Pattern.compile("\\d+");
    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ofPattern("yyyy-MM-dd");

    static long calculate() {
        return List.of("10", "20", "bad", "30")
                .stream()
                .filter(s -> DIGITS.matcher(s).matches())
                .mapToLong(Long::parseLong)
                .sum();
    }

    public static void main(String[] args) {
        long result = calculate();
        String date = LocalDate.of(2026, 11, 29).format(FORMAT);

        System.out.println("READY sum=" + result + " day=" + date);
    }
}
~~~

Deterministic output:

~~~text
READY sum=60 day=2026-11-29
~~~

The example loads classes from `java.util.regex`, `java.time`, and `java.util.stream` to illustrate startup work performed by the JVM. **It is not a benchmark representative of every real-world application.** Do not infer that a tiny app's numbers match a framework-heavy server.

Compile and package the JAR:

~~~shell
javac -encoding UTF-8 -d classes StartupProbe.java
jar --create --file app.jar --main-class StartupProbe -C classes .
java -jar app.jar
~~~

Here:

- `javac -d classes` writes `StartupProbe.class` into a temporary build directory.
- `jar --create ... --main-class` packages the class and entrypoint metadata into `app.jar`.
- When measuring and creating the cache, **only run `-jar app.jar`**, not from the `classes` directory.
- Keep `app.jar` **untouched** across training, cache creation, and measurement; do not recompile between runs.

On Windows PowerShell, `jar` and `javac` use the same syntax. Depending on system permissions, `javac` may create `classes` automatically; if not, create it beforehand.

## 5. JDK 24: Official Three-Phase Workflow

First verify **JDK 24**:

~~~shell
java --version
javac --version
~~~

On machines with multiple Java installations, `java` and `javac` must come from the same JDK. Run all subsequent commands in the directory containing **`app.jar`**.

### Step 1 — Training: Collecting the AOT Description

~~~shell
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconf \
     -jar app.jar
~~~

Use **one line** on Windows:

~~~powershell
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconf -jar app.jar
~~~

The JVM **executes the application** during training, observes eligible classes and behavior, and writes **`app.aotconf`**. With this example you will still see `READY ...`. This AOT configuration file is generated for the VM to consume in the next step; **do not edit it manually**.

**For servers:** Start until ready, drive meaningful request paths (such as health checks and representative requests), and then shut the app down **in a controlled way** so training finishes and flushes the configuration. If you only start the process without exercising key components, the cache may miss essential classes.

### Step 2 — Assembly: Building `app.aot`

~~~shell
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconf \
     -XX:AOTCache=app.aot \
     -jar app.jar
~~~

On Windows, also put the command on one line as above.

This step **does not re-run `main` as a business execution**; the JVM reads the description from `app.aotconf` and builds the binary cache **`app.aot`**. Verify the file actually exists and has non-zero size before using it.

### Step 3 — Production: Running with the Cache

~~~shell
java -XX:AOTCache=app.aot -jar app.jar
~~~

Application output must still be:

~~~text
READY sum=60 day=2026-11-29
~~~

If all compatibility conditions hold, HotSpot loads `app.aot` and reuses pre-loaded/pre-linked parts. **The cache never alters the `calculate()` algorithm or output values.**

### Full Workflow Summary

~~~mermaid
flowchart TD
    A["Package JAR: app.jar"] --> B["Record<br/>-XX:AOTMode=record"]
    B --> C{"Is app.aotconf<br/>valid?"}
    C -->|"No"| F["Stop build, investigate error"]
    C -->|"Yes"| D["Create<br/>-XX:AOTMode=create"]
    D --> E{"Does app.aot<br/>exist?"}
    E -->|"No"| F
    E -->|"Yes"| G["Smoke test with cache"]
    G --> H{"Output right and cache loaded?"}
    H -->|"No"| F
    H -->|"Yes"| I["Package app + cache"]
    I --> J["Measure startup then deploy"]
~~~

**Important:** Every step must use the **same artifact and compatible application configuration**. Never switch `-jar app.jar` to `-cp classes StartupProbe` mid-workflow and expect the JVM to still use the cache.

## 6. JDK 25 and Newer: Streamlined Cache Creation

**JEP 514 (JDK 25)** introduces `-XX:AOTCacheOutput=app.aot`. Running the app in training mode with this option automatically spawns **a second JVM for assembly** when training ends, saving operators from running `create` manually.

~~~shell
# JDK 25+ (one command for training and automatic assembly)
java -XX:AOTCacheOutput=app.aot -jar app.jar

# Production run
java -XX:AOTCache=app.aot -jar app.jar
~~~

**Do not copy `-XX:AOTCacheOutput` into JDK 24 commands.** This option was introduced starting in JDK 25. The manual record/create workflow remains useful when you need to control and archive intermediate configurations.

| Aspect | JDK 24 | JDK 25–27 |
|---|---|---|
| Base feature | JEP 483: AOT Class Loading & Linking | Continues to support AOT cache |
| Step-by-step cache creation | `AOTMode=record` → `AOTMode=create` | `record`/`create` still supported |
| Single-command cache creation | **Lacks** JEP 514 `AOTCacheOutput` | Has `-XX:AOTCacheOutput=...` |
| Optimization data in cache | Primarily classes and related objects | JEP 515 adds **AOT method profiling** from Java 25 |
| GC compatibility for object caching | Restricted, notably with ZGC | **JEP 516 (JDK 26)** improves object caching across all GCs |
| Mandatory cache verification | `-XX:AOTMode=on` | Java 25/26: `on`; Java 27: prefer `required` |

**Pitfalls to avoid:** Do not describe JEP 483 as compiling apps to native executables, and do not claim JDK 24 already caches JEP 515 method profiles. That expansion arrived **starting in JDK 25**.

### Why Is JDK 26 Different?

**JEP 516** changes how cached objects are stored to avoid relying on a specific garbage collector's format, supporting low-latency collectors such as ZGC. This affects **where object-caching optimizations apply and how performance should be evaluated**. Still, a cache never becomes unconditionally portable across JDKs, CPU architectures, or application versions.

If changing GCs between training and production, check release notes and compatibility for your exact JDK. Avoid concluding that "since JEP 516 exists, every GC/JVM option works with every AOT cache."

## 7. Measuring Startup: Baseline vs. Cached Application

### 7.1. Measuring Two Comparable Configurations

**Baseline (default JVM, without an app-specific AOT cache):**

~~~shell
java -jar app.jar
~~~

**AOT variant (same JAR/JDK):**

~~~shell
java -XX:AOTCache=app.aot -jar app.jar
~~~

Both must use the **same `app.jar`**, same JVM, same inputs, and equivalent machine state. Before benchmarking, confirm the AOT configuration **actually loaded the cache** (Section 8). Do not measure while cache creation is running concurrently.

**Do not default the baseline to `-XX:AOTMode=off`.** `off` disables JVM AOT caching broadly, including certain default class-sharing optimizations; that is a **separate secondary configuration**, not equivalent to running `java -jar app.jar` as users normally do.

### 7.2. Quick Timing with OS Tools

On Linux, use `/usr/bin/time` when available:

~~~bash
/usr/bin/time -f "elapsed=%e sec" java -jar app.jar
/usr/bin/time -f "elapsed=%e sec" \
  java -XX:AOTCache=app.aot -jar app.jar
~~~

On macOS, `time` takes different options:

~~~bash
/usr/bin/time -p java -jar app.jar
/usr/bin/time -p java -XX:AOTCache=app.aot -jar app.jar
~~~

On Windows PowerShell:

~~~powershell
Measure-Command { & java -jar app.jar | Out-Null }
Measure-Command { & java -XX:AOTCache=app.aot -jar app.jar | Out-Null }
~~~

**These commands are smoke measurements only**, insufficient for performance conclusions. PowerShell adds shell/pipeline overhead, while OS caches, background tasks, and power management strongly skew runs lasting tens or hundreds of milliseconds.

### 7.3. Repeated Measurement with a Harness

If **hyperfine** (an external CLI benchmarking tool, not part of the JDK) is installed, you can run:

~~~shell
hyperfine --warmup 5 --runs 30 --export-json aot-benchmark.json \
  'java -jar app.jar' \
  'java -XX:AOTCache=app.aot -jar app.jar'
~~~

In PowerShell, place the entire command on one line:

~~~powershell
hyperfine --warmup 5 --runs 30 --export-json aot-benchmark.json 'java -jar app.jar' 'java -XX:AOTCache=app.aot -jar app.jar'
~~~

`hyperfine` **is not bundled with the JDK**; if unavailable, use an OS process timer and repeat at least a few dozen times under the same rules. This lesson **does not require installing extra software** to understand or build an AOT cache.

### 7.4. Presenting Results

| Configuration | Valid samples | Median (ms) | P95 (ms) | Notes |
|---|---:|---:|---:|---|
| `java -jar app.jar` | Record after measuring | Record after measuring | Record after measuring | Default JVM, no app-specific cache |
| `java -XX:AOTCache=app.aot -jar app.jar` | Record after measuring | Record after measuring | Record after measuring | Confirmed cache actually loaded |

Median percentage improvement:

~~~text
improvement(%) = 100 × (median_baseline - median_AOT) / median_baseline
~~~

If positive, the AOT configuration has a faster median; if 0, results are tied within measurement precision; if negative, **AOT was slower** in that experiment. Never pre-fill unmeasured speedup figures.

For servers, add columns or a separate table for **time-to-ready** and **time-to-first-successful-request**, ensuring each trial starts a fresh process with consistent readiness checks and isolated data/ports/test environments.

### 7.5. Conditions for Trustworthy Measurements

- Measure with the **same JDK build, OS/CPU, CPU quota, memory, GC, and JVM flags**.
- Verify the cache is present and valid; check hashes of the JAR and corresponding cache.
- Run **harness** warm-ups and then time **fresh JVM startups**; do not "warm up" using one long-running JVM if measuring cold start.
- Distinguish **cold OS page cache** from **warm filesystem cache**; document which state you measured.
- Minimize background tasks, concurrent builds/compilations, clock drift, and thermal throttling.
- Do not leave verbose `-Xlog:class+load` or heavy JFR sampling enabled **during timed runs** unless the baseline enables them identically.
- Check program output and exit codes: a process crashing quickly due to an error **is not** a valid fast startup.
- Compare medians, P95, and variance; never draw conclusions from a single fastest run.

## 8. Verifying the JVM Actually Uses the Cache

**Seeing `app.aot` on disk is not enough.** The JVM may ignore it if the classpath/JAR changed, Java version differs, architecture differs, or JVM flags are incompatible.

### JDK 24: Enabling Appropriate Logging

~~~shell
java -Xlog:cds -XX:AOTCache=app.aot -jar app.jar
~~~

On JDK 24, the `java` documentation recommends **`-Xlog:cds`** to see why an AOT cache was accepted or rejected. Use class-loading logging when deeper investigation is needed:

~~~shell
java -Xlog:class+load=info \
  -XX:AOTCache=app.aot -jar app.jar
~~~

Classes reused from the archive typically show a source like **shared objects file**. Log volume can be large, so use it only for diagnostics rather than during regular benchmarks.

### JDK 25 and Newer: AOT Logging

~~~shell
java -Xlog:aot -XX:AOTCache=app.aot -jar app.jar
~~~

Starting in JDK 25, the `java` docs use the `aot` tag to diagnose incompatible conditions. Inspect archive/cache loading entries and fallback warnings before trusting benchmark numbers.

### Fail-Fast Mode by Version

On **JDK 24**:

~~~shell
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
~~~

On **JDK 27**:

~~~shell
java -XX:AOTMode=required -XX:AOTCache=app.aot -jar app.jar
~~~

`required` in JDK 27 is the newer, clearer name for `on`; **do not assume `required` exists on JDK 24**. On JDK 25–26, continue using `on` for strict checks. In mandatory mode, if the cache fails to load, the JVM **exits with an error** instead of silently proceeding.

In production, **`auto`** mode (the default when only `-XX:AOTCache` is passed) is usually safer for availability: if a cache is incompatible, the JVM can **fall back** and run without it. However, **silent fallback is a performance observability risk**; catch it via logs/metrics in CI and monitor it in production.

## 9. Building a Cache Regeneration Pipeline for Releases

A standard pipeline must track **which inputs produced a cache**, when to regenerate it, how to verify correctness, and how to release it bound to the exact application build.

### 9.1. Inputs to Bind to a Cache

| Group | Metadata to record per release | On change |
|---|---|---|
| Application | SHA-256 of `app.jar`, dependency JARs, classpath order or `-jar` path | **Regenerate cache** |
| JVM | Vendor/distribution, `java --version`, release/update level, HotSpot architecture | **Regenerate cache**; never reuse files from another JDK |
| Platform | OS, CPU architecture, relevant container/base image | **Regenerate cache** for target |
| JVM flags | GC settings, module-path, classpath, agents, `--add-modules`, class-loading settings | **Check compatibility and usually regenerate** |
| Training | Training command, exercised load/code paths, duration, and exit code | **Re-evaluate** when startup workload changes |
| Output | Hash and size of `app.aot`, JDK release, build ID, runtime path | Aids comparison and traceability |

Model of a **logical cache key**:

~~~text
cache-key = hash(
    app-artifact-hash,
    dependency-artifact-hashes-in-order,
    jdk-vendor-and-exact-version,
    os-and-cpu-architecture,
    launch-command-and-compatible-jvm-flags,
    training-profile-revision
)
~~~

This is a **CI-system key design**, not a key generated automatically by the JDK. Never assume two `.aot` files built from identical inputs are always **byte-for-byte identical**; the goal of reproducibility is a **compatible, verified artifact whose inputs are traceable**.

### 9.2. Recommended CI/CD Flow

~~~mermaid
flowchart TD
    A["Build JAR + lock dependencies"] --> B["Pull JDK/container image<br/>matching target environment"]
    B --> C["Create AOT cache:<br/>record/create (24)<br/>or AOTCacheOutput (25+)"]
    C --> D{"Non-empty cache<br/>and training succeeded?"}
    D -->|"No"| E["Fail pipeline<br/>keep logs"]
    D -->|"Yes"| F["Smoke test:<br/>AOTMode=on/required"]
    F --> G{"Correct output and cache loaded?"}
    G -->|"No"| E
    G -->|"Yes"| H["Benchmark baseline/AOT"]
    H --> I["Package JAR + AOT + metadata"]
    I --> J["Publish with shared release ID"]
    J --> K["Deploy on matching JVM/OS/arch"]
    K --> L["Monitor startup & fallback"]
~~~

**Reproducibility here includes validation:** a cache built successfully that fails to load in staging **must not be marked valid for production**.

### 9.3. Version-Specific Deployment Commands

**On JDK 24**, in a build environment with `app.jar`:

~~~shell
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconf -jar app.jar
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconf -XX:AOTCache=app.aot -jar app.jar
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
~~~

**On JDK 25–26**, use the shorter path:

~~~shell
java -XX:AOTCacheOutput=app.aot -jar app.jar
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
~~~

**On JDK 27**, use the same cache-creation path, but verify with `required`:

~~~shell
java -XX:AOTCacheOutput=app.aot -jar app.jar
java -XX:AOTMode=required -XX:AOTCache=app.aot -jar app.jar
~~~

Once smoke tests pass, attach `app.aot` **alongside the matching `app.jar` version** and metadata; publish them to your release/container image/artifact repository. Never let a new application accidentally load a prior release's cache just because the filename is still `app.aot`.

### 9.4. Safe Rollout and Rollback

- Build the cache in a build/staging area **without overwriting the cache currently serving production**.
- Generate clear metadata, then verify hash/size and run smoke tests.
- When servers reference a fixed path, **swap to the new cache file only after completion**; use atomic rename or versioned release directories on the same filesystem where appropriate.
- Retain both the JAR and cache of the previous release for **synchronized rollback**.
- If a cache is damaged or missing and operations can tolerate slower startup, `auto` lets the application keep running. Configure alerts so degraded performance does not go ignored.
- When a cache is mandatory for a test or benchmark, use `on`/`required` to **fail fast**; never enable fail-fast blindly if it could cause avoidable downtime.
- Never reuse an `.aot` built on another CPU architecture or container/JDK just because the filename matches.

### 9.5. Security and Safety During Training

**Training actually executes application code.** Therefore:

- Use only test data or suitable clones; avoid real payments, sending live emails, deleting data, or running risky migrations.
- Provide training-appropriate config and endpoints; there is no need to copy production secrets just for caching to work.
- For servers, provide a clean training shutdown endpoint, a maximum timeout, and error-handling controls.
- Restrict access to cache files and build logs; avoid accidentally publishing artifacts/metadata containing environment details.
- Ensure libraries and agents in training match production. Agents that dynamically instrument or rewrite classes can disable or break AOT linking/caching.

## 10. Selecting a Representative Training Workload

A cache only optimizes classes that appeared or were identified by the JVM during training. Thus, the pipeline needs a **predefined workload**.

Example for an HTTP service:

| Training phase | Tasks | Goal |
|---|---|---|
| Startup | Start service, load config, initialize server, wait for readiness | Capture classes used during startup |
| Warm request | Send a safe read request to critical endpoints | Load classes initialized only on the first request |
| Primary branches | Run read queries, JSON serialization, test authentication | Collect classes on typical execution paths |
| Shutdown | Graceful shutdown, wait for process exit | Ensure config/cache files flush completely |

You do not need to train every endpoint. A **representative set of code paths** matters more than running for a long time repeating the same flow. When systems use plugins, dynamic class generation, or per-tenant varying classpaths, measure whether real gains shrink; do not try to force nondeterministic classes into a shared cache.

**Do not confuse training with load testing:** cache creation explores reusable classes and artifacts. Benchmarking throughput, GC, and latency under load remains a separate process.

## 11. Compatibility Checks: Why Was the Cache Skipped?

| Symptom | Possible cause | How to inspect and fix |
|---|---|---|
| `app.aot` was not created | Training failed, assembly did not run, missing write permissions | Check exit code, logs, `app.aotconf`, and the `create` command. |
| JVM runs without using the cache | `AOTMode=auto` fell back due to cache incompatibility | Use `-Xlog:cds` (24) or `-Xlog:aot` (25+); test fail-fast. |
| `AOTMode=required` unrecognized on JDK 24 | New mode name introduced in JDK 27 | Use `-XX:AOTMode=on` for checks on JDK 24. |
| `Unrecognized VM option AOTCacheOutput` on JDK 24 | JEP 514 option introduced in JDK 25 | Use two-step record/create on Java 24. |
| Startup no faster even when cache loads | Too few classes, external I/O bottleneck, page cache, tiny app | Profile time breakdown, make training more representative, measure true ready-to-serve. |
| Cache works only on build host | Mismatched OS/CPU/JDK, classpath, JAR path, metadata, or JVM flags | Rebuild cache on a target-equivalent environment; pin exact versions. |
| Cache invalidated after editing JAR | JAR contents, timestamps, or path changed | Build a fresh cache **after final packaging**; never modify JARs after training. |
| Some classes still load from JAR | Classes absent from training or ineligible for caching | Inspect `-Xlog:class+load=info`; check workload and API limits. |
| Enabling JVMTI/agent prevents cache load | Instrumentation/class transformation conflicts with AOT linking | Compare training vs. production config; check JEP 483 and exact logs. |
| High variance in startup numbers | OS noise, CPU scaling, warm filesystem cache, background tasks | Use multiple samples, control environment, report median/P95. |

**Classpath note:** CDS/AOT docs recommend explicit JARs with stable ordering and file state. Classpaths containing non-empty class directories or `*` wildcards can exclude classes from caching or hurt reproducibility. For Spring Boot applications packaged as executable JARs with nested JARs, follow the **framework's AOT cache packaging guide** rather than assuming every `-jar` behaves identically to the simple JAR in this lesson.

## 12. Pre-Release Acceptance Test Scenarios

### 12.1. Functional Testing

- Run **baseline** and **cached** with identical inputs; compare exit codes, stdout, and permitted side effects.
- For server products, run a smoke test covering health checks and valid request responses; verify outputs and logs.
- Confirm zero behavioral differences when AOT linking runs alongside production agents and module flags.

### 12.2. Cache Usability Testing

- In CI, use `AOTMode=on` (JDK 24–26) or `AOTMode=required` (JDK 27) so failures surface instead of falling back.
- Capture diagnostic `-Xlog:cds` or `-Xlog:aot` logs in a dedicated verification step.
- Verify version, hashes, application paths, and JDK match release metadata.

### 12.3. Performance Testing

- Measure baseline and AOT using the **exact same process/ready measurement harness**.
- Use at least 5 harness warm-up iterations where appropriate and roughly 20–30 timed runs.
- Save latency distributions, median, P95, and hardware/software metadata.
- Compare across JDKs using **caches freshly built on each JDK**, never a JDK 24 `.aot` on JDK 25 or 27.
- On JDK 25+ with JEP 515, also consider measuring **warm-up to target throughput**, not startup time alone.

### 12.4. Failure-Mode Testing

- Temporarily run with a **nonexistent** cache path and observe `auto` fallback; ensure app correctness alongside emitted alerts.
- Test fail-fast mode in a staging environment to prove the pipeline catches unusable caches.
- Test rollback: the prior version must use the **prior JAR/cache pair** on a compatible JDK, never pairing a new cache with an old JAR.
- Verify memory limits, cache size, cache-creation duration, and low-disk handling.

**Acceptance criteria:** cache matches application/JDK/OS/architecture, fail-fast checks pass, business outputs match, measurements document methodology, and gains outweigh cache operational overhead. **Do not force AOT adoption if benchmarks show no practical benefit.**

## 13. Self-Practice Exercises

1. **Three phases:** Rewrite the three record/create/production commands for `app.jar` on JDK 24, and explain how `app.aotconf` differs from `app.aot`.
2. **Accurate measurement:** Explain why `System.nanoTime()` at the start of `main` does not measure full JVM startup; give a better measurement method for CLIs and one for HTTP services.
3. **Fair baseline:** Compare `java -jar app.jar` with `java -XX:AOTMode=off -jar app.jar`. Why do these two configurations not necessarily share identical JVM optimizations?
4. **False result:** If a cached run exits immediately with an error and `hyperfine` reports a tiny elapsed time, what must you check before using the numbers?
5. **Server startup:** The first request triggers loading hundreds of extra classes. Describe a representative training workload and when to shut down the server to build the cache.
6. **Cache key design:** Construct a cache key incorporating JAR hash, JDK version, CPU architecture, OS, and JVM config; list events requiring cache regeneration.
7. **Testing fallback:** Simulate an unusable cache and compare `auto` with `on`/`required`. Which suits CI, and which suits production?
8. **Moving from JDK 24 to 25:** Replace the two record/create steps with `-XX:AOTCacheOutput`. Explain why startup and warm-up must still be re-measured.
9. **JDK 26:** State JEP 516's contribution for GCs and why it does not turn the cache into a universal artifact across all JDKs/CPUs.
10. **Framework apps:** An application packages multiple nested JARs and is instrumented by a javaagent. List the checks to perform before concluding the cache has no effect.

**You have mastered this lesson when** you can build an AOT cache with the exact target JDK, verify the JVM loads it, measure startup reproducibly, and explain clearly when a release pipeline must regenerate the cache.

## 14. Official and Practical References

1. OpenJDK, [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — feature introduced in JDK 24 and compatibility limits of ahead-of-time class preparation.
2. Oracle, [`java` Command — JDK 24, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache) — `AOTMode=record/create/auto/on`, `AOTConfiguration`, `AOTCache`, and `-Xlog:cds`.
3. Oracle, [`java` Command — JDK 25, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache) — `-XX:AOTCacheOutput`, `-Xlog:aot`, and streamlined training/assembly.
4. Oracle, [`java` Command — JDK 27, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache) — `AOTMode=required` and current compatibility/fallback rules.
5. OpenJDK, [JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — command-line improvements starting in JDK 25.
6. OpenJDK, [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — warm-up improvements starting in JDK 25.
7. OpenJDK, [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — garbage collector compatibility improvements starting in JDK 26.
8. Oracle, [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — `-XX:AOTMode=required` change relative to `on`.
9. Spring Framework, [JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html) — stable classpath/JAR requirements, logging, and practical framework deployment compatibility.

> **Technical summary:** **JDK 24:** `record → create → production`. **JDK 25+:** `AOTCacheOutput → production` may be used. **All versions:** verify the cache is actually used, measure across fresh JVM startups, and regenerate the cache whenever the application, JDK, or deployment environment changes. A trustworthy workflow matters more than an advertised speedup number.
