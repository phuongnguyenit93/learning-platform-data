# Comparing Clean Builds, Incremental Builds, and Cached Builds

When working on a Java project, the same build command can take just a few seconds on a subsequent run yet noticeably longer on the first run or after clearing outputs. The difference typically comes from how the build tool uses existing outputs, checks input changes, and reuses previously produced results.

Three execution modes commonly compared are **clean builds**, **incremental builds**, and **cached builds**. They have different goals and preconditions. A clean build verifies that outputs can be generated from managed inputs; an incremental build avoids repeating unnecessary work inside the current workspace; a cached build reuses results matching known inputs, even when local outputs are gone.

To compare accurately, distinguish task caches from dependency caches, configuration caches, daemon state, and leftover data in the workspace. Looking solely at the duration of a single `build` command makes it easy to draw wrong performance conclusions or miss correctness bugs.

## 1. Three Build Types and Their Goals

### 1.1. Clean Build

A clean build deletes outputs created by prior builds and then re-executes the steps needed to produce artifacts. With Gradle, this commonly uses:

```bash
./gradlew clean build
```

With Maven:

```bash
./mvnw clean verify
```

Gradle `clean` typically deletes project output directories like `build/`; Maven `clean` typically deletes `target/`. Then the build tool compiles, processes resources, runs tests, and packages according to requested tasks/lifecycles.

A clean build answers the question: *Without relying on leftover project outputs from a previous build, can the build generate the needed results from current inputs?*

A clean build is not necessarily a build completely devoid of any cache. For instance, Gradle `clean build` can still use local/remote build caches if caching is enabled; downloaded dependency metadata and artifacts may also remain in user caches. Therefore, specify clearly whether "clean" refers to project outputs, task caches, or dependency caches as well.

### 1.2. Incremental Build

An incremental build leverages existing outputs and redoes only the work affected by input changes. If nothing changed, many tasks can be marked `UP-TO-DATE` or skipped per plugin incremental logic.

With Gradle:

```bash
./gradlew build
```

Re-running the same command in the same workspace when sources and inputs are unchanged typically marks many tasks `UP-TO-DATE`. Modifying a Java source file causes tasks depending on that source to re-run, while unaffected tasks keep using existing outputs.

With Maven:

```bash
./mvnw verify
```

Maven and its plugins can avoid some work based on timestamps, output state, or plugin-specific incremental logic. However, Maven core does not provide a general up-to-date/task-output cache model equivalent to Gradle across all plugins. Incremental behavior depends on specific goals/plugins and configuration.

An incremental build answers the question: *Within the current workspace, after this change, which parts actually need to be reprocessed?*

### 1.3. Cached Build

A cached build reuses results saved from an earlier execution when the build tool determines current inputs match that cache entry. Results can come from a local cache or a remote cache.

With Gradle, tasks can be marked `FROM-CACHE` when outputs are retrieved from the build cache. Example:

```bash
./gradlew build --build-cache
```

If task outputs were deleted by `clean`, yet the cache entry still exists and the task is cache-eligible, Gradle can pull outputs from the cache instead of re-executing the task.

A cached build answers the question: *Has the result for this exact set of inputs already been produced and stored earlier so it can be safely reused?*

Caching does not mean reusing stale outputs arbitrarily. A cache entry is safe only when a task declares complete inputs/outputs, executes deterministically, and its cache key accurately represents every factor affecting the result.

## 2. High-Level Comparison

| Characteristic | Clean Build | Incremental Build | Cached Build |
|---|---|---|---|
| Goal | Recreate outputs from scratch in project workspace. | Redo only parts affected by changes. | Reuse stored outputs for matching inputs. |
| Local outputs | Usually deleted before building. | Retained and checked. | Can be restored from cache if local outputs are missing. |
| Typical duration | Longer because outputs must be recreated. | Fast when changes are small or absent. | Fast on matching cache hits. |
| Used to verify | Ability to build from a clean output state. | Accuracy of up-to-date/incremental logic. | Correctness and reusability of cache. |
| Risks to watch | May still use build cache or dependency cache unless disabled. | Hidden inputs can leave outputs stale. | Missing input declarations can make cache return wrong outputs. |
| Typical scenario | CI clean verification, pre-release, investigating stale outputs. | Developer editing code frequently. | CI across branches, multiple runners, or repeated builds. |

These three modes are not completely isolated commands. One invocation can delete outputs first and then use the build cache to restore some task outputs. Another invocation can use up-to-date checking for one task and a cache hit for another.

