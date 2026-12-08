# Distinguishing the dependency cache, build cache, and configuration cache in Gradle

## 1. Goal: understanding the three questions that Gradle caches answer

When building a Java project with Gradle, the word "cache" can refer to **three different mechanisms**. They can all operate in a single run, yet they store **different kinds of data**, have different hit/miss conditions, and are not "fixed" by the same command.

- **Dependency cache:** "Have the metadata and JAR artifacts that the build needs from repositories already been downloaded/resolved in a previous run?" It reduces downloads and network round trips during dependency resolution.
- **Build cache:** "Given the same inputs, has Gradle previously produced these **task outputs** in any earlier build?" It can **restore the result** instead of re-running an expensive task.
- **Configuration cache:** "Given the same task request and corresponding configuration inputs, can Gradle reuse the **configured task graph** computed in the previous build?" It reduces the cost of the **configuration phase**.

The three layers solve three different kinds of work:

```text
1. Resolve dependencies       -> Dependency cache (metadata/artifacts)
2. Configure build/task graph -> Configuration cache (configured graph/state)
3. Execute/cache task outputs -> Up-to-date checks + Build cache
```

The diagram above is a **learning model**; in a real build, dependency resolution may happen during configuration or execution depending on the API, and the configuration cache may also store resolved dependency state. Do not treat the three steps as a strict absolute order for every Gradle build.

**This lesson belongs to Build Tool Gradle -> Cache Layers.** You will learn how to use the three caches, recognize hits/misses from logs, understand how `UP-TO-DATE` differs from `FROM-CACHE`, configure a local/remote build cache, analyze `--offline` and `--refresh-dependencies`, and try a Java 17+ lab with Groovy DSL and a custom `@CacheableTask`.

## 2. One-minute comparison table

| Criterion | Dependency cache | Build cache | Configuration cache |
| --- | --- | --- | --- |
| What does it store? | Module/version metadata, artifact files, and resolution results for reuse when needed. | **Task/artifact transform outputs** computed from inputs and implementation. | **Configured task graph/state**, task dependencies, task properties, and resolved configurations. |
| Question answered | "Do I need to download libraries again?" | "Do I need to run this work again?" | "Do I need to configure the build again?" |
| Primary unit | Module coordinates, repository identity, metadata/artifacts. | Task output cache key (implementation, inputs, outputs...). | Cache entry for **task requests** and configuration inputs. |
| Enabled by default? | **Yes**, Gradle caches dependencies automatically. | **Not enabled by default** in Gradle 9.9 documentation; enabled via flag/property. | **Not enabled by default** in Gradle 9.9 documentation; enabled via flag/property. |
| Quick enable | No separate flag needed. | `--build-cache`. | `--configuration-cache`. |
| Persistent enable | Configure TTL/repository policy when needed. | `org.gradle.caching=true`. | `org.gradle.configuration-cache=true`. |
| Common location | `$GRADLE_USER_HOME/caches/modules-2/`. | Local build cache in `$GRADLE_USER_HOME/caches/` or a custom directory; a **remote build cache** can be added. | `<root-build>/.gradle/configuration-cache/`. |
| Shareable across agents? | A safely provisioned/copied dependency cache mechanism can be used; pay attention to locking/repository provenance. | **Yes**, via a configured remote build cache. | **Not shared across machines** per current documentation; usually build-local state. |
| Observable sign | Fewer HTTP requests/downloads; `--offline` resolves when artifacts are already present. | `FROM-CACHE` on a cacheable task. | Log messages like "configuration cache entry stored/reused"; the configuration phase can be skipped. |
| When Java source changes | Not necessarily re-downloading libraries. | Relevant task cache key/input changes -> executes or hits cache with matching output. | Can still reuse configuration if source files are only **task inputs**, not config inputs. |
| When build.gradle changes | The dependency graph may change and require resolution. | Build logic/task implementation or task inputs may change the key. | Usually invalidated because a configuration input changed. |

**Key distinction:** the file `commons-lang3-3.17.0.jar` in the dependency cache is **not** the output `CacheDemo.class` of `compileJava`. Likewise, a cache entry for the `compileJava` task cannot replace Gradle knowing **which tasks** must run and how tasks are configured.

## 3. Gradle build lifecycle and where caches sit

Gradle divides the lifecycle into **initialization -> configuration -> execution**.

1. **Initialization:** reads settings, builds the project hierarchy, and processes settings plugins/build boundaries.
2. **Configuration:** evaluates build scripts/plugins, configures tasks and the task graph. During this phase or when Gradle needs an artifact classpath, dependency resolution can occur.
3. **Execution:** checks task inputs/outputs, skips unnecessary tasks, loads outputs from the build cache if applicable, or runs actual actions.

High-level execution path:

```text
Start Gradle invocation
         |
         v
Read settings / build environment
         |
         v
Has reusable configuration cache entry?
       /   \
     Yes    No
      |      |
      |      +--> Configure projects/tasks and store entry
      |                  |
      +------------------+
         |
         v
Scheduled task graph
         |
         v
For each relevant task:
  - no work / NO-SOURCE / skipped?
  - local outputs valid? -> UP-TO-DATE
  - outputs missing and cacheable, key hit? -> FROM-CACHE
  - otherwise execute task action -> SUCCESS / FAILED
         |
         v
Build result
```

This is a simplified flow: Gradle also performs validation, incremental execution, artifact transforms, work avoidance, and parallel execution. **The dependency cache is not itself a "FROM-CACHE" branch**: dependency downloads can be avoided even when the `compileJava` task actually executes.

### 3.1. A cache hit does not mean "the entire build does nothing"

For example, all of the following can happen at the same time:

- Configuration cache **REUSED**: Gradle does not need to re-evaluate `build.gradle` in the normal way.
- Dependency cache **HIT**: external JARs are already present; no re-download is needed.
- `:compileJava UP-TO-DATE`: bytecode exists in the workspace and inputs/outputs have not changed.
- `:test FROM-CACHE`: the output of another cacheable task is restored.
- `:run` still **EXECUTES**: the application needs to run to print stdout.

Therefore, asking "Gradle cached it, why did a task still run?" is not enough for diagnosis. You must state the exact **cache layer, task, input, and outcome**.

## 4. Dependency cache — caching libraries and resolution results

### 4.1. What is inside the dependency cache?

When a project declares:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

Gradle needs to identify the module `org.apache.commons:commons-lang3:3.17.0`, its metadata (POM/Gradle module metadata if available), dependency/variant graph, and appropriate artifact. The cache stores this information so subsequent runs do not repeat every network request and download.

The typical location is:

```text
~/.gradle/caches/modules-2/
    files-2.1/
        org.apache.commons/
            commons-lang3/
                3.17.0/
                    ...
    metadata-.../
        ...
```

The internal structure, metadata/hash directory names, and exact locations may change across Gradle releases. Do not hardcode the `files-2.1` path into a build script or Java application; let Gradle resolve the dependency and provide the classpath.

**Gradle User Home** defaults to `~/.gradle` on Unix and the `.gradle` directory in the user profile on Windows, unless `GRADLE_USER_HOME`, `-g`, or a corresponding setting is used. **Do not confuse Gradle User Home with the root project's `.gradle/`**: the two locations serve different purposes.

