# Measuring a Baseline and Separating Startup, Configuration, and Execution Time in Gradle

## Lesson Objectives

When a Gradle build is “slow”, the first question is not “what extra cache should we enable?” but rather **where is it slow, compared to what baseline, and under what conditions?** A `./gradlew build` command can spend time starting the JVM/Gradle Daemon, reading settings and build logic, configuring projects, resolving dependencies, and then executing tasks. The latency perceived by a developer may also include downloading the Gradle Wrapper, downloading dependencies, connecting to the daemon, or waiting for the OS to allocate CPU/I/O. Without measuring first, it is very easy to optimize the wrong phase.

This **Build Performance** topic focuses on how to **establish a reproducible baseline**, distinguish **startup, initialization/settings, configuration, and task execution**, and interpret measurements accurately. The examples illustrate **Gradle Java 17**, though the methodology applies to Kotlin/Android/Groovy and multi-project builds with corresponding workloads.

After this lesson, you will be able to:

1. Define a complete baseline including **task, commit, Gradle Wrapper, JDK, machine, OS, flags, cache/daemon state, data source, and statistics**.
2. Distinguish **wall-clock time** of the entire command from the duration of each phase/task; avoid double-counting parallel task durations.
3. Use **--profile** to generate a local HTML report and **--scan** when you need a detailed timeline, configuration breakdown, dependency resolution, and cache insights.
4. Distinguish **cold daemon/warm daemon**, **cold outputs/warm outputs**, **build cache**, **configuration cache**, **dependency cache**, and a “clean build”.
5. Design three primary workloads: **no-op build**, **incremental build after a small edit**, and **clean/full rebuild**.
6. Use **help** as a reference signal for configuration overhead without turning it into a mechanical subtraction method.
7. Run a Java 17 lab with **:core** and **:app** and verify the application prints the expected result.
8. Create a standalone benchmark runner using **Java 17 ProcessBuilder + System.nanoTime** to collect multiple wall-time samples.
9. Compute **min, median, p90, mean**, relative change, and speedup; recognize noise, outliers, and missing warm-ups.
10. Distinguish an uninstrumented benchmark from a profiling run that carries instrumentation overhead.
11. Use **Gradle Profiler** for professional scenarios/warm-ups/iterations and before–after comparisons.
12. Apply optimizations to the right phase: daemon, configuration avoidance, dependency resolution, caching, incremental tasks, and parallelism.
13. Design a baseline report for CI/teams, taking into account Build Scan privacy boundaries.
14. Avoid false conclusions such as “the Gradle build tasks add up to 40 seconds so the total build must take 40 seconds” or “UP-TO-DATE proves the build cache hit”.

**Guiding principle:** **Measure the same workload, hold other conditions constant, collect multiple samples, inspect phases, and only then change one variable.**

Examples use **Groovy DSL**, with Kotlin DSL and Unix/PowerShell commands where relevant. To run the Java code, you need **JDK 17** and a **Gradle Wrapper supporting Java 17**. The lab uses built-in Gradle plugins and needs no Java dependencies from Maven Central. The Wrapper needs the distribution either already cached or downloaded on the first run.

---

## 1. What Is a Performance Baseline?

A **performance baseline** is a set of observations recorded **before** applying an optimization change, serving as a reference point for comparison. It is not just a number like “12-second build”, but the full context that gives that number meaning.

Example of a well-formed baseline:

~~~text
Scenario: local-no-op-assemble
Git commit: a1b2c3d (illustrative)
Task: :app:assemble
Gradle: Wrapper version pinned in gradle-wrapper.properties
JDK: 17, Java home recorded
Machine: 8 logical CPU, RAM 16 GiB, SSD
Environment: Linux x86_64, developer laptop plugged in
Daemon: warm compatible daemon
Configuration cache: OFF
Build cache: OFF
Task outputs: already built, expected UP-TO-DATE
Dependency artifacts: warmed
Warm-ups: 3 (not counted)
Samples: 10
Metric: external wall-clock elapsed milliseconds
Statistic: median and p90
~~~

The commit, CPU/RAM count, and sample count values above are **formatting examples only**, not actual measurements from a learner's machine.

### 1.1. Why record the workload?

**./gradlew help** and **./gradlew :app:assemble** do two different things. **./gradlew clean build** and **./gradlew build** also differ; one command with cache hits and another without are not equivalent.

Define the question first:

| Practical question | Workload to measure |
| --- | --- |
| Is opening a terminal and invoking Gradle slow? | **help** or a small task, cold/warm daemon separately |
| Does every command take several seconds even with no changes? | **no-op :app:assemble**, inspect startup/configuration |
| Is editing one class and compiling slow? | Controlled file edit + **:app:compileJava** |
| How long does CI take to recompile from a clean checkout? | Clean build on CI with the same daemon/cache policy |
| Are tests slow? | **:app:test** or a realistic suite with a fixed test count |
| Is dependency resolution slow? | Build Scan dependency resolution and network/caches state |
| Is producing release artifacts slow? | Actual pipeline task (assemble/shadowJar/publish) with controlled side effects |

A benchmark of **help** cannot represent full test/compile time, but it helps pinpoint costs prior to task execution.

### 1.2. What must be held constant

When comparing before/after, hold constant:
- **Git commit/source tree** if you are measuring a Gradle flag or plugin change.
- **Gradle Wrapper** and Gradle distribution.
- **Daemon JDK**, Java/Kotlin toolchains, JVM args, and heap.
- **Worker count / parallel mode**.
- **Build cache / configuration cache flags** and cache state.
- **Exact task selector**, arguments, and system/project properties.
- **OS/CPU/RAM/disk**, system load, and network state.
- **Warm/cold daemon mode**, A/B execution order.
- **Repositories** and offline/online dependency state.

If a condition changes, record the difference. Do not conclude that performance improved because of a plugin simply because you measured after dependency downloads had already completed.

### 1.3. Goals of a baseline

A good baseline answers:
- What is the **total wall time**?
- How much does **startup** take?
- How much does **Settings/buildSrc/project configuration** take?
- Which slow tasks appear in the **task execution timeline**?
- Does **dependency resolution** occur during configuration or execution?
- What is the breakdown of **UP-TO-DATE/FROM-CACHE/NO-SOURCE/EXECUTED**?
- Are **median/p90** stable across multiple runs?
- Is there a meaningful improvement when changing a single factor?

---

## 2. Milestones Inside a Gradle Build

Gradle has a fundamental three-phase model—**initialization → configuration → execution**—but detailed performance reports further break this down into **startup, settings/buildSrc, loading projects, configuring projects, dependency resolution, and tasks**.

~~~text
User runs ./gradlew :app:assemble
       |
       v
Wrapper script / client JVM
       |
       +--> (first time) check/download Gradle distribution
       |
       v
Gradle startup / connect to or start Daemon
       |
       v
Initialization: settings, build tree, init scripts, buildSrc
       |
       v
Configuration: plugins, build scripts, tasks, dependency graph
       |
       v
Task execution: compileJava -> classes -> jar -> assemble
       |
       v
Gradle returns exit code, process exits
~~~

This is a **conceptual diagram**, not a guarantee that every I/O operation or dependency resolution fits into a single “box”: some dependencies may resolve during configuration and some during task execution; the configuration cache can skip most of configuration; and Gradle can execute tasks in parallel.

### 2.1. Startup

In a Build Scan/profile, startup may include:
- JVM initialization/class loading.
- Gradle Daemon startup if no compatible daemon exists.
- First-time Wrapper distribution download (if it occurs).
- Init scripts or corresponding startup steps.

**The first run after installing a new Gradle/JDK can be abnormally slow.** Do not treat that number as an everyday warm-daemon baseline.

### 2.2. Initialization and settings/buildSrc

