# Distinguishing the configuration cache from the task output build cache

Gradle provides several mechanisms to speed up repeated builds. Two frequently mentioned mechanisms are the **Configuration Cache** and the **Build Cache**. Their names are similar, yet they store different kinds of data and optimize different phases of a build.

The Configuration Cache stores the build's configuration state, including the configured task graph, so Gradle can skip most of the configuration phase on subsequent runs. The Build Cache stores outputs of cacheable tasks so Gradle can reuse results rather than re-executing tasks. Alongside these two, Gradle also has up-to-date checking to determine whether existing outputs in the workspace remain valid.

Distinguishing these three mechanisms helps read logs accurately, configure builds properly, and avoid false expectations—such as assuming enabling the Configuration Cache automatically skips compilation, or thinking the Build Cache lets Gradle skip the entire configuration phase.

## 1. Three common mechanisms in repeated builds

A Gradle build can pass through these phases:

    Build initialization
          |
          v
    Configure projects and tasks
          |
          v
    Build task graph
          |
          v
    Execute tasks
          |
          v
    Create or update outputs

The three optimization mechanisms target different parts:

| Mechanism | Reused data | Work avoided |
| --- | --- | --- |
| Configuration Cache | Saved configuration state and task graph | Re-evaluating build scripts and configuring tasks when configuration inputs are unchanged |
| Up-to-date checking | Existing workspace outputs plus recorded input/output state | Executing tasks when inputs are unchanged and current outputs remain valid |
| Build Cache | Outputs of cacheable tasks from a previous build | Executing tasks when a matching cache entry exists; Gradle restores outputs from cache |

The Configuration Cache reduces build preparation time. Up-to-date checking and the Build Cache reduce work during task execution. A single build can use all three mechanisms in the same run.

## 2. What does the Configuration Cache store?

The Configuration Cache stores the result of the build configuration phase so Gradle can reuse it in the next run. This state includes the information required to proceed with the configured task graph, along with configuration data Gradle needs to restore.

On the first run with Configuration Cache:

1. Gradle initializes the build and reads settings.
2. Gradle evaluates build scripts and configures projects/tasks.
3. Gradle constructs the task graph for the requested tasks.
4. Gradle stores the configuration state if the build is compatible and nothing prevents storing it.
5. Gradle executes tasks normally.

When rerunning the same request and configuration inputs still match, Gradle can load the saved state rather than re-running the entire configuration phase.

The Configuration Cache does not store compiled JAR contents, test reports, or the build/classes directory as a copy of task outputs. That data belongs to up-to-date checking or the Build Cache.

### Stored configuration relates to the task request

The Configuration Cache is tied to a build request and the configuration state needed to fulfill that request. For instance, the configuration for:

    ./gradlew :app:build

can differ from the configuration for:

    ./gradlew :app:test

Because task selectors and related configuration may differ, do not assume a single entry always serves every build command. Gradle manages entries matching specific requests and configuration inputs.

## 3. Enabling and using the Configuration Cache

You can enable the Configuration Cache for a single run:

    ./gradlew build --configuration-cache

On Windows:

    gradlew.bat build --configuration-cache

On the first run, Gradle runs configuration and stores the cache. On a subsequent run:

    ./gradlew build --configuration-cache

if configuration inputs have not changed and the build is compatible, the log may display a message like:

    Reusing configuration cache.

It can be enabled persistently in gradle.properties:

    org.gradle.configuration-cache=true

When needing to disable it for a single run:

    ./gradlew build --no-configuration-cache

The option names are --configuration-cache and --no-configuration-cache. Enabling the cache does not guarantee Gradle will always reuse an entry; reuse depends on validity of saved state and current configuration inputs.

## 4. When is the Configuration Cache reused?

Gradle needs to identify which inputs affect the configuration phase. If a relevant input changes, the saved state may no longer be valid and Gradle must reconfigure.

Changes that can force the Configuration Cache to be regenerated include:

- Build scripts such as build.gradle or build.gradle.kts change.
- settings.gradle or settings.gradle.kts changes.
- Build logic, convention plugins, or plugins used in configuration change.
- The Gradle version or certain configuration environment elements change.
- Values of properties, system properties, or environment variables read during the configuration phase change.
- Contents of files read by build scripts to decide configuration change.
- Task selectors or build requests require a different configuration state.
- Configuration objects or actions cannot be serialized/restored per Configuration Cache requirements.