### 4.2. The cache holds metadata and artifacts — not just a set of JARs

Gradle may have downloaded POM/module metadata and built the graph without needing the JAR bytecode yet for the current task. For example:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

This command lets you inspect the dependency graph; it **does not guarantee that all binary artifacts have been downloaded**. Conversely, `compileJava` needs the compiler classpath and typically causes the relevant JARs to be resolved/downloaded. When doing the `--offline` lab, **warm** a real task that uses that artifact.

### 4.3. Fixed-version libraries vs. dynamic versions

There are three cases:

| Declaration | Characteristics |
| --- | --- |
| `implementation 'org.apache.commons:commons-lang3:3.17.0'` | Fixed version. Gradle reuses the cache if the data matches and revalidation is not needed. |
| `implementation 'com.example:library:2.+'` | **Dynamic version**: Gradle needs to know which version currently matches `2.+`, typically caching the version selection result with a TTL. |
| `implementation 'com.example:library:1.0-SNAPSHOT'` | **Changing module**: metadata/artifacts can change even though coordinates do not, requiring rechecks according to TTL/changing status. |

By default, Gradle caches **dynamic version selection** and **changing modules** for about **24 hours** according to current dependency caching documentation. This can be adjusted independently in **Groovy DSL**:

```groovy
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
    resolutionStrategy.cacheChangingModulesFor 4, 'hours'
}
```

This is an **optional configuration**, not included in the baseline lab. Choose the TTL based on requirements and repository policy; too short a TTL causes builds to constantly check the remote, while too long a TTL risks keeping stale snapshots/version selections.

To explicitly declare a module that is "republished under the same version" as changing:

```groovy
dependencies {
    implementation('com.example:custom-lib:1.0.0') {
        changing = true
    }
}
```

This is an **illustrative fragment** using a hypothetical module `com.example:custom-lib`; it cannot run on its own if the repository does not contain that artifact. For release libraries, avoid republishing under the same coordinates, and use immutable versions along with dependency locking/verification when reproducibility is required.

### 4.4. Repository identity and download provenance

Gradle records artifacts together with repository/metadata provenance: different repositories can serve different bytes for the same `group:name:version`. The cache is not an arbitrary file list shared indiscriminately across all repositories.

Consequences:

- If you switch from `mavenCentral()` to a private repository or change repository order/filters, Gradle may need to re-query and may not use cached artifacts from another source in the way you expect.
- A private artifact cached on machine A does not mean machine B, using a different repository policy, can resolve it in `--offline`.
- Do not copy a JAR directory out of the dependency cache and have consumers reference it by absolute path; doing so bypasses metadata/variant/security policies and easily breaks when Gradle cleans the cache.
- For CI, use controlled artifact repository proxies/mirrors, dependency locking/verification, and explicit cache policies.

### 4.5. The --offline flag: use existing cache, do not fabricate artifacts

```bash
./gradlew compileJava --offline --console=plain
```

`--offline` instructs Gradle dependency resolution **not to access remote repositories** and instead rely on what is already cached. It is useful when disconnected from the network or when you want to detect unprepared dependencies.

If required artifacts/metadata are missing, the build **fails**, even if the Java source has not changed. That **does not prove the build cache or configuration cache is broken**.

**Important limitation:** if the Gradle Wrapper distribution is not yet present, the Wrapper itself may need to download Gradle before `--offline` is processed by Gradle. A custom Gradle task that makes HTTP calls on its own is also not necessarily blocked solely by `--offline`; this flag is not a firewall for every process.

### 4.6. The --refresh-dependencies flag: refresh resolution, do not delete all caches

```bash
./gradlew compileJava --refresh-dependencies --console=plain
```

Gradle rechecks metadata/artifacts against repositories and recomputes dynamic/changing selections as appropriate. It **does not force re-downloading all bytes**: it can use HTTP HEAD/checksums or cached content if the server indicates the artifact has not changed.

**Do not equate**:

- `--refresh-dependencies` != `clean`.
- `--refresh-dependencies` != deleting `$GRADLE_USER_HOME/caches`.
- `--refresh-dependencies` != `--rerun-tasks`.
- `--refresh-dependencies` does not mean the build cache/task outputs or configuration cache are deleted.

If your goal is to observe **dependency resolution itself** when the configuration cache is enabled, you can run it in isolation:

```bash
./gradlew compileJava --no-configuration-cache --refresh-dependencies --console=plain
```

This syntax isolates the experiment from reusing a configured task graph; it is **not required by default in every project**. In a real build with the configuration cache, Gradle can store resolved dependency state and change how/when resolution runs; read the logs for the right mode.

### 4.7. Dependency cache and security

The dependency cache is a **performance cache**, not a trust certificate for artifacts. To reduce supply-chain risk:

- Use managed HTTPS repositories; limit unnecessary repositories and avoid HTTP fallbacks.
- Pin release versions, and limit dynamic versions/changing modules in release CI.
- Apply **dependency verification** (checksums/signatures per policy), dependency locking, and repository content filters where appropriate.
- Never manually modify cached JAR binaries or disable verification just to get a "cache hit."
- Do not delete the entire Gradle User Home when only a single dependency is missing; identify the coordinate, repository, credentials, and network error first.

## 5. Build cache — caching task outputs, not libraries

### 5.1. When are task outputs reused?

Gradle can determine that a task previously received the **same inputs and the same implementation**, and that the cacheable task's outputs were stored. When the workspace outputs are no longer present, Gradle fetches the stored copy from the build cache instead of re-running the work.

Example with `compileJava`:

```text
src/main/java/example/CacheDemo.java
                  |
                  v
             :compileJava
                  |
                  v
    build/classes/java/main/example/CacheDemo.class
```

Dependency JARs such as Commons Lang are **input classpath** for compilation. Bytecode `CacheDemo.class` is the **task output**. The build cache lets Gradle reuse output bytecode if the cache key matches; it does not replace Maven Central or dependency resolution.

### 5.2. Enabling the build cache

For a single invocation only:

```bash
./gradlew compileJava --build-cache --console=plain
```

Or in the project/user `gradle.properties`:

```properties
org.gradle.caching=true
```

Disable for a single invocation:

```bash
./gradlew compileJava --no-build-cache --console=plain
```

**Per Gradle 9.9 documentation**, the build cache is **not enabled by default**. Having a local build cache directory configured by default **does not mean task output caching mode is enabled**. The build cache can be enabled via CLI or property without setting up a remote server.

### 5.3. What information makes up a cache key?

A cacheable task has a cache key influenced by:

- Implementation/task action classpath, including relevant plugin/build logic code.
- Names/values of **declared task input properties**.
- Input files, normalized paths, and file contents according to annotations.
- Names of declared output properties and factors required so outputs can be reused safely.
- Factors in Gradle input snapshotting/caching rules.

**Do not** naively assume the cache key is just a hash of the Java source. Changing the compiler/toolchain, options, plugin implementation, relevant classpath, or generated inputs can produce a different key. By design, the task path is not a direct input to the cache key, allowing outputs to be shared across matching tasks, though cacheability/relocatability and normalization determine the actual result.

To reuse outputs safely, a task must:

1. Produce **deterministic** outputs from declared inputs.
2. Declare all inputs (`@Input`, `@InputFiles`, `@Classpath`...) and outputs (`@OutputFile`, `@OutputDirectory`...).
3. Have no unmodeled hidden inputs such as current time/random/environment.
4. Produce no significant side effects outside declared outputs.
5. Allow Gradle to determine that the task is genuinely **cacheable**.

### 5.4. @CacheableTask and built-in tasks

**Not every task is cacheable.** A custom task type usually must opt in with `@CacheableTask` and declare appropriate inputs/outputs. Gradle includes built-in cache-supporting tasks such as `JavaCompile`, `Test`, `Javadoc`, `ValidatePlugins`, and certain artifact transforms.

Conversely, `Copy`/`Jar` generally should not be cached like expensive computational tasks: copying/repacking can be fast, and not every task of those types reads/writes the build cache by default.

A task that only writes to the console, such as:

```groovy
tasks.register('sayHi') {
    doLast {
        println 'Hi'
    }
}
```

has no declared output files. **Do not** assume `--build-cache` makes this task cacheable or produces `FROM-CACHE`.

### 5.5. UP-TO-DATE vs. FROM-CACHE

This is a distinction learners must master:

| Gradle outcome | Meaning |
| --- | --- |
| `SUCCESS` (or task with no label) | Task actions executed successfully. |
| `UP-TO-DATE` | The workspace already has outputs and the input/output snapshots match; **no re-execution needed**. |
| `FROM-CACHE` | Task outputs were **restored from the build cache** with a matching cache key. |
| `NO-SOURCE` | A source-processing task has no sources to process. |
| `SKIPPED` | Task was skipped due to enabled/`onlyIf`/skip reason. |
| `FAILED` | Task execution failed. |

`UP-TO-DATE` **does not prove** the build cache is enabled: Gradle performs up-to-date checks even with `--no-build-cache`. `FROM-CACHE` **does not mean** Gradle just fetched a Maven dependency from the Internet; it is a task-output restoration.

If the workspace already has outputs and is considered up-to-date, Gradle usually **does not need to consult the build cache** for that task. To demonstrate `FROM-CACHE`, you need to remove local outputs (such as via `clean`) while **preserving the build cache**.

### 5.6. Local vs. remote build cache

The build cache has:

- **Local cache:** on the current machine (located by default in Gradle User Home). A Gradle invocation can retrieve outputs from an earlier build on the same machine, even after `clean`.
- **Remote cache:** an internal HTTP/cache service or compatible backend that can share cacheable outputs across dev/CI machines. Organizations typically allow CI to **push** and developers to **pull only** to limit untrusted artifacts.

When both caches are active, Gradle checks local first and then remote; if loaded from remote, that entry can be saved locally for next time. **A remote cache only works when configured**; it does not appear merely from enabling `--build-cache`.

### 5.7. Configuring local/remote cache in settings.gradle

**Local-only** example:

```groovy
buildCache {
    local {
        enabled = true
        push = true
    }
}
```

This is a fragment in `settings.gradle`, used when you want control over the local cache. You still need `--build-cache` or `org.gradle.caching=true` for Gradle to actually enable task output caching.

**Remote-only-as-addition** example (illustrative host; requires a valid endpoint to work):

```groovy
buildCache {
    local {
        enabled = true
        push = true
    }
    remote(HttpBuildCache) {
        url = 'https://cache.example.org/cache/'
        push = false
    }
}
```

This fragment **replaces** the local-only fragment if a remote cache is needed; do not paste both. `https://cache.example.org/cache/` is an illustrative URL, **not a guaranteed live server**. If a private cache requires authentication, obtain credentials through Gradle Providers/secrets; do not write plaintext tokens into Git. Do not disable certificate validation or use insecure HTTP just to "make the cache work."

**Distinguishing read/write permissions**: `enabled` controls whether the cache backend is used for reading; `push` controls whether outputs are written to the backend. Enterprise remote cache policies typically set `push = false` on developer machines.

## 6. Configuration cache — caching configuration and the task graph

### 6.1. Build configuration can be very expensive

Every time `./gradlew test` runs, Gradle normally reads settings/build scripts, loads plugins, configures projects/tasks, builds the task graph, and may resolve part of the dependencies. With hundreds of modules/convention plugins, this phase can take significant time even when all tasks are `UP-TO-DATE`.

**Configuration cache** stores the **configured task graph and state** so that on subsequent runs with the same task requests/configuration inputs, Gradle can **skip the configuration phase** and restore the task graph directly.

Enable for a single run:

```bash
./gradlew help --configuration-cache --console=plain
```

Enable persistently in `gradle.properties`:

```properties
org.gradle.configuration-cache=true
```

Disable for an invocation when debugging:

```bash
./gradlew help --no-configuration-cache --console=plain
```

Per Gradle **9.9** documentation, the configuration cache is not yet enabled by default; it is targeted to become the default in Gradle 10. When using a different future Gradle version, check that version's own documentation.

### 6.2. What does the configuration cache store?

A cache entry includes:

- The set of selected tasks and task dependency relationships.
- Task configuration state (inputs, outputs, properties/serialized state).
- Relevant resolved configurations, artifact metadata, and classpath state needed for that graph.
- Information about **configuration inputs** to check whether the entry is still reusable.

It **does not store all compile/test task results to replace the build cache**, nor does it contain a copy of Maven Central libraries like the dependency cache.

Typical **location**:

```text
<root-build>/
└── .gradle/
    └── configuration-cache/
        ...
```

This is **project-local state**, not the `$GRADLE_USER_HOME/caches/modules-2` directory or a remote build cache. The configuration cache is currently not shared across developers/CI machines as simply as an HTTP remote build cache. Some cache restoration mechanisms in CI may help bring the state back to an appropriate machine per separate documentation, but do not assume it is a network service following the build cache protocol.

### 6.3. Miss/store/reuse

Run the same task request twice:

```bash
./gradlew help --configuration-cache --console=plain
./gradlew help --configuration-cache --console=plain
```

Assuming unchanged settings/plugins/environment and a compatible build:

- The first run is a **miss**: Gradle configures the build and then **stores** the cache entry.
- The next run is a **hit**: Gradle **reuses** the entry, skipping the configuration phase.

Logs usually contain messages like "Configuration cache entry stored" or "Configuration cache entry reused"; the exact wording can vary by Gradle version, warning mode, and console settings. Do not confuse this message with a task-level `FROM-CACHE` outcome.

### 6.4. When is the configuration cache invalidated?

The cache entry must be reconfigured if **configuration inputs** tracked by Gradle change, such as:

- `settings.gradle`, `build.gradle`, applied scripts, or build logic/plugin classpath changes.
- Relevant Gradle properties, system properties, and environment variables read during configuration change.
- External files read during the configuration phase (and tracked by Gradle) change.
- A different task request or build configuration parameters affecting the graph.
- Certain Gradle/CI/environment changes that make the cache key/state incompatible.

**Modifying a `.java` source file does not automatically invalidate the configuration cache.** If Java sources are only `@InputFiles` for `compileJava`, Gradle can reuse the configuration cache while only `compileJava` becomes out-of-date.

