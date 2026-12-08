# Measuring Build Time and Identifying Bottlenecks Before Optimizing

Slow builds reduce developer feedback speed, lengthen CI times, and make it harder for teams to release frequently. However, a vague feeling that "the build is slow" is not enough to identify what needs fixing. A build can spend time in initialization, project configuration, dependency downloading, compilation, code generation, test execution, packaging, or waiting on system resources. Each cause requires a different way of measuring and addressing.

To improve build performance, you first need a **baseline**, re-measure under the same conditions, and determine which work dominates the total time. Only then should you try a single change with a clear hypothesis and compare the results. This process avoids optimizing a task that has no meaningful impact on how long users actually wait.

## 1. Understanding the Build Time to Measure

A build command typically consists of multiple stages. It can be modeled simply as:

```text
Start build process
          |
          v
Read Settings / POM and configure projects
          |
          v
Resolve plugins and dependencies
          |
          v
Build task graph / plan lifecycle
          |
          v
Execute tasks or plugin goals
          |
          v
Verify, package, and write outputs
```

This is a conceptual model. Some work may happen interleaved or in parallel; dependency resolution can occur during configuration or when a task needs dependencies; Gradle and Maven also organize their lifecycles differently.

Before measuring, define the question you need to answer:

- **Time from command invocation to result:** how long must a user or CI wait?
- **Configuration time:** how long does the build tool take to read build scripts/POMs and prepare tasks?
- **Task execution time:** which tasks consume the most time?
- **Time on the critical path:** which pieces of work determine when the build can finish?
- **External wait time:** downloading dependencies, accessing repositories, databases, containers, or remote services?
- **Resource usage:** are CPU, memory, disk, network, or garbage collection limiting the build?

A build can have a sum of task CPU times greater than the actual elapsed time because some tasks run in parallel. Therefore, adding up individual task durations does not always equal the time a user waits.

## 2. Establishing a Comparable Baseline

A baseline is an initial measurement recorded under controlled conditions. Without a baseline, after a change you cannot tell whether the build is genuinely faster or merely running in a different environment.

### 2.1. Fixing Inputs

When comparing two builds, try to keep stable:

- Git commit and working tree state.
- Gradle Wrapper or Maven Wrapper version.
- JDK running the build and Java toolchain/compiler.
- Resolved plugin and dependency versions.
- Build command, tasks, profiles, and project properties.
- Operating system, CPU, RAM, disk, and container/CI limits.
- State of caches, daemon, and downloaded dependencies.
- Background load on the machine and other builds running.

If any of these factors change, record them. For example, comparing builds from two different commits can make sense when evaluating a code change, but it is no longer an isolated measurement for a configuration optimization.

### 2.2. Measuring Multiple Times

Do not draw conclusions from a single run. Results can be affected by CPU load, antivirus activity, system updates, network conditions, or JIT warm-up.

A simple practice:

1. Choose the exact build command to measure.
2. Run once to initialize the daemon, download dependencies, or warm up caches if the scenario is a warm build.
3. Run several more times under the same conditions.
4. Record each run's duration and use the median as the representative number.
5. Record the variance as well, not just a single average.

For example:

| Run | Duration |
|---|---:|
| 1 | 42.1 seconds |
| 2 | 31.4 seconds |
| 3 | 30.8 seconds |
| 4 | 31.2 seconds |
| 5 | 30.9 seconds |

The first run may take longer due to dependency downloads, daemon startup, or cold caches. If the goal is to evaluate daily developer experience, warm runs are usually what matters. If the goal is to evaluate a new CI runner, cold builds also have their own significance. Do not mix the two types of results in the same comparison.

### 2.3. Distinguishing Cold Builds and Warm Builds

A **cold build** generally refers to a build when one or more caches have not been warmed up, the daemon is not ready, or dependencies are not yet on the machine. A **warm build** is a build after the environment already has the appropriate cache/daemon state.

Concepts to distinguish:

- Gradle daemon: a background process that keeps the JVM and state alive so subsequent builds reduce startup cost.
- Configuration cache: stores the result of build configuration so it can be reused on matching runs.
- Build cache: stores outputs of cacheable tasks to restore instead of re-executing.
- Up-to-date checking: skips a task when inputs have not changed and outputs remain valid.
- Dependency cache: stores downloaded artifacts and metadata from repositories.

A warm run may benefit from multiple different mechanisms. When measuring, specify which mechanisms are enabled and what state each cache is in.