Example:

    val useCloud = providers.gradleProperty("useCloud").orNull == "true"

    if (useCloud) {
        // Configure dependencies or tasks for the cloud environment
    }

If the value of useCloud changes, configuration may change accordingly. Gradle needs an entry corresponding to the new value.

Conversely, editing an ordinary Java file does not normally force reconfiguring the entire build if that file is only an input to the compilation task and is not read by build scripts during configuration. The compilation task itself may still need to rerun or undergo up-to-date checking separately.

## 5. Conditions making a build incompatible with the Configuration Cache

To store and restore configuration state, Gradle requires build logic to obey configuration cache rules. Older build scripts or custom tasks might access project state at execution time, hold non-serializable references, or read external data without proper declarations.

For example, a custom task should not retain the Project object for arbitrary use inside its action. Instead, pass required data via task properties and the Provider API.

Illustrative style to avoid:

    tasks.register("printVersion") {
        doLast {
            println(project.version)
        }
    }

A task action directly accessing Project during the execution phase may be incompatible with the Configuration Cache. Capture the value during configuration and pass it to a task property:

    abstract class PrintVersion : DefaultTask() {
        @get:Input
        abstract val versionText: Property<String>

        @TaskAction
        fun printVersion() {
            println(versionText.get())
        }
    }

    tasks.register<PrintVersion>("printVersion") {
        versionText.set(project.version.toString())
    }

This example shows the needed data converted into an explicit property. In real projects, task types are typically placed in build logic or convention plugins rather than defined directly inside build scripts.

When running with --configuration-cache, Gradle may report compatibility problems. Read the generated report and fix each issue using recommended APIs. Some Gradle versions provide options to control issue severity such as warning or fail; consult documentation matching the project's Gradle Wrapper.

Do not ignore warnings by forcing builds to continue if the goal is reliable cache storage and reuse. Confirm that a subsequent run actually reports cache reuse.

## 6. What does the Build Cache store?

The Build Cache stores outputs of cacheable tasks. Once a cacheable task has run with a specific set of inputs, Gradle can store the corresponding outputs. If another build produces the same input key and the task is cacheable, Gradle can restore those outputs instead of re-running the action.

Java compilation task example:

    src/main/java/com/example/Main.java
                |
                v
            compileJava
                |
                v
    build/classes/java/main/com/example/Main.class

The compileJava task has inputs such as source code, classpath, and compiler options. When inputs are declared and yield the same key as a previous build, Gradle can retrieve .class files from the Build Cache.

The Build Cache can include:

- **Local build cache:** cache on the current machine.
- **Remote build cache:** shared cache via a configured server or service.

With a remote cache, a CI machine or developer machine can reuse outputs generated by another machine, provided the task is cacheable and input keys match.

The Build Cache does not store the entire configured task graph. It stores task output results.

## 7. Enabling and using the Build Cache

You can enable the Build Cache for a single run:

    ./gradlew build --build-cache

On Windows:

    gradlew.bat build --build-cache

Or enable in gradle.properties:

    org.gradle.caching=true

Disable for a single run:

    ./gradlew build --no-build-cache

When the Build Cache is enabled, cacheable tasks can fetch results from cache. Logs typically display the status:

    FROM-CACHE

This indicates Gradle restored outputs from cache rather than executing the task in the current workspace.

The Build Cache does not force every task to be cacheable. A task must be designed and declared properly to cache outputs safely. Tasks with side effects, external state dependencies, or unstable results should not be cached.

## 8. Conditions for task outputs to be reused from the Build Cache

Gradle derives the cache key from information about the task and declared inputs. Contributing factors can include:

- Task type and task implementation.
- Actions and implementation classpath of the task.
- Values of input properties.
- Contents of input files or file collections.
- Classpaths and related compiler properties.
- Output/cache configuration and properties affecting results.

When the cache key matches an available entry and the task is cacheable, Gradle can restore outputs.

This depends on complete input declarations. If a task reads an environment variable, config file, or external data without declaring it as an input, Gradle may compute a cache key that fails to reflect the actual work. Reused outputs can then be wrong.

