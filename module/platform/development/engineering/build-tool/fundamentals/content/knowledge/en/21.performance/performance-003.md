# Cold Builds, Warm Builds, and Fair Comparison Conditions

When evaluating Gradle performance, a common question is: "How long does the build take?". A time figure is meaningful only when you know what state the build started from. A first run on a new machine, a build after dependencies are downloaded, a build with no modified files, and a build restoring outputs from the build cache are completely different situations.

A **cold build** generally refers to a run when one or more cache/state layers have not been warmed up. A **warm build** generally refers to a run after the daemon, dependencies, configuration, or outputs have been used previously. These two terms do not have a single universal definition for every benchmark. Therefore, describe the exact initial state rather than merely labeling runs "cold" or "warm".

A fair measurement must answer: which part of the build is being measured, which caches are preserved, which caches are cleared or invalidated, which tasks actually ran, and whether runs share the same conditions. Otherwise, a team might falsely conclude that a change sped up the build when only the cache state or environment differed.

## 1. Why Distinguish Cold Builds and Warm Builds?

A Gradle build has many sources of cost:

- Starting the JVM and Gradle daemon.
- Loading classes, initializing plugins, and performing JIT compilation.
- Reading settings/build scripts, building the project model, and creating the task graph.
- Resolving dependencies, downloading metadata and artifacts from repositories.
- Checking input/output snapshots and task history.
- Executing tasks such as compilation, testing, code generation, and packaging.
- Reading/writing files on storage.
- Restoring outputs from local or remote build caches.
- Running external processes, accessing the network, or interacting with services.

The first run may pay the cost for many of these steps at once. The second run can leverage a live daemon, downloaded dependencies, a stored configuration cache, existing outputs, and a warm OS filesystem cache. Comparing only two total duration numbers makes it impossible to know what caused the difference.

For example, a project's first run takes 90 seconds and its second run takes 8 seconds. From those two numbers alone, you cannot conclude that Gradle optimized compilation to be 82 seconds faster. The first run may have downloaded dependencies, started the daemon, compiled everything, and run tests; on the second run, tasks were `UP-TO-DATE` and Gradle only checked status.

## 2. "Cold" and "Warm" Have Multiple Independent Dimensions

There is no single switch that turns an entire build cold or warm. Each state layer must be considered separately.

| State Layer | Cold Usually Means | Warm Usually Means |
|---|---|---|
| Gradle daemon/JVM | Daemon is not running or a new process must start. | Daemon is running, JVM has loaded classes and may be partially JIT-compiled. |
| Dependency cache | Dependency metadata/artifacts are not in Gradle User Home. | Dependencies were resolved/downloaded and remain cached. |
| Project task outputs | Outputs do not exist or were deleted. | Outputs from a previous build still exist. |
| Task history | Workspace lacks matching execution history. | Gradle has snapshots/history to compare inputs/outputs. |
| Configuration cache | No matching entry exists for the current build/configuration. | A matching entry can be reused. |
| Build cache | No matching cache entry exists or cache is disabled. | Local/remote cache has matching outputs to restore. |
| OS filesystem/page cache | File data may not reside in memory cache. | Recently read files may remain in the OS page cache. |
| Repository/network | Metadata and artifacts must be fetched over the network. | Local caches or mirrors reduce network access. |

A single run can be cold in one layer and warm in another. For instance, `clean build` can delete project outputs while still preserving the dependency cache, daemon, and configuration cache. That is a "rebuild from clean outputs with a warm dependency cache", not a completely cold build.

When reporting benchmarks, describe the state of each important layer instead of applying a single blanket label.

## 3. Distinguishing Gradle's Cache Types

The mechanisms below are often grouped together as "the Gradle cache", yet they hold different data and affect build times in different ways.

### 3.1. Dependency Cache

Gradle stores resolved metadata and artifacts in Gradle User Home, typically `~/.gradle/caches` on Unix-like systems or the `.gradle` directory in the user profile on Windows.

The dependency cache avoids re-downloading JARs/POMs/module metadata on every build. If the cache remains valid, Gradle can resolve dependencies faster and reduce repository queries.

`clean` does not delete the dependency cache. Therefore:

```bash
./gradlew clean build
```