Do not delete all user caches arbitrarily just to create a cold build. If you need to measure a cold build, use a controlled environment or dedicated cache directory and document the conditions. Deleting caches can increase network load, affect other projects, and create a scenario unlike real CI.

## 3. Measuring Overall Time from the Command Line

### 3.1. Linux and macOS

The shell provides the `time` command to measure execution time of a command:

```bash
time ./gradlew build
time ./mvnw verify
```

Typically the output distinguishes real (wall-clock) time, user-mode CPU time, and system-mode CPU time. Wall-clock is the metric closest to how long the user waits.

### 3.2. Windows PowerShell

PowerShell has `Measure-Command`:

```powershell
Measure-Command { .\gradlew.bat build }
Measure-Command { .\mvnw.cmd verify }
```

The result includes `TotalSeconds`, `TotalMilliseconds`, and other time components. Use the same shell, same command, and same conditions when comparing.

### 3.3. Recording CI Times

CI can display job, step, or stage durations. Distinguish between:

- Time waiting for a runner to be allocated (queue time).
- Time checking out source and restoring caches.
- Time running the build tool.
- Time uploading artifacts and reports.
- Time waiting on services or manual steps.

If a job takes 12 minutes but Gradle only runs for 5 minutes, optimizing Gradle tasks cannot solve the remaining 7 minutes. Measure per step to find the true scope.

## 4. Measuring and Analyzing Gradle Builds

Gradle provides multiple levels of observability. Start with a tool at an appropriate level of detail, then dig deeper once you have a hypothesis.

### 4.1. Checking Build Version and Environment

```bash
./gradlew --version
```

This command displays the Gradle version, the JVM running Gradle, and related environment details. This is baseline data to save when comparing two machines.

`./gradlew --version` does not necessarily show every Java toolchain that tasks will use. If the build uses `java.toolchain`, record the toolchain configuration and actual compiler details.

### 4.2. Using the Gradle Build Profile

You can run:

```bash
./gradlew build --profile
```

Gradle generates an HTML profile report in the build's `build/reports/profile/` directory. The report provides information on configuration time, tasks, and certain build activities to help identify time-consuming areas.

A profile is useful for initial diagnosis because it shows where the build spends time. It does not replace a CPU profiler or deep analysis of a custom task. When comparing, keep the same command and conditions; enabling measurement tools may introduce a small amount of overhead.

### 4.3. Using Build Scan/Develocity When Configured by the Organization

If the project integrates Gradle Build Scan or Develocity, you can use:

```bash
./gradlew build --scan
```

A Build Scan can provide the build timeline, task execution, dependency resolution, cache hits/misses, configuration, and environment. The timeline helps show which tasks run sequentially, which run in parallel, and which lie on the critical path.

Generating a scan depends on plugins/configuration and organizational policy. Build Scans can collect build and environment information, so follow internal data policies before sharing scans outside the organization.

### 4.4. Using `--info` Logs

```bash
./gradlew build --info
```

`--info` provides more details on tasks, caches, dependencies, and execution decisions. It is useful when a profile highlights a notable task but it is unclear why the task ran or was skipped.

`--debug` produces a much larger volume of logs:

```bash
./gradlew build --debug
```

Use it only when deep investigation is needed. Debug logs can contain sensitive paths, repositories, environment details, or configurations; inspect logs before sharing.

### 4.5. Viewing the Task Graph with Dry-Run

```bash
./gradlew build --dry-run
```

`--dry-run` shows which tasks will be included in the task graph and their expected order, without executing tasks as in a real build. This is a tool for understanding work scope, not for timing measurements.

If the build graph has hundreds of tasks but only a few actually run due to up-to-date checks or caching, read task outcomes in a real build run to understand what actually executed.

## 5. Reading Gradle Results Correctly

### 5.1. Distinguishing Configuration Time and Task Execution Time

A build can be slow before the first task even starts. For example:

- Many build scripts and plugins need to be configured.
- Plugins perform filesystem access or read metadata during the configuration phase.
- Logic in `allprojects`, `subprojects`, or `afterEvaluate` creates substantial configuration work.
- The configuration cache is not used or misses.

If task execution is short but total time is long, optimizing the compiler or tests may not help much. Check the configuration section in the profile/scan and evaluate using the configuration cache, lazy configuration, or reducing logic executed during configuration phase.

### 5.2. Task Duration Is Not Synonymous with Critical Path

