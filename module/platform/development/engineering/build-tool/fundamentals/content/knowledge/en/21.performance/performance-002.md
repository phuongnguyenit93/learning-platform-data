# Distinguishing Configuration Time, Dependency Download Time, and Task Execution Time

When a build command takes a long time, you should not assume the compiler or tests are the cause. Both Gradle and Maven perform many operations: initializing the build, reading configuration, locating plugins, resolving dependencies, downloading artifacts, planning work, and then executing compilers, tests, and packaging. Each part has different causes of slowness and different optimization strategies.

This lesson distinguishes three categories of time: **configuration time**, **dependency resolution/download time**, and **task execution time**. They are related, though they do not always happen strictly sequentially. Dependency resolution can occur while Gradle configures projects or when a task needs a classpath; plugins and build logic must also be resolved before certain projects are configured. To optimize effectively, you need to determine which activity consumes the time rather than looking only at total build duration.

## 1. Three Time Categories in a Build

| Time Category | Typical Work | Common Signs |
|---|---|---|
| Configuration time | Initializing build model, reading settings/build scripts, applying plugins, configuring tasks, building task graph | Slow before tasks start; many projects or heavy build logic processing |
| Dependency resolution/download time | Reading metadata, selecting versions, downloading POM/module metadata/JAR/plugin artifacts | Waiting on repositories or network; first run is slower; logs show resolve/download activity |
| Task execution time | Compiling, running tests, processing resources, packaging, generating reports | Tasks have large durations; CPU, I/O, or test processes are active |

Conceptual diagram:

```text
Build command
   |
   v
Initialize and read configuration
   |
   v
Resolve required dependencies
   |
   v
Build task graph
   |
   v
Execute tasks
   |
   v
Build result
```

This is a diagnostic classification, not a rigid claim that dependency downloads always occur between configuration and execution. When resolution occurs depends on the build tool, plugins, and how build scripts access dependencies.

For example, a Gradle run might spend 2 seconds on initialization/configuration, 8 seconds resolving and downloading uncached artifacts, 20 seconds compiling/testing, and 3 seconds generating reports. Total time is 33 seconds, but optimization needs to target the portion consuming the time.

These numbers are illustrative only. Real builds may overlap I/O, daemon startup, workers, and task execution, so they do not always add up as three independent blocks.

## 2. Gradle Build Lifecycle

Gradle has three major phases: Initialization, Configuration, and Execution.

### Initialization

Gradle determines which builds participate, reads settings, and creates the corresponding projects. For multi-project builds, settings define the root project, subprojects, and included builds.

```groovy
rootProject.name = 'commerce'
include 'app', 'domain', 'infrastructure'
```

During initialization, Gradle may need to resolve plugins or build logic declared in settings, plugin management, or included builds. As a result, a build can spend time before the first application task begins.

### Configuration

Gradle evaluates build scripts and plugins to construct the project model, configure tasks, dependencies, and task relationships.

```groovy
plugins {
    id 'java'
}

tasks.register('hello') {
    doLast {
        println 'Hello'
    }
}
```

Tasks are registered/configured during the configuration phase. Code inside `doLast` is a task action and only runs when the task is included in the execution graph.

If build scripts traverse large filesystems, invoke processes, query the network, or eagerly resolve configurations during configuration, those activities can lengthen configuration time.

### Execution

After determining the task graph, Gradle executes the tasks that need to run according to dependencies and ordering rules.

```bash
./gradlew :app:test
```

Gradle configures the necessary build, determines the task graph for `:app:test` and its prerequisites, and executes the required tasks. Not all registered tasks are executed.

### Dependency Resolution Is Not a Fixed Fourth Phase

Initialization and configuration have clear lifecycle boundaries, whereas dependency resolution can happen at multiple points. Plugin resolution can occur while processing settings/build logic; project dependencies can be resolved when tasks need compile/runtime classpaths; eager build scripts can force early resolution during configuration.

When measuring performance, record the specific activity and related phase rather than lumping all dependency download time into one fixed block.

## 3. Dependency Resolution vs. Artifact Download

**Dependency resolution** is the process where the build tool determines which modules and versions satisfy requirements in the dependency graph. It evaluates coordinates, metadata, version constraints, platforms/BOMs, exclusions, variants, capabilities, and transitive dependencies.

**Artifact download** is the process of fetching required files from a repository, such as POMs, Gradle Module Metadata, JARs, ZIPs, or plugin artifacts.

Example:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