## 3. Types of Caches to Distinguish

In a Java build there can be multiple cache layers. They store different things and are not cleared by the same command.

| Cache/State Type | Stored Contents | Example |
|---|---|---|
| Project outputs | Classes, resources, JARs, and reports created by the current build. | `build/`, `target/`. |
| Gradle up-to-date history | Information comparing task inputs/outputs across invocations in a workspace. | `UP-TO-DATE` tasks. |
| Gradle build cache | Outputs of cacheable tasks keyed by cache key. | Local/remote cache, `FROM-CACHE` tasks. |
| Gradle configuration cache | Build configuration results to avoid reconfiguring everything. | Configuration cache entries. |
| Dependency cache | Resolved/downloaded dependency metadata and artifacts. | Gradle user home or Maven local repository. |
| Gradle Daemon/JVM state | Running JVM process, loaded classes, runtime state. | Idle Gradle Daemon. |
| Maven plugin state | Timestamps, markers, or incremental data managed by plugins. | Compiler/resources/generator plugins. |

### 3.1. Project Outputs Are Not the Build Cache

`.class` files in `build/classes` or `target/classes` are outputs living in the workspace. If a task evaluates as `UP-TO-DATE`, Gradle can keep those outputs and skip running the task.

The build cache is where reusable results are stored. Deleting `build/` removes local outputs, yet cache entries may still remain.

### 3.2. Dependency Cache Is Not Task Output Cache

Gradle cache and Maven local repository store resolved dependency metadata/artifacts. `clean` does not normally delete them.

For example, a clean build may still avoid re-downloading `org.example:library:1.2.0` because the dependency artifact is already in the cache. This does not mean the compile task pulled its outputs from the build cache.

### 3.3. Configuration Cache Is Not Build Cache

Gradle Configuration Cache stores the result of build configuration. It reduces configuration cost rather than directly storing task class/JAR outputs.

A build can simultaneously:

- Reuse the Gradle Daemon.
- Reuse the Configuration Cache.
- Mark some tasks `UP-TO-DATE`.
- Fetch other task outputs `FROM-CACHE`.
- Use dependencies already in the dependency cache.

When analyzing performance, identify accurately which mechanism produced the time savings.

## 4. Gradle: How Does Up-to-Date Checking Work?

Gradle tracks a task's inputs and outputs. When a task is requested, Gradle compares current state against prior execution history.

If inputs have not changed and outputs remain valid, the task can be marked `UP-TO-DATE`. The task action does not need to run again.

Example:

```text
Run 1:
  compileJava -> executes, creates class files
  processResources -> executes, copies resources
  jar -> executes, creates JAR

Run 2, unchanged inputs:
  compileJava -> UP-TO-DATE
  processResources -> UP-TO-DATE
  jar -> UP-TO-DATE
```

If `src/main/java/com/example/OrderService.java` is edited, Gradle can determine `compileJava` needs to re-run. Downstream tasks depending on compile output like `classes` or `jar` may also need updating. `processResources` can stay `UP-TO-DATE` if resource inputs did not change.

### 4.1. Task Inputs Must Be Complete

A task is checked accurately only if every factor affecting output is declared. Inputs can be:

- Source files and resource files.
- Configuration properties.
- Environment variables passed via Providers/inputs.
- Tool versions or compiler classpaths.
- Outputs of another producer task.
- Files or directories outside source roots.

If a task reads an environment variable inside `doLast` without declaring it, Gradle may not know the value changed. In that case, the task can become `UP-TO-DATE` even though the correct output should differ.

### 4.2. Task Outputs Must Be Declared Properly

Gradle needs to know which outputs a task owns. If a task writes files without declaring outputs, Gradle cannot fully manage up-to-date state or build caching for those files.

Example:

```groovy
def generatedFile = layout.buildDirectory.file('generated/build-info.txt')
def buildLabel = providers.gradleProperty('buildLabel').orElse('local')

tasks.register('generateBuildInfo') {
    inputs.property('buildLabel', buildLabel)
    outputs.file(generatedFile)

    doLast {
        def output = generatedFile.get().asFile
        output.parentFile.mkdirs()
        output.text = "label=${buildLabel.get()}\n"
    }
}
```

In the example, the property affecting file content is declared as an input, while the generated file is an output. When `buildLabel` changes, the task is evaluated as needing to re-run.

## 5. Gradle: Reading Task Outcomes

Gradle output normally shows each task's status. Common outcomes:

| Outcome | Meaning |
|---|---|
| `SUCCESS` | Task executed and completed. |
| `UP-TO-DATE` | Tracked inputs/outputs do not require re-execution. |
| `FROM-CACHE` | Outputs were retrieved from the build cache. |
| `NO-SOURCE` | Task has no matching sources to process. |
| `SKIPPED` | Task was skipped due to conditions/configuration. |
| `FAILED` | Task executed but failed. |

Example log:

```text
> Task :compileJava UP-TO-DATE
> Task :processResources UP-TO-DATE
> Task :classes UP-TO-DATE
> Task :jar UP-TO-DATE
```

This usually indicates outputs in the workspace were retained because Gradle saw the tasks did not need to re-run. It does not indicate the tasks retrieved outputs from the build cache.

Another example:

```text
> Task :compileJava FROM-CACHE
> Task :processResources FROM-CACHE
> Task :jar FROM-CACHE
```

The corresponding outputs came from the cache. This signals a cache hit rather than the task actions executing again.

## 6. Gradle: Enabling and Disabling Build Cache

Build cache can be enabled in `gradle.properties`:

```properties
org.gradle.caching=true
```

Or enabled for a single invocation:

```bash
./gradlew build --build-cache
```

Disable build cache for a single invocation:

```bash
./gradlew build --no-build-cache
```

`--no-build-cache` disables using the build cache for that invocation. It does not delete project outputs, stop the Gradle Daemon, clear the dependency cache, or turn off up-to-date checking.

### 6.1. Which Tasks Can Use the Build Cache?

Not every task is automatically cacheable. Tasks must be designed with complete inputs/outputs, safe reusability, and marked/implemented appropriately for caching. Standard compilation or resource-transform tasks can normally participate in this mechanism; custom tasks with side effects usually should not.

Tasks that publish, deploy, send emails, or update external systems should not be cached like pure file-producing tasks, because a cache hit could skip executing the required side effect.

### 6.2. Local Cache and Remote Cache

Gradle can use a local build cache on the machine and a remote build cache shared across developers/CI.

```groovy
// settings.gradle or corresponding build configuration
buildCache {
    local {
        enabled = true
    }
}
```

Remote caches require configuring an endpoint and appropriate access policy. Only allow trusted builds to write to the cache; builds from untrusted code could produce malicious outputs or poison a shared cache if uncontrolled.

In team environments, a remote cache can help CI pull outputs from developer builds or earlier jobs. Ensure cache keys accurately reflect toolchains, task implementations, and all inputs affecting outputs.

## 7. Why Can clean build Still Be a Cached Build?

A common point of confusion is the command:

```bash
./gradlew clean build --build-cache
```

`clean` deletes outputs in the project, but does not necessarily clear the local/remote build cache. When compile/package tasks run after clean, Gradle can find matching cache entries and restore outputs.

Thus, this command can be:

- Clean with respect to local outputs.
- Cached with respect to reused task outputs.
- Warm with respect to the Gradle Daemon if the daemon is already running.
- Warm with respect to the dependency cache.

If wanting to test a clean build without using the task build cache, run:

```bash
./gradlew clean build --no-build-cache
```

This command can still use the dependency cache and daemon. If wanting a cold-start daemon, stop the daemon first; if wanting to test dependency resolution from scratch, manage an isolated Gradle user home or cache in a test environment. Do not delete global caches on shared machines just for a measurement.

## 8. Three Gradle Experiments to Understand the Differences

Suppose a project has a `build` task and Gradle Wrapper.

### Experiment A: Clean Build Without Build Cache

```bash
./gradlew clean build --no-build-cache
```

Observe:

- Project outputs are deleted first.
- Needed tasks re-execute.
- Build cache is not used for this invocation.
- Dependency cache and daemon may still be reused.

This is a good test to check the ability to regenerate outputs from current inputs without task-output caching.

### Experiment B: Incremental Build in the Workspace

```bash
./gradlew build --no-build-cache
```

Run the command again without changing inputs. Many tasks should be marked `UP-TO-DATE`.

Next, edit one source file and re-run. Observe which tasks re-run and which remain up-to-date.

This experiment tests the workspace's up-to-date/incremental behavior without using the build cache.

### Experiment C: Build Cache After Outputs Are Deleted

```bash
./gradlew clean build --build-cache
./gradlew clean build --build-cache
```

The first run produces outputs and can store cache entries for cacheable tasks. The second run deletes project outputs and can then retrieve task outputs from cache.

If seeing `FROM-CACHE`, Gradle reused the output. If a task still shows `SUCCESS`, the task may not be cacheable, no cache entry exists, inputs differed, or caching was disabled for that task.