Suppose task A takes 40 seconds, task B takes 35 seconds, and they run in parallel. The total wall-clock time a user waits may be close to 40 seconds plus overhead, rather than 75 seconds. Conversely, a chain of dependent tasks taking 10 seconds each can form a 50-second critical path.

Therefore, inspect the timeline and dependency relationships rather than just sorting tasks by duration. Prioritize work that prevents the build from finishing or forces other workers to wait.

### 5.3. Understanding Task Outcomes

Common task outcomes in Gradle output:

- `SUCCESS`: the task executed.
- `UP-TO-DATE`: inputs did not change and outputs remain valid, so the task was skipped.
- `FROM-CACHE`: outputs were restored from the build cache.
- `NO-SOURCE`: no matching sources to process.
- `SKIPPED`: the task was skipped by a condition or configuration.
- `FAILED`: the task failed.

If a task is `UP-TO-DATE`, its previous execution duration is not time spent in the current run. If a task is `FROM-CACHE`, the build still spends time checking the cache and restoring outputs, though usually less than re-running the task.

### 5.4. Sum of Task Times Can Exceed Wall-Clock Time

When Gradle runs tasks in parallel, task execution times overlap. A report summing task durations can exceed total build time. To understand how long users wait, use wall-clock time and the critical path timeline.

## 6. Measuring Maven Builds

Maven uses a lifecycle/phase and plugin goal model. By default, Maven output typically displays total time per project in the reactor and overall build time at the end.

### 6.1. Recording Version and Command

```bash
./mvnw --version
```

This command shows the Maven version and Java runtime Maven is using. When comparing, record the Maven Wrapper, JDK, profiles, properties, and CLI flags.

### 6.2. Reading Total Time and Reactor Summary

Run:

```bash
./mvnw verify
```

Maven typically prints `Reactor Summary` and `Total time`. For multi-module builds, the summary helps identify which projects have different outcomes or notable durations. The total time at the end is close to the duration Maven records for the build session; use `time` or `Measure-Command` if you need external wall-clock timing.

### 6.3. Enabling Detailed Logs

```bash
./mvnw -X verify
```

`-X` enables debug output, showing extensive details about plugins, goals, dependencies, and execution. The output is very verbose, so use it only when you need to determine what happens inside a phase or plugin.

You can add timestamps to Maven SLF4J simple logger logs in environments using a logger that supports these properties:

```bash
./mvnw -Dorg.slf4j.simpleLogger.showDateTime=true \
       -Dorg.slf4j.simpleLogger.dateTimeFormat=HH:mm:ss.SSS \
       verify
```

Timestamp availability depends on the Maven version and logger provider in use. If timestamps do not appear as expected, check the logger configuration for that Maven version rather than assuming every Maven installation produces the same output.

Timestamps help estimate intervals between messages, but they do not replace a dedicated profiler. Plugins may log unevenly or perform background work between two log lines.

### 6.4. Identifying Notable Projects or Plugin Goals

Maven prints lines such as:

```text
--- maven-compiler-plugin:...:compile (...) @ order-domain ---
--- maven-surefire-plugin:...:test (...) @ order-domain ---
```

These lines help identify which plugin goal is running and for which project. Combine timestamps, debug logs, and test reports to narrow down the cause. If you need precise timing per plugin goal, use an organization-approved profiler/extension compatible with the Maven version in use; do not install an arbitrary extension just to measure, as it can alter the very environment being measured.

### 6.5. Measuring by Module in the Reactor

In multi-module builds, you can run a single project along with its required dependencies:

```bash
./mvnw -pl application -am verify
```

`-pl` selects the project; `-am` (also make) tells Maven to also build projects in the reactor that the selected project depends on. This helps isolate part of the build, though results cannot replace full-reactor measurements if the target is full pipeline time.

### 6.6. Running in Parallel in Maven

Maven supports parallel reactor builds via `-T`:

```bash
./mvnw -T 1C verify
```

`1C` requests a thread count based on CPU core count as supported by Maven. Increasing concurrency can reduce wall-clock time when modules are independent and resources remain available. However, check warnings for non-thread-safe plugins, inter-module dependencies, CPU/RAM limits, and load on external services. Do not enable parallelism as a default optimization before establishing a baseline and verifying build safety.

## 7. Separating Build Types to Measure the Real Experience

A project has many different build scenarios. Do not measure a single command and generalize that all operations are fast or slow.