typically still uses previously downloaded dependencies. This command does not measure dependency download time on an uncached machine.

`--refresh-dependencies` tells Gradle to refresh dependency metadata/cache according to resolution rules. It is not equivalent to a completely fresh Gradle User Home and should not be used as the standard way to create all kinds of cold builds.

### 3.2. Task Outputs and Task History

Task outputs typically reside in each project's `build/` directory. Gradle uses input/output snapshots and execution history to determine whether a task can be `UP-TO-DATE` or must re-run.

The `clean` task normally deletes the project's build directory. It does not delete all of Gradle User Home, does not delete the dependency cache, and does not necessarily clear project-local state such as the configuration cache inside `.gradle`.

After `clean`, tasks that produce outputs must run again or restore outputs from the build cache if the task is cacheable and a matching cache entry exists. Therefore, enabling the build cache while benchmarking `clean build` can produce `FROM-CACHE` outcomes instead of executing the compiler/task actions.

### 3.3. Configuration Cache

The configuration cache stores build configuration results so Gradle can skip or substantially reduce re-running the configuration phase on matching runs.

First use:

```bash
./gradlew build --configuration-cache
```

Gradle may create a configuration cache entry. Subsequent runs with compatible build logic, task requests, and configuration inputs can reuse that entry:

```bash
./gradlew build --configuration-cache
```

If build scripts, plugins, or configuration inputs change, the entry can be invalidated and Gradle must re-configure. If the build is not yet compatible with the configuration cache, Gradle may report problems and fail to reuse it as expected.

The configuration cache is not the build cache. It stores matching configuration/task graph state, and does not replace outputs of compile/test tasks.

### 3.4. Build Cache

The build cache stores outputs of cacheable tasks keyed by a cache key computed from implementation and declared inputs. If the key matches, Gradle can restore outputs instead of executing task actions.

The build cache can be local or remote. The local build cache is typically stored in Gradle User Home; a remote build cache can share outputs across machines or CI jobs.

A task reporting `FROM-CACHE` means outputs were restored from cache. This differs from `UP-TO-DATE`, where existing local outputs are already valid and Gradle needs no action.

### 3.5. Daemon and JVM Warm-Up

The Gradle daemon is a background process reusable across builds. The daemon avoids JVM startup costs and retains some process state. The JVM can also optimize code via JIT compilation after hot code paths execute repeatedly.

The first build after daemon startup typically incurs startup, class loading, and plugin initialization costs. Subsequent runs can be faster even when the task graph and outputs do not change.

### 3.6. OS Filesystem Cache

The operating system can retain recently read file contents in a memory cache. When a build re-reads the same sources, JARs, or metadata, read operations can be faster because physical storage access is avoided.

The OS page cache is outside Gradle's direct management. Methods for clearing it vary by OS, often require administrative privileges, and can affect other processes. In routine benchmarks, treat this as an environmental factor and keep run conditions consistent rather than arbitrarily purging the page cache before each run.

## 4. Build Scenarios That Should Be Measured Separately

A useful benchmark usually includes multiple scenarios rather than a single aggregate number.

| Scenario | Initial State | Question Answered |
|---|---|---|
| First build on a fresh environment | Fresh workspace and Gradle User Home, new daemon, uncached dependencies. | How long must a new user/CI wait for the very first build? |
| Clean build with warm dependency cache | Build outputs deleted; dependency cache present. | What is the full compile/test/package cost excluding initial dependency downloads? |
| Warm no-change build | Outputs intact, task history and daemon present; no inputs modified. | How long does the build take to check status and finish when all tasks are up-to-date? |
| Warm incremental build | Build already ran; one specific input changes. | Which tasks run after a small change and how long does it take? |
| Build cache restore | Local outputs absent, but matching cache entries exist. | How much time can local/remote caching save? |
| Configuration cache reuse | Matching configuration entry already created. | How much configuration phase cost can be saved? |
| Cold daemon, warm dependencies | Fresh daemon, but dependency cache remains. | What is the JVM/Gradle startup cost in an environment with cached dependencies? |

Do not merge these scenarios into a single "build time". They represent different experiences: fresh CI, cached CI, repeated developer builds, editing a single file, or building in a different workspace.

## 5. First Build on a Fresh Environment Scenario