Gradle evaluates **settings.gradle(.kts)**, included projects, included builds, and build logic. Profiling docs have a separate **Settings and buildSrc** category; an initial buildSrc build or included plugin build can take significant time, while subsequent runs typically exhibit up-to-date/caching behavior.

**A settings plugin doing heavy I/O** can slow down almost all commands, including **help**. In that case, optimizing `compileJava` will not solve the root cause.

### 2.3. Loading/configuring projects

Configuration evaluates build scripts, applies plugins, creates/registers tasks, and constructs the task graph. Common issues include:
- Eager configuration of all tasks.
- Cross-project configuration of many unnecessary modules.
- Network calls during plugin `apply`.
- Resolving dependencies immediately while evaluating `build.gradle`.
- Reading thousands of files during configuration.

A **no-op build** can be dominated by configuration, even without running the compiler.

### 2.4. Dependency resolution

Dependency resolution can happen:
- During configuration, especially if a build script eagerly calls `configurations.compileClasspath.files`.
- During execution, or at the point Gradle needs artifact inputs.
- When the configuration cache is stored/restored, with semantics varying by Gradle version.

**Do not treat dependency resolution as a fourth phase that adds rigidly to wall time**: it can overlap with other phases. Build Scan helps identify where it occurs.

### 2.5. Task execution

Task execution includes:
- Compiling code.
- Processing resources.
- Running unit/integration tests.
- Generating sources/reports/artifacts.
- Restoring outputs from the build cache, or skipping `UP-TO-DATE` tasks.
- Custom task actions/tools.

**Do not equate “the task graph has 50 tasks” with “50 tasks actually executed”.** Lifecycle tasks like `assemble` may only depend on other tasks and have no significant action of their own.

### 2.6. Why wall time does not always equal the sum of durations

With parallel task execution, two tasks can run **concurrently**:

~~~text
Time: 0s      2s      4s      6s
Task A: [===========4s===========]
Task B:       [=======3s=======]
Total elapsed from A start to B end: 5s
Sum durations A + B: 7s
~~~

If a dashboard reports a sum of durations of 7 seconds, it **does not prove** the total build took 7 seconds; in the example, elapsed time is only 5 seconds. In real builds there are also startup, configuration, daemon idle gaps, artifact transforms, and other processes.

**Rule:** use only **external wall clock** or profiler-defined “total build elapsed” for the real time a user waits. **Sum of task durations** helps identify total work volume, not wall-clock duration.

### 2.7. The critical path matters more than cumulative tasks

Shaving 3 seconds off a task that runs in parallel with another task lasting over 10 seconds may **not reduce total wall time at all**. Optimizing tasks on the **critical path** usually has a greater impact on perceived duration. The timeline in Build Scan is more useful than a sorted table of total task durations when a build uses parallel execution.

---

## 3. Wall-Clock, Profile, and Build Scan: Three Different Measurement Layers

| Tool / method | What it measures | When to use | Limitations |
| --- | --- | --- | --- |
| **External wall-clock timer** | From process start to exit | Comparing overall end-to-end impact | Cannot identify which phase is slow on its own |
| **Gradle --profile** | HTML category breakdown | Local investigation without publishing data | Less detailed than Build Scan; has measurement overhead |
| **Gradle --scan / Build Scan** | Performance timeline/config/dependency resolution/task details | Deep analysis and team sharing when permitted | May publish build data to an external service; check policy |
| **Gradle Profiler** | Multiple benchmark runs, scenarios/warmup, profiling | Rigorous before–after measurement on controlled workloads | Separate tool requiring installation and setup |
| **JFR/async-profiler** | JVM methods/CPU/allocation level | Pinpointing bottlenecks in specific code/plugins | Instrumentation cost; does not replace wall-time baseline |

### 3.1. What does external wall-clock include?

If you use a Java `ProcessBuilder` to invoke **./gradlew**, timing from before **ProcessBuilder.start()** to after **waitFor()** typically includes:
- Launching the shell/Wrapper client.
- Opening/connecting to the Daemon or spawning a single-use Daemon.
- Configuration and task execution.
- Overhead before the process exits.

This can differ from “BUILD SUCCESSFUL in 2s” reported by Gradle itself because **the start/end measurement boundaries differ**, and because downloading the Wrapper distribution or process creation can sit outside Gradle's internal timer.

### 3.2. Do not measure with System.currentTimeMillis inside a task and call it the total build

If you put `timeStart` in `doFirst` of `compileJava` and `timeEnd` in `doLast`, you only measure part of one task; startup/configuration happens before it, and other tasks may run in parallel.

To measure the full CLI invocation, place the timer **outside the Gradle process**. To analyze phases, use **--profile/Build Scan**, not a task marker subtracting two timestamps.

---

## 4. Using --profile to Separate Phases

The Gradle CLI supports:

~~~bash
./gradlew :app:assemble --profile
~~~