| Scenario | Question to Answer | Example Command |
|---|---|---|
| Fast compile | How long does compiling a change to one Java file take? | `./gradlew compileJava` |
| Fast test | How long do unit tests take to run? | `./gradlew test` |
| Incremental build | After a small change, which tasks must re-run? | `./gradlew build` after a controlled change |
| Full local build | How long does a clean build of the project take? | `./gradlew clean build` |
| CI verification | How long does the full verification pipeline take? | `./gradlew build` or `./mvnw verify` |
| Package/release | How long do artifact creation and release steps take? | `./gradlew assemble`/release task or Maven `package`/`verify` per workflow |
| Single-module build | Which module causes slowness and what are its dependencies? | `./gradlew :module:build`, `./mvnw -pl module -am verify` |

`clean build` measures a different scenario from incremental build. Clean deletes project build outputs, forcing tasks to re-run; it does not necessarily delete the dependency cache or all build tool caches. Always state clearly whether you are measuring a clean build or an incremental build.

## 8. Finding Bottlenecks by Cause Category

Once you have profiles or logs, categorize the cause before changing configuration.

### 8.1. Build Startup and Configuration

Signs:

- Long time from command invocation to the first task.
- Many projects or plugins are configured even when running a small task.
- Root build script contains a lot of dynamic logic.
- Configuration cache misses or is frequently invalidated.

Where to investigate:

- Check configuration time in the profile/scan.
- Check which plugins are applied and where configuration logic runs.
- Look for filesystem operations, process calls, or network access during configuration phase.
- Review `allprojects`, `subprojects`, `afterEvaluate`, and cross-project configuration callbacks.
- Check configuration cache compatibility and reasons why the cache is not used.

Improvement directions may include lazy configuration, using `tasks.register`/`configureEach`, avoiding heavy work in the configuration phase, reducing unnecessary plugins, and fixing causes of configuration cache invalidation.

### 8.2. Dependency Resolution and Network

Signs:

- First build is much slower than subsequent runs.
- Logs show downloading many artifacts or metadata files.
- CI frequently contacts remote repositories.
- Some dependencies use dynamic versions or continuously changing metadata.

Where to investigate:

- Inspect the dependency graph and number of artifacts to resolve.
- Check which repositories are queried and download times.
- Verify the dependency cache is being used properly.
- Check internal mirrors/repositories and network stability.
- Use explicit versions and dependency locking where appropriate.

Do not switch all builds to offline mode just to get nicer timings. Offline builds can fail when dependencies are missing from cache and do not represent CI environments that need to fetch new dependencies.

### 8.3. Java Compilation and Annotation Processing

Signs:

- `compileJava` or `compileTestJava` takes up most of the time.
- Small changes trigger recompilation across many source sets.
- Annotation processors generate many files or run slowly.

Where to investigate:

- Identify which source set and compile task are slow.
- Check source file count and compiler options.
- Check annotation processors, code generators, and code generation tasks.
- Verify whether incremental compilation is working.
- Check if dependency or compiler option changes break incrementality.

Do not rush to increase worker counts if the compiler is constrained by RAM or disk. Over-parallelization can increase garbage collection and I/O, making the build slower.

### 8.4. Unit Tests and Integration Tests

Signs:

- The `test` task takes up most of the time.
- A few tests have long durations or run unstably.
- Tests depend on databases, containers, HTTP services, or wait times.

Where to investigate:

- Inspect test reports and per-test/per-class durations.
- Separate unit tests from integration tests if they have different runtime requirements.
- Look for tests with sleeps, retries, long timeouts, or unnecessary network calls.
- Check setup/teardown and fixture startup cost.
- Identify which tests can safely run in parallel.

Do not delete tests or weaken assertions just to make builds faster without evaluating the risk. The goal is to reduce unnecessary cost while maintaining appropriate verification coverage.

### 8.5. Packaging, Copying, and Resource Processing Tasks

Signs:

- `jar`, `war`, `processResources`, `copy`, archive, or documentation tasks consume substantial time.
- Many large files are copied or compressed repeatedly.
- Custom tasks re-run even when inputs have not changed.

Where to investigate:

- Inspect task inputs/outputs and up-to-date status.
- Check whether an entire directory is reprocessed when only one file changes.
- Check whether filtering/transforms are applied to binary files.
- Verify tasks declare complete outputs and inputs so Gradle can skip or cache them.

### 8.6. CPU, Memory, and Disk

Signs:

- CPU stays near 100% for most of the build.
- RAM hits limits, the JVM frequently runs garbage collection, or containers hit OOM.
- Disk has high latency or many small files are created/read.
- Increasing worker counts makes durations worse.

Where to investigate:

- Observe CPU/RAM/disk during the build.
- Check heap sizes of Gradle/Maven and test workers.
- Inspect GC logs or use Java Flight Recorder/a profiler when deep CPU/memory analysis is needed.
- Check container limits and the number of CPUs visible to the JVM.
- Re-measure after changing concurrency or heap separately.

### 8.7. External Services and Network Operations

Integration tests, code generation, or release tasks may wait on external services. If a task is primarily waiting on the network, adding CPU or heap will not help. Measure service call durations, retries, timeouts, and repository/API latency.

## 9. Finding the Tasks That Actually Affect Completion Time

A task with a large duration is not necessarily the overall bottleneck. You must check whether it lies on the critical path or blocks other tasks from proceeding.

For example:

```text
compileDomain (12s) ----+
                       +--> package (8s) --> verify (4s)
compileApi (18s) -------+
```

If `compileDomain` and `compileApi` run in parallel, the longest path before `package` is 18 seconds. Reducing `compileDomain` from 12 to 6 seconds may not noticeably reduce total time if `compileApi` still takes 18 seconds. Reducing `compileApi` directly impacts the critical path.

In practice, task graphs are more complex and can involve many branches, worker processes, and resource contention. Use timelines/profiles to identify the work blocking build completion.

Prioritize using three factors:

1. Tasks on the critical path or frequently forcing other tasks to wait.
2. Tasks appearing in the scenario the team runs most often (for example, incremental builds on each code edit).
3. Tasks whose cause can be changed without reducing build reliability.

A 2-minute task that only runs in a weekly release build may be less important than a 20-second task run dozens of times per day.

## 10. Gradle Profiler and Controlled Benchmarking

Gradle Profiler is a dedicated tool for benchmarking Gradle builds. It supports running multiple iterations and scenarios to measure different types of changes, such as incremental builds after editing one file, or builds with configuration cache or build cache.

It is suitable when you need to compare a performance change with small differences and want to reduce manual measurement noise. Use a tool version compatible with Gradle, define clear scenarios, and run on the same machine/runner or machines with equivalent specs.

A good benchmark should specify:

- The command or tasks executed.
- Cache state before each iteration.
- Which files are modified between runs.
- Whether the daemon is used.
- Whether configuration cache/build cache are enabled.
- Number of warm-up runs and measured iterations.
- Reported metrics, such as median and duration distribution.

Do not take a single `clean build` run to draw conclusions about the effectiveness of configuration cache or incremental compilation. Each feature requires a scenario reflecting how it is actually used.

## 11. Designing Measurements for Gradle Caching Mechanisms

Different caches address different parts of the build. To evaluate them, design isolated measurements.

| Mechanism | What It Optimizes | Scenario to Measure |
|---|---|---|
| Gradle daemon | JVM/Gradle startup cost across runs | Compare first run vs. subsequent runs in the same environment |
| Configuration cache | Reusing build configuration results | Run same tasks multiple times, observe cache reuse and invalidation reasons |
| Build cache | Reusing task outputs from local/remote cache | Re-run build or build on another runner with matching inputs/cache keys |
| Up-to-date checking | Skipping tasks when inputs/outputs are unchanged | Re-run build without modifying sources |
| Incremental compilation | Processing only affected sources | Edit one Java file and measure the compile task |
| Dependency cache | Reducing re-downloads of existing artifacts/metadata | Compare cold dependency resolution with controlled warm resolution |

A single build can use both up-to-date checking and build cache. When a task is up-to-date, Gradle does not need to fetch outputs from the cache. When a task must run and the cache has a matching entry, outputs can be restored from the cache.

### 11.1. Testing the Configuration Cache

You can run:

```bash
./gradlew build --configuration-cache
```

On the first run, Gradle may have to configure and store the cache. On subsequent runs, if inputs and conditions match, Gradle can reuse the configuration cache. Inspect messages showing whether the cache was stored/reused and any reasons it was skipped or invalidated.

If build scripts or plugins are not yet compatible, fix the root cause instead of trying to force caching. Do not evaluate benefits from the first run alone, since that is typically the store run rather than a reuse run.

### 11.2. Testing the Build Cache

Build cache can be enabled via build configuration or command:

```bash
./gradlew build --build-cache
```

To measure effectiveness, compare truly cacheable tasks with stable inputs/outputs. If a task is not cacheable or its cache key differs due to changing inputs, caching will not help.

Do not mark a task with non-deterministic inputs/outputs as cacheable just to increase cache hits. A task must declare complete inputs and outputs and avoid depending on unmodeled external state; otherwise, the build may return incorrect stale outputs.

### 11.3. Distinguishing `clean` and Incremental

```bash
# Clean build
./gradlew clean build

# Incremental/warm build after a small change or no source changes
./gradlew build
```

`clean` deletes project outputs via the clean task. It does not necessarily clear the daemon, dependency cache, or build cache. Therefore, `clean build` can still benefit from the dependency cache or build cache. State clearly which caches are preserved when calling a measurement "cold".

## 12. Scenario-Based Maven Measurement Techniques

Maven does not share the exact same configuration cache and build cache model as Gradle core. Still, you can measure individual phases, plugin goals, and modules to locate time-consuming areas.

### 12.1. Comparing Compile and Test

```bash
# Run only up to compiling test sources
./mvnw test-compile

# Continue through the test phase
./mvnw test

# Run through the full lifecycle to verify
./mvnw verify
```

If `test-compile` is fast but `test` is slow, the time is likely spent in test execution or runtime setup. If `compile` is already slow, examine the compiler, annotation processors, and sources/modules being compiled.

### 12.2. Temporarily Isolating Test Execution During Diagnosis

Maven provides commonly used properties:

```bash
# Skip running tests, while still compiling test sources
./mvnw package -DskipTests

# Skip both compiling and running tests
./mvnw package -Dmaven.test.skip=true
```

These two commands serve diagnostic purposes or build situations where skipping tests is permitted. They are not equivalent in verification: `-DskipTests` may still compile tests; `maven.test.skip` skips both test compilation and execution. Do not use a build that skipped tests as evidence that tests passed.

### 12.3. Inspecting Plugins and Dependencies

When suspecting a plugin goal or dependency resolution, use `-X` to inspect details. You can use `dependency:tree` to examine the graph:

```bash
./mvnw dependency:tree
```

If a plugin or dependency downloads slowly, check repositories, mirrors, metadata, and network timing. Avoid changing versions or repositories at the same time as compiler/test changes, because it becomes hard to tell what caused an improvement.

## 13. Using a Profiler When Logs Are Not Enough

A build profile shows which area is slow, but sometimes you need to know which code inside a task consumes CPU or memory. In such cases you can use Java Flight Recorder (JFR), Java Mission Control, or an organization-approved profiler.

JFR can collect:

- CPU execution samples.
- Garbage collection and allocations.
- Thread states and contention.
- I/O and certain JVM events.
- Activity of the build process or test worker if recorded on the right process.

Example enabling recording for a Java process with an appropriate JVM option:

```text
-XX:StartFlightRecording=filename=build.jfr,settings=profile,dumponexit=true
```

Pass the option to the right JVM. The Gradle daemon, worker processes, and test JVMs may be separate processes; attaching the option to a JVM not running the target task will fail to capture the desired data. Maven also runs in its own JVM and may launch forked test processes.

Do not start with deep profiling before identifying which task or phase is notable. Profiling adds overhead and generates large data; use it after profiles/logs have narrowed the scope.

## 14. From Measurements to Root-Cause Hypotheses

Once you have metrics, write a testable hypothesis. For example:

| Observation | Hypothesis | Next Verification Check |
|---|---|---|
| Configuration takes most of the time | Plugins or root project logic perform too much configuration | Inspect build scan/profile and check configuration cache |
| `compileJava` is slow after every edit | Incremental compilation is broken or annotation processors re-run | Check compiler logs, task inputs, and processors |
| `test` consumes substantial time | A few tests are slow or external service setup takes long | Check test reports, separate unit/integration tests, and measure tests individually |
| First CI build is slow, subsequent ones are fast | Dependency cache or daemon is cold | Compare cold/warm runs and cache hits/misses |
| Many tasks wait before a final task | Final task or critical-path dependency is blocking | Inspect timeline and task dependency relationships |
| Adding workers makes build slower | CPU/RAM/disk contention or non-thread-safe tasks | Measure CPU, memory, GC, and test with different concurrency |
| Maven is slow only in one module | Plugin goal or dependency specific to that module | Inspect reactor summary, timestamps, and dependency tree |