Gradle must locate metadata for `jackson-databind`, discover related dependencies, select matching versions, and fetch artifacts if they are not already cached.

In some cases Gradle reads metadata without re-downloading JARs because the artifacts are already cached. Conversely, expired metadata or dynamic versions requiring re-checks can generate repository requests even when the underlying JAR has not changed.

| Component | Typical Contents | Role |
|---|---|---|
| POM | Coordinates, dependencies, scopes, Maven metadata | Describes artifacts and dependencies |
| Gradle Module Metadata | Variants, attributes, capabilities, constraints | Provides rich module information for Gradle |
| JAR | Bytecode and resources | Used at compile time or runtime |
| Plugin artifact | Plugin implementation and dependencies | Provides build logic |
| Checksum/signature | Content verification data | Supports artifact verification |

The first run on a new machine may need to download the wrapper distribution, plugins, build logic dependencies, project dependencies, and metadata before compiling/testing. Subsequent runs are typically faster thanks to caches. However, changes to build scripts, dependencies, cache state, or task inputs can force part of the work to run again.

## 4. Plugin Resolution vs. Project Dependency Resolution

Distinguish build logic dependencies from application dependencies.

### Plugin Resolution

Plugins provide build capabilities:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

Gradle needs to find the plugin marker, implementation artifact, and plugin dependencies. This process can occur before application tasks execute.

Plugin repositories can be configured in settings:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

If a plugin is not cached, the repository is slow, or the plugin pulls in many dependencies, the build can be slow right in initialization/configuration.

### Buildscript Classpath

Older build logic or certain script plugins may declare dependencies via `buildscript` classpath:

```groovy
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath 'com.example:build-plugin:1.4.0'
    }
}
```

These are dependencies for the build script itself, distinct from the application's runtime/compile dependencies.

### Project Dependencies

```groovy
dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
}
```

These are dependencies of the application's source code or runtime. They are typically resolved when a configuration such as `compileClasspath` or `runtimeClasspath` is used.

If the build spends time before the first task, inspect plugins/build logic and configuration code. If compilation tasks start and then wait to download JARs, examine project dependency resolution and repositories.

## 5. When Does Gradle Resolve Dependencies?

Gradle uses configurations to describe groups of dependencies. With the Java plugin, common configurations include:

- `compileClasspath`: dependencies needed to compile main sources.
- `runtimeClasspath`: dependencies needed when running main sources.
- `testCompileClasspath`: dependencies needed to compile tests.
- `testRuntimeClasspath`: dependencies needed when running tests.

Declaring a dependency does not necessarily download all artifacts immediately. Resolution typically happens when a configuration is requested in a resolvable state, such as a compiler task needing `compileClasspath`.

A build script can force early resolution:

```groovy
configurations.compileClasspath.files.each {
    println it
}
```

Accessing `.files` can make Gradle resolve the configuration immediately when the build script is evaluated. Doing this across multiple configurations or projects can significantly increase configuration time.

Avoid resolving dependencies eagerly when unnecessary. Prefer `Provider`, `Configuration`, `FileCollection`, and task inputs so Gradle defers the work until needed.

Example task using the runtime classpath:

```groovy
tasks.register('inspectLibraries') {
    inputs.files(configurations.runtimeClasspath)

    doLast {
        configurations.runtimeClasspath.files.each { file ->
            println file.name
        }
    }
}
```

This is an illustrative example. For long-lived custom tasks, declare properly typed input properties and avoid unsupported access to the project model inside task actions if configuration cache support is needed.

## 6. Eager Configuration Increases Configuration Time

A build script can perform heavy work as soon as Gradle configures the project, even when the associated task is not run.

Example:

```groovy
// Runs immediately during the configuration phase.
def allFiles = fileTree('src').files
println "Found " + allFiles.size() + " files"

tasks.register('countSources') {
    doLast {
        println allFiles.size()
    }
}
```

Accessing `fileTree.files` at configuration time can traverse a large filesystem. Even if the user runs an unrelated task, this code slows down configuration.

Defer access until the task action:

```groovy
tasks.register('countSources') {
    doLast {
        def allFiles = fileTree('src').files
        println "Found " + allFiles.size() + " files"
    }
}
```

In real custom tasks, model source files via an input property so Gradle knows what data the task depends on:

```groovy
abstract class CountSources extends DefaultTask {
    @InputFiles
    abstract ConfigurableFileCollection getSources()

    @TaskAction
    void count() {
        println "Found " + sources.files.size() + " files"
    }
}

tasks.register('countSources', CountSources) {
    sources.from(fileTree('src'))
}
```