This scenario simulates a fresh machine or CI runner lacking a Gradle User Home cache.

State to describe:

- Workspace is freshly checked out or lacks prior project build state.
- Gradle User Home is a new directory with no prior dependency cache or local build cache.
- No daemon is running.
- No configuration cache entry exists.
- No project outputs from prior runs exist.
- Repositories/network and access permissions match the real environment.

In PowerShell, you can use a dedicated Gradle User Home for the experiment:

```powershell
$env:GRADLE_USER_HOME = "$env:TEMP\gradle-home-cold-01"
.\gradlew.bat build --no-build-cache --no-configuration-cache
```

Each cold dependency measurement should use a fresh Gradle User Home or an environment reset under a controlled procedure. Reusing the same directory after the first run means subsequent runs are no longer cold dependency runs.

This scenario includes time to download the Gradle distribution if the wrapper distribution is absent, resolve plugins and dependencies, start the JVM, configure the build, and execute tasks. If the goal is to measure a user's first-build experience, keeping these costs makes sense. If the goal is only to measure compilation speed, a different scenario is needed so network/startup costs are not mixed into the measurement.

Do not delete a user's real Gradle User Home to run experiments. Using a separate test directory preserves personal caches and avoids affecting other projects.

## 6. Clean Build with Warm Dependency Cache

This scenario is commonly used to measure full project execution cost when dependencies are already available.

Example:

```bash
./gradlew clean build --no-build-cache --no-configuration-cache
```

This command:

- Deletes build directory outputs via the `clean` task.
- Keeps the dependency cache in Gradle User Home.
- Disables the build cache so cacheable tasks must regenerate outputs in this run.
- Disables the configuration cache so configuration phase results are not reused.
- May still use an active daemon unless the environment is reset separately.

This is not a completely cold build. It is a clean execution measurement with a warm dependency cache and configuration cache disabled.

If you want to measure a clean build with configuration cache reuse, generate the entry first and re-run under the same conditions. Note explicitly that the measurement reuses the configuration cache.

Note: `clean` is normally a task in the task graph. Do not manually delete the `build/` directory while Gradle is running or while other build processes share the workspace.

## 7. Warm No-Change Build

A warm no-change build simulates a developer re-running the same command after a successful build with no input changes.

Example:

```bash
./gradlew build --configuration-cache --build-cache
./gradlew build --configuration-cache --build-cache
```

The first run may configure the build, fetch missing dependencies, execute tasks, and store the configuration cache. The second run can reuse the configuration cache; many tasks with valid outputs will be marked `UP-TO-DATE`.

This scenario measures the cost of a repeated build with no changes. It is useful for evaluating the developer experience of repeated builds, but does not represent full compile/test times.

When reading results, inspect task outcomes:

- `UP-TO-DATE`: task did not need to re-run because current outputs remain valid.
- `FROM-CACHE`: outputs were restored from the build cache.
- `SUCCESS`: task action executed successfully.
- `NO-SOURCE`: task had no matching sources to process.
- `SKIPPED`: task was skipped due to a condition.

If a warm build is fast because most tasks are `UP-TO-DATE`, that is a valid result for a no-change scenario. Do not interpret it as faster compilation if the compiler did not actually run.

## 8. Warm Incremental Build After a Small Change

This is often the most meaningful scenario for the daily development loop. Workflow:

1. Run an initial build to produce outputs and task history.
2. Modify one specific defined input, such as one Java file or resource.
3. Re-run the same task request.
4. Record which tasks ran, which were `UP-TO-DATE`, and overall time.

Example:

```bash
./gradlew test
```

After editing a Java file, run:

```bash
./gradlew test --info
```

Results may include affected compile tasks executing, unaffected tasks remaining `UP-TO-DATE`, and test tasks re-running per the dependency/output model. The Gradle compiler can perform incremental compilation if supported by the task/compiler and conditions match.

Do not modify multiple unrelated files in the same incremental benchmark if you want to understand the impact of a single change. Also control the exact modification so each measurement starts from the same baseline.

## 9. Build Cache Restore Is a Separate Scenario

The build cache can restore outputs when tasks cannot use local outputs yet a matching cache entry exists. This is common in CI when fresh runners are provisioned with a shared remote cache.

To measure cache restore:

- Use the same source revision and same task inputs that created the prior cache entry.
- Delete local outputs or use a fresh workspace.
- Keep the remote/local build cache configured and accessible.
- Enable the build cache.
- Observe `FROM-CACHE` task outcomes.

An example command might be:

```bash
./gradlew build --build-cache --no-configuration-cache
```

This command only enables the build cache; to reliably measure cache restore, prepare an appropriate workspace and cache state. If local outputs still exist and are valid, tasks may report `UP-TO-DATE` instead of `FROM-CACHE`.

Do not call a cache restore result a "warm no-op build". A no-op build retains local outputs; cache restore reconstructs outputs from cache entries. The two situations can have very different durations and I/O costs.

## 10. Measuring Configuration Cache and Task Execution Separately

The configuration cache reduces configuration cost. It can have a major impact on large builds with many projects/plugins and task registrations, especially when task execution itself is short.

To measure configuration cache:

1. Choose the same task request and same build revision.
2. Run first with `--configuration-cache` to create the entry.
3. Re-run the same request and same configuration inputs.
4. Confirm logs indicate the configuration cache was reused.
5. Compare against a run using `--no-configuration-cache` with other cache conditions controlled.

You cannot determine how much configuration cache helps from the first run enabling it, because the first run pays the cost of storing the cache entry. Separate the store run from the reuse run.

Similarly, when measuring the build cache, separate the run that populates the cache entry (tasks execute and store outputs) from the run that fetches outputs from cache. Measuring one store and one hit and averaging them hides the behavior of each case.

## 11. `clean`, `--rerun-tasks`, `--no-build-cache`, and `--refresh-dependencies` Are Not the Same

The following commands/options are often used interchangeably when trying to "make a build cold", yet they change different states.

| Command/Option | Primary Effect | What Does It Not Do? |
|---|---|---|
| `clean` | Deletes build outputs covered by the `clean` task. | Does not delete the dependency cache, Gradle daemon, configuration cache, or entire build cache. |
| `--rerun-tasks` | Forces tasks in the graph to re-execute instead of relying on up-to-date state. | Does not clear the dependency cache or create a fresh Gradle User Home. |
| `--no-build-cache` | Disables reading/writing the build cache for that run. | Does not disable up-to-date checking or the configuration cache. |
| `--no-configuration-cache` | Does not use the configuration cache for that run. | Does not disable the dependency cache, build cache, or task up-to-date checking. |
| `--refresh-dependencies` | Requests refreshing dependency metadata/artifact cache per Gradle rules. | Does not wipe all caches and does not guarantee every artifact is re-downloaded. |
| `--stop` | Stops Gradle daemons matching the invoked Gradle version. | Does not delete the dependency cache, task outputs, or cache files. |
| `--no-daemon` | Requests not using a persistent daemon; Gradle may still launch a single-use daemon to satisfy JVM settings. | Does not guarantee skipping all JVM startup costs or making dependency/task caches cold. |

For example, `clean --no-build-cache` is one way to ensure task outputs are regenerated rather than fetched from the build cache. It can still use the dependency cache and an active daemon.

`--rerun-tasks` is useful when forcing tasks to re-run for investigation. However, if tasks have side effects or large durations, do not use it as a warm no-change benchmark since it deliberately discards up-to-date checking benefits.

## 12. Conditions for a Fair Comparison Between Two Changes

When comparing two code branches, two Gradle versions, two plugins, or two build configurations, control the variables that can affect duration.

### 12.1. Same Hardware and Environment

- Same machine or same runner class with equivalent CPU, RAM, and storage.
- Same OS, filesystem, and power mode.
- No other heavy CPU/disk/network workloads running concurrently.
- Same JDK distribution and version for the relevant daemon/compiler/runtime.
- Same Gradle Wrapper version, unless the Gradle version itself is the variable under test.
- Same JVM args, heap size, worker count, and parallel execution settings.

If the goal is to compare Gradle versions, hold all other conditions constant and change only the Gradle Wrapper version. If the goal is to compare `--parallel`, do not simultaneously change heap, daemon, test suite, or cache policies.

### 12.2. Same Source and Task Request