A good hypothesis states what will change if it holds true. For example: "If database tests are the bottleneck, running unit tests separately will drastically reduce duration; test reports will show integration tests having long durations." This is far more concrete than saying "maybe Gradle is slow."

## 15. Testing Optimizations One Change at a Time

Once the bottleneck is identified, make one small change and re-measure.

1. Save the baseline, command, and conditions.
2. State the root-cause hypothesis.
3. Change one primary factor, such as enabling configuration cache or fixing a non-incremental task.
4. Run the exact same scenario under the same conditions.
5. Compare median, variance, critical path, and correctness.
6. Keep the change if the benefit is meaningful and reliability is preserved; otherwise revert or test another hypothesis.

For example, if `processResources` re-runs every time because inputs/outputs are not declared properly, fix the task to model inputs/outputs. Then verify the `UP-TO-DATE` status on the next run and re-measure the incremental build. Do not measure only `clean build`, because the defect lies in skipping work when inputs are unchanged.

If tests are the bottleneck, inspect which tests are slow and why. Separating integration tests can help developers run unit tests faster, while CI still runs integration tests per policy. Separating tests does not mean dropping verification.

## 16. Metrics to Record in a Performance Report

A simple yet useful report should include:

| Field | Contents |
|---|---|
| Measurement target | Incremental build, clean build, test, verify, or release |
| Source revision | Git commit and working tree state |
| Build command | Full command, tasks/phases, and properties |
| Build tool | Gradle/Maven Wrapper version and relevant plugins |
| JVM/toolchain | Vendor, version, heap, toolchain, and compiler release |
| Cache state | Daemon, configuration cache, build cache, dependency cache |
| Environment | OS, CPU, RAM, container limits, disk, and network |
| Wall-clock | Elapsed time from start to finish |
| Notable tasks/phases | Duration, status, position on critical path |
| Resources | CPU, memory, GC, disk/network as needed |
| Outcome | Test pass/fail, artifacts produced, errors or warnings |
| Notes | Environment differences, cache warm-up, background activity |

Save profiles, Build Scan links, or logs sanitized for sensitive information. Reports help the team compare over time and spot when a build change degrades performance.

## 17. Common Mistakes When Measuring Builds

- **Running once and drawing conclusions.** A single run can be skewed by network, CPU, or caches.
- **Comparing a cold build to a warm build.** The two scenarios have different conditions and goals.
- **Failing to record JDK, Wrapper, or plugin versions.** Environmental differences can alter results.
- **Looking only at total time.** You cannot tell whether configuration, dependencies, compilation, or tests are responsible.
- **Looking only at the longest task.** That task may run in parallel and not sit on the critical path.
- **Summing task durations to infer wall-clock time.** Tasks can overlap.
- **Using `--dry-run` for timing.** It does not execute tasks, so it does not reflect real build time.
- **Using debug logs for every benchmark.** Verbose logging adds overhead and distorts results.
- **Deleting global caches without a plan.** This affects other projects and creates unrepresentative cold scenarios.
- **Enabling parallelism before measuring.** Concurrency can cause resource contention or expose non-thread-safe plugins.
- **Disabling tests to report faster builds.** The build is faster but no longer provides the same level of verification.
- **Changing multiple factors simultaneously.** You cannot tell which change produced the result.
- **Optimizing before forming a hypothesis.** You may waste effort on an area that does not affect real wait time.

## 18. Practical Example: Investigating a Long Gradle Build

Suppose `./gradlew build` takes about 4 minutes on a development machine. The team follows these steps:

**Step 1: establish a baseline.** Run the same commit, Wrapper/JDK, and command multiple times. Record a median around 235 seconds for warm builds.

**Step 2: generate a profile.** Run `./gradlew build --profile`, open the HTML report, and observe that `test` dominates duration while configuration takes only a small fraction.

**Step 3: inspect test reports.** A group of integration tests starts a database container per test class. Most of the time is spent in setup and teardown rather than assertions.

**Step 4: form a hypothesis.** If sharing a fixture/container across the test group reduces startup time while still isolating data, test runtime will decrease.

**Step 5: make the change and re-measure.** The team adjusts the test fixture, re-runs the same scenario, and checks test results. The median drops to 170 seconds, and all tests still execute and pass.

**Step 6: verify in CI.** Run the pipeline on an equivalent runner, re-check test reports, and measure multiple times. Only after confirming stable results is the change kept.