This clarifies inputs and allows Gradle to manage the task better.

## 7. Task Execution Does Not Mean Every Task Does Real Work

A task may appear in the task graph without necessarily executing its action.

| Outcome | Meaning |
|---|---|
| `EXECUTED` | The task executed its action |
| `UP-TO-DATE` | Inputs/outputs match recorded state; the task does not need to re-run |
| `FROM-CACHE` | Outputs were restored from the build cache |
| `NO-SOURCE` | No matching source inputs to process |
| `SKIPPED` | The task was skipped due to a condition or configuration |
| `FAILED` | The task executed and failed |

Example:

```text
:compileJava UP-TO-DATE
:test FROM-CACHE
:jar SKIPPED
```

The build can be fast because compile outputs are valid and test outputs are fetched from cache. If total time remains high, the bottleneck may lie in configuration, dependency resolution, or another task.

### Three Different Types of Caches

| Cache | What Does It Reuse? | What Can It Reduce? |
|---|---|---|
| Configuration cache | Configuration results and task graph for matching invocations | Configuration time |
| Build cache | Outputs of cacheable tasks | Task execution time |
| Dependency cache | Downloaded dependency metadata and artifacts | Resolve/download time |

Enabling the build cache does not automatically make build scripts configure faster. Enabling the configuration cache does not pre-download all dependencies. The dependency cache does not replace compiler/test outputs.

## 8. Configuration Cache in Gradle

The configuration cache stores the build configuration state so subsequent runs can skip most build script evaluation when input conditions match.

```bash
./gradlew test --configuration-cache
```

On the first run, Gradle configures the build and stores a cache entry. On subsequent runs, if the build logic is compatible and configuration inputs have not changed, Gradle can reuse the configuration cache.

It can be enabled in `gradle.properties`:

```properties
org.gradle.configuration-cache=true
```

When settings, build scripts, plugins, version catalogs, or tracked configuration inputs change, the cache can be invalidated and Gradle must re-configure.

Things that easily hinder the configuration cache:

- Accessing or holding a Gradle `Project` object inside task actions in an unsupported way.
- Using mutable global variables to share state between tasks.
- Invoking processes or reading environment/configuration outside declared input models.
- Producing side effects during configuration.
- Using legacy plugins that do not support configuration cache.

Read Gradle's diagnostic messages and address compatibility rather than disabling the cache at the first issue.

## 9. Dependency Cache in Gradle

Gradle stores artifacts and metadata in the user cache, typically under the Gradle user home. The dependency cache can include:

- Module and version metadata.
- Dynamic version resolution results.
- Downloaded artifacts such as JARs, POMs, and module metadata.
- Repository information and cache state.

Builds on a machine with a populated cache may not need to re-download dependencies. A fresh CI runner may need to fetch many artifacts.

### Refreshing Dependencies

```bash
./gradlew build --refresh-dependencies
```

This option tells Gradle to refresh dependency cache state and check required metadata/artifacts. It does not mean every JAR is guaranteed to be re-downloaded if existing artifacts still match.

This is a diagnostic or deliberate update tool and should not be added to routine build commands, as it can increase network access and build times.

### Offline Mode

```bash
./gradlew build --offline
```

Offline mode instructs Gradle not to access the network to resolve dependencies. The build only succeeds if required metadata and artifacts are already cached. It is useful for checking whether a build depends on repositories during that run; it is not a way to update dependencies.

### Cache TTL

Gradle caches dynamic version and changing module resolution results for a period of time. For a development project needing faster snapshot pickup, you can configure:

```groovy
configurations.configureEach {
    resolutionStrategy {
        cacheChangingModulesFor 10, 'minutes'
        cacheDynamicVersionsFor 30, 'minutes'
    }
}
```

This example shortens the corresponding cache durations. Setting TTL too low can cause builds to query repositories constantly, slowing pipelines and increasing network dependency. Change it only when genuinely needed and with a clear scope.

## 10. Dependency Downloads Governed by Network and Repositories

If logs show the build stalling on HTTP requests, possible causes include:

- Slow repository responses.
- Slow DNS, proxy, or TLS handshake.
- Repositories requiring authentication.
- Metadata being re-checked frequently.
- Multiple repositories being tried sequentially.
- Dynamic versions or snapshots requiring update checks.
- Plugins or build logic downloading many artifacts.

Increasing worker counts will not fix a slow repository. Increasing heap also will not make a Maven server respond faster.