Conversely, declaring unstable inputs or data that changes unnecessarily can cause cache keys to change constantly and reduce cache hit rates.

## 9. @CacheableTask and custom tasks

For custom tasks, Gradle cannot automatically guess all inputs and outputs used by the action. The task must declare appropriate properties.

Example of a task creating an info file from an input file:

    @CacheableTask
    abstract class GenerateInfo : DefaultTask() {
        @get:InputFile
        @get:PathSensitive(PathSensitivity.RELATIVE)
        abstract val sourceFile: RegularFileProperty

        @get:OutputFile
        abstract val outputFile: RegularFileProperty

        @TaskAction
        fun generate() {
            val input = sourceFile.get().asFile
            val output = outputFile.get().asFile
            output.parentFile.mkdirs()
            output.writeText(input.readText().trim())
        }
    }

    tasks.register<GenerateInfo>("generateInfo") {
        sourceFile.set(layout.projectDirectory.file("version.txt"))
        outputFile.set(layout.buildDirectory.file("generated/info.txt"))
    }

In this example:

- @CacheableTask indicates the task is designed to support output caching.
- @InputFile declares the input file.
- @OutputFile declares the output file.
- PathSensitivity defines how file paths participate in input identification.

If version.txt changes, the cache key changes and old outputs are no longer valid. If inputs are unchanged, Gradle can reuse outputs from cache.

Real-world tasks must declare every input property affecting the result. If a task also reads a mode flag, locale, or another config file, those values must also be declared. Incomplete input declarations can produce false cache hits.

## 10. How does up-to-date checking differ from the Build Cache?

Up-to-date checking is the mechanism for checking task outputs already existing in the current workspace. Gradle compares input and output states against the previous execution.

If inputs have not changed and outputs still exist, the task can be marked:

    UP-TO-DATE

The task does not need to rerun because outputs in the workspace are already valid.

The Build Cache works differently: if outputs are not available in the workspace yet a matching entry exists in cache, Gradle can restore outputs and mark the task:

    FROM-CACHE

Comparison table:

| Scenario | Up-to-date checking | Build Cache |
| --- | --- | --- |
| Outputs exist in workspace and remain valid | Skips task, uses current outputs | No need to pull from cache |
| Outputs deleted yet cache has matching entry | Cannot use missing outputs | Restores outputs from cache |
| Inputs changed and cache has result for new inputs | Current outputs are not up-to-date | Can restore matching entry if built before |
| Inputs changed and no cache entry exists | Runs task | Runs task and may store outputs |

Up-to-date checking generally operates based on local task state. The Build Cache can share results across workspaces. The two mechanisms complement each other.

## 11. Three common statuses seen in logs

When reading Gradle output, distinguish:

| Status | Meaning |
| --- | --- |
| **UP-TO-DATE** | Outputs already exist in workspace and inputs have not changed per checking rules. |
| **FROM-CACHE** | Outputs were restored from the Build Cache. |
| **EXECUTED** or task with no reuse suffix | The task executed its action in the current build. |

The Configuration Cache is not a task status in the same way. It is normally shown via a message in the configuration section, for example:

    Reusing configuration cache.

A single build can show all of these together:

    Reusing configuration cache.
    :compileJava UP-TO-DATE
    :test FROM-CACHE
    :jar

This means Gradle reused configuration state; compileJava used still-valid local outputs; test restored results from the Build Cache; and jar still executed because it needed to update outputs or lacked a matching cache entry.

## 12. Configuration Cache and Build Cache can be used independently

The two caches solve two different problems. You can enable one without enabling the other.

| Configuration Cache | Build Cache | Behavior |
| --- | --- | --- |
| Off | Off | Gradle configures the build every time; tasks use up-to-date checking without pulling outputs from Build Cache. |
| On | Off | Can skip configuration when entry is valid; tasks still execute or become up-to-date per workspace. |
| Off | On | Gradle still configures the build; cacheable tasks can pull outputs from Build Cache. |
| On | On | Can reuse both configuration state and task outputs. |

Example enabling both:

    ./gradlew build --configuration-cache --build-cache

Or in gradle.properties:

    org.gradle.configuration-cache=true
    org.gradle.caching=true