- Use the same commit or identical source tree contents.
- Use the same task request, such as `build`, `test`, or `:app:assemble`.
- Use the same project properties, environment variables, and build parameters.
- Use the same test filters, test data, and external services.
- Use the same dependency lock state and repositories/mirrors when measuring task execution.
- Do not allow one branch to have extra generated files or outputs left over from a prior build.

### 12.3. Same Cache State

Before measuring, explicitly define whether each cache is kept or reset:

- Gradle daemon: reused or fresh process?
- Dependency cache: warm or fresh Gradle User Home?
- Task outputs/history: preserved or clean workspace?
- Configuration cache: entry reused or disabled/invalidated?
- Build cache: disabled, local hit, or remote hit?
- OS filesystem cache: uncontrolled or controlled by a specific procedure?

Do not compare run A with a warm dependency cache against run B that has to download dependencies over the network. That is not a fair measurement of build logic speed.

### 12.4. Same Network and Repository Conditions

If the benchmark includes dependency resolution, control repository endpoints, mirrors, proxies, DNS, and network speed. A throttled artifact download or temporary repository slowdown can skew results.

If the benchmark is not meant to measure networking, pre-populate the dependency cache and use the same warm cache state for both cases. Avoid unlocked dynamic versions or changing modules if they could resolve to different metadata across runs.

## 13. Warm-Up, Run Counts, and Aggregating Results

A single measurement is insufficient for conclusions. Build times fluctuate due to JIT, GC, filesystem, scheduler, antivirus, network, or background load.

A warm build measurement procedure might include:

1. Prepare the workspace and cache state for the scenario.
2. Run one or more warm-up iterations excluded from results.
3. Run multiple iterations with the same task request and unchanged inputs.
4. Record wall-clock time and task outcomes for each iteration.
5. Compute the median and record min/max or percentiles if sample size is large enough.
6. Repeat for the other configuration under the same conditions.

The median is usually less distorted by a single anomalous run than the arithmetic mean. Still, do not report only the median if runs fluctuate wildly; report the spread and investigate the cause.

For cold builds, each iteration must be reset to the same cold state. Resetting only before the first iteration turns subsequent iterations into warm runs. You can use a separate workspace/Gradle User Home per measurement, or use a controlled reset procedure and state clearly whether reset cost is included in timing.

## 14. What to Measure Beyond Total Duration

Wall-clock time is the key metric for users, but it alone cannot explain causes.