### Repository Order and Content Filters

Declare only needed repositories and restrict content where appropriate:

```groovy
repositories {
    mavenCentral()

    maven {
        url = uri('https://repo.example.com/releases')
        content {
            includeGroup 'com.example.internal'
        }
    }
}
```

Content filters restrict which groups are searched in the internal repository. This clarifies resolution and reduces queries to the wrong source. Ensure policies do not accidentally exclude needed dependencies.

Organizations can use a repository manager to proxy Maven Central and cache artifacts. This reduces latency, improves resilience during upstream outages, and controls dependency sources. A repository manager needs retention, metadata, access control, and release artifact immutability policies.

## 11. Task Execution Limited by CPU, I/O, or External Processes

Once a task begins, execution time has multiple causes:

- CPU-bound: compiler, bytecode processing, static analysis.
- I/O-bound: reading many files, unpacking archives, copying resources.
- Process-bound: test workers, Docker, Node, external compilers.
- Network-bound: integration tests calling remote services.
- Contention: multiple tasks competing for CPU, RAM, disk, or locks.

A long-running test task is not necessarily caused by dependency downloads. It may be waiting on a database, HTTP server, or timeout.

Check which tasks have large durations, which processes are active, and which resources are saturated before increasing parallelism.

## 12. Parallel Execution Does Not Fix Every Kind of Slowness

Gradle can run independent tasks in parallel when the task graph and configuration allow. However, parallelism can increase contention.

- If CPU is saturated, adding workers can make individual tasks slower.
- If disk is overloaded, concurrent compilers/tests reading and writing can slow I/O.
- If repositories are slow, concurrent requests can increase pressure on the server.
- If tasks depend on each other, they cannot run arbitrarily in parallel.

For multi-project builds, you can enable parallel project execution:

```properties
org.gradle.parallel=true
```

Or:

```bash
./gradlew build --parallel
```

Enable it only after confirming build logic and tasks are safe under concurrency. Parallelism leverages resources when independent work exists; it does not replace eliminating redundant work or fixing slow repositories.

## 13. Measuring Time with Gradle Profiles and Logs

Start with:

```bash
./gradlew test --profile
```

Gradle can generate a profile report in the build's reports directory, typically under:

```text
build/reports/profile/
```

The profile report provides timing data for the build and activities such as configuration, task execution, or dependency resolution depending on the version. Exact paths and report details may vary by version.

You can increase logging:

```bash
./gradlew test --info
```

Or inspect stack traces on failure:

```bash
./gradlew test --stacktrace
```

Build Scans can provide timelines and task/dependency details. Publishing scans depends on plugins, configuration, and organizational data-sharing policies; check for sensitive data before sharing.

If time before the first task is large, inspect initialization/settings, plugin resolution, buildscript classpath, per-project configuration, configuration cache hits/misses, and eagerly forced dependency resolution.

If the first task appears quickly but compile/test tasks take long, inspect dependency resolution/downloads, compile/runtime classpaths, CPU/RAM/disk, test processes, external services, and task inputs/outputs.

## 14. Diagnosing Dependency Resolution

Inspect the dependency graph:

```bash
./gradlew :app:dependencies --configuration compileClasspath
```

This command can trigger resolution of the configuration. Do not treat it as an entirely zero-impact measurement; note that the command itself requests dependency resolution.

Find out why a version was chosen:

```bash
./gradlew :app:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

`dependencyInsight` helps analyze version conflicts and constraints, not network performance. If slow downloads are suspected, check `--info` logs, Build Scans, or repository manager logs.

You can compare two runs:

```bash
./gradlew test --offline
./gradlew test --refresh-dependencies
```

- `--offline` checks whether the build can use caches without network access.
- `--refresh-dependencies` requests re-checking dependency status.

Do not compare a single run and draw firm conclusions. Results also depend on task outputs, daemon, filesystem cache, network, and build state. Repeat under controlled conditions.

## 15. Maven Lifecycle and Execution Time

Maven has a lifecycle model composed of phases. For JAR packaging, common phases include:

```text
validate
   |
compile
   |
test
   |
package
   |
verify
   |
install
   |