Do not assume that enabling one cache automatically enables the other. Check options and logs separately.

## 13. Example of a first build and subsequent builds

Suppose a project has tasks compileJava, processResources, test, and jar.

### First run

Run:

    ./gradlew build --configuration-cache --build-cache

Gradle has no Configuration Cache entry and no output cache entries yet:

    Configuration phase: executed
    compileJava: executed
    processResources: executed
    test: executed
    jar: executed

After the run, Gradle can store configuration state and outputs of cacheable tasks.

### Second run, no changes

Run again:

    ./gradlew build --configuration-cache --build-cache

Possible result:

    Configuration Cache: reused
    compileJava: UP-TO-DATE
    processResources: UP-TO-DATE
    test: UP-TO-DATE
    jar: UP-TO-DATE

Gradle reuses configuration and uses still-valid local outputs. The Build Cache is unnecessary when all outputs already exist in the workspace.

### After deleting the build directory

Run:

    ./gradlew clean
    ./gradlew build --configuration-cache --build-cache

Task outputs were deleted. If the Build Cache has matching entries, Gradle can restore outputs:

    Configuration Cache: reused
    compileJava: FROM-CACHE
    processResources: FROM-CACHE
    test: FROM-CACHE
    jar: FROM-CACHE

The Configuration Cache can still be reused because cleaning outputs does not necessarily change configuration inputs. The Build Cache supplies task outputs again.

This is an illustrative example; actual statuses depend on whether tasks are cacheable, whether outputs are properly declared, whether cache entries exist, and the project's clean configuration.

## 14. Remote Build Cache

A local Build Cache helps only when the current machine previously generated a matching result. A remote Build Cache lets multiple machines share output caches.

A build can:

1. Run on CI machine A and produce outputs of compileJava.
2. Store outputs in the remote cache.
3. Run on CI machine B with identical inputs and task implementation.
4. Restore outputs from the remote cache without recompiling.

Gradle can configure a remote cache in settings.gradle:

    buildCache {
        remote(HttpBuildCache) {
            url = "https://cache.example.com/"
            enabled = true
            push = false
        }
    }

This example illustrates a read-only remote HTTP cache. A trusted build machine can be configured to push:

    buildCache {
        remote(HttpBuildCache) {
            url = "https://cache.example.com/"
            enabled = true
            push = true
        }
    }

In practice, configure appropriate authentication and access control. Only trusted machines or pipelines should have write permission to shared caches, since cached outputs can be reused by other builds.

The remote Build Cache is not a remote Configuration Cache. It stores task outputs. The Configuration Cache has its own mechanism for storing configuration state in the Gradle workspace.

## 15. How does clean affect caches?

The command:

    ./gradlew clean

typically deletes the project's build directory, meaning task outputs residing in the build directory. It does not mean deleting the entire Configuration Cache or Build Cache.

After clean:

- Local task outputs may be deleted.
- Up-to-date checking cannot use lost outputs.
- The Build Cache may still hold matching outputs and restore them.
- The Configuration Cache may remain valid if configuration inputs did not change.

Therefore, a clean build is not necessarily a completely uncached build. It normally means build outputs in the workspace are regenerated or restored from the Build Cache.

To test a build without the Build Cache:

    ./gradlew clean build --no-build-cache

To test without the Configuration Cache:

    ./gradlew clean build --no-configuration-cache

If truly testing in a clean environment is required, consider a fresh workspace and a separate Gradle User Home, because caches can live outside the project directory. Do not arbitrarily delete global caches on shared machines.

## 16. Why can the Configuration Cache be invalidated?

Some changes do not necessarily invalidate task outputs, yet invalidate configuration state.

Examples:

- Modifying build.gradle or settings.gradle.
- Changing plugin versions.
- Modifying a file read during the configuration phase.
- Changing a Gradle property used to select modules or configure tasks.
- Changing an environment variable read directly by build scripts.
- Changing task selectors or related configuration.

In those cases, Gradle may reconfigure the build and create a new Configuration Cache entry. Tasks can still be marked UP-TO-DATE or FROM-CACHE if task inputs and cache keys have not changed.

This is an important distinction: a configuration cache miss does not mean all task output caches also miss.

## 17. Why can the Build Cache miss?