This example illustrates the reasoning process, not a guarantee that optimizing test fixtures always yields a specific improvement. Results depend on the project and environment.

## 19. Practical Example: A Slow Maven Reactor

Suppose a Maven reactor has `domain`, `persistence`, `api`, and `application`. `./mvnw verify` takes 6 minutes.

Workflow:

1. Record Maven Wrapper, JDK, commit, and command.
2. Use `time ./mvnw verify` or `Measure-Command` to get wall-clock time.
3. Inspect the reactor summary and total time at the end of the log.
4. Run `./mvnw -pl application -am verify` to isolate the application project and its reactor dependencies.
5. Enable timestamps/debug when needed to identify slow plugin goals.
6. Inspect Surefire/Failsafe test reports to find long-running tests.
7. If the build has independent modules, try `-T 1C` after confirming plugins are thread-safe and resources are sufficient.
8. Compare multiple runs under the same conditions and verify test results.

If `application` depends on all modules, building it alone may still pull in many projects. Do not compare `-pl application -am` duration directly against the full reactor without clearly noting the work scope.

## 20. Build Performance Measurement and Optimization Workflow

You can follow this sequence for a new project or a slow build:

1. **Identify the experience to improve.** For example, developer incremental build, CI verify, or release packaging.
2. **Lock down the baseline.** Same source, build tool, JDK, command, and cache state; run multiple times.
3. **Break down total time.** Use wall-clock and appropriate profiles/scans or logs.
4. **Identify the bottleneck.** Classify into configuration, dependency resolution, compilation, tests, packaging, I/O, or external services.
5. **Inspect the critical path.** Determine what actually prevents the build from completing.
6. **Write a testable hypothesis.** State the cause and expected outcome if the hypothesis holds.
7. **Try one change.** Keep all other factors constant.
8. **Re-measure the same scenario.** Compare median, variance, resources, and task graph.
9. **Verify correctness.** Tests, artifacts, and the dependency graph must remain valid.
10. **Save results.** Record changes, before/after metrics, and benchmark conditions for future comparison.

## 21. Practice Exercise

A Gradle build shows the following times during a warm build:

| Phase/task | Observed Duration |
|---|---:|
| Configuration | 35 seconds |
| `compileJava` | 22 seconds |
| `compileTestJava` | 8 seconds |
| `test` | 95 seconds |
| `jar` | 6 seconds |
| Other tasks | 14 seconds |
| Total build wall-clock | 128 seconds |

Analyze:

1. Why can the sum of individual item times exceed wall-clock time?
2. Which task is worth investigating first if the goal is to reduce daily build time?
3. Which report should be opened to find slow tests inside the `test` task?
4. If configuration takes 35 seconds, which tool should be used to examine configuration causes?
5. If `compileJava` is only slow after a clean build, what measurement should be performed to evaluate incremental compilation?
6. Why must daemon, configuration cache, build cache, and dependency cache be explicitly documented?
7. What questions can `--dry-run` answer, and what questions can it not answer?
8. If comparing two configuration changes, which inputs must be kept stable?
9. If increasing worker counts makes the build slower, which system resources should be observed?
10. How do you confirm an optimization does not reduce the verification level of the build?

You can practice on a small Java project: run `./gradlew build --profile`, inspect the report, re-run with the same sources, then edit one file and measure an incremental build. With Maven, compare `./mvnw test-compile`, `./mvnw test`, and `./mvnw verify` while recording wall-clock time and checking the reactor summary.

## 22. Principles for Maintaining Build Performance

- Measure the actual scenario users or CI run.
- Save baselines and benchmark conditions so results are comparable.
- Separate cold builds, warm builds, clean builds, and incremental builds.
- Use profiles/scans/logs to locate slow areas before making changes.
- Examine task timelines and the critical path, not just the task with the largest duration.
- Distinguish configuration, dependency resolution, compilation, tests, and packaging.
- Use caches appropriately and ensure task inputs/outputs are fully declared.
- Increase parallelism only after checking plugins, dependencies, and resource limits.
- Use a deep profiler once logs and profiles have narrowed the scope.
- Test one change at a time and re-measure using the same scenario.
- Keep tests and correctness checks in the workflow.
- Record measurements, root causes, and outcomes to detect regressions later.

Build optimization starts with understanding where time is being spent. With a reliable baseline, clear timeline, and task graph, a team can focus on the true bottleneck, test controlled changes, and confirm effectiveness with data rather than guesswork.