deploy
```

Each phase can have one or more plugin goals bound to it. When running:

```bash
mvn verify
```

Maven executes phases preceding `verify` in lifecycle order along with their bound goals.

Maven must also read POMs, inherit parents, apply profiles, build the effective model, and resolve plugins and dependencies before executing goals. Time before the compiler or tests may come from model building, plugin resolution, or dependency resolution.

### Maven Model Building

Before executing goals, Maven constructs the project model from:

- The current POM.
- Parent POMs.
- Properties and interpolation.
- Dependency management.
- Plugin management.
- Activated profiles.
- Modules in the reactor.

Complex parent POMs or many profiles can increase preparation time. Plugins are also resolved when Maven needs to execute goals.

### Dependency Resolution

Maven reads metadata and downloads dependencies by scope. Dependencies needed for compile, test, or runtime may be resolved at different points in the lifecycle. Slow repositories can make Maven spend time before compilation or tests begin.

### Goal Execution

Once preparation is complete, plugin goals perform compilation, testing, packaging, reporting, or deployment. This is the closest equivalent to task execution in Gradle, though Maven uses lifecycle/goals rather than a task graph of the same model.

## 16. Measuring and Diagnosing Maven

Run:

```bash
mvn -B -ntp test
```

- `-B` enables batch mode.
- `-ntp` disables transfer progress output so CI logs are easier to read.

When debugging is needed:

```bash
mvn -X test
```

`-X` enables very verbose debug output. Logs can be long and contain sensitive paths or properties depending on plugins; review before saving or sharing.

Inspect the dependency graph:

```bash
mvn dependency:tree
```

Inspect the effective POM:

```bash
mvn help:effective-pom
```

These commands help understand configuration and graphs, though they do not replace measuring time with a profiler or CI timeline.

Maven typically stores downloaded artifacts in the local repository, defaulting to `.m2/repository` under user home. When artifacts are already present and considered valid, Maven can reuse them instead of re-downloading.

Offline mode:

```bash
mvn -o test
```

If required dependencies or plugins are missing from the local repository, the build fails instead of accessing the network.

Updating snapshots:

```bash
mvn -U verify
```

`-U` tells Maven to check for updated snapshots and missing releases. It does not mean all release dependencies are always re-downloaded from scratch.

## 17. Maven Parallel Builds

Maven can execute independent modules in the reactor in parallel:

```bash
mvn -T 1C verify
```

`-T 1C` requests a thread count based on core count according to Maven's rule. You can specify a fixed thread count, such as `-T 4`.

Parallel reactor builds can reduce duration when modules are independent. However, if tests or plugins contend over databases, ports, the filesystem, or shared resources, parallel execution can cause failures or slower builds.

Do not enable parallelism simply because a build is long. Identify whether the slowness is in model/dependency resolution or goal execution; thread count does not solve every cause.

## 18. Comparing Gradle and Maven

| Activity | Gradle | Maven |
|---|---|---|
| Reading build structure | Initialization and settings evaluation | Reading POMs, building Maven model/reactor |
| Build configuration | Configuration phase | Model building and plugin/lifecycle preparation |
| Downloading plugins | Plugin management/build logic resolution | Plugin resolution |
| Resolving application dependencies | Configuration resolution when needed | Dependency resolution per project/goal |
| Downloading artifacts | Dependency cache and repositories | Local repository and remote repositories |
| Work planning | Task graph | Lifecycle phases and plugin goals in reactor |
| Execution | Task actions | Plugin goals |
| Output reuse | `UP-TO-DATE`, build cache | Some plugins support incremental/caching; model differs from Gradle |
| Reducing repeated configuration | Configuration cache | Maven model/plugin behavior and plugin-level optimizations |
| Parallelism | Task/project execution per configuration | Reactor parallelism via `-T` |

Do not try to map every Maven detail to a Gradle phase or vice versa. The two tools have different models. This table only helps identify conceptually comparable activities.

## 19. Factors Increasing Configuration Time in Gradle

### Many Projects or Included Builds

Builds with many projects may need to evaluate numerous build scripts and plugins. Included builds or separate build logic can also increase initialization work.

### Build Scripts Doing Work Outside Configuration

Examples include traversing tens of thousands of files, reading large files, spawning processes, querying the network, or eagerly resolving dependencies.

### Heavy Plugin Configuration

Plugins may scan sources, analyze the project model, or register many tasks. Older plugins may not take advantage of lazy configuration well.

### Eager Task Creation

Using eager APIs to create/configure every task unnecessarily makes the configuration phase heavier. Prefer `tasks.register` and `tasks.named` where appropriate.

### Not Reusing Configuration

If build scripts or plugins are incompatible with the configuration cache, Gradle may have to re-configure on every invocation.

### How to Diagnose

- Use `--profile` or Build Scan.
- Check configuration time per project.
- Inspect plugins and build logic.
- Search for file/network/process access during configuration phase.
- Check configuration cache hits/misses and miss reasons.

## 20. Factors Slowing Dependency Downloads

- **Slow repository responses:** check latency, DNS, proxy, TLS, and repository server health.
- **Cold cache:** new runners or fresh user homes lack metadata/artifacts.
- **Dynamic versions and snapshots:** flexible selectors or changing modules may require periodic metadata checks.
- **Too many repositories:** unnecessary repositories or unclear content filters can cause resolution to probe multiple sources.
- **Plugins pulling many dependencies:** plugins have their own dependency graphs and must be downloaded before project configuration completes.
- **Unshared caches in CI:** if each job uses a fresh Gradle user home or Maven local repository, artifacts must be re-downloaded.

You can use CI platform caches or a repository proxy, provided cache keys and invalidation are well designed.

## 21. Factors Slowing Task Execution

- **Compilation:** large source volume, annotation processors, compiler options, generated sources, or toolchain overhead.
- **Tests:** slow tests, sequential tests, application context startup, databases/containers, network, or timeouts.
- **Resource processing:** copying many files, template filtering, compressing, or transforming resources.
- **Static analysis:** Checkstyle, PMD, SpotBugs, and similar tools scanning multiple modules.
- **Packaging:** building fat JARs, compressing assets, signing artifacts, or building images can be CPU- and I/O-intensive.
- **External tools:** Docker, Node, npm, native compilers, or external scripts with their own startup and caches.

Identify the specific task consuming time and analyze its inputs/outputs, CPU, memory, disk, processes, and network usage.

## 22. A Controlled Performance Measurement Workflow

To avoid optimizing based on guesswork:

1. Choose a representative build command, such as `./gradlew clean test` or `mvn clean verify`.
2. Record commit, JDK, build tool version, OS, runner, and cache state.
3. Measure a cold build in a clean cache environment if evaluating dependency downloads.
4. Measure a warm build when dependencies and output caches are present.
5. Use profiles/timelines to determine configuration, resolution, and task execution times.
6. Identify the task or activity consuming the most time.
7. Change one factor at a time, such as configuration cache, repository proxy, or test parallelism.
8. Re-run under equivalent conditions and compare multiple runs.
9. Verify correctness: builds/tests must preserve the same results.
10. Document changes and evidence so the team can re-verify.

| Run Type | Typical State | What It Measures |
|---|---|---|
| Cold dependency cache | Required artifacts/metadata missing | Initial repository and download cost |
| Warm dependency cache | Dependencies already cached | Remaining resolution and task costs |
| Warm task outputs | Task inputs/outputs unchanged | `UP-TO-DATE` or build cache reuse |
| Configuration cache hit | Matching build configuration stored | Reduced configuration cost |
| Clean build | Project outputs deleted | Compile/test/package cost from scratch, dependency cache may still be warm |

`clean` normally deletes project outputs, which does not mean clearing the Gradle dependency cache or Maven local repository. Thus, `clean test` does not automatically create a cold dependency cache.

## 23. Do Not Confuse Clean Builds with Cold Caches

```bash
./gradlew clean test
```

This command deletes project outputs and then runs tests. Gradle can still reuse downloaded dependencies and the configuration cache if conditions match.

To check dependencies offline:

```bash
./gradlew test --offline
```

To check fresh resolution:

```bash
./gradlew test --refresh-dependencies
```

To check whether task outputs can be reused, re-run the same task with the same inputs and inspect `UP-TO-DATE`/`FROM-CACHE` statuses. Do not merge measurements with different goals into a single number.

## 24. CI Caches: Choosing the Right Data to Store

In CI, you can cache:

- Gradle user home or appropriate dependency cache directories.
- Maven local repository.
- Wrapper distribution.
- Certain output caches if supported by the build tool and pipeline.
- Dependency verification/lock metadata stored in the repository as source input.

Do not blindly cache the entire workspace. Stale outputs can make builds confusing if tasks fail to declare inputs/outputs properly or cache keys do not fully reflect the environment.

### Gradle CI Cache

Dependency caching can reduce download times on fresh runners. Gradle remote build cache can share task outputs across builds if tasks are cacheable and inputs are properly declared.

- Dependency cache stores library metadata and artifacts.
- Build cache stores task outputs.

### Maven CI Cache

The Maven local repository holds downloaded dependencies and plugins. Caching the repository directory can reduce network time, though you must avoid unsafe concurrent writes to a shared cache across multiple unmanaged jobs or processes.

Cache keys can be based on OS, JDK, build files, or wrapper version depending on the CI platform. Keys that are too broad can cause incompatible caches; keys that are too narrow can cause frequent cache misses.

## 25. Optimizing Configuration Time in Gradle

Useful directions typically include:

- Prefer lazy task registration with `tasks.register`.
- Configure existing tasks with `tasks.named`.
- Use `configureEach` instead of eager configuration where appropriate.
- Avoid resolving dependencies in build scripts before tasks need them.
- Avoid traversing large filesystems or invoking processes/network during the configuration phase.
- Move shared logic into convention plugins with clean APIs.
- Enable the configuration cache after resolving compatibility issues.
- Reduce unnecessary plugins or heavy configuration.
- Avoid creating unused tasks and project models.

Do not remove needed tasks or dependencies just to reduce time. The goal is to avoid unnecessary work and defer work until needed.

## 26. Optimizing Dependency Resolution and Downloads

- Use reliable, stable repositories close to runners.
- Use an organizational repository proxy/cache where appropriate.
- Pin versions and use explicit platforms/BOMs.
- Avoid dynamic versions or snapshots in release builds.
- Limit redundant repositories and configure content filters.
- Use CI dependency caching with sensible keys.
- Refresh dependencies only intentionally.
- Inspect plugin resolution separately from application dependencies.
- Do not re-download unnecessary artifacts in every task action.

If the build is only slow on the first run, caching may be the main solution. If warm builds are still slow on resolution, check metadata refresh, repositories, and dynamic versions.

## 27. Optimizing Task Execution

- Identify the slowest tasks via profiles/timelines.
- Ensure task inputs/outputs are declared properly.
- Avoid causing tasks to re-run due to timestamps or unstable inputs.
- Enable the build cache for cacheable tasks where appropriate.
- Optimize test setup and eliminate duplicate tests.
- Use parallel execution when tasks are independent and resources allow.
- Reduce unnecessary file/resource processing.
- Optimize annotation processors and generated sources.
- Separate heavy integration tests from fast feedback loops when workflow permits.
- Re-measure after each change.

## 28. Diagnostic Example: Build Slow Before the First Task

Situation: running `./gradlew test`, the terminal sits silent for about 25 seconds before `:compileJava` appears.

Possible causes lie in:

- Gradle daemon startup or JVM startup.
- Initialization/settings evaluation.
- Plugin resolution.
- Configuration of many subprojects.
- Eagerly forced dependency resolution.
- Configuration cache miss.

How to investigate:

1. Run with `--info` and `--profile`.
2. Inspect configuration time per project.
3. Check plugin management and buildscript classpath.
4. Search for code accessing `.files`, `.get()`, or resolving configurations in build scripts.
5. Check whether the configuration cache is being reused.
6. Compare the first run and subsequent runs under the same conditions.

Do not increase worker counts before knowing whether task execution has even started.

## 29. Diagnostic Example: Build Slow at `compileJava`

Situation: configuration is fast, yet `:app:compileJava` takes 40 seconds and logs show heavy download activity.

The cause may be an uncached compile classpath or dependency resolution needing new metadata/artifacts.

How to investigate:

1. Check whether `:app:compileJava` actually executes.
2. Inspect `compileClasspath` using `dependencies`.
3. Check repositories and `--info` logs.
4. Identify which JARs are downloaded and request durations.
5. Compare against an offline run if the cache is already populated.
6. Inspect annotation processors and the compiler once dependencies are ready.

If the compile task takes long even when dependencies are cached, examine CPU, source count, annotation processors, and compiler behavior instead of continuing to tune repositories.

## 30. Diagnostic Example: Slow Maven Tests

Situation: `mvn test` spends significant time before Surefire begins.

Possible causes:

- Maven is downloading plugins or dependencies.
- Parent POMs/profiles make model building complex.
- Repositories are slow.
- Compiler plugin or annotation processors need to resolve artifacts.

If Surefire starts promptly but tests drag on, the cause may be test setup, databases, external services, or test concurrency.

How to investigate:

1. Use `mvn -B -ntp test` for cleaner CI logs.
2. Use `mvn -X test` when deep debugging is needed.
3. Check whether the local repository caches dependencies.
4. Use `mvn dependency:tree` to inspect the graph.
5. Check Surefire reports to find slow tests.
6. Separate compile and test times by running the corresponding goals.
7. Re-measure under recorded warm/cold conditions.

## 31. Quick Decision Table

| Symptom | What to Check First | Suggested Tools |
|---|---|---|
| Slow before the first task | Initialization/configuration/plugin resolution | Gradle `--profile`, Build Scan, `--info` |
| Slow finding plugins | Plugin repositories and build logic classpath | Plugin management, resolution logs |
| Slow when compile classpath is built | Dependency resolution/downloads | `dependencies`, `dependencyInsight`, repository logs |
| First run slow, subsequent runs much faster | Cold dependency cache or task output cache | Cold/warm comparison, offline mode |
| Configuration slow every time | Build scripts/plugins, configuration cache | `--configuration-cache`, profile report |
| Compile task runs long | Compiler, annotation processors, source count | Task timing, compiler logs |
| Test task runs long | Test bodies, test workers, external services | Test reports, test logging |
| Package task runs long | Archiving, compression, signing, image creation | Task profile, process/I/O |
| Maven slow before goals | POM model, plugin/dependency resolution | `mvn -X`, effective POM |
| Maven slow inside Surefire | Test execution | Surefire reports and test logs |

## 32. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Dependency download is always a separate phase after configuration | Resolution/downloads can occur when configuration or tasks require dependencies. |
| Configuration time is only reading build files | It also includes script evaluation, applying plugins, building models, and potentially eager work. |
| Every task in the graph executes its action | Tasks can be `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED`. |
| `clean` deletes all caches | `clean` typically deletes project outputs, not the user dependency cache. |
| Build cache reduces configuration time | Configuration cache reuses configuration results; build cache reuses task outputs. |
| `--refresh-dependencies` always re-downloads every JAR | Gradle refreshes cache state and performs required checks; valid artifacts may be reused. |
| Adding workers always makes builds faster | It helps only when independent work exists and resources are not saturated. |
| Maven `-T` solves slow repositories | It increases reactor parallelism; it does not eliminate network latency or model building. |
| Running offline is a way to update dependencies | Offline mode only uses existing caches and does not contact repositories. |
| Total build time is enough to find bottlenecks | Timelines/profiles and phase separation are needed. |

## 33. Checklist for Measuring and Optimizing a Slow Build

Before changing configuration, record:

- Exact build command and measurement target.
- Commit, JDK, Gradle/Maven version, and OS.
- Whether the build uses cold or warm caches.
- Time from command invocation to the first task.
- Per-project configuration time if available.
- Dependency resolve/download time.
- Which tasks take the most time.
- Whether tasks executed, were `UP-TO-DATE`, or were `FROM-CACHE`.
- Whether CPU, RAM, disk, and network are saturated.
- Which plugins or build logic perform eager work.
- Whether CI caches dependencies and outputs appropriately.
- Whether optimizations preserve compile/test/package results.

## 34. Process for Choosing the Right Optimization Direction

```text
Slow build
   |
   v