**Why be careful with configuration inputs?** If a plugin reads the network/processes in an untracked way during the configuration phase, Gradle may reuse stale state. With modern build logic, use `ProviderFactory`, `ValueSource`, or appropriate file content providers instead of reading dynamic data arbitrarily.

### 6.5. How the configuration cache and dependency resolution intersect

Gradle can now cache **resolved dependency state** as part of a configuration entry. On a hit, resolved configurations/files/metadata are restored instead of re-resolving the graph. This **does not turn the configuration cache into the dependency cache**: JAR bytes are still managed by the dependency artifact cache, and Gradle must still ensure the cache entry/configuration inputs are valid.

An easily misunderstood example:

- On the first run, `compileJava` is configured and resolves Commons Lang.
- On the next run, the configuration cache hits: Gradle does not have to re-evaluate all dependencies as a brand-new graph.
- If you want to actively check a Maven repository after a dependency graph or TTL change, use the appropriate explicit mode and read resolution logs; do not guess solely from the word "reused."

### 6.6. Compatibility requirements for build logic

The configuration cache imposes clear constraints on task implementations:

**Wrong in the model:**

```groovy
// ANTI-PATTERN: task action accesses the Project object.
tasks.register('badTask') {
    doLast {
        println project.version
    }
}
```

Inside the task action, `project.version` accesses the live Gradle Project model and can cause a configuration cache problem. A better approach is to capture an immutable value at configuration time and use managed task inputs:

```groovy
def releaseVersion = version.toString()
tasks.register('showVersion') {
    def snapshot = releaseVersion
    doLast {
        println snapshot
    }
}
```

**This snippet only illustrates avoiding reading `Project` at execution time**; in a production plugin, define a typed `@Input Property<String>` like the custom task lab below. Do not hold `Project`, `Gradle`, `Settings`, `Configuration`, or live JVM types in task state. Do not rely on deprecated `gradle.taskGraph.afterTask` / `buildFinished` listeners running after configuration: on a configuration cache hit, configuration callbacks are not re-registered in the old way.

**Do not "fix" incompatibilities by always using `--configuration-cache-problems=warn`.** The warn flag is only a diagnostic aid, can hide bugs that need fixing, and does not guarantee build success; the default usually fails when problems exist.

### 6.7. Cache state can contain sensitive data

The configuration cache serializes task state, which can include configuration with credentials if build logic handles them improperly. Gradle has an encryption mechanism for state, but you still need access control, local disk cleanup, and proper secret handling; do not put tokens/plaintext passwords into logs or cacheable outputs or share the entire directory indiscriminately.

**Unlike a remote build cache:** configuration state is sensitive internal data tied to the build/Gradle environment. Do not copy `.gradle/configuration-cache` directly to another machine expecting it to be compatible or safe like a remote task-output cache.

## 7. Runnable Java 17+ lab: observing all three caches in the same project

The lab has **a real Java application** depending on Apache Commons Lang to test the **dependency cache**, a `JavaCompile` task to test the **build cache**, and a custom `@CacheableTask` writing a text file for easy inspection of output/cache keys. `--configuration-cache` will show the configured graph being reused while tasks may still execute or be `UP-TO-DATE`.

### 7.1. Tools and directory structure

Prerequisites:

- JDK **17+** and a compatible Gradle Wrapper.
- Internet access or a local cache already containing `org.apache.commons:commons-lang3:3.17.0` for initial resolution.
- Linux/macOS shell or Windows PowerShell.

Directory tree:

```text
cache-layers-lab/
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── settings.gradle
├── build.gradle
└── src/main/java/example/CacheDemo.java
```

The Gradle Wrapper must be generated with `gradle wrapper` or `gradle init` using a compatible Gradle installation; `build.gradle` does not create wrappers by itself. A wrapper bootstrap may download the Gradle distribution, so initial network conditions are independent of the build's dependency caching.

### 7.2. File settings.gradle

```groovy
rootProject.name = 'cache-layers-lab'
```

### 7.3. Complete build.gradle file (Groovy DSL)

This file **has imports at the top**, which is allowed before the Gradle `plugins { }` block. `WriteGreeting` is a **custom task type written in Groovy inside the build script**, requiring no `buildSrc` or separate plugin build.

```groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

plugins {
    id 'application'
}

group = 'example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

application {
    mainClass = 'example.CacheDemo'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

@CacheableTask
abstract class WriteGreeting extends DefaultTask {
    @Input
    abstract Property<String> getRecipient()

    @OutputFile
    abstract RegularFileProperty getDestination()

    @TaskAction
    void writeGreeting() {
        def path = getDestination().get().asFile.toPath()
        Files.createDirectories(path.getParent())
        Files.writeString(
            path,
            "Hello, " + getRecipient().get() + "!\n",
            StandardCharsets.UTF_8
        )
    }
}

tasks.register('writeGreeting', WriteGreeting) {
    recipient.convention(
        providers.gradleProperty('greetingName').orElse('Gradle')
    )
    destination.convention(
        layout.buildDirectory.file('generated/greeting.txt')
    )
}
```

**Explanation of configuration blocks:**

1. `application` applies the Java plugin, providing `compileJava`, `run`, `jar`, `build`, and `clean`.
2. `repositories.mavenCentral()` and `implementation` force Gradle to resolve Apache Commons Lang; this provides the material to observe the **dependency cache**.
3. `application.mainClass` is used by `run`; the Java application code below uses `StringUtils.capitalize` from the real dependency.
4. `options.release = 17` specifies the Java API/bytecode target; requires a JDK compiler supporting `--release 17`.
5. `WriteGreeting` is annotated with **`@CacheableTask`** so the task type allows caching outputs, unlike an ad-hoc `Task.doLast` without declared outputs.
6. `@Input Property<String> recipient` tells Gradle that the `recipient` text is a changeable input that must affect the cache key.
7. `@OutputFile RegularFileProperty destination` defines the exact output file; `Files.createDirectories` only creates the parent of the declared output.
8. `@TaskAction` writes a **UTF-8 file** whose content depends strictly on the `recipient` input; it does not depend on current timestamps, randomness, or the network.
9. `providers.gradleProperty('greetingName').orElse('Gradle')` is a lazy provider. The task uses `Gradle` if no property is passed, or `Team` when the invocation includes `-PgreetingName=Team`.
10. `layout.buildDirectory.file(...)` declares the output via `ProjectLayout` at configuration time, and then inside the action only reads the task's managed property. This model is friendlier to the Configuration Cache.
11. Neither `org.gradle.caching=true` nor `org.gradle.configuration-cache=true` is configured in the baseline: we enable them with separate flags to observe each layer clearly.

**Do not copy the `WriteGreeting` class into a `.java` file**: it is a Groovy custom task class inside `build.gradle`. The **complete Java 17 source** is in the next file.

### 7.4. File src/main/java/example/CacheDemo.java

```java
package example;

import org.apache.commons.lang3.StringUtils;

public final class CacheDemo {
    private CacheDemo() {
    }

    public static void main(String[] args) {
        String who = args.length == 0 ? "Gradle" : args[0];
        String message = StringUtils.capitalize("hello");
        System.out.println(message + ", " + who + "!");
    }
}
```