## 9. Changing Inputs and Observing Incremental Behavior

To understand incremental builds, do not just re-run with no changes. Change each kind of input and observe the scope of affected tasks.

| Change | Tasks That May Need to Re-Run |
|---|---|
| Edit Java source | `compileJava` and downstream tasks depending on class outputs. |
| Edit resource | `processResources` and packaging tasks depending on resource outputs. |
| Edit test source | `compileTestJava`, test-related tasks. |
| Edit test resource | `processTestResources` and related test tasks. |
| Change dependency/version | Resolution and tasks using affected classpaths. |
| Change compiler/toolchain | Compile tasks may need to produce new outputs. |
| Change custom task input | Custom task and downstream consumers need updating. |
| Delete output file | Task owning the output must re-run or restore from cache. |

Not every change causes the entire build to re-run. Gradle tries to track relationships among inputs, outputs, and task dependencies to execute only what is necessary.

## 10. Maven: Clean Builds and Repeated Builds

Maven has lifecycle phases and plugin goals. `clean` deletes project outputs, usually `target/`; then `verify` or `package` runs the needed phases.

Clean build:

```bash
./mvnw clean verify
```

Subsequent build without clean:

```bash
./mvnw verify
```

The second run can be faster thanks to plugins recognizing outputs/sources do not need reprocessing, dependencies already being downloaded, JVM/process readiness in the same invocation, or plugin-specific mechanisms. However, do not assume every Maven goal has Gradle-equivalent up-to-date behavior.

### 10.1. Maven Compiler Plugin

The Compiler Plugin can inspect sources and class outputs to decide whether to recompile. Detailed behavior depends on plugin version and settings like incremental compilation, stale source detection, or compiler options.

If changing a compiler argument, annotation processor, or JDK that the plugin does not fully track, stale outputs may remain. Check configuration and run `clean` when full state verification is needed.

### 10.2. Maven Resources Plugin

The Resources Plugin handles resources and filtering. If a filtered property changes between two invocations, the plugin must detect the new value to update outputs. If a plugin or custom build wrapper misses property changes, forcing reprocessing or running `clean` in the workflow may be needed.

### 10.3. Plugin Incremental State Is Not a General Cache

A Maven plugin can manage its own timestamps, markers, or output files. That is not equivalent to a general task-output cache with comprehensive cache keys and a shared remote cache like Gradle Build Cache.

The Maven ecosystem can use extensions or additional plugins to provide caching, though behavior depends on installed components. When comparing, state explicitly which extensions/cache layers are active.

## 11. Maven Local Repository and Dependency Cache

The Maven local repository usually lives at `~/.m2/repository` (configurable). It stores resolved/installed artifacts and metadata.

The command:

```bash
./mvnw clean verify
```

does not delete the local repository. Thus, a clean build can still use previously downloaded dependencies.

To test reliance on the local repository, an isolated local repository can be used:

```bash
./mvnw -Dmaven.repo.local=/tmp/m2-isolated clean verify
```

The path above is an example for Unix-like environments. On Windows, pick a suitable temporary directory. The first run can be slow due to downloading dependencies. Do not use this as a routine measurement unless the goal is testing dependency resolution.

The Maven local repository can also hold internal artifacts `install`ed from other sources. If building a module with `-pl` without including upstream projects in the reactor, Maven may resolve previously installed artifacts. This is a source of discrepancy between clean outputs and a clean dependency environment.

## 12. Comparing Three Build Types in Maven

| Type | Example Command | What Is Actually Tested |
|---|---|---|
| Clean build | `./mvnw clean verify` | Recreating project outputs after deleting `target/`. |
| Non-clean build | `./mvnw verify` | Plugins handling existing state and deciding work via their own logic. |
| Build with warm dependency cache | `./mvnw verify` after dependencies downloaded | Reducing network/artifact resolution via local repository; not a general task-output cache. |
| Build with Maven caching extension | Depends on extension/config | Must read extension docs to know keys, outputs, scope, and cache limits. |

When saying "Maven cached build", clarify whether referring to the dependency cache, plugin incremental state, daemon reuse via `mvnd`, or a caching extension. Otherwise, comparisons with Gradle `FROM-CACHE` will be inaccurate.

## 13. Maven Experiments: Clean and Non-Clean

### Experiment A: Clean Build

```bash
./mvnw clean verify
```

Record duration, test count, and outputs in `target/`. Confirm artifacts and reports are generated.