Time mostly before first task?
   |
   +-- Yes --> Check initialization/configuration/plugins
   |             |
   |             +--> Eager build scripts?
   |             +--> Slow plugin resolution?
   |             +--> Configuration cache miss?
   |
   +-- No
          |
          v
Time mostly in dependency resolution/download?
          |
          +-- Yes --> Check repositories, caches, metadata, version selectors
          |
          +-- No
                 |
                 v
           Task execution slow?
                 |
                 +--> Compiler / annotation processors
                 +--> Tests / external services
                 +--> Static analysis
                 +--> Packaging / I/O
```

After identifying the slow portion, apply the corresponding fix:

- Slow configuration: reduce eager work, optimize plugins/build logic, use configuration cache when compatible.
- Slow downloads: use caches, repository proxies, pin versions, and control refreshes.
- Slow tasks: optimize inputs/outputs, build cache, tests, compiler, I/O, or parallelism based on evidence.

## 35. Practical Principles

Configuration time, dependency download time, and task execution time are three perspectives to separate when analyzing build performance. Gradle has initialization/configuration/execution phases, while dependency resolution can occur at various points depending on how the build is written. Maven builds its model, resolves plugins/dependencies, and then executes lifecycle goals. Both have caches and parallelism mechanisms, serving different types of work.

When a build is slow, measure before optimizing. Determine whether time is spent before the first task, during resolution/downloads, or inside specific tasks. Then use the corresponding tools: Gradle profile/configuration cache/dependency insight, Maven debug/effective POM/dependency tree, repository logs, and task reports. An optimization is valuable only when it reduces the target time while preserving build correctness and reproducibility.