A task may fail to find a cache entry because:

- Input files changed.
- Input properties changed.
- Compiler options or classpaths changed.
- Task implementation or plugin implementation changed.
- Cache keys differ due to paths or declared input properties.
- The task is not marked cacheable.
- The task reads undeclared data or produces non-deterministic outputs.
- No cache entry exists in local or remote cache.
- The remote cache is unreachable or denies permissions.

If a task executes instead of showing FROM-CACHE, that does not mean the Build Cache is broken. Inputs may genuinely have changed, or the task may never have created a matching cache entry.

Use logs and build scans if configured by the organization to see why a task was not cached. Do not add @CacheableTask to a task just to increase cache hits before ensuring determinism and proper input/output declarations.

## 18. Non-cacheable tasks and side effects

Some tasks are unsuitable for output caching:

- Tasks sending emails or calling external APIs.
- Tasks deploying applications to environments.
- Tasks writing data to external systems.
- Tasks depending on current time or undeclared network data.
- Tasks producing non-deterministic outputs for given inputs.
- Tasks with side effects that must occur each time, not just creating output files.

If a side-effecting task is cached, Gradle may skip its action on a cache hit. That can prevent external operations from happening even though the build succeeds.

A cacheable task should be a reproducible transformation from declared inputs to declared outputs. Operations like deploy or publish should generally not be treated as pure reusable artifact-generation tasks.

## 19. Configuration Cache and configuration avoidance

Gradle has configuration avoidance APIs such as:

    tasks.register("generateReport") {
        // Configure task when needed
    }

    tasks.named("test") {
        // Configure an already-registered task
    }

Configuration avoidance defers creating/configuring unnecessary tasks. The Configuration Cache stores completed configuration state for reuse in subsequent runs.

The two mechanisms complement each other, yet are not identical:

- Configuration avoidance reduces configuration work within a single build.
- Configuration Cache reduces repeating the configuration phase across multiple builds.

A build should use register/named APIs and the Provider API properly even before enabling the Configuration Cache. That makes builds more efficient and more compatible with newer mechanisms.

## 20. Diagnosing why the Configuration Cache is not reused

If Gradle appears to reconfigure on every build, check:

1. Does the command enable --configuration-cache or org.gradle.configuration-cache=true?
2. Did the previous run store the cache successfully?
3. Did logs report a Configuration Cache entry stored, or an issue preventing storage?
4. Did build scripts, settings, plugins, or build logic change?
5. Were any properties, environment variables, or config files read during the configuration phase?
6. Did a task or plugin access incompatible APIs?
7. Does the current command use the same task selector and configuration requests?
8. Is Gradle using a different workspace or Gradle User Home?

Run with:

    ./gradlew build --configuration-cache --configuration-cache-problems=warn

The problems=warn option can be helpful during migration on Gradle versions that support it. Check documentation for your exact wrapper version and do not treat warning mode as proof that a build is fully compatible.

Read the Configuration Cache report generated by Gradle to locate the build script, plugin, or task causing issues. After fixing, rerun and confirm the next run prints the reuse message.

## 21. Diagnosing why the Build Cache has no hits

If a task always executes without showing FROM-CACHE, check:

1. Is the Build Cache enabled?
2. Is the task cacheable?
3. Did the task declare all inputs and outputs?
4. Are inputs genuinely identical to the previous build?
5. Did task implementation or compiler/plugin versions change?
6. Does the local/remote cache hold a matching entry?
7. Is the remote cache reachable with read permissions?
8. Does the task produce non-deterministic outputs or read implicit data?

The command:

    ./gradlew build --build-cache --info

can provide additional details on cache keys and why tasks executed depending on the Gradle version. If a task's outputs were deleted and it is not cached, the task must rerun to recreate outputs.

For custom tasks, check annotations and input/output properties. A task missing input declarations can yield false cache hits; a task missing output declarations may fail to support output caching as intended.

## 22. Testing each mechanism independently

To understand which phase is accelerating the build, test separate configurations on a sample project or test workspace.

### Enabling only Configuration Cache

    ./gradlew clean build --configuration-cache --no-build-cache
    ./gradlew build --configuration-cache --no-build-cache

First run configures and executes tasks. Next run can reuse configuration while tasks rely on workspace up-to-date checking.