### Experiment B: Re-Run Without Clean

```bash
./mvnw verify
```

Observe plugin logs to see which goals reprocess and which skip parts of their work. Do not infer cache hits from total duration alone.

### Experiment C: Build with an Isolated Local Repository

```bash
./mvnw -Dmaven.repo.local=/tmp/m2-isolated clean verify
```

Compare against using a local repository already containing dependencies. Differences may come mainly from downloading dependencies and repository access, not incremental compilation.

### Experiment D: Check True Cleanliness

Inspect `target/` after `clean`, then re-run the build. If a required output still exists outside `target/`, determine whether it comes from the workspace, plugin state, or a separate cache.

## 14. Why Can a Build Cache Be Wrong?

Caching speeds up builds by avoiding re-executing work, yet is only safe if the build tool accurately tracks every factor affecting the result.

### 14.1. Hidden Inputs

A task reads an environment variable, system property, file outside the project, Git revision, or network resource without declaring it as an input. The cache key does not reflect that change, so stale outputs may be used for a new environment.

### 14.2. Undeclared Outputs

A task writes extra files outside its declared output directory. Cache restoration may fail to restore those files, or task state fails to fully describe results.

### 14.3. Non-Deterministic Tasks

A task uses timestamps, random values, unstable file traversal orders, or local machine state. Given the same declared inputs, outputs may vary.

### 14.4. Side Effects

Tasks that publish, deploy, or update external services are unsuitable for caching like pure file-transforming tasks. A cache hit can skip executing the required action.

### 14.5. Different Toolchains

If a task does not accurately track compiler/tool versions or arguments, outputs from a different JDK/tool may be wrongly reused.

Before enabling caching on a custom task, declare complete inputs/outputs, ensure determinism, and verify that cache hits produce the exact expected results.

## 15. How to Design a Fair Comparison

Comparing clean, incremental, and cached builds is meaningful only when other factors are controlled.

### 15.1. Use the Same Source Revision

Every measurement must use the same commit or working tree snapshot. If one run includes an extra source change, duration and task graph differ because the workload changed.

Record:

```bash
git rev-parse HEAD
git status --short
```

### 15.2. Use the Same Toolchain

Keep constant:

- JDK running the build and Java toolchain.
- Gradle/Maven Wrapper version.
- Plugin and extension versions.
- JVM arguments.
- OS/container image.
- CPU/RAM and worker limits.

If any configuration changes, record it as a variable of the experiment.

### 15.3. Control the Dependency Cache

If the goal is measuring task execution, keep the dependency cache warm and stable so network latency does not add noise. If the goal is measuring cold dependency resolution, use an isolated cache and record network downloads.

Do not compare a build that already downloaded all dependencies against a build re-downloading dependencies and conclude the build cache is faster.

### 15.4. Distinguish Cold/Warm Daemons

Gradle Daemon and Maven Daemon can alter startup times. When measuring build caching, fix the daemon state or measure cold/warm separately. Do not let one measurement use a warm daemon while another starts a fresh process without recording it.

### 15.5. Run Multiple Times and Use the Median

A single measurement can be skewed by CPU load, filesystem cache, network, or GC. Run multiple times under equivalent conditions and compare medians/percentiles. Record both the first run and subsequent runs to observe warm-up.

## 16. Suggested Experiment Matrix

A simple matrix for Gradle:

| Case | Command/Condition | Goal |
|---|---|---|
| A. Clean, cache off | `clean build --no-build-cache` | Measure generating outputs from scratch without task-output cache. |
| B. Incremental, cache off | `build --no-build-cache` twice without input changes | Observe `UP-TO-DATE`. |
| C. Incremental after source change | Edit one source then `build --no-build-cache` | Observe affected tasks. |
| D. Cache populate | `clean build --build-cache` | Generate outputs and store cache entries. |
| E. Cache restore | `clean build --build-cache` again | Observe `FROM-CACHE`. |
| F. Cache off after populate | `clean build --no-build-cache` | Compare when cache is disabled. |

Corresponding Maven matrix:

| Case | Command/Condition | Goal |
|---|---|---|
| A. Clean build | `clean verify` | Recreate project outputs. |
| B. Non-clean build | Subsequent `verify` | Observe plugin incremental behavior. |
| C. Source change | Edit source then `verify` | See what compiler/plugins reprocess. |
| D. Warm dependency cache | Re-run with local repo containing dependencies | Reduce network/downloads. |
| E. Isolated dependency cache | Run with fresh local repository | Observe resolution/download cost. |
| F. Extension cache | Only when project uses a caching extension | Measure per extension's specific semantics. |