`StringUtils.capitalize("hello")` returns `Hello`. The application's result **does not depend on the `writeGreeting` task**. The two parts demonstrate separate caches:

- `compileJava`/`run` need Commons Lang.
- `writeGreeting` only needs Gradle + Gradle's Java runtime, not Commons Lang to run the text generator, even though Gradle may still configure the Java project.

### 7.5. First build/run

Linux/macOS:

```bash
./gradlew clean run --args="Team" --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean run --args="Team" --console=plain
```

**Stdout printed by the Java application:**

```text
Hello, Team!
```

This is the output **of the Java main method**, not the full Gradle transcript. Gradle also prints task logs and success/failure depending on the version. On the first run, if Maven Central is not yet in the cache, Gradle may download metadata/JARs; afterward it reuses dependency artifacts via the dependency cache mechanism.

Do not expect the `:compileJava` task to definitely show `FROM-CACHE` on the first run: without a matching cached output yet, Gradle must compile.

## 8. Experiment A — Dependency cache with --offline and --refresh-dependencies

### 8.1. Warming a real dependency

Run:

```bash
./gradlew clean compileJava --console=plain
```

Because the source imports `org.apache.commons.lang3.StringUtils`, the compile classpath must contain the Commons Lang binary. When the build succeeds, the resolved metadata/JAR should be in the Gradle User Home cache.

Inspect the dependency graph:

```bash
./gradlew dependencies --configuration compileClasspath --console=plain
```

The output will include the relevant dependency `org.apache.commons:commons-lang3:3.17.0` (possibly with additional transitive metadata). **This only inspects the graph**; do not use the `dependencies` command alone as proof that JAR bytecode has been downloaded.

### 8.2. Testing offline

```bash
./gradlew compileJava --offline --console=plain
```

With artifacts and metadata warmed, the command can succeed even though Gradle is not allowed to access remote dependency repositories. On a fresh machine without caches, `--offline` can fail.

**Correct interpretation:** offline success proves Gradle has enough cached data for **this invocation**; it does not prove a build cache hit or configuration cache reuse.

### 8.3. Testing an intentional refresh

```bash
./gradlew compileJava --refresh-dependencies --info --console=plain
```

Gradle rechecks dependencies. When there are no changes, it may only perform metadata/HTTP conditional checks and reuse cached bytes; **it is not forced to re-download the JAR**. Running with `--info` helps observe resolution; exact output depends on the remote repository, cache freshness, and Gradle release.

### 8.4. Changing the version to see the right kind of cache miss

Change the dependency in `build.gradle` to **another valid version** provided by the repository, then run `compileJava`. Gradle may need to resolve the new module, while at the same time the `JavaCompile` cache key changes because the compiler classpath changed.

**Intersecting lesson:** a dependency change can cause a **dependency cache miss** and a **build cache miss** simultaneously, and changing `build.gradle` also usually invalidates the configuration cache. But those are **three different causes**, not a single cache.

## 9. Experiment B — Build cache with an output-producing custom task

The `writeGreeting` task has a declared input `recipient`, a declared output `destination`, and `@CacheableTask`. It is an ideal example for observing `UP-TO-DATE` and `FROM-CACHE`.

### 9.1. First run: execute + store output

```bash
./gradlew clean writeGreeting --build-cache --console=plain
```

The task writes the file `build/generated/greeting.txt` with content:

```text
Hello, Gradle!
```

**This is file content**, with a trailing newline; it is **not task stdout**. View the file on Unix:

```bash
cat build/generated/greeting.txt
```

Windows PowerShell:

```powershell
Get-Content .\build\generated\greeting.txt
```

When the task actually runs, Gradle can store the output in the local build cache because the task type is cacheable and the inputs/outputs are valid.

### 9.2. Second run: UP-TO-DATE, not necessarily FROM-CACHE

```bash
./gradlew writeGreeting --build-cache --console=plain
```

Because the output file is still present and inputs have not changed, Gradle typically reports:

```text
> Task :writeGreeting UP-TO-DATE
```

This is **local work avoidance**. The build cache is enabled, but Gradle does not need to restore the output from the cache. Do not claim `UP-TO-DATE` means "fetched the file from the remote cache."

### 9.3. After clean: FROM-CACHE if a matching cache entry exists

```bash
./gradlew clean writeGreeting --build-cache --console=plain
```

`clean` deletes project build outputs; it **does not automatically delete the local build cache in Gradle User Home**. If the first run stored the output, the corresponding code/inputs/Gradle configuration have not changed, and the cache entry is still present, the outcome of `writeGreeting` is typically:

```text
> Task :writeGreeting FROM-CACHE
```

Gradle **restored** `build/generated/greeting.txt` without executing the `writeGreeting()` action. The file content remains:

```text
Hello, Gradle!
```

**This is a conditional expectation, not guaranteed stdout on every machine.** If the cache is fresh, the cache entry was evicted, task implementation/configuration changed, the remote is unavailable, or the key differs, Gradle will execute the task and show `SUCCESS`. Both can be correct in terms of build correctness.

### 9.4. Changing a declared input: the task must produce different output

```bash
./gradlew writeGreeting -PgreetingName=Team --build-cache --console=plain
```

`recipient` changes from `Gradle` to `Team`, so the task cache key/input snapshot changes. If there is no matching cached output for Team yet, the task executes and writes:

```text
Hello, Team!
```

If an earlier build already stored the right output for Team, Gradle can use `FROM-CACHE` instead of executing: **what matters is that the file/behavior matches the Team input**, not always seeing `SUCCESS`.

Run again with `-PgreetingName=Team`:

```bash
./gradlew writeGreeting -PgreetingName=Team --build-cache --console=plain
```

If the file is still present and unchanged, it is usually `UP-TO-DATE`. If you switch back to the default `Gradle`, Gradle must adjust the output to reflect the declared input (execute or load the matching output from cache).

### 9.5. Comparison when disabling the build cache

```bash
./gradlew clean writeGreeting --no-build-cache --console=plain
```

After `clean`, the output file is gone; when the build cache is disabled for the invocation, the task must run its action to recreate the file, even if equivalent outputs were previously cached. Up-to-date checking still exists: if you omit `clean` and run the same command a second time, the task can still be `UP-TO-DATE`.

### 9.6. --rerun-tasks has a different effect

```bash
./gradlew writeGreeting --rerun-tasks --console=plain
```

`--rerun-tasks` forces Gradle to execute the selected tasks and their dependencies, bypassing up-to-date checks. It does not mean "delete the dependency cache" or "delete the configuration cache." Use this flag to debug task execution, not as a way to optimize regular builds.

## 10. Experiment C — Configuration cache on the same project

### 10.1. First run stores configuration

```bash
./gradlew writeGreeting --configuration-cache --build-cache --console=plain
```

Gradle creates the task graph/cache entry if one does not exist yet. The `writeGreeting` task may be `UP-TO-DATE` because outputs from previous experiments are present. **There is no contradiction here:** the configuration cache is about reusing **task configuration**, whereas task outcomes depend on work avoidance/build cache.

### 10.2. Second run reuses configuration

```bash
./gradlew writeGreeting --configuration-cache --build-cache --console=plain
```

If configuration inputs and the task request have not changed, Gradle reports a reused entry. The task can still be `UP-TO-DATE` because the output already exists. The two cache hits **are determined independently**.