After the build finishes, Gradle generates an **HTML profile report** in **build/reports/profile/** of the root project (unless the project has customized the reporting location). Filenames typically include a timestamp to prevent overwriting.

### 4.1. Common categories

According to the Gradle Profiling docs, categories include:
- **Startup**.
- **Settings and buildSrc**.
- **Loading projects**.
- **Configuring projects**.
- **Task execution**.

Depending on the Gradle version, the report has subcategories and different layouts. This is a **high-level breakdown**; Build Scan figures are generally more detailed.

### 4.2. Running a lightweight build separately

~~~bash
./gradlew help --profile --console=plain
~~~

**help** is a lightweight task useful for exposing startup/configuration overhead. If `help` already takes most of the time, inspect settings, `buildSrc`, plugins, and configuration-time dependency resolution before rushing to optimize the Java compiler.

**Do not subtract time(help) from time(assemble) and conclude that the difference is exact execution time**: the two invocations can differ in daemon/caches, task graph, lazy configuration, artifact resolution, and profiling overhead.

### 4.3. Running an execution workload

~~~bash
./gradlew :app:assemble --profile --console=plain
~~~

In the report, check:
1. Startup.
2. Settings/buildSrc.
3. Loading/configuring projects.
4. Task execution: which tasks executed, were `UP-TO-DATE`, or were skipped.
5. Total build duration and daemon/cache conditions.

### 4.4. Measure clean only when clean is clearly defined

In the multi-project lab, to delete outputs of both `:core` and `:app` and recompile:

~~~bash
./gradlew :core:clean :app:clean :app:assemble \
    --no-build-cache --no-configuration-cache \
    --profile --console=plain
~~~

**:core:clean** and **:app:clean** are tasks in the same invocation; this is a **clean-build scenario that includes clean work**. Its duration includes the clean tasks; it is not strictly equal to “time to compile from an empty directory without counting file deletions”.

When you need to benchmark *compile cost from a fresh state*, you can use Gradle Profiler **cleanup-tasks** before each measured invocation to separate cleanup work from the measurement. Explicitly state the scenario definition instead of calling everything a “clean build”.

### 4.5. A report does not re-measure past runs

If a build ran an hour ago without **--profile**, you cannot generate a profile report afterward and assume it describes the earlier run. Cache state and task outputs may have changed; you must run the defined scenario to produce current evidence.

### 4.6. Report paths and access control

The HTML report is generated locally; preserve it as a CI artifact if the team needs to compare or review it. Do not commit the entire **build/** directory to Git. Avoid using the generated HTML as a stable automated parsing source for production metrics, as the report layout can change across Gradle versions; use Gradle Profiler CSV/JSON or supported Build Scan data APIs when automation is needed.

---

## 5. Using --scan / Build Scan for Deeper Analysis

Modern Gradle supports:

~~~bash
./gradlew :app:assemble --scan
~~~

Build Scan provides a Performance page and related views:
- Total build duration.
- Startup and daemon/environment details.
- Configuration breakdown by scripts/plugins.
- Dependency resolution timing and where it occurred.
- Task execution timeline, caching outcomes, and parallelism.
- Relevant environment, Gradle/JDK/plugin details.

**A Build Scan may be published to a service external to your organization.** It contains information about the build environment, console logs, paths, dependencies, and other metadata. Only enable/publish when policy permits, and consider an internal Develocity option if your organization has one. An “unguessable” scan URL is not a substitute for real access control.

### 5.1. When a scan shows slow configuration

Open Performance → Configuration. Sort scripts/plugins by apply/configuration time. If a plugin causes configuration to take several seconds, check:
- Does `apply()` read files or make network calls?
- Is there `afterEvaluate`, eager `tasks.all`, or unconditional configuration of every task?
- Is dependency resolution occurring during configuration?
- Is `buildSrc` / an included build rebuilding build logic?
- Are all projects being configured for a small task?

**Measure before editing.** Avoid modifying multiple plugins/flags at once, because you will not be able to tell which factor caused the improvement.

### 5.2. When a scan shows slow execution

Inspect:
- Critical path and long-running tasks.
- Test runtime, test worker startup/fork count.
- Java/Kotlin compilation and annotation processing.
- Artifact transforms and dependency downloads.
- Non-incremental/non-cacheable tasks.
- `UP-TO-DATE`/`FROM-CACHE`/`NO-SOURCE` ratios.
- Parallel capacity, CPU contention, and I/O bottlenecks.

A task that consumes high cumulative CPU time on a parallel branch is not always the one to optimize before a critical-path task.

### 5.3. When a scan shows slow dependency resolution

Look closely at **resolution during configuration**. In `build.gradle`, an anti-pattern example:

~~~groovy
// Anti-pattern: forces resolution during configuration.
def allJarsNow = configurations.compileClasspath.files
~~~

This line forces Gradle to resolve the configuration while evaluating the script (if the configuration already exists), even when the task needing it is not run. With a large dependency graph or network latency, even **help** can become slow.

Prefer declaring task inputs with **Provider/Configuration** so Gradle resolves when needed. Verify the proper pattern for the specific task type against the task API; do not arbitrarily move logic into **doLast** if configuration cache or task input modeling requires otherwise.

### 5.4. Profiling does not replace benchmarking

**--scan/--profile** are useful for finding root causes, but instrumentation and publishing can add overhead. Use them to locate hotspots, then verify effectiveness using multiple **wall-clock samples** of the same scenario with consistent instrumentation settings.

---

## 6. Designing Scenarios: Cold, Warm, No-op, Clean, and Incremental

A baseline should not mix different build types.

### 6.1. Cold daemon vs. warm daemon

**Cold daemon**: no compatible Gradle Daemon exists, so Gradle must create/start a new one. JVM startup/class loading/JIT costs are typically higher.

**Warm daemon**: a daemon compatible with the Gradle version/JDK/JVM args already exists; it reuses JIT-warmed state and file-watching metadata where applicable.

Use:

~~~bash
./gradlew --status
~~~

to view daemons for the corresponding Gradle version. Use:

~~~bash
./gradlew --stop
~~~

only in an **isolated** measurement environment, because it can stop daemons being used by others for that Gradle version on the same Gradle User Home/machine. Do not put `--stop` into a repeated benchmark on a shared workspace without control.

### 6.2. --no-daemon does not mean zero JVM startup

~~~bash
./gradlew :app:assemble --no-daemon
~~~

requests not reusing a long-lived daemon. Per Gradle docs, if the client JVM arguments are incompatible with the JVM required for the build, Gradle may still spawn a **single-use daemon** and stop it after the build. Therefore **--no-daemon** is not the same as “running everything in the same client JVM with zero overhead”.

Do not use **--no-daemon** to simulate a developer running continuously with a warm daemon; those are different workloads.

### 6.3. Cold outputs / clean build

Clean outputs means previously generated files/classes/JARs are deleted, so tasks must recreate them as needed. **It does not implicitly delete dependency caches, the Gradle Daemon, the Gradle distribution, or the remote build cache.**

Example:

~~~bash
./gradlew :core:clean :app:clean :app:assemble
~~~

If the build cache is enabled and cache entries exist, compiler/archive tasks can report **FROM-CACHE** instead of executing from scratch. To benchmark full execution, disable the build cache or design a scenario that controls the cache store.

### 6.4. Warm outputs / no-op build

After a successful `assemble`, run again:

~~~bash
./gradlew :app:assemble
~~~

if inputs/outputs have not changed, work-producing tasks can be **UP-TO-DATE**. This run measures the overhead of maintaining the project/model/task graph and skip decisions; it does not reflect compile time for new code.

A no-op build can still take significant time due to settings, plugins, dependency resolution, configuration, or daemon startup.

### 6.5. Incremental build

A realistic workflow:
1. Build successfully from source.
2. Edit a method body, keeping the public ABI intact.
3. Invoke **:app:compileJava** or **:app:assemble**.
4. Record which tasks re-execute and the elapsed time.
5. Revert the source before running another scenario.

Do not use **--rerun-tasks** for an incremental scenario: that flag intentionally forces tasks to re-run and destroys the semantics you are trying to measure.

### 6.6. Build cache vs. configuration cache

| Mechanism | What it stores | Signal |
| --- | --- | --- |
| **Dependency cache** | Artifacts/metadata downloaded from Maven/Ivy repositories | Fewer downloads, dependencies resolved locally |
| **Build cache** | Task outputs keyed by input fingerprints | **FROM-CACHE** |
| **Configuration cache** | Configured task graph and configuration state | **Reusing configuration cache** |
| **Up-to-date checks** | Task output/input history in the current workspace | **UP-TO-DATE** |
| **Gradle Daemon** | JVM runtime reuse and some in-memory state | No new daemon started |

**FROM-CACHE is not UP-TO-DATE; a configuration-cache hit is not a build-cache hit.** A single invocation can both reuse the configuration cache and restore task outputs from the build cache.

### 6.7. Do not run --offline before preparing dependencies

~~~bash
./gradlew :app:assemble --offline
~~~

disables network dependency resolution, but **is only valid when the cache already holds every required artifact**. If an artifact is not yet cached, the build can fail; do not treat an offline failure as proof of repository latency. In a lab with no external modules, `--offline` can run, though the Wrapper distribution still needs to be present prior to invocation.

---

## 7. Step-by-Step Baseline Measurement Procedure

### Step 1 — Choose a single workflow

For example: **:app:assemble** with a warm daemon, outputs already built, and no source changes. Do not alternate `:app:run` and `:app:assemble` and combine their durations.

### Step 2 — Record the environment

~~~bash
./gradlew --version
java -version
./gradlew --status
~~~

Record the Gradle Wrapper distribution, Gradle daemon JVM, Java toolchain, OS/CPU/RAM, and commit ID. **--version** does not measure compilation; it is a metadata-recording step.

### Step 3 — Verify build correctness

~~~bash
./gradlew :app:assemble
~~~

If the build fails or source output is wrong, fix correctness before benchmarking. Optimizing a broken build is not an appropriate goal.

### Step 4 — Warm up intentionally

Run the workload a few times to avoid cold JIT/class-loading/cache outliers:

~~~bash
./gradlew :app:assemble
./gradlew :app:assemble
./gradlew :app:assemble
~~~

Three runs is an **example**; the appropriate warm-up count depends on the scenario and tool. Explicitly note that warm-ups are excluded from samples.

### Step 5 — Collect at least several samples, never a single run

Collect 7–10 wall times, or more if variance is high. Do not change flags, file contents, or external dependencies between samples. If task state accidentally changes, discard that run or move to a new scenario.

### Step 6 — Compute median and p90

Median represents the center more robustly than mean when a few outliers occur. **p90** (90th percentile) shows the slow tail; with only 5 samples, p90 is very sensitive to a single sample, so always report `n`.

### Step 7 — Run profiling separately

~~~bash
./gradlew :app:assemble --profile
~~~

or a Build Scan permitted by policy. Inspect Startup, Settings/buildSrc, Loading/Configuring Projects, and Task Execution.

### Step 8 — Change one variable

For example, enable **--configuration-cache** while keeping everything else identical to the baseline. Measure the **first-run cache miss** separately from **subsequent cache hits**. Do not enable configuration cache, upgrade the Gradle Wrapper, and switch JDKs all at once and then credit a single factor for the speedup.

### Step 9 — Repeat multiple samples

Run the same workflow after the change with similar warm-ups. Compare median/p90, effect size relative to noise, and correctness. You can alternate A/B order if the system warms up or throttles over time to reduce bias.

### Step 10 — Save results

Store CSV/JSON data, commit and flags, profile/scan URLs if permitted, environment details, and observations. Another person should be able to reproduce the setup and observe a similar trend.

---

## 8. Java 17 Lab: A Multi-Project Build for Real Measurements

The lab creates **:core** and **:app**. `app` uses code from `core` and does not depend on Maven Central, so network dependency resolution will not skew basic experiments. It provides tasks **:app:assemble**, **:app:compileJava**, **:app:run**, and **help** for comparing workloads.

### 8.1. Directory layout

~~~text
gradle-performance-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── core/
│   ├── build.gradle
│   └── src/main/java/lab/core/Normalizer.java
├── app/
│   ├── build.gradle
│   └── src/main/java/lab/app/Main.java
└── tools/
    ├── BaselineRunner.java
    └── TimeStats.java
~~~

The **Wrapper** must be generated by Gradle from a trusted distribution or taken from a trusted project. Do not create a fake `gradle-wrapper.jar` as a text file. Choose a Gradle Wrapper version compatible with JVM 17 per the Gradle compatibility matrix.

### 8.2. settings.gradle

~~~groovy
rootProject.name = 'gradle-performance-lab'

include 'core', 'app'
~~~

### 8.3. Root build.gradle

~~~groovy
plugins {
    id 'base'
}
~~~

The root has the **base** plugin to provide basic lifecycle tasks; the two modules configure Java individually. Do not use `subprojects { ... }` to introduce cross-project configuration complexity unrelated to this topic.

### 8.4. core/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}
~~~

### 8.5. core/src/main/java/lab/core/Normalizer.java

~~~java
package lab.core;

import java.util.Locale;

public final class Normalizer {
    private Normalizer() {
    }

    public static String normalize(String input) {
        if (input == null) {
            throw new IllegalArgumentException("input");
        }
        return input.strip().toUpperCase(Locale.ROOT);
    }
}
~~~

**Locale.ROOT** keeps results consistent across different locales. This Java 17 code requires no external libraries.

### 8.6. app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'lab.app.Main'
}
~~~

**project(':core')** creates the dependency graph between `app` and `core`, allowing Gradle to schedule producer compilations/artifacts appropriately. When running `:app:compileJava`, Gradle may use class directories instead of always building `:core:jar`; that is valid.

### 8.7. app/src/main/java/lab/app/Main.java

~~~java
package lab.app;

import lab.core.Normalizer;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "BASELINE_OK: " +
                Normalizer.normalize("  gradle  ")
        );
    }
}
~~~

### 8.8. Running the application

Linux/macOS:

~~~bash
./gradlew :app:run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run
~~~

**Exact Java stdout line:**

~~~text
BASELINE_OK: GRADLE
~~~

Gradle also prints task logs/BUILD SUCCESSFUL, so this is not the full console transcript.

### 8.9. Running the build task

~~~bash
./gradlew :app:assemble
~~~

Expect Gradle to compile Java sources, process resources, and generate the JAR/distribution artifacts required for the application plugin. The exact task graph depends on the Gradle version. Do not assume preset durations; real samples must be measured on the learner's environment.

### 8.10. Testing a full clean build of both modules

~~~bash
./gradlew :core:clean :app:clean :app:assemble \
    --no-build-cache --no-configuration-cache \
    --console=plain
~~~

The `:core:clean` and `:app:clean` tasks ensure outputs for both modules are removed in this scenario. With the build cache disabled, Gradle will have to recreate the required outputs. **The clean tasks and associated overhead are also included in elapsed time**; declare this definition accurately.

### 8.11. Testing a no-op build

After a successful `assemble`:

~~~bash
./gradlew :app:assemble \
    --no-build-cache --no-configuration-cache \
    --console=plain
~~~

If no inputs/outputs changed, tasks with outputs can be **UP-TO-DATE**. The goal here is not measuring compiler throughput, but no-op overhead.

### 8.12. Inspecting configuration with help

~~~bash
./gradlew help \
    --no-build-cache --no-configuration-cache \
    --profile --console=plain
~~~

Open the report and check Startup/Settings/buildSrc/Configuring Projects. For a small lab, duration may be only a couple of seconds or less after warm-up; do not claim any single number as “standard” for all machines.

### 8.13. Comparing profiles of help and assemble

~~~bash
./gradlew help --profile
./gradlew :app:assemble --profile
~~~

Both generate separate profile reports. Compare the configuration phase within each run; do not subtract the two total times and call the difference “task execution only” because selected tasks can alter the task graph/resolution and caching.

---

## 9. Java 17 Benchmark Runner: Measuring Multiple Wall-Time Samples

Goal: have a **pure Java** utility that invokes the Gradle Wrapper multiple times and measures **wall-clock** via **System.nanoTime()**. It does not need the Gradle API to compile.

This is a **tool that actually executes the passed Gradle command**. Only use it with trusted commands inside your repository; do not accept untrusted command input without validation.

### 9.1. File tools/BaselineRunner.java

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public final class BaselineRunner {
    private BaselineRunner() {
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {

        if (args.length < 3) {
            throw new IllegalArgumentException(
                    "Usage: BaselineRunner <warmups> <runs> <gradle-args...>"
            );
        }

        int warmups = Integer.parseInt(args[0]);
        int runs = Integer.parseInt(args[1]);

        if (warmups < 0 || runs < 1) {
            throw new IllegalArgumentException(
                    "warmups must be >= 0 and runs >= 1"
            );
        }

        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT)
                .contains("win");

        List<String> command = new ArrayList<>();
        if (windows) {
            command.add("cmd.exe");
            command.add("/c");
            command.add("gradlew.bat");
        } else {
            command.add("./gradlew");
        }
        command.addAll(Arrays.asList(args).subList(2, args.length));

        List<Long> samples = new ArrayList<>();

        for (int i = 0; i < warmups + runs; i++) {
            ProcessBuilder builder = new ProcessBuilder(command);
            builder.redirectErrorStream(true);
            builder.redirectOutput(
                    ProcessBuilder.Redirect.DISCARD
            );

            long start = System.nanoTime();
            Process process = builder.start();
            int exitCode = process.waitFor();
            long elapsedNanos = System.nanoTime() - start;
            long elapsedMillis = TimeUnit.NANOSECONDS
                    .toMillis(elapsedNanos);

            if (exitCode != 0) {
                throw new IllegalStateException(
                        "Gradle exit=" + exitCode
                        + " on iteration=" + (i + 1)
                        + ". Run the command manually to inspect logs."
                );
            }

            if (i < warmups) {
                System.out.println(
                        "warmup " + (i + 1)
                        + " completed (excluded)"
                );
            } else {
                samples.add(elapsedMillis);
                System.out.println(
                        "sample " + (i - warmups + 1)
                        + " = " + elapsedMillis + " ms"
                );
            }
        }

        Collections.sort(samples);
        int n = samples.size();
        double median = n % 2 == 1
                ? samples.get(n / 2)
                : (samples.get(n / 2 - 1)
                        + samples.get(n / 2)) / 2.0;
        int p90Index = (int) Math.ceil(n * 0.90) - 1;
        long p90 = samples.get(p90Index);
        double mean = samples.stream()
                .mapToLong(Long::longValue)
                .average()
                .orElseThrow();

        System.out.printf(
                Locale.ROOT,
                "n=%d median=%.1f ms p90=%d ms mean=%.1f ms%n",
                n, median, p90, mean
        );
    }
}
~~~

### 9.2. How it works

- **warmups** is the number of invocations before collecting samples.
- **runs** is the number of measured invocations.
- All arguments after the first two are passed verbatim to the **Gradle Wrapper**.
- On Unix it runs **./gradlew**, on Windows **cmd.exe /c gradlew.bat**.
- Measures from **ProcessBuilder.start** to **waitFor** (approximately external wall elapsed time).
- Stops and throws an error if any Gradle invocation returns a non-zero exit code.
- **Does not modify source code**; the runner only executes the requested tasks.
- Do not modify outputs/repositories/caches between samples.

**Note:** the runner discards console output to reduce I/O noise. If a build fails, run the Gradle command manually to inspect the error; do not use the runner to hide failures. Timing output **has no fixed numbers** since every machine differs; only the app output in section 8 can be predicted exactly.

### 9.3. Compiling the runner on Linux/macOS

~~~bash
mkdir -p .benchmark-classes

javac --release 17 -encoding UTF-8 \
    -d .benchmark-classes tools/BaselineRunner.java
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force .benchmark-classes | Out-Null

javac --release 17 -encoding UTF-8 -d .benchmark-classes tools\BaselineRunner.java
~~~

Output classes go into **.benchmark-classes/** at root, **not inside build/**, so module `clean` tasks do not delete the benchmark runner.

### 9.4. Measuring no-op assemble with warm-up

First run:

~~~bash
./gradlew :app:assemble \
    --no-build-cache --no-configuration-cache
~~~

Then measure:

~~~bash
java -cp .benchmark-classes BaselineRunner \
    3 7 :app:assemble \
    --no-build-cache --no-configuration-cache \
    --console=plain
~~~

**3 warmups, 7 samples**; each sample may vary. Compiled artifacts already exist, so this is a **no-op assemble** scenario, not 7 clean compiles.

On PowerShell, write on one line to avoid line-continuation issues:

~~~powershell
java -cp .benchmark-classes BaselineRunner 3 7 :app:assemble --no-build-cache --no-configuration-cache --console=plain
~~~

Illustrative output format:

~~~text
warmup 1 completed (excluded)
warmup 2 completed (excluded)
warmup 3 completed (excluded)
sample 1 = <measured ms>
...
sample 7 = <measured ms>
n=7 median=<measured ms> p90=<measured ms> mean=<measured ms>
~~~

**This is only a format example**, not byte-for-byte stdout from a real machine. Do not put guessed numbers into a baseline report.

### 9.5. Why ProcessBuilder is useful

Different shells measure time differently (Bash `time`, PowerShell `Measure-Command`, GNU `/usr/bin/time`). A Java runner using **System.nanoTime** keeps the formula consistent and measures process duration. However:
- Windows `cmd.exe` has different overhead from a Unix shell.
- Timer resolution and schedulers vary.
- Different JDKs/OSes can affect results.
- The JVM process running the runner has its own overhead **outside the sample timer**.

Therefore only compare on the **same machine/environment** or record full machine context.

### 9.6. When not to use this runner

It measures a repeated command **on the output state created by previous runs**. It is not suitable if you want 7 **fresh clean builds** without resetting outputs on every iteration.

For a rigorous clean scenario, use **Gradle Profiler** with `cleanup-tasks` or a harness that resets workspace state in a controlled manner, rather than calling the same command 7 times and labeling it “clean build”.

---

## 10. Java 17 TimeStats: Illustrating Median and p90 Calculation

To get a **fully deterministic** calculation independent of the Gradle runtime, create **tools/TimeStats.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public final class TimeStats {
    private TimeStats() {
    }

    public static void main(String[] args) {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "Provide positive millisecond samples"
            );
        }

        List<Long> samples = new ArrayList<>();
        for (String value : args) {
            long ms = Long.parseLong(value);
            if (ms <= 0) {
                throw new IllegalArgumentException(
                        "Milliseconds must be positive"
                );
            }
            samples.add(ms);
        }

        Collections.sort(samples);
        int n = samples.size();

        long min = samples.get(0);
        double median = n % 2 == 1
                ? samples.get(n / 2)
                : (samples.get(n / 2 - 1)
                        + samples.get(n / 2)) / 2.0;

        int p90Index = (int) Math.ceil(0.90 * n) - 1;
        long p90 = samples.get(p90Index);

        double mean = samples.stream()
                .mapToLong(Long::longValue)
                .average()
                .orElseThrow();

        System.out.printf(Locale.ROOT, "n=%d%n", n);
        System.out.printf(Locale.ROOT, "min=%d ms%n", min);
        System.out.printf(
                Locale.ROOT, "median=%.1f ms%n", median
        );
        System.out.printf(Locale.ROOT, "p90=%d ms%n", p90);
        System.out.printf(
                Locale.ROOT, "mean=%.1f ms%n", mean
        );
    }
}
~~~

Compile and run from root:

~~~bash
javac --release 17 -encoding UTF-8 \
    -d .benchmark-classes tools/TimeStats.java

java -cp .benchmark-classes TimeStats 790 810 820 800 880
~~~

If `.benchmark-classes` does not exist yet, create the folder as in section 9.3 first.

**Exact stdout:**

~~~text
n=5
min=790 ms
median=810.0 ms
p90=880 ms
mean=820.0 ms
~~~

The sorted values are **790, 800, 810, 820, 880**. The median is the middle element **810**. Using the **nearest rank** method with `n=5`, p90 is the element at rank **ceil(0.9 × 5)=5**, which is **880**. Mean = (790+810+820+800+880)/5 = **820.0**.

**Caution:** there are multiple ways to compute percentiles; this lesson explicitly chooses nearest-rank. When comparing against Gradle Profiler/Develocity dashboards, check that the same percentile definition is used before comparing differences.

---

## 11. Mathematically Correct Before/After Baseline Analysis

### 11.1. Time reduction

Suppose **median baseline = 1200 ms** and **median variant = 960 ms** (hypothetical numbers):

~~~text
absolute reduction = 1200 - 960 = 240 ms

relative time reduction
    = (1200 - 960) / 1200 * 100%
    = 20%
~~~

**A 20% time reduction** is not the same as **20% faster by throughput factor**. When stating the speedup ratio:

~~~text
speedup = old_time / new_time = 1200 / 960 = 1.25x
~~~

This is 25% higher in speed factor if the workload is identical. In reports, use **“time reduction 20%”** or **“speedup 1.25×”** clearly, without mixing them.

### 11.2. Meaning of p90

If the median improves but p90 degrades significantly, possible causes include:
- Random daemon restarts.
- GC or CPU contention.
- Network latency variability.
- Occasional build cache misses.
- Varying test worker startup times.
- Unstable CI hosts.

An optimization for developer workflows should consider both **typical duration** and **tail latency**.

### 11.3. One sample does not prove an improvement

Suppose run A takes 8.1s and run B takes 7.9s. A 0.2s difference can easily be smaller than filesystem, JIT/GC, or scheduler noise. You need multiple samples and scatter/spread analysis; avoid claiming a speedup based on a single pair of timings.

### 11.4. A/B testing to reduce warm-up/thermal bias

If possible, measure in rounds:
- A warm-ups + samples.
- B warm-ups + samples.
- Repeat A to see if baseline drifted.
- Repeat B if needed.

For automated benchmarking, use **Gradle Profiler** and isolate scenarios, keeping caches/warm-ups consistent. Do not compare a cold-daemon run A with a warm-daemon run B and attribute the difference to code improvements.

---

## 12. Gradle Profiler for Professional Benchmarking

The open-source **Gradle Profiler** tool is recommended by Gradle when benchmarking/profiling across multiple iterations and scenarios.

### 12.1. Basic command

After installing the **gradle-profiler** binary from a trusted source, at the lab root:

~~~bash
gradle-profiler --benchmark \
    --project-dir . \
    :app:assemble
~~~

Gradle Profiler runs multiple iterations and generates reports such as **profile-out/benchmark.html**, **benchmark.csv**, and **benchmark.json**. It supports warm-ups, iterations, and sample statistics.

**gradle-profiler** is not a built-in task in `./gradlew`. If the shell says command not found, install the CLI per the Gradle Profiler project instructions; do not substitute **./gradlew gradle-profiler**.

### 12.2. Designing performance.scenarios

Illustrative **performance.scenarios** file:

~~~text
no_op_assemble {
    tasks = [":app:assemble"]
}

clean_assemble {
    cleanup-tasks = [":core:clean", ":app:clean"]
    tasks = [":app:assemble"]
}
~~~

**Meaning:**
- `no_op_assemble` applies when outputs already exist and nothing has changed.
- `clean_assemble` runs `cleanup-tasks` before each measured run, separating cleanup cost from the main work better than putting `clean` and `assemble` in the same invocation.

Gradle Profiler CLI/DSL options may evolve by version; check **gradle-profiler --help** and the documentation for your installed version.

### 12.3. Running scenarios

~~~bash
gradle-profiler --benchmark \
    --scenario-file performance.scenarios \
    --warmups 3 \
    --iterations 10 \
    no_op_assemble clean_assemble
~~~

In Gradle Profiler, the cache state and daemon mode of a scenario must also be controlled, not just the warm-up count. If you run `clean_assemble` with the build cache enabled, tasks can restore outputs from the cache; that is not a raw CPU compile benchmark.

### 12.4. CSV/JSON output

Gradle Profiler provides machine-readable results to:
- Preserve raw samples.
- Compare median/p25/p75/max/standard deviation.
- Compare Gradle/DSL/plugin versions before and after.
- Track performance regressions.
- Aggregate statistics rather than relying on a single number.

Do not hard-code fixed CSV/JSON field names across tool versions; inspect the actual schema in the generated report.

### 12.5. Method-level profiling

If a Build Scan indicates that **a specific plugin** takes a lot of time, Gradle Profiler supports JFR/async-profiler to locate CPU/allocation hotspots in code. Perform JVM-level analysis only after identifying the slow phase, because profilers add overhead and setup cost.

---

## 13. Reading Phase Breakdowns Correctly: Five Common Traps

### 13.1. “Startup took 60%” on the first run does not mean 60% every day

If Gradle just downloaded a distribution or started a daemon, startup can be huge. The second run reusing the daemon and warmed caches behaves completely differently. Measure cold startup and warm startup separately.

### 13.2. “Configuring projects 2s” does not mean all settings/buildSrc work took 2s

Profiles have separate **Settings and buildSrc** and **Loading Projects** categories. Looking only at Configuring Projects while ignoring settings/init scripts/build logic can misattribute the problematic phase.

### 13.3. “Task execution 1s” does not mean the real compiler took 1s

The task execution phase might only be checking `UP-TO-DATE`, restoring `FROM-CACHE`, or skipping `NO-SOURCE`, with no actual compilation occurring. Always inspect **task outcomes** and input state, not just total execution duration.

### 13.4. “Summing task timings equals total build time”

Wrong when tasks run in parallel, overlap, use multiple workers, or run artifact transforms. Use the timeline/critical path and external wall clock.

### 13.5. “A run with --scan/--profile always reflects the production workload”

Profiling adds instrumentation and may export/publish data. To measure speedups accurately, either use a series of measurements with identical profiling settings or run a separate non-instrumented benchmark. Avoid comparing a profiled “before” with an unprofiled “after” without noting the difference.

---

## 14. Phase-Specific Optimizations After Measuring

| Phase / symptom | Cause category | Optimization to verify |
| --- | --- | --- |
| High cold startup | Daemon startup, JDK/JIT, Gradle distribution download | Warm daemon/pre-provisioned Wrapper, unified JVM args |
| Warm startup still high | Init scripts, non-reusable daemon, JVM mismatch | Compare JVM args/version, inspect init scripts |
| Slow Settings/buildSrc | Recompiling plugin/build logic, I/O in settings | Extract minimal build logic, avoid I/O at initialization |
| Slow Loading/configuring projects | Eager configuration, cross-project logic | Lazy `tasks.register`/`configureEach`, configure only needed work |
| Dependency resolution at configuration | `configurations.*.files` read too early | Deferred resolution, Provider/Configuration wiring |
| High network dependency resolution | Slow repositories, dynamic/changing versions | Appropriate metadata caching, repository ordering, lock fixed versions |
| Slow `compileJava` task | Annotation processors, large classpath, ABI changes | Incremental compile, compile avoidance, classpath hygiene |
| Slow `test` tasks | Test discovery/fork setup, integration environment | Optimize test setup, split suites, worker configuration |
| Many tasks re-run despite unchanged inputs | Missing or unstable inputs/outputs | Incremental build modeling, `@Input`/`@Output` contract |
| Task execution cache misses | Build cache off, non-cacheable task, changing inputs | Proper `@CacheableTask`, normalized inputs/outputs |
| Workload has parallel stalls | Task critical path, resource contention | Tune task graph, parallel workers matched to CPU/RAM |
| Slow no-op build | Configuration dominates, invalid configuration cache | Configuration cache after verifying compatibility |

### 14.1. Daemon: right for developer workflows

The Gradle Daemon is enabled by default in modern Gradle. Do not turn it off just because an old CI config used `--no-daemon`. On developer laptops and long-lived CI agents, daemon reuse saves startup cost. For ephemeral containers running a single build, warm-daemon benefit may be minimal; the baseline should reflect the real CI architecture.

### 14.2. Configuration cache: measure both miss and hit

~~~bash
./gradlew :app:assemble --configuration-cache
./gradlew :app:assemble --configuration-cache
~~~

The first run can store the entry; the second can show **Reusing configuration cache** if inputs are unchanged. Do not average the two runs into a single number. Build logic must be compatible; if configuration cache errors occur, fix them rather than hiding them with warning flags.

### 14.3. Build cache: keep distinct from configuration cache

~~~bash
./gradlew :core:clean :app:clean \
    :app:assemble --build-cache
~~~

If matching cache entries exist, compile/package outputs can be **FROM-CACHE**. That does not prove the configuration cache hit too. To benchmark real execution workloads, set cache on/off conditions explicitly.

### 14.4. Avoid eager task realization

In a custom Gradle plugin, use:

~~~groovy
tasks.register('generateDocs') {
    // Lazy configuration.
}
~~~

instead of eagerly creating and configuring thousands of tasks when they are not requested. A task created during configuration may never execute, yet its configuration/eager resolution cost still slows every invocation.

### 14.5. Do not perform network I/O in plugin apply

A plugin calling an endpoint when applied to 100 projects can make **help** slow. Move network interactions into an appropriate task with declared inputs/outputs and safe caching, or replace them with versioned artifact/repository resolution.

### 14.6. Apply optimizations only after reading the critical path

If a report shows `:core:compileJava` takes 4 seconds while running in parallel with a 15-second test suite, shaving 1 second off `compileJava` may not reduce total wall time. Re-measure the timeline and critical path to confirm the gain.

---

## 15. CI Baseline: What Needs to Be Saved?

Illustrative results table (**hypothetical numbers**, not actual lab measurements):

| Scenario | Daemon | Build cache | Configuration cache | Median wall | p90 wall | Notes |
| --- | --- | --- | --- | ---: | ---: | --- |
| no-op-assemble | warm | off | off | 1.4s | 1.8s | Tasks UP-TO-DATE |
| no-op-assemble | warm | off | hit | 0.7s | 0.9s | Configuration reused |
| clean-assemble | warm | off | off | 7.8s | 8.5s | Recompile |
| clean-assemble | warm | on | off | 3.0s | 4.1s | FROM-CACHE if entry present |
| cold-help | cold | off | off | 3.2s | 4.0s | Startup dominated |

Do not read this table as expected thresholds for every project: CPU/JVM/plugins/dependencies and cache topology make real numbers vary widely.

### 15.1. CI metadata to record alongside

~~~text
Scenario ID
Repository and commit SHA
Branch/PR
Gradle Wrapper version and distribution checksum
Gradle daemon JDK and Java toolchains
OS image / CPU / RAM / disk type
Task selector and all flags
Parallel workers and org.gradle.jvmargs
Daemon state (cold/warm)
Build cache mode (off/local/remote/hit rates)
Configuration cache mode (off/miss/hit)
Dependency cache/network state
Warmup count and measured iteration count
Wall-clock samples, median, p90
Profile/Build Scan link (if allowed)
Failure count and task outcomes
Measurement date and owner
~~~

### 15.2. Never turn a failed build into a sample

If an invocation fails due to `javac`, tests, network, OOM, timeout, wrapper download error, or machine restart, the baseline must mark it failed/outlier according to policy. **Never put 0 ms or a truncated duration into a histogram of successful builds.**

### 15.3. Watch out for clock synchronization

**System.nanoTime** is appropriate for measuring elapsed duration within the same JVM process, not an absolute timestamp comparable across machines. Never subtract a UTC timestamp on machine A from machine B to compute a build duration if clocks are not synchronized.

### 15.4. Resource contention

CI workers running multiple Gradle processes on the same host can contend for CPU/RAM/disk. For accurate comparative benchmarks, use dedicated runners or restrict concurrency; record the host and background workload. Benchmarking while the system is deploying or downloading dependencies increases variance.

### 15.5. Confidentiality of Build Scans

If a build contains internal package names, paths, environment identifiers, logs, or sensitive repository metadata, verify Build Scan retention and access controls. Do not publish publicly just to get a pretty timeline; local **--profile** exchanges far less data.

---

## 16. Common Pitfalls and How to Analyze Them

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| First run 40s, second run 5s | Wrapper download, cold daemon/JIT, dependency cache | Compare startup and network logs |
| `--no-daemon` is slower | Loss of daemon reuse / single-use daemon overhead | Measure warm daemon vs. `--no-daemon` separately |
| `help` takes 12s | Slow settings/plugins/configuration | `--profile help`, scan Configuration |
| `assemble` is fast but `test` is slow | Test execution bottleneck | Scan task timeline / test workers |
| Total build 8s, sum of tasks 15s | Tasks ran in parallel | Critical path / wall clock |
| Profile missing from `build/reports/profile` | Wrong build root, task didn't finish, or custom layout | Check console report location, filesystem |
| `FROM-CACHE` appears without compiling | Output restored from build cache | Cache key, task outcome, artifact correctness |
| `UP-TO-DATE` called a build cache hit | Confusing local history with output cache | Check outcome, `clean` then `--build-cache` |
| No-op is still slow | Configuration/daemon/init scripts | `help` vs. `assemble` profile, config cache |
| Configuration cache misses | Config inputs changed, unsupported plugin, different task selector | Gradle invalidation diagnostics |
| `--profile` before is slower than unprofiled after | Different instrumentation | Measure both sides with the same flags |
| Build Scan shows resolution during configuration | Eager resolutions | Inspect scripts/plugins/`configurations.files` |
| `--offline` fails | Dependencies not cached yet | Warm dependencies before measuring offline |
| Clean build still shows `FROM-CACHE` | Build cache still holds entries | Disable cache or define a separate clean+cache-on scenario |
| `--rerun-tasks` treated as incremental | Flag forces re-execution | Never use `--rerun-tasks` for incremental tests |
| Same command varies wildly in duration | Daemon/JIT/GC/CPU/system load | Warm-up, more samples, p90, check environment |
| Changing JVM flag spawns a new daemon | Daemon compatibility mismatch | `--status`, `--version`, jvmargs |
| Different Gradle Wrapper version | Benchmarking different environments | Pin wrapper, compare properties |
| Java toolchain download slows build | JDK toolchain missing | Pre-install toolchain or measure provisioning scenario |
| `:app:assemble` produces no `Main` stdout | `assemble` only builds, doesn't run | Use `:app:run` to verify app behavior |
| `gradle-profiler` command not found | CLI tool not installed | Install separately per docs |
| Gradle Profiler no-op scenario re-executes | Inputs/outputs changed or cleanup configured | Verify task outcomes/scenario configuration |
| Source modified between samples | Workload no longer identical | Reset source, classify as incremental scenario |
| p90 from 5 samples fluctuates heavily | Too few samples | Collect more samples, document percentile method |
| Benchmark script masks errors via pipe | Gradle exit code swallowed | Check exit code of every invocation |
| Shared CI cache is unsafe | Untrusted writes / cache poisoning | Restrict remote cache writers/readers |

### 16.1. Compact debug checklist

1. Is there a clear baseline scenario name and exact task selector?
2. Are Gradle Wrapper/JDK/OS identical?
3. Is the daemon warm or cold? Did JVM args spawn a new daemon?
4. Are build cache / configuration cache ON/OFF and hit/miss recorded?
5. Were dependency artifacts downloaded prior to measuring?
6. Did tasks actually `EXECUTED` or were they `UP-TO-DATE`/`FROM-CACHE`?
7. Were artifacts deleted or source files modified between samples?
8. Is profiler overhead / scan publishing present on only one side?
9. Are median/p90/sample count recorded?
10. Were durations taken from external wall clock or profile categories?
11. Do task durations overlap?
12. Did the optimization actually reduce critical path / total wall time?

---

## 17. Exercises with Answers

### Exercise 1 — A baseline only records “10s build”

**Answer:** insufficient. It needs task, commit, flags, Gradle/JDK, daemon/caches, hardware, and sample count.

### Exercise 2 — Help takes 8s while compileJava takes only 1s

**Answer:** inspect Startup, Settings/buildSrc, Loading/Configuring Projects, and dependency resolution during configuration. Do not rush to optimize the compiler.

### Exercise 3 — Running a clean build while build cache is enabled

**Answer:** local outputs are deleted, but task outputs can still be `FROM-CACHE`. To measure full execution, disable the build cache or design a scenario controlling cache state.

### Exercise 4 — Is UP-TO-DATE a cache hit?

**Answer:** no. `UP-TO-DATE` uses the current workspace's output/history; `FROM-CACHE` restores from the build cache.

### Exercise 5 — Why is warm-up needed?

**Answer:** to avoid mixing abnormal JVM startup/JIT/class-loading/dependency-setup costs into steady-state measurements. Warm-up count must be stated.

### Exercise 6 — Can you subtract total help from total assemble to get execution time?

**Answer:** inaccurate. The two invocations can differ in task graph, cache state, lazy config, dependency resolution, and profiler overhead. Inspect phase breakdowns within the same build.

### Exercise 7 — Sum of task durations = 25s, wall time = 14s

**Answer:** valid when tasks overlap/run in parallel. Use the timeline and critical path; do not add task durations rigidly.

### Exercise 8 — Does --no-daemon guarantee no daemon process?

**Answer:** not always. If the client JVM is incompatible with the build's requirements, Gradle may spawn a single-use daemon; no reusable daemon remains after the invocation.

### Exercise 9 — Gradle's built-in profiling options?

**Answer:** Gradle provides `--profile` to generate a local HTML report; `--scan` creates a Build Scan with more detail but may publish metadata; Gradle Profiler is a separate CLI tool for scenario benchmarking.

### Exercise 10 — Seeing the configuration cache message “Reusing configuration cache”

**Answer:** Gradle reused the task graph/configuration. It does not by itself prove task outputs came `FROM-CACHE`; inspect task outcomes separately.

### Exercise 11 — Comparing plugin A and B while upgrading Gradle at the same time

**Answer:** root cause cannot be isolated. Keep Gradle Wrapper/JDK/flags fixed, or split experiments one variable at a time.

### Exercise 12 — TimeStats for 790, 810, 820, 800, 880

**Answer:** `n=5`, `min=790ms`, `median=810ms`, nearest-rank `p90=880ms`, `mean=820ms`.

### Exercise 13 — Before median 1200ms, after 960ms

**Answer:** saved 240ms; time reduction = 20%; speedup factor = 1.25x.

### Exercise 14 — Cold build is slow due to first-time dependency downloads

**Answer:** label this a cold-dependency scenario; to benchmark compile performance, warm/download dependencies beforehand. Do not mix into warm measurements.

### Exercise 15 — Changing JVM args prevents Gradle daemon reuse

**Answer:** daemon compatibility depends on Gradle version/JDK/JVM args; check `--status` and reports. The two runs do not share the same warm-daemon condition.

### Exercise 16 — A build has 30 tasks; do all 30 run actions?

**Answer:** no. Lifecycle tasks, `UP-TO-DATE`, `FROM-CACHE`, and `NO-SOURCE` tasks do not necessarily run actions. Check task outcomes.

### Exercise 17 — Sum of test execution drops by 5s, but wall time does not change

**Answer:** those tasks may not be on the critical path; inspect the timeline/parallelism and CPU contention.

### Exercise 18 — Does the benchmark runner print Gradle stdout?

**Answer:** in the lab, `BaselineRunner` discards Gradle stdout/stderr and checks the exit code; it prints warm-ups/samples/summary. To debug errors, run the Gradle command manually.

### Exercise 19 — Can p90 differ across tools for the same samples?

**Answer:** yes, if tools use different percentile interpolation methods. This lesson uses nearest-rank; always compare using the same definition.

### Exercise 20 — When to use --profile instead of --scan?

**Answer:** when you need a basic local breakdown without publishing data to an external service. Build Scan provides richer detail if policy permits.

### Exercise 21 — Does a command running only help represent a full CI check?

**Answer:** no. `help` mainly helps observe initialization/configuration; CI `check` includes compilation/tests/artifact tasks.

### Exercise 22 — Why use System.nanoTime instead of currentTimeMillis?

**Answer:** `nanoTime` measures elapsed duration within the same JVM with monotonic clock semantics, independent of wall-clock timestamp synchronization.

### Exercise 23 — When should you use Gradle Profiler?

**Answer:** when you need multi-iteration benchmarks, warm-ups, scenarios like no-op/clean/incremental, and machine-readable outputs, especially when comparing Gradle/plugin/Java upgrades.

### Exercise 24 — p90 is unchanged while median improves?

**Answer:** better median helps typical runs, but unchanged p90 suggests tail bottlenecks still exist; analyze the sample distribution and root causes.

### Exercise 25 — Can Build Scans be uploaded anywhere?

**Answer:** no. They can contain internal logs/metadata; check privacy/access/repository policies. Never publish without authorization.

### Exercise 26 — Which phase does optimizing with configureEach affect?

**Answer:** primarily reduces eager task configuration/realization, potentially cutting configuration overhead; profile before/after to verify impact on a real workload.

### Exercise 27 — Editing a method body while running --rerun-tasks

**Answer:** no longer a standard incremental scenario; `--rerun-tasks` forces work items to re-run. Remove the flag and check Gradle incremental compilation.

### Exercise 28 — What does the lab Java app print?

**Answer:** when running `:app:run`, the exact line printed by Java `main` is **BASELINE_OK: GRADLE**.

---

## 18. Checklist for Real-World Projects

- [ ] Does every measurement have a clear scenario ID and workload/task selector?
- [ ] Is external wall time distinguished from internal Gradle breakdowns?
- [ ] Are Gradle Wrapper, Java daemon/toolchain, OS, CPU, RAM, and disk recorded?
- [ ] Are the commit/source tree and flags recorded?
- [ ] Is the daemon classified as warm/cold?
- [ ] Is `--no-daemon` not misused as a vague proxy for a cold workspace?
- [ ] Are Wrapper downloads and dependency downloads separated from compile time?
- [ ] Are Build cache ON/OFF and hit/miss recorded?
- [ ] Are Configuration cache ON/OFF and hit/miss recorded?
- [ ] Is dependency cache/network state identical before and after?
- [ ] Are no-op/clean/incremental measured as distinct scenarios?
- [ ] Does the clean scenario state the cleanup tasks and whether clean time is included?
- [ ] Is `--rerun-tasks` avoided when simulating incremental builds?
- [ ] Are there at least several warm-up runs before measured samples?
- [ ] Are there enough samples to read median/p90 and noise?
- [ ] Do you avoid drawing conclusions from a single `BUILD SUCCESSFUL in ...` line?
- [ ] Is `SUM` of task durations distinguished from elapsed/critical path?
- [ ] Are `--profile`/`--scan` used to identify the slow phase?
- [ ] Does scan/publication comply with privacy/security policy?
- [ ] Are Settings and `buildSrc`, and Loading/Configuring Projects inspected separately?
- [ ] Is configuration-time dependency resolution monitored?
- [ ] Are `UP-TO-DATE`/`FROM-CACHE`/`NO-SOURCE`/`EXECUTED` outcomes inspected?
- [ ] Do before–after runs use identical profiling instrumentation settings?
- [ ] Is only one variable changed at a time when attributing an optimization?
- [ ] When changing Gradle/JDK, is a new baseline measured and compatibility verified?
- [ ] Is CI runner/resource contention controlled or recorded?
- [ ] Are build failures excluded from success-duration samples with notes?
- [ ] Does the report record median/p90, sample count, and percentile method?
- [ ] Are functional correctness checks run after optimization?
- [ ] Is impact on the critical path verified rather than optimizing tasks that do not affect wall time?
- [ ] Is there a rollback mechanism if performance regresses or correctness changes?

## Official Documentation and Reference Tools

- [Gradle — Improve the Performance of Gradle Builds](https://docs.gradle.org/current/userguide/performance.html): baseline first, daemon/build cache/configuration cache, configuration bottlenecks, and dependency resolution.
- [Gradle — Build Scan / Profiling](https://docs.gradle.org/current/userguide/inspect.html): `--scan`, `--profile`, Startup, Settings and buildSrc, Loading Projects, Configuration, and Tasks.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--profile`, `--scan`, `--parallel`, `--max-workers`, `--build-cache`, `--configuration-cache`, `--no-daemon`.
- [Gradle — The Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): daemon compatibility, warm/cold, single-use daemon, and JVM args.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.caching`, `org.gradle.configuration-cache`, `org.gradle.jvmargs`, and build properties.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): skipping the configuration phase on hit, input invalidation, task graph/parallelism.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): `FROM-CACHE`, task outputs, cache keys/relocatability.
- [Gradle — The Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution.
- [Gradle — Gradle Profiler](https://github.com/gradle/gradle-profiler): benchmark scenarios, warm-ups, iterations, JSON/CSV, and profiling tools.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle Wrapper/JDK compatibility.

**Conclusion:** Optimizing a Gradle build starts with **defining a reproducible baseline**, then **separating startup, settings/buildSrc, configuration, dependency resolution, and task execution** via `--profile` or Build Scan, measuring **external wall time** across multiple samples, reading median/p90, and changing one factor at a time. **No-op, incremental, clean, cold/warm daemon, and cache modes** must be separate scenarios. Never use the sum of task durations as total elapsed time when tasks overlap, never treat `UP-TO-DATE` as `FROM-CACHE`, and never claim an improvement from a single run. A performance optimization is only valuable when **wall time on a real workload drops while the build remains correct**.