Do not label Maven case D as a "task output cache" if only using the local repository. Name experiments accurately after the actual mechanism.

## 17. Measuring Time and Reading Results

At minimum, record:

- Wall-clock duration of the invocation.
- Configuration time (if provided by the build tool).
- Duration of key tasks/goals.
- Counts of `SUCCESS`, `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, and `FAILED` tasks.
- Counts of passing/failing/skipped tests.
- Dependency downloads and network time.
- CPU, peak memory, and process count.
- Cache hit/miss or plugin incremental messages.

Example results table:

| Run | Mode | Total Time | Executed Tasks | Up-to-date | From-cache | Notes |
|---|---|---:|---:|---:|---:|---|
| 1 | Clean, cache off | 120 s | 42 | 0 | 0 | Output generation baseline. |
| 2 | Incremental | 18 s | 2 | 40 | 0 | Unchanged inputs. |
| 3 | Cache restore | 24 s | 0 | 0 | 42 | Outputs restored. |

Numbers only illustrate formatting, not benchmarks for Gradle/Maven. Actual durations depend on the project, hardware, plugins, tests, and cache.

### 17.1. Do Not Compare Total Duration Alone

A faster build could result from skipped tests, omitted tasks, or already-cached dependencies. Without checking task outcomes and test reports, you can mistake a build skipping work for an optimized build.

### 17.2. Compare Correctness Too

Low duration is worthless if outputs are wrong. For each mode, verify:

- Artifacts exist and have expected contents.
- Manifests/resources/classes are accurate.
- Tests actually ran or results were reused under an explicit policy.
- Digests or normalized contents match the baseline.
- The build did not omit critical inputs.

## 18. When to Use Each Build Type?

| Scenario | Suitable Choice | Reason |
|---|---|---|
| Developer editing a few Java files | Incremental build | Avoids recompiling/reprocessing unaffected resources. |
| Verifying independence from stale outputs | Clean build | Rebuilds project outputs from scratch. |
| CI building multiple branches with identical task inputs | Build cache | Can reuse task outputs from a shared cache. |
| Investigating stale outputs | Clean build and incremental comparison | Distinguishes old outputs from broken input tracking. |
| Verifying cache correctness | Cache off/on and restore experiments | Confirms cache entries match inputs. |
| Release candidate | Clean verification per policy, optionally with trusted cache | Full verification while optimizing time if cache is sound. |
| Testing dependency repository/network | Isolated dependency cache | Separates download cost from task execution. |
| Investigating Maven plugin incremental behavior | Compare `clean verify` vs. `verify` after changes | Sees how plugins detect source/property changes. |

There is no rule that every release must disable all caches. A trustworthy cache can be used in CI releases. What is essential is accurate cache keys, trusted writers, verified artifacts, and reproducibility when needed.

## 19. Clean Build Is Not Synonymous with Cold Build

Distinguish the following terms:

- **Clean workspace output:** `build/` or `target/` was deleted.
- **Cold task cache:** task-output cache not used for the invocation.
- **Cold dependency cache:** dependency artifacts/metadata not yet in local cache.
- **Cold daemon:** no suitable daemon JVM currently running.
- **Cold filesystem cache:** file data not yet held in OS page cache; usually hard to control precisely.

A `clean build` command can be clean for workspace outputs yet warm in the other four dimensions. When reporting benchmarks, state conditions explicitly instead of simply writing "cold build".

### 19.1. Gradle: Creating Clean Task Execution Conditions

```bash
./gradlew --stop
./gradlew clean build --no-build-cache
```

This stops the daemon first, then runs a build without using the task build cache. The dependency cache may still be used and the invocation starts a fresh JVM.

### 19.2. Gradle: Testing Cache Restore

```bash
./gradlew clean build --build-cache
./gradlew clean build --build-cache --info
```

The second run can show `FROM-CACHE` for cacheable tasks if inputs and task implementations match cache entries. If no cache hit occurs, inspect the reason rather than assuming the cache is broken.

### 19.3. Maven: Clean Outputs While Keeping Local Repository

```bash
./mvnw clean verify
```

This cleans project outputs while the dependency cache remains warm.

### 19.4. Maven: Using an Isolated Local Repository

```bash
./mvnw -Dmaven.repo.local=/path/to/temp-m2 clean verify
```

This isolates the local repository to inspect dependency resolution. It is not equivalent to disabling a general Maven task-output cache.

## 20. Common Mistakes When Comparing Builds

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `clean build` still fast and shows `FROM-CACHE` | `clean` does not clear Gradle build cache. | Use `--no-build-cache` if the goal is disabling task cache. |
| Second build lacks `UP-TO-DATE` | Inputs changed, outputs missing, task lacks output declarations, or always runs. | Check `--info`, task inputs/outputs, and plugin behavior. |
| Build cache enabled but no `FROM-CACHE` | Task not cacheable, cache miss, different inputs, or cache misconfigured. | Confirm task eligibility, cache config, and key inputs. |
| Stale output despite `UP-TO-DATE` task | Hidden input or inaccurate output declaration. | Declare all inputs affecting output and task-owned outputs. |
| Wrong output after cache restore | Task cacheability unsafe or cache key missing input. | Temporarily disable cache, fix task model, audit cache writer and invalidation. |
| Maven `verify` still runs compiler | Plugin detected source/output changes or lacks incremental skip. | Read plugin logs and version/config; do not assume it is a bug. |
| Maven clean build downloads few dependencies | Local repository already holds artifacts. | Use isolated local repo if measuring cold dependency resolution. |
| Gradle build faster yet tests did not run | Test task absent from graph or skipped. | Inspect task graph and test reports. |
| Unstable timing comparisons | Varying CPU/network/daemon/filesystem caches. | Fix environment, repeat runs, and use median. |
| Two artifacts have different digests | Timestamps, metadata, toolchain, or actual contents differ. | Compare archive entries and normalized contents. |

## 21. Optimizing While Preserving Correctness

The goal of optimization is reducing redundant work without skipping necessary work.

### 21.1. Declare Complete Task Inputs/Outputs

This is the foundation for up-to-date checking and build caching. Do not use `@Internal`, ignore environment values, or hardcode files outside the build model if they affect outputs.

### 21.2. Split Tasks by Responsibility

Compile, resource processing, code generation, packaging, and publishing tasks should have clear inputs/outputs. Monolithic tasks are hard to make incremental; overly tiny tasks add configuration/scheduling overhead. Split along meaningful work boundaries.

### 21.3. Cache Only Deterministic Tasks

Tasks with side effects or external state dependencies should not be cached like file-transform tasks. For custom tasks, enable caching only when outputs can be safely reused.

### 21.4. Manage Dependency Versions

Dynamic versions or changing snapshots can alter results across builds. Use fixed versions, dependency locking/constraints, and suitable repository policies for release builds.

### 21.5. Keep Tests and Verification in the Task Graph

Do not trade away mandatory tests for speed. If CI caches tests, ensure test inputs are tracked and tests do not rely on unmodeled external state.

## 22. Build Cache in CI

The build cache is especially useful when multiple CI jobs build the same project or branches share many identical task inputs. A remote cache lets subsequent jobs pull outputs created by earlier jobs.

### 22.1. Separating Cache Writer and Reader Permissions

A common model:

- Trusted main/release builds can write to the cache.
- Pull requests from forks or untrusted sources can only read allowed/public caches, never writing into high-trust shared caches.
- Cache namespaces and retention are managed organizationally.

This reduces the risk of untrusted builds writing outputs into the cache that a release build later reuses.

### 22.2. Cache Hits Do Not Replace Release Verification

Caching can make compilation/testing faster, yet releases still require mandatory gates and verifying artifacts were properly built/published. Caching does not prove an artifact was signed, published, or verified by an authorized workflow.

### 22.3. Cache Keys and Toolchains

If compiler versions, plugin implementations, dependency classpaths, or build parameters change, cache keys must reflect those changes. Standard Gradle tasks and properly implemented cacheable tasks handle many of these factors; custom tasks must declare them completely.

## 23. Combining Modes in the Development Workflow

A practical workflow can use different modes by objective:

```text
Developer editing code
    -> incremental build for fast feedback