| Metric | What Does It Show? |
|---|---|
| Total wall-clock time | Time from invoking the command until Gradle exits. |
| Configuration time | Cost of settings/build scripts/plugin configuration. |
| Task execution time | Time spent executing task actions. |
| Critical path | Chain of dependent tasks determining overall completion time. |
| Task outcomes | Which tasks were `SUCCESS`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED`. |
| CPU utilization | Whether the build is CPU-bound or spending significant time waiting. |
| Memory/GC | Heap pressure, garbage collection, and risk of running out of RAM. |
| Disk I/O | Cost of reading/writing sources, JARs, and outputs. |
| Network traffic | Dependency downloads or external service interactions. |

If total time drops while task execution time stays constant, the improvement may come from the configuration cache, daemon warm-up, or dependency resolution. If task execution time drops, check which tasks changed outcomes or ran faster.

## 15. Gradle Performance Measurement Tools

### 15.1. Gradle `--profile`

Gradle can generate a profile report:

```bash
./gradlew build --profile
```

Reports are typically created in `build/reports/profile/`. They provide information on configuration time, tasks, and certain build operations. Profiling carries overhead and should not be used as the sole baseline timing for ultra-short benchmarks; use the same options for both sides of a comparison.

### 15.2. `--info` and `--debug`

`--info` is useful for inspecting task outcomes and certain cache/up-to-date details. `--debug` generates very large logs and can noticeably alter measured times. Use verbose logging for diagnosis, and run primary timing measurements with consistent, minimal logging.

### 15.3. Gradle Profiler

Gradle Profiler is a dedicated tool for benchmarking Gradle builds. It supports defining scenarios, warm-ups, iterations, and source-change mutations to simulate real builds. It is suitable when repeatedly comparing configuration cache, incremental builds, build cache, or build logic changes.

When using Gradle Profiler, read the scenario configuration and verify exactly how it prepares the workspace and caches. Do not assume every default scenario simulates the exact same cold/warm state.

### 15.4. Build Scans

Build scans can provide detailed task, configuration, cache, and environment analysis. When using them, follow your organization's security policy because build scans may transmit build data to a configured scan service. Do not expose secrets, tokens, or sensitive data in logs/build scans.

## 16. A Reproducible Benchmark Plan

Suppose a team wants to compare two versions of a convention plugin, aiming to understand the impact on developer experience.

You can design the following scenarios:

| Scenario | Preparation | Measurement Command | What to Record |
|---|---|---|---|
| First build | Fresh workspace, fresh Gradle User Home. | `./gradlew build --no-build-cache --no-configuration-cache` | Total time, dependency downloads, task outcomes. |
| Clean execution | Warm dependency cache, clean outputs, build cache/configuration cache off. | `./gradlew clean build --no-build-cache --no-configuration-cache` | Compile/test/package execution time. |
| Warm no-change | Build succeeded previously, no input changes. | `./gradlew build --configuration-cache --build-cache` | Configuration cache reuse, count of up-to-date tasks. |
| Incremental source edit | Baseline build generated outputs; edit one specific source file. | `./gradlew test --info` | Invalidated tasks, compile/test time. |
| Remote cache restore | Fresh workspace, remote cache already holds outputs for the same inputs. | `./gradlew build --build-cache` | Count of `FROM-CACHE` tasks, cache download time. |

For each scenario, run an appropriate number of iterations and document warm-up runs. For first builds, use a fresh Gradle User Home per iteration. For warm no-change, do not run `clean` between iterations as doing so changes the scenario.

## 17. Example of Reading Benchmark Results

Suppose two configurations A and B produce illustrative results:

| Scenario | Config A | Config B | Observations |
|---|---:|---:|---|
| First build, cold dependency cache | 120 s | 118 s | Small difference; dependency/network download may dominate. |
| Clean execution, warm dependency cache | 72 s | 61 s | Likely improvement in task execution or graph. Inspect profile. |
| Warm no-change | 9 s | 4 s | Confirm configuration cache/task outcomes; most tasks may be up-to-date. |
| Incremental source edit | 18 s | 13 s | Check invalidated task graph and compiler/test execution. |
| Remote cache restore | 14 s | 8 s | Check count of `FROM-CACHE` tasks and output download cost. |

These figures only illustrate how to analyze results, not actual benchmark data. Do not conclude B is faster in every situation just because B has a lower number in one scenario. If users mostly work with warm incremental builds, that scenario should carry higher weight than first builds; if ephemeral CI runners are spun up constantly, cold/remote-cache scenarios become more important.

When differences appear, check:

- Which tasks executed in A but were up-to-date or from-cache in B?
- Were any tasks dropped from the graph or tests skipped?
- Did config B alter output, coverage, or test behavior?
- Is the dependency graph identical?
- Was the configuration cache reused in both?
- Were there differences in network, daemon, JDK, or machine load?

Performance is meaningful only if the build still performs the same work and produces the same artifacts and verification quality.

## 18. Common Unfair Comparisons

### 18.1. Comparing First Run with Second Run

The first run may have to download dependencies and start the daemon; the second uses caches. The difference cannot be attributed solely to code changes.

### 18.2. Running `clean` on Only One Side

One side must recompile/repackage while the other has `UP-TO-DATE` outputs. Measurements do not share the same initial state.

### 18.3. Enabling Build Cache on Only One Side

One configuration can restore outputs from cache while the other executes tasks. That benchmarks cache policy, not pure task execution speed.

### 18.4. Enabling Configuration Cache on Only One Side

Differences may come from reusing the configuration phase. When comparing plugin implementations, decide whether you want to include configuration cache effects and keep conditions consistent.

### 18.5. Running Two Benchmarks Concurrently on the Same Machine

The two builds compete for CPU, disk, RAM, daemon, and network. Each side's duration no longer reflects standalone performance. Run sequentially or on separate equivalent runners.

### 18.6. Changing Multiple Factors at Once

For example, changing Gradle version, JDK, worker count, parallel mode, and heap size in one experiment. When results change, you cannot determine which factor caused the effect. Change one variable at a time or design a deliberate factorial experiment.

### 18.7. Using `--debug` on One Side Only

Debug logging incurs heavy overhead and I/O. Differing logging levels skew benchmarks. Use the same logging level and measurement tools across cases.

### 18.8. Forgetting to Check Task Outcomes

A build might be faster because tests did not run, source sets were empty, tasks were skipped by `onlyIf`, or the task graph lacked dependencies. Always confirm both builds performed the same work.

## 19. How to Report Results So Others Can Verify Them

A benchmark report should record:

- Measurement goal: first build, clean execution, warm no-change, incremental, or cache restore.
- Commit/source revision and task request.
- Gradle Wrapper version, JDK version, and OS.
- CPU, RAM, storage, and runner type.
- JVM args, parallel/worker settings, and important environment variables.
- State of daemon, dependency cache, task outputs, configuration cache, build cache, and network.
- How state was prepared/reset before each iteration.
- Number of warm-up and measured runs.
- Individual iteration results, median, and spread.
- Task outcomes, configuration/task execution times, and graph changes.
- Uncontrolled differences or limitations.

Example reporting table template:

| Field | Value |
|---|---|
| Scenario | Warm incremental build |
| Revision | `abc1234` |
| Task request | `test` |
| Gradle/JDK | `Gradle 8.x / JDK 21` |
| Daemon | Reused |
| Dependency cache | Warm |
| Task outputs | Baseline generated |
| Configuration cache | Reused |
| Build cache | Disabled |
| Input change | One Java file in `:service` |
| Iterations | 10 (2 warm-up, 8 measured) |
| Result | Median and range of the 8 measured runs |
| Task outcomes | `compileJava`: SUCCESS; unrelated tasks: UP-TO-DATE; ... |

Values in the table are placeholders for real data, not mandatory defaults. Do not simply report "warm build: 5 seconds" without stating which tasks ran, which caches were used, and whether inputs changed.

## 20. Guidelines for Choosing Scenarios by Goal

You do not always need to measure every build type. Choose scenarios matching the experience you need to improve:

- **New developer machine:** first build with a fresh Gradle User Home and cold dependency cache.
- **Ephemeral CI runner:** clean execution with dependency cache/mirror or remote build cache per actual CI configuration.
- **Developer re-running a build with no edits:** warm no-change with daemon and configuration cache reused.
- **Developer editing one file and running tests:** warm incremental build with controlled input changes.
- **CI sharing outputs across runners:** remote build cache restore.
- **Build with many projects and plugins:** configuration cache store/reuse and configuration time.
- **Heavy compile/test workloads:** clean execution and task execution profiles.

When optimizing, prioritize scenarios representing how the build is used most frequently and where business impact is highest. A major improvement in first builds may not help developers if the incremental loop is the main cost; conversely, optimizing warm no-ops helps little if CI always runs in fresh workspaces without caches.

## 21. Principles to Remember

- "Cold" and "warm" describe state; always specify which caches/processes are cold or warm.
- `clean` deletes build outputs within the clean task's scope, not the dependency cache or all Gradle caches.
- `--no-build-cache`, `--no-configuration-cache`, `--rerun-tasks`, `--refresh-dependencies`, and `--no-daemon` affect different mechanisms.
- Warm no-change builds typically measure status/configuration check overhead; they do not measure full compile/test if tasks are `UP-TO-DATE`.
- Warm incremental builds must start from the same baseline with controlled input changes.
- Build cache restore (`FROM-CACHE`) differs from up-to-date local outputs (`UP-TO-DATE`).
- Configuration cache, dependency cache, build cache, task history, and OS filesystem cache are not a single cache.
- Fair comparisons require matching source, task request, JDK, Gradle, machine, network, and cache states.
- Run multiple iterations, separate warm-ups from measured runs, and report medians with spread.
- Always inspect task outcomes to ensure builds perform the same work.
- Never sacrifice test or artifact correctness for lower build times.

Cold builds and warm builds represent different usage states. Meaningful Gradle benchmarking requires defining the state of the daemon, dependency cache, task outputs, configuration cache, build cache, and filesystem/network environment before running. Then choose appropriate scenarios, hold remaining conditions constant, measure multiple times, and check task outcomes. A good report does not merely present seconds—it explains what work Gradle executed or skipped, why results are reproducible, and what limitations still affect the measurement.