### Enabling only Build Cache

    ./gradlew clean build --no-configuration-cache --build-cache
    ./gradlew clean build --no-configuration-cache --build-cache

Configuration still runs again. Because clean deletes outputs, cacheable tasks can restore outputs from the Build Cache.

### Enabling both

    ./gradlew clean build --configuration-cache --build-cache
    ./gradlew build --configuration-cache --build-cache

Subsequent runs can reuse configuration state and eligible task outputs.

When benchmarking, record timings, task statuses, and logs. Do not compare a warm-cache build time against a cold-cache build time without stating the conditions explicitly.

## 23. Common misconceptions

### Thinking Configuration Cache stores JARs or class files

Incorrect. It stores configuration state and the task graph. Task outputs belong to up-to-date checking or the Build Cache.

### Thinking Build Cache skips the configuration phase

Incorrect. Gradle still needs to initialize and configure the build to determine tasks and inputs. The Configuration Cache is the mechanism that reduces work in that phase.

### Thinking clean deletes all caches

Incorrect. clean typically deletes outputs in the build directory. The Configuration Cache and Build Cache can reside in Gradle User Home and continue persisting.

### Thinking UP-TO-DATE and FROM-CACHE are the same

Incorrect. UP-TO-DATE uses existing workspace outputs; FROM-CACHE restores outputs from cache.

### Thinking every task can be cached

Incorrect. Tasks need suitable characteristics and proper input/output declarations. Tasks with side effects or non-deterministic inputs can be unsafe to cache.

### Thinking a cache hit proves outputs are right

A cache hit only shows Gradle found an entry by cache key and restored it. Correctness depends on input declarations, task implementation, cache trustworthiness, and verification workflows.

### Thinking two machines with the same source have the same build

Not necessarily. Plugins, toolchains, dependency graphs, properties, repositories, task configuration, and environments can differ. Control these inputs for reproducible builds.

## 24. Summary comparison table

| Criterion | Configuration Cache | Build Cache | Up-to-date checking |
| --- | --- | --- | --- |
| Goal | Speed up configuration | Reuse task outputs | Avoid re-running tasks when local outputs remain valid |
| Stored data | Configuration state / task graph | Outputs of cacheable tasks | Local input-output history/state |
| Scope | Configured build request | Task and cache key | Task in current workspace |
| Shareable across machines? | Not a task-output sharing mechanism | Yes, via remote build cache | Not an output-sharing mechanism |
| Build script changes | May invalidate entry | Affects only if corresponding task implementation/inputs change | Does not directly decide if task inputs/outputs are unchanged |
| Deleting build directory | Typically does not delete config entry | Cache entries may still remain | Local outputs are lost so tasks are no longer up-to-date |
| Log indicator | Reusing configuration cache | FROM-CACHE | UP-TO-DATE |

## 25. Practical guidelines for real projects

- Enable Configuration Cache to reduce configuration time when the build is compatible.
- Use configuration avoidance and the Provider API to write modern build logic.
- Fix compatibility issues rather than hiding warnings.
- Enable Build Cache for reproducible tasks with complete input/output declarations.
- Use a remote Build Cache for CI or multi-developer teams when suitable infrastructure exists.
- Do not cache tasks with side effects that must execute every time.
- Distinguish valid local outputs from outputs restored from cache.
- Do not treat clean as deleting all caches.
- Log and measure configuration and task execution times separately.
- Verify task results, test reports, and artifacts after enabling caching.

## 26. Conclusion

The Configuration Cache and the Build Cache address two different parts of a Gradle build. The Configuration Cache stores configuration state to reduce re-evaluating build scripts and building the task graph. The Build Cache stores outputs of cacheable tasks for reuse when inputs and task implementations produce the same cache key. Up-to-date checking is a third mechanism that reuses outputs already present in the workspace when input and output states remain valid.

A single build can reuse the Configuration Cache, skip compileJava as UP-TO-DATE, and restore test outputs from the Build Cache in the same run. Understanding the exact origin of each status helps pinpoint where a build saves time, investigate cache misses, and design safe tasks. Efficiency is trustworthy only when build logic is compatible, inputs/outputs are fully declared, and tasks produce deterministic results.