Pull request CI
    -> build cache to reuse eligible task outputs
    -> run mandatory tests/verification

Nightly or release rehearsal
    -> clean verification to catch stale output dependencies
    -> may use trusted cache if policy allows

Investigating stale output/cache issues
    -> clean + cache off
    -> incremental runs after individual input changes
    -> controlled cache populate/restore
```

This is a suggested organization. Each project must define verification depth, CI budget, and cache trust boundaries.

## 24. Observation Checklist When Running Each Build Type

### Clean Build

- Were project outputs deleted in the right scope?
- Does the build regenerate all classes, resources, reports, and artifacts?
- Does it depend on generated files outside the output directory?
- Was the build cache or dependency cache used without being noted?
- Did mandatory tests actually run?

### Incremental Build

- Which tasks are `UP-TO-DATE` and why?
- When editing sources/resources/config, do related tasks re-run?
- When adding/deleting files in input directories, do tasks detect it?
- Do custom tasks declare complete inputs/outputs?
- Are there hidden inputs or shared state?

### Cached Build

- Which tasks are `FROM-CACHE`?
- Is the cache local or remote?
- Does the cache key reflect the toolchain and all inputs?
- Is the cache writer trustworthy?
- Do restored outputs match freshly executed outputs?
- Did a cache hit skip any task side effects?

## 25. Practical Example: Comparing Three Gradle Build Modes

In a small Java project with a Wrapper, follow this sequence and record task outcomes:

1. Run `./gradlew --stop` if starting with a cold daemon.
2. Run `./gradlew clean build --no-build-cache --info` and record duration/output.
3. Re-run `./gradlew build --no-build-cache --info`; observe `UP-TO-DATE` tasks.
4. Edit a Java source file, re-run the command above, and observe affected tasks.
5. Enable build cache with `./gradlew clean build --build-cache --info`.
6. Re-run `./gradlew clean build --build-cache --info` and look for `FROM-CACHE` tasks.
7. Run `./gradlew clean build --no-build-cache` to compare with task caching disabled.
8. Inspect artifacts, test reports, and JAR contents in each case.
9. If custom tasks exist, change a declared input and an environment variable used by the task; confirm the task reacts properly.
10. Record daemon state, dependency cache, and toolchain to avoid misattributing speedup causes.

## 26. Practical Example: Comparing Maven Clean and Incremental

In a Maven project with a Wrapper:

1. Run `./mvnw clean verify` and save logs/test reports.
2. Re-run `./mvnw verify` in the same workspace.
3. Edit a Java source file and run `./mvnw verify`.
4. Edit a filtered resource and change the corresponding property; confirm resource output updates.
5. Run `./mvnw -Dmaven.repo.local=/path/to/temp-m2 clean verify` to observe dependency resolution cost with an isolated repository.
6. Read logs of compiler/resources/test plugins to see whether they executed or skipped work.
7. If the project uses a caching extension, run a separate experiment per extension docs and note which cache was used.
8. Compare test counts, artifact inventories, and output contents across runs.

## 27. Common Misconceptions

### "Clean build means deleting all caches"

No. `clean` typically deletes project outputs. Gradle build cache, dependency cache, Maven local repository, and daemons can still remain.

### "Second build is faster means task cache hit"

No. Tasks might have been `UP-TO-DATE`, dependencies already downloaded, daemon already warm, or filesystem cache active. Read task outcomes and logs.

### "UP-TO-DATE and FROM-CACHE are the same"

No. `UP-TO-DATE` reuses existing outputs in the workspace; `FROM-CACHE` retrieves outputs from the build cache.

### "--no-build-cache forces every task to re-run"

No. It disables the task build cache for the invocation, yet up-to-date checking can still skip tasks whose current outputs are valid.

### "Second Maven verify equals Gradle FROM-CACHE"

No. Maven plugins may have incremental logic, yet should not be assumed to represent a general task-output cache.

### "Build cache always makes builds faster"

No. Cache lookup, serialization, network transfer, and output restoration also have overhead. Very fast tasks or large cache entries may not benefit.

### "Every task can be cached"

No. Tasks with side effects or hidden inputs can produce wrong results if outputs are reused.

### "Fastest build is best build"

No. Builds must produce right artifacts and run proper verification gates. Speed is only meaningful when correctness is preserved.

## 28. Conclusion

A clean build deletes project outputs before regenerating them; an incremental build leverages existing outputs and redoes only affected parts; a cached build reuses stored outputs for matching inputs. In Gradle, distinguish `UP-TO-DATE` from `FROM-CACHE`, and separate the build cache from configuration cache, dependency cache, and daemon. In Maven, `clean` deletes `target/`, while non-clean runs depend on each plugin's incremental behavior; the Maven local repository is merely a dependency cache and not a general task-output cache.

To compare fairly, keep source revision, toolchain, dependency state, daemon condition, and test scope constant; measure multiple times, read task/plugin outcomes, and verify artifacts/reports. Use clean builds to verify reproducibility, incremental builds to test change detection, and build caches to verify safe reusability. A build is truly optimized only when it becomes faster while still producing accurate outputs and keeping all required verification steps intact.