### 10.3. Changing a task input property while still potentially reusing configuration

```bash
./gradlew writeGreeting -PgreetingName=Team \
  --configuration-cache --build-cache --console=plain
```

`providers.gradleProperty('greetingName').orElse('Gradle')` is wired **lazily** to `@Input Property<String> recipient`. If the provider is only read as a task input at execution/serialization according to supported rules, changing `greetingName` does not necessarily force Gradle to re-evaluate all build scripts; the configured graph can be reused, while the task's input/output changes and the task needs to execute or load differently from the build cache.

**Do not promise a fixed console transcript**: Gradle may invalidate the configuration entry if there are other configuration-time reads of the property or flags affecting the graph. To be certain, read the actual stored/reused messages and report.

### 10.4. Changing build.gradle usually invalidates the entry

If you edit `build.gradle` to change repositories, dependencies, or the `WriteGreeting` definition, Gradle must re-evaluate the build configuration and may change the corresponding build cache key. This is a **configuration cache miss due to changed build logic**; if task outputs are still valid, tasks can be up-to-date or hit the build cache after reconfiguration.

### 10.5. What if Java source changes?

Change the Java string in `CacheDemo.java` from `"hello"` to `"welcome"` and run:

```bash
./gradlew compileJava --configuration-cache \
  --build-cache --console=plain
```

If the source file is not a **configuration input**, Gradle can reuse the task graph; however, `compileJava` receives the new source and must execute or find a matching cached class output. The dependency cache still holds the fixed Commons Lang version, unless there is a separate repository/cache state issue.

## 11. Reading the combined status table

| Scenario | Dependency cache | Build cache / task outcome | Configuration cache |
| --- | --- | --- | --- |
| First build on a new machine | May download metadata/JARs. | Tasks usually execute, then may store outputs. | Miss/store if enabled. |
| Unchanged rebuild | Reuses metadata/artifacts. | Tasks with outputs are usually `UP-TO-DATE`. | Reused if same request/config inputs. |
| `clean` then build with `--build-cache` | External JARs usually remain cached. | Cacheable tasks can be `FROM-CACHE`. | Can reuse if entry is still valid. |
| `--offline` with sufficient artifacts | Resolves from dependency cache, no remote repo access. | Build cache can hit/miss independently. | Can reuse if inputs/request are compatible. |
| `--refresh-dependencies` | Rechecks resolution/remote metadata. | Task outputs are affected only if relevant inputs change. | May need to update resolved state, depending on invocation. |
| Java source changed | Dependency cache usually unchanged. | `JavaCompile` task input changes. | Can reuse config entry. |
| External dependency version changed | Resolves new artifact/version. | Compile/test cache key may change due to classpath. | Usually invalidates because build script/config changed. |
| Added Gradle task/plugin | Does not necessarily change external libraries. | Task implementation/key or graph changes. | Invalidates when build logic changes. |
| Fresh CI machine with remote build cache | Dependency cache may be cold. | Remote `FROM-CACHE` if outputs/key match. | Config cache is not automatically shared to a new CI machine. |

**Interpreting "slow speed" correctly:** recompiling because source/task inputs changed is a build cache miss; re-downloading JARs because a repository/version changed is a dependency resolution issue; reconfiguring because build script/env/properties changed is a configuration cache miss. A slow build can be caused by all three or something completely different (tests, disk I/O, daemon warm-up, toolchains).

## 12. Gradle flags to remember

| CLI/property | Related layer | Meaning |
| --- | --- | --- |
| `--offline` | Dependency resolution | Do not call remote dependency repositories; use existing cache. |
| `--refresh-dependencies` | Dependency resolution | Recheck dependency metadata/artifacts; does not force re-downloading unchanged bytes. |
| `--build-cache` | Task output cache | Allow using the build cache for the invocation. |
| `--no-build-cache` | Task output cache | Disable the build cache for the invocation. |
| `org.gradle.caching=true` | Task output cache | Enable persistently. |
| `--configuration-cache` | Configuration | Allow storing/reusing the configured task graph. |
| `--no-configuration-cache` | Configuration | Disable for the invocation. |
| `org.gradle.configuration-cache=true` | Configuration | Enable persistently. |
| `--configuration-cache-problems=warn` | Configuration diagnostic | Turn certain problems into warnings; not recommended long-term. |
| `--rerun-tasks` | Task execution | Force task execution; does not delete caches. |
| `clean` | Task outputs | Delete project build outputs per the clean task; does not automatically delete Gradle User Home caches. |
| `--info`/`--debug` | Diagnostics | Add logs about resolution, caching decisions, and task execution. |
| `--stacktrace` | Diagnostics | Exception details when a build fails. |

**Be careful with flag combinations:** `--offline` and `--refresh-dependencies` have opposing goals (no network vs. forced recheck); do not use them as a "clear all caches" recipe and expect easily analyzable results. Choose one goal per experiment.

## 13. Configuration/cache isolation in CI and remote cache

### 13.1. CI has three different kinds of data to manage

- **Dependency artifacts:** mirrors/caches help reduce Maven downloads, but require credentials, repository provenance, and dependency verification.
- **Task outputs:** a remote build cache can be shared between CI/developers if tasks are cacheable and inputs are deterministic; configure pull/push clearly.
- **Configuration state:** usually local to the workspace/Gradle environment; not simply shared via a remote build cache URL.

Do not mount a single writable Gradle User Home across multiple CI containers that cannot share file locks; Gradle docs note that cache locking depends on processes being able to communicate. Use cache volumes/read-only snapshots/output sharing per specific CI/Gradle guidance, rather than having multiple runners arbitrarily write concurrently to the same `caches/modules-2`.

### 13.2. Distinguishing cold, warm, and clean builds

| Term | Accurate understanding |
| --- | --- |
| **Cold dependency cache** | Metadata/artifacts are not yet available in the current Gradle User Home. |
| **Warm dependency cache** | Relevant artifacts/metadata are present; remote checks may still occur per TTL. |
| **Cold build cache** | No matching entry exists yet for the task cache key. |
| **Warm build cache** | Matching entry exists; task can be `FROM-CACHE` if workspace outputs are not yet up-to-date. |
| **Clean build** | Project build outputs deleted via the clean task; dependency/build/config caches may **still remain**. |
| **Configuration cache miss** | Entry is missing/invalid for the task request and config inputs. |
| **Configuration cache reuse** | Task graph is restored; does not mean tasks already have outputs. |

**A common benchmark trap:** `./gradlew clean build` does not mean "every cache is cold." To measure download, configuration, and task execution separately, use Gradle logs/build scans, keep the test environment consistent, and document exactly which directories you deleted or provisioned.

### 13.3. How to read performance measurements

Do not measure only total `BUILD SUCCESSFUL in ...`. Observe:

1. Downloaded bytes / remote HTTP metadata requests.
2. Configuration time and cache store/reuse status.
3. Tasks executed, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`.
4. Task durations for compilation/tests/code generation.
5. Remote cache hit/miss and upload/download costs.
6. Gradle Daemon, JVM/toolchain warm-up, filesystem/OS cache, annotation processors.
7. Changes in the dependency graph and build logic between two runs.

If a remote build cache returns a large output slower than executing a short task, the net benefit can be negative. Do not enable caching on every task merely because an annotation exists; measure the real workload.

### 13.4. Cache correctness matters more than cache hit rate

A **cacheable task missing a declared input** can reuse the **wrong output**. For example, a task generates a file from the `BUILD_NUMBER` environment variable without declaring it as an input: Gradle may think the inputs are identical and load the old result. The right approach is to put that value into a managed `Property<String>`, using `providers.environmentVariable('BUILD_NUMBER')` when appropriate, or disable caching if the output is non-deterministic.

Do not hide the problem by forcing `--rerun-tasks` in every CI build; fix the input/output modeling, tasks, and caching contract.

## 14. Common cache misses and how to handle them

| Symptom | Related cache | Explanation and verification steps |
| --- | --- | --- |
| Gradle downloads Commons Lang again in CI | Dependency | CI has a separate Gradle User Home or lacks the artifact, or repository/metadata differs. Check network/repo/cache persistence. |
| `--offline` fails "could not resolve" | Dependency | Required artifact/metadata is missing, or plugin dependency/toolchain is not cached. Warm the right task first; do not blindly change build cache flags. |
| `--refresh-dependencies` still does not re-download JAR | Dependency | Gradle checked remote checksums/metadata and confirmed the artifact is unchanged. That can be the right behavior. |
| SNAPSHOT does not see new version | Dependency | Changing module TTL, publication policy, or stale repository metadata. Check TTL and `--refresh-dependencies`. |
| Changing repository stops cached artifact from being used | Dependency | Repository stickiness/provenance, credentials, or content filters. Identify the actual repository. |
| Re-running `compileJava` shows `UP-TO-DATE`, not `FROM-CACHE` | Task work avoidance | Output files are still present; Gradle does not need to load cache. Try `clean` then `--build-cache` when demonstrating. |
| `clean compileJava --build-cache` still shows `SUCCESS` | Build cache | No cache entry yet, task not cacheable, or key differs. Enable `--info`, inspect task classpath/input state. |
| Custom task never shows `FROM-CACHE` | Build cache | Missing `@CacheableTask`, declared output, cache enabled, or task has a caching-disabled reason. |
| Cache hit but wrong output | Build cache correctness | Hidden inputs, wrong path sensitivity, non-deterministic output. Fix task contract, test clean/relocated build. |
| Remote build cache fails to connect | Build cache | URL, auth, TLS, HTTP status, firewall, or cache policy. Check remote config and server health. |
| `--build-cache` enabled but Gradle still configures everything | Configuration | Build cache does not cache the configuration phase. Use `--configuration-cache` if compatible. |
| Configuration cache says "stored" every time | Configuration | Build scripts, env/system properties, config files, or task requests changed; inspect report/config inputs. |
| Configuration cache reports `Project` in task action | Configuration | Task holds live Gradle model at execution time. Use managed task properties/providers instead of `project.*`. |
| Build cache hit but configuration cache miss | Both independent | Output cache key matched, config inputs/task graph invalidated. Not a contradiction. |
| Configuration cache reused but `JavaCompile` runs | Configuration + task | Source/task input changed; task graph reused, task must execute. |
| Changing `-PgreetingName` leaves old output unchanged | Build cache correctness | Check that property is wired to `@Input`, real task code, cache output, and command. |
| After `clean`, `.gradle/configuration-cache` still remains | Configuration | `clean` deletes build outputs; it does not clean the project configuration cache by default. |
| Deleting `~/.gradle/caches` makes Gradle download everything again | Dependency + build cache | Deleting both dependency/download cache and local build cache is broad; unnecessary when debugging one task. |
| Gradle 9.x reports problems in old cached code | Configuration/plugin compat | Plugin/build logic uses incompatible API/lifecycle; check report, Gradle/Java support matrix, and fix code. |

## 15. Safety when cleaning caches: prefer targeted scoping

### 15.1. Do not delete the entire ~/.gradle out of habit

Gradle User Home may contain:

- Cached dependency metadata/artifacts.
- Local build cache/task outputs.
- Wrapper distributions and other Gradle toolchains/caches.
- Lock/daemon/Gradle state information.

Deleting everything can make the next build significantly slower, require network access again, and destroy cache benefits for other projects. Do not do so without understanding the directory and root cause.

### 15.2. When you want to rebuild project artifacts

```bash
./gradlew clean build --console=plain
```

`clean` clears project outputs; the dependency cache and local task build cache can still be reused. If you **want to verify that actions actually re-run**, you can use `--rerun-tasks` or disable the build cache as appropriate for your goal, instead of deleting everything.

### 15.3. When you want to temporarily bypass the configuration cache

```bash
./gradlew build --no-configuration-cache --console=plain
```

This flag **does not delete old entries**; it only instructs the current build not to use the configuration cache. Per Gradle documentation, the configuration cache is stored in `.gradle/configuration-cache` of the root build; if manual invalidation is strictly necessary, you can delete **just that directory** when no build is running, provided you understand the impact on the build and avoid automated recursive deletion on unverified paths.

### 15.4. When dependency resolution picks the wrong version

Check:

1. `./gradlew dependencyInsight --dependency <module-name> --configuration compileClasspath`.
2. Repositories in settings/project (especially private Maven repositories or mirrors).
3. Dynamic/changing TTL and constraints/BOM/lockfiles.
4. `--refresh-dependencies` if there is reason to need a remote recheck.
5. Verify that the artifact was actually published and check credentials/HTTP status.

**Do not toggle `--build-cache` to fix a version conflict**: the build cache does not decide the dependency graph.

## 16. Practice exercises and guided answers

**Exercise 1 — Output classification.** Into which cache does Gradle download `commons-lang3-3.17.0.jar` from Maven Central? **Dependency cache**. Where is `CacheDemo.class` generated by `compileJava` cached when `--build-cache` is enabled? **Task output build cache**, if cacheable/key matches.

**Exercise 2 — Unchanged re-run.** After running `./gradlew writeGreeting --build-cache` a second time, what is the usual outcome? **`UP-TO-DATE`**, because the output file is still in the workspace.

**Exercise 3 — After clean.** Run `./gradlew clean writeGreeting --build-cache` next with a warm cache. Expected outcome? **`FROM-CACHE`** if a valid entry exists; if no cache entry exists yet, the task reports **`SUCCESS`** after running its action.

**Exercise 4 — Build cache disabled.** Run `./gradlew clean writeGreeting --no-build-cache`. Why not `FROM-CACHE`? Because the flag disables the task output cache for the invocation, even though the dependency cache still works.

**Exercise 5 — Changing input.** Run `-PgreetingName=Team`. Why does the file change from `Hello, Gradle!` to `Hello, Team!`? Because `recipient` is a declared `@Input`, affecting the cache key/task execution.

**Exercise 6 — Offline.** After `compileJava` has downloaded Commons Lang, run `./gradlew compileJava --offline`. Why can it build? Because dependency metadata/artifacts are available in the dependency cache, not because `JavaCompile` is `FROM-CACHE`.

**Exercise 7 — New machine.** A CI runner has not downloaded Commons Lang, and `--offline` fails. Can enabling only the configuration cache produce the JAR? **No**; the configuration cache does not supply the bytes of a missing external dependency.

**Exercise 8 — Refresh.** When running `--refresh-dependencies` and the server returns an unchanged artifact, does Gradle have to re-download the JAR? **No**.

**Exercise 9 — Dynamic version.** Declare `com.example:library:2.+` and want to recheck versions after 10 minutes. What configuration is used? `cacheDynamicVersionsFor 10, 'minutes'` on the relevant `resolutionStrategy`.

**Exercise 10 — SNAPSHOT.** Artifact `1.0-SNAPSHOT` was republished, but Gradle does not see it yet. Which cache is involved? **Dependency cache changing-module TTL**; check repo metadata and `--refresh-dependencies`.

**Exercise 11 — Configuration cache.** Run `./gradlew help --configuration-cache` twice unchanged. First run stores, second run can reuse. What is reused? The **configured task graph/state**, not a `.class` file.

**Exercise 12 — Java source changes.** `CacheDemo.java` changes content; must the configuration cache miss? **No**, if the file is only a task source input and does not affect configuration; `compileJava` will inspect the new input.

**Exercise 13 — Config input changes.** `build.gradle` adds a plugin or changes a dependency version. Which cache is likely invalidated? The **configuration cache**, and it may also affect the dependency/build cache depending on the change.

**Exercise 14 — Undeclared task output.** A custom task creates `build/generated/report.txt` without `@OutputFile`. Should you attach `@CacheableTask` and expect `FROM-CACHE`? **No**; fix the complete inputs/outputs first.

**Exercise 15 — Hidden input.** A task writes the current time into its output without declaring a time input. Can the cache store the wrong output? **Yes**; design for determinism or properly model volatile inputs and consider not caching.

**Exercise 16 — Remote cache.** Why can CI get `FROM-CACHE` on a cold machine while still downloading dependency artifacts? Because the **remote build cache** holds task outputs, whereas CI's **dependency cache** is cold.

**Exercise 17 — Comparing cache flags.** What do `--offline`, `--build-cache`, and `--configuration-cache` affect respectively? Network resolution; task output reuse; configuration graph reuse.

**Exercise 18 — Security.** Should files in `~/.gradle/caches/modules-2` be assumed signature-verified? **No**; enable dependency verification/trust policies when needed.

**Exercise 19 — Debugging.** Task `writeGreeting` is not `FROM-CACHE` after `clean`. List three possibilities: cache not yet warm, task key/input/implementation changed, or cache disabled/entry cleaned.

**Exercise 20 — CI benchmark.** A `clean build` takes 20 seconds on machine A and 5 seconds on machine B. Can you conclude the configuration cache is 4x faster? **No**; you must separate downloads, configuration, output cache, JDK/daemon, disk, network, and task durations.

### Quick self-check

1. **Does Gradle cache dependencies automatically?** Yes.
2. **Is the build cache enabled by default in Gradle 9.9?** No.
3. **Is the configuration cache enabled by default in Gradle 9.9?** No.
4. **Where is the dependency cache usually located?** Gradle User Home `caches/modules-2`.
5. **Where is the configuration cache usually located?** Root build `.gradle/configuration-cache`.
6. **What does the build cache key use?** Task implementation, declared inputs/outputs, and relevant snapshotting factors.
7. **Is `UP-TO-DATE` a build-cache hit?** No.
8. **Is `FROM-CACHE` a dependency download hit?** No.
9. **Does `clean` delete the Maven dependency cache?** Not by default.
10. **Does `clean` delete the local build cache in Gradle User Home?** Not by default.
11. **Does `--offline` automatically download missing dependencies?** No.
12. **Does `--refresh-dependencies` force re-downloading every byte?** No.
13. **What is the usual default dynamic/changing TTL?** 24 hours.
14. **Does a custom task need declared outputs to cache properly?** Yes.
15. **Does `@CacheableTask` make a task deterministic?** No, the developer must ensure correctness.
16. **Can the configuration cache be reused even if Java source changes?** Yes, if the source is not read as a configuration input.
17. **Can the configuration cache be shared via a remote build cache URL?** Not via the current remote task build cache mechanism.
18. **Can CI with a cold dependency cache simultaneously warm a remote build cache?** Yes.
19. **Does `--rerun-tasks` delete the configuration cache?** No.
20. **When a cache hit produces wrong output, should you increase the hit rate or fix task modeling?** Fix task input/output correctness.

## 17. Official documentation and further reading

- **Gradle — Dependency Caching:** repository identity, metadata/artifacts, TTL, offline, refresh, cleanup/locking: https://docs.gradle.org/current/userguide/dependency_caching.html
- **Gradle — Build Cache:** enabling/disabling task output caching, local/remote caches, cacheability, HTTP cache config: https://docs.gradle.org/current/userguide/build_cache.html
- **Gradle — Important Concepts of Build Cache:** task cache key, repeatable outputs, snapshots: https://docs.gradle.org/current/userguide/build_cache_concepts.html
- **Gradle — Configuration Cache:** cache entries/inputs, task graph reuse, resolved dependency state, supported features: https://docs.gradle.org/current/userguide/configuration_cache.html
- **Gradle — Enabling and Configuring Configuration Cache:** enable flags/properties, invalidation, warnings, storage: https://docs.gradle.org/current/userguide/configuration_cache_enabling.html
- **Gradle — Configuration Cache Requirements:** Gradle Project objects at execution, providers, task properties, environment, credentials, and lifecycle callbacks: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
- **Gradle — Command-Line Interface:** `--offline`, `--refresh-dependencies`, `--build-cache`, `--configuration-cache`, `--rerun-tasks`: https://docs.gradle.org/current/userguide/command_line_interface.html
- **Gradle — Improve Build Performance:** choosing caches and optimizing the right bottlenecks: https://docs.gradle.org/current/userguide/performance.html
- **Gradle — Working with Files and Tasks:** declaring task inputs/outputs, `@CacheableTask`, and incremental behavior: https://docs.gradle.org/current/userguide/incremental_build.html
- **Gradle — Java Plugin and Application Plugin:** `JavaCompile`, `run`, dependencies, and source sets: https://docs.gradle.org/current/userguide/java_plugin.html and https://docs.gradle.org/current/userguide/application_plugin.html
- **Gradle — Dependency Verification:** checksum/signature/trust policy when using cached artifacts: https://docs.gradle.org/current/userguide/dependency_verification.html
- **Apache Commons Lang documentation** (such as `StringUtils.capitalize` in the Java lab): https://commons.apache.org/proper/commons-lang/javadocs/api-release/org/apache/commons/lang3/StringUtils.html

**Conclusion:** The **dependency cache** avoids re-resolving/re-downloading libraries, the **build cache** reuses **task outputs**, and the **configuration cache** reuses the **configured task graph**. The three layers can hit/miss independently. Do not confuse `UP-TO-DATE` (outputs already present in the workspace) with `FROM-CACHE` (outputs restored from the build cache), or confuse `--refresh-dependencies` with `clean`. When debugging performance, always record the Gradle/JDK versions, flags, task request, file/repository changes, and logs for each layer; prioritize **cache correctness, declared inputs/outputs, and dependency trust** over chasing a high cache hit rate.
