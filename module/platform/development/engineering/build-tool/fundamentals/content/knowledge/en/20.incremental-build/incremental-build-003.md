# Hidden inputs causing wrong results even when a task is considered up-to-date

Incremental builds save time by re-executing only tasks whose inputs changed or that lack valid outputs. This mechanism is reliable only when the build tool has full visibility into everything affecting each task's result.

A task might additionally read environment variables, system properties, files outside the source tree, Git state, the current time, or network data without declaring those values as inputs. When these values change, Gradle may still mark the task `UP-TO-DATE` or fetch stale outputs from the build cache. The build succeeds, yet the artifact contains outdated data.

That is the **hidden input** problem: a task uses a value that affects the output, but the build tool does not track that value. This lesson explains how this happens, how to model inputs/outputs completely, and how to investigate when a task is considered up-to-date but produces incorrect results.

## 1. Incremental builds rely on what is declared

To decide whether a task needs to rerun, the build tool needs to know:

- Which inputs the task reads.
- Which outputs the task produces.
- Whether current inputs differ from the previous run.
- Whether current outputs still exist and remain suitable.
- Whether previously stored results in the build cache can be reused.

In Gradle, tasks can declare inputs and outputs via APIs or annotations. Gradle snapshots the declared properties and uses them to determine whether the task needs to re-execute or can pull outputs from the cache.

```mermaid
flowchart TD
    A["Task is requested"] --> B["Read declared inputs"]
    B --> C["Compare fingerprints and outputs"]
    C --> D{"Any changes or missing outputs?"}
    D -->|"No"| E["UP-TO-DATE or cache hit"]
    D -->|"Yes"| F["Execute task"]
    F --> G["Write outputs"]
    G --> H["Store execution history/cache if applicable"]
    E --> I["Build continues"]
    H --> I
```

The diagram illustrates the principle. Gradle also considers task implementation, classpath, task type, cache state, and other execution conditions. Still, the core point remains: **Gradle can accurately track only those inputs modeled in the build**.

If a task reads an environment variable without declaring it, Gradle cannot know that the variable changed. If a task reads an external file without declaring it as an input, changes to the file's content may not trigger a task rerun. If a task writes a file not declared as an output, Gradle cannot properly manage the file's lifecycle and state.

## 2. Distinguishing `UP-TO-DATE`, the build cache, and the configuration cache

Three concepts are often confused:

| Mechanism | Purpose | What is reused |
|---|---|---|
| Incremental build / up-to-date checking | Avoid re-executing a task when tracked inputs and outputs have not changed. | Existing outputs in the build workspace. |
| Build cache | Reuse task outputs from a local or remote cache when the cache key matches. | Outputs of a task executed in another build. |
| Configuration cache | Reuse build configuration results to reduce configuration time. | Build configuration state, not task outputs. |

Hidden inputs can break both up-to-date checking and the build cache because both depend on the inputs/outputs model. The configuration cache is a separate mechanism; a build may encounter configuration cache issues from accessing unsupported state, but that is not the same failure as stale task outputs.

### 2.1. `UP-TO-DATE`

A task can be marked `UP-TO-DATE` when Gradle determines that tracked inputs are unchanged and outputs remain valid relative to the previous execution. The task does not rerun its action.

If the action reads a hidden value that changed, the `UP-TO-DATE` conclusion can be semantically wrong: Gradle sees that everything it knows about is identical, whereas the task actually needs to produce different outputs.

### 2.2. `FROM-CACHE`

A task can receive outputs from the build cache if Gradle finds a result with a matching cache key. The cache key is derived from the task implementation, declared inputs, and other factors Gradle tracks.

If an input affecting the output is omitted, two runs with different hidden values can share the same cache key. In that case, Gradle may return outputs from the previous run even though the correct result should differ.

### 2.3. `NO-SOURCE`, `SKIPPED`, and `SUCCESS`

Other statuses must also be understood correctly:

- `NO-SOURCE`: the task had no matching sources to process.
- `SKIPPED`: the task was skipped based on a condition or configuration.
- `SUCCESS`: the task executed and completed successfully.
- `UP-TO-DATE`: the task did not need to re-execute according to tracked inputs/outputs.
- `FROM-CACHE`: outputs were retrieved from the build cache.

A task displaying `SUCCESS` does not prove all inputs were declared either. If a task runs while reading a hidden input, it can still produce non-reproducible or unsafe-to-cache outputs.

## 3. What is a hidden input?

An input is hidden when the task depends on that value, yet the build tool does not recognize it as an input requiring fingerprinting or tracking.

Example of a task generating a build information file:

```groovy
tasks.register('writeBuildInfo') {
    outputs.file(layout.buildDirectory.file('generated/build-info.txt'))

    doLast {
        def version = project.version
        def branch = System.getenv('GIT_BRANCH')
        def output = layout.buildDirectory.file('generated/build-info.txt').get().asFile
        output.parentFile.mkdirs()
        output.text = "version=${version}\nbranch=${branch}\n"
    }
}
```

The task declares the output, but does not declare `project.version` or `GIT_BRANCH` as inputs. If the branch changes while declared inputs remain unchanged, Gradle may consider the task up-to-date and keep the old branch content.

This task may run properly the first time, so the bug does not show up immediately. The issue surfaces only when a hidden value changes while Gradle still decides it does not need to re-execute.

## 4. Common sources of hidden inputs

### 4.1. Environment variables

Example:

```groovy
def environmentName = System.getenv('APP_ENV')
```

A task might generate different configs for `dev`, `staging`, and `production`. If `APP_ENV` is not declared as an input, Gradle does not know the output must change when this variable changes.

Commonly omitted variables:

- `APP_ENV`, `DEPLOY_ENV`, `REGION`.
- `GIT_COMMIT`, `GIT_BRANCH`, `BUILD_NUMBER`.
- `JAVA_HOME`, variables pointing to external compilers or tools.
- Locale, timezone, or encoding variables.
- Variables controlling feature flags or endpoints.

### 4.2. System properties and Gradle properties

A task may read:

```groovy
System.getProperty('app.mode')
project.findProperty('releaseVersion')
```

If these values affect outputs, they must be included in the task's input model. Simply passing a property via `-D` or `-P` does not mean every custom task automatically tracks it.

### 4.3. Files outside the source root

A task might read files in a home directory, personal config directory, another workspace, or an absolute path:

```groovy
def config = new File(System.getProperty('user.home'), '.company/build.properties')
```

If the file changes without being declared as an input, the task may retain stale outputs. Files outside the project are often hard to control and may differ between local machines and CI.

### 4.4. Git state

A task might invoke `git rev-parse HEAD`, read the current branch, tag, or working tree dirty state. If Git results affect manifests, resources, or versions, they are inputs.

A common example is a task writing the commit SHA into `build-info.properties` without declaring the revision as an input. When switching to another commit, the build information file may still contain the old SHA.

Branch names are not stable identifiers of a source revision either: a branch can move while keeping the same name. When artifact traceability is needed, use the actual commit SHA and include it in inputs.

### 4.5. Current time and random data

A task might write a timestamp or random ID into outputs:

```groovy
def generatedAt = java.time.Instant.now()
```

If time is not declared, Gradle may reuse old outputs even if the task was expected to generate a fresh timestamp. If current time is declared as an input, the value changes constantly and the task nearly always needs to rerun; outputs also become hard to reproduce.

Decide clearly on your goal:

- If timestamps are unnecessary, remove them from artifacts.
- If a release timestamp is needed, pass a fixed build timestamp from the pipeline and declare it as an input.
- If randomness is needed but must be reproducible, pass a fixed seed and declare the seed as an input.
- If a task genuinely needs to produce a fresh value every time, do not mark it cacheable and do not assume outputs can be reused.

### 4.6. Content from the network or external services

A task might download schemas, call APIs, read remote configuration, or fetch data from a service. A URL is not enough to describe response content if the data at that URL can change.

If a task only declares the URL without tracking content version/checksum, the cache key may not change even when server data has changed. For download tasks, model the URL and request parameters as inputs, the downloaded file as an output, and use checksums, versions, or appropriate revalidation mechanisms to identify content.

Do not arbitrarily cache tasks with side effects or dependencies on unstable external services. For example, tasks that publish artifacts, create tickets, or update remote server state are not pure file-generating tasks suitable for caching like compilation tasks.

### 4.7. External tools and runtime configuration

A task might invoke external executables like `protoc`, `node`, `docker`, native compilers, or shell scripts. The executable path, tool version, arguments, and configuration can affect outputs.

If a task tracks only source files without tracking tool versions or tool configuration, executable updates may not cause the task to rerun. Use Gradle toolchains or managed dependencies/plugins where possible; for external tools, declare versions/paths or a metadata file as an appropriate input.

### 4.8. File listings and directory state

A task might scan a directory using Java APIs or shell commands while declaring only a few specific files. When new files are added or deleted, outputs may need to change even though declared inputs do not fully reflect the file set.

Declare a file collection or directory input rather than manually scanning an untracked directory. Directory inputs allow Gradle to track contents and the file set according to configured sensitivity.

### 4.9. Data produced by another task

Task B might read a file generated by Task A while referencing only a hard-coded path. Without declaring the producer/consumer relationship, Gradle might run B before A or fail to recognize A's output as B's input.

Use the producer task's output provider as the consumer task's input so Gradle knows where the data comes from and can infer task dependencies.

## 5. Hidden outputs also break incremental builds

The problem is not limited to inputs. If a task creates or modifies a file without declaring it as an output, Gradle cannot fully manage that output's state.

Example:

```groovy
tasks.register('generateReport') {
    doLast {
        file("${buildDir}/reports/custom/report.txt").text = 'report'
    }
}
```

The task does not declare `outputs.file(...)`. Gradle does not know the report file is a managed output of the task. This affects up-to-date checking, the build cache, and data relationships with other tasks.

Declare the output:

```groovy
tasks.register('generateReport') {
    def reportFile = layout.buildDirectory.file('reports/custom/report.txt')
    outputs.file(reportFile)

    doLast {
        def output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.text = 'report'
    }
}
```

Tasks must also avoid writing files outside declared outputs. If two tasks write to the same directory or modify the same file without an explicit relationship, results can depend on execution order and make caching unsafe.

## 6. Declaring inputs and outputs in Gradle

Gradle provides APIs for declaring inputs/outputs in the task action DSL and annotations for custom task types.

### 6.1. Common input types

| API/annotation | Purpose |
|---|---|
| `inputs.property(...)` / `@Input` | Scalar values such as version, environment, flag, or seed. |
| `inputs.file(...)` / `@InputFile` | A single input file. |
| `inputs.files(...)` / `@InputFiles` | A set of input files. |
| `inputs.dir(...)` / `@InputDirectory` | An input directory. |
| `@Classpath` | Input classpath fingerprinted with classpath semantics. |
| `@CompileClasspath` | Compile classpath using normalization suited for compilation tasks. |
| `@Nested` | A nested object containing annotated input properties. |
| `@Internal` | Property excluded from fingerprinting; do not use for values that actually affect outputs. |

### 6.2. Common output types

| API/annotation | Purpose |
|---|---|
| `outputs.file(...)` / `@OutputFile` | A single file created by the task. |
| `outputs.files(...)` / `@OutputFiles` | Multiple output files. |
| `outputs.dir(...)` / `@OutputDirectory` | Output directory managed by the task. |
| `@LocalState` | Local state that is not a cacheable/distributable output. |

Inputs and outputs must accurately describe what the task reads and writes. Do not declare a large directory as an output if the task owns only one file inside it and another task also writes to the same directory; overlapping output scopes make ownership and correctness hard to determine.

### 6.3. Declaring properties with the Provider API

Gradle's Provider API helps connect properties to values coming from the project, environment, or other tasks. Example:

```groovy
def appEnvironment = providers.environmentVariable('APP_ENV').orElse('dev')
def outputFile = layout.buildDirectory.file('generated/app-config.properties')

tasks.register('generateAppConfig') {
    inputs.property('appEnvironment', appEnvironment)
    outputs.file(outputFile)

    doLast {
        def file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.text = "app.environment=${appEnvironment.get()}\n"
    }
}
```

When `APP_ENV` changes from `dev` to `staging`, the provider value used as an input changes, so the task can be evaluated as needing a rerun. The output file is also explicitly declared for Gradle to inspect and manage.

Do not read `System.getenv('APP_ENV')` directly inside `doLast` while omitting the input declaration like the buggy example earlier.

## 7. Custom task types with `@Input` and `@OutputFile`

For complex tasks or tasks reused in multiple places, create a task type with explicitly annotated properties.

Example in `build.gradle.kts`:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class GenerateEnvironmentFile : DefaultTask() {
    @get:Input
    abstract val environmentName: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText("environment=${environmentName.get()}\n")
    }
}

tasks.register<GenerateEnvironmentFile>("generateEnvironmentFile") {
    environmentName.set(
        providers.environmentVariable("APP_ENV").orElse("dev")
    )
    outputFile.set(
        layout.buildDirectory.file("generated/environment.properties")
    )
}
```

In this example:

- `environmentName` is a scalar input because its value affects file content.
- `outputFile` is an output because the task creates the file at that path.
- The environment value is wired through the Provider API rather than read implicitly inside the action.
- Gradle can compare inputs across runs and knows which task owns the output.

If a task is designed to be deterministic, uses only declared inputs, and has no side effects outside its outputs, consider marking it `@CacheableTask`. Do this only after confirming the task can safely reuse outputs on another machine or from a remote cache.

## 8. `@Internal` does not mean an input is unimportant

`@Internal` tells Gradle that the property does not participate in the task's fingerprint. It is appropriate for properties holding references or values that do not affect the result. If a property affecting the output is marked `@Internal`, the task can falsely be treated as up-to-date or a cache hit.

Inappropriate example:

```kotlin
@get:Internal
abstract val environmentName: Property<String>
```

If `environmentName` determines the content of the generated file, it must be `@Input`. Using `@Internal` to stop Gradle from tracking a changing value does not make the task more correct; it simply hides information from the incremental build model.

## 9. File inputs and path sensitivity

When a task reads files or directories, Gradle needs to know whether to include file paths as part of the input fingerprint or care only about content.

With task input APIs, path sensitivity can be configured:

| Path sensitivity | General meaning |
|---|---|
| `ABSOLUTE` | Absolute path is included in the fingerprint. |
| `RELATIVE` | Relative path inside the input root is included in the fingerprint. |
| `NAME_ONLY` | Only the file name is included, not the full relative path. |
| `NONE` | Path is excluded; file content is still fingerprinted. |

Example with Groovy DSL:

```groovy
import org.gradle.api.tasks.PathSensitivity

tasks.register('processTemplates') {
    inputs.files(fileTree('src/templates'))
        .withPropertyName('templates')
        .withPathSensitivity(PathSensitivity.RELATIVE)

    outputs.dir(layout.buildDirectory.dir('generated/templates'))

    doLast {
        // Process the templates declared as inputs.
    }
}
```

`RELATIVE` is often useful when outputs do not depend on the absolute checkout location. If a task genuinely produces different outputs based on absolute paths, choose a declaration reflecting the actual semantics instead of ignoring paths to increase cache hits.

Path sensitivity does not replace declaring file inputs. If a task scans `src/templates` without declaring that directory/file collection, Gradle still does not know its contents or file set changed.

## 10. Files generated by another task: wiring producer to consumer

Suppose task `generateSchema` creates a JSON file and task `validateSchema` reads it. A good practice is using the producer task's output provider as the consumer's input.

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class GenerateSchema : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("{\"version\":1}\n")
    }
}

abstract class ValidateSchema : DefaultTask() {
    @get:InputFile
    abstract val schemaFile: RegularFileProperty

    @TaskAction
    fun validate() {
        val content = schemaFile.get().asFile.readText()
        check(content.contains("version"))
    }
}

val generateSchema = tasks.register<GenerateSchema>("generateSchema") {
    outputFile.set(layout.buildDirectory.file("generated/schema.json"))
}

tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(generateSchema.flatMap { it.outputFile })
}
```

When `schemaFile` receives the output provider from `generateSchema`, Gradle can infer the producer/consumer relationship and run the schema generation task before the validation task. At the same time, the file is modeled as an input of `validateSchema`, so content changes can trigger the validation task to rerun.

Avoid writing only:

```kotlin
schemaFile.set(layout.buildDirectory.file("generated/schema.json"))
```

if that file is actually generated by another task in the same build and you have not declared a producer dependency. Hard-coding the path tells Gradle where to read the file, but does not necessarily indicate which task must generate it first.

## 11. Toolchains and executables can also be inputs

If a task uses a JDK, compiler, or external tool, results may vary with tool versions. Gradle Java toolchains help select a JDK explicitly:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

For custom tasks invoking external executables, determine how to track the executable's version/path and its arguments. For instance, a task invoking the `protoc` generator needs to know the generator version and input `.proto` files; tracking only `.proto` files while ignoring tool versions can cause stale outputs to be reused after upgrading the generator.

Prefer dedicated plugins or task types since they typically already declare tool classpaths, inputs, and outputs. If using `Exec` or spawning processes in `doLast`, include the executable, arguments, and configuration files affecting the result in the task model.

## 12. When should a task not be cached?

Not every task is a pure output-generating task. Some tasks perform side effects such as:

- Publishing artifacts to a repository.
- Uploading files to a server.
- Sending notifications or creating tickets.
- Updating a database or external system.
- Deploying an application.
- Calling an API to mutate remote state.

These operations cannot be safely reused simply because inputs match: the external action may need to happen on every request. Such tasks should not be marked cacheable merely to speed up builds.

For custom task types, `@DisableCachingByDefault` can explicitly express that a task is not cached by default. This alone does not solve every up-to-date issue; design the task and its outputs according to actual semantics. For an operation that must execute every time, avoid declaring outputs that make Gradle conclude it is up-to-date, or use an appropriate execution condition after understanding the impact.

`outputs.upToDateWhen { false }` can force a task not to be treated as up-to-date, but should not be used to mask missing inputs. If a task is deterministic file generation, declare complete inputs so incremental builds work properly. If a task has side effects, design it as a non-reusable task.

## 13. Hidden inputs and the remote build cache

A remote build cache allows multiple developers or CI runners to reuse task outputs. This saves time but raises the bar for task correctness.

Suppose a task generates a config file based on `APP_ENV` without declaring that variable:

```text
Runner A:
  APP_ENV=staging
  task runs and produces app.properties for staging
  output is stored in the remote cache

Runner B:
  APP_ENV=production
  declared inputs match Runner A
  Gradle finds an identical cache entry
  staging output is reused for production
```

As a result, build B may succeed yet contain staging configuration. This is a more severe correctness bug than a task running redundantly, because the cache distributes wrong outputs across environments.

Before marking a custom task cacheable, confirm:

- Every value affecting outputs is an input.
- All outputs are declared and the task writes only to outputs it owns.
- Outputs are deterministic for identical inputs.
- No dependence on unmodeled local machine state.
- No side effects that must re-execute every time.
- Paths and file normalization are properly declared so the cache can be reused safely.

If unsure, keep the task non-cacheable until the inputs/outputs model is clear.

## 14. Hidden inputs in test tasks

Test tasks can also depend on state outside the classpath and test sources:

- What data a database currently holds.
- What content a sandbox API returns.
- Environment variables toggling features.
- Current clock or timezone.
- Fixture files located outside test resources.
- Credentials or endpoints provided to the runner.

Gradle tracks test classes, classpaths, and some declared task configurations, but cannot automatically know the full state of external services called by tests. If tests read external data, decide how to manage it: create input fixtures, use test containers, isolate the environment, or disable caching/up-to-date checks for the task in appropriate situations.

Do not use the build cache to reuse test results if tests depend on changing external state that is not modeled. A cached passing test does not prove an external service is still working right now.

## 15. Maven and hidden inputs

Maven organizes builds around lifecycle phases and plugin goals rather than a general-purpose task graph/input-output model like Gradle. Nevertheless, the same issue can arise when a plugin or build process omits an input affecting outputs.

Example of resource filtering:

```xml
<properties>
    <deployment.environment>dev</deployment.environment>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/filtered-resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
```

If outputs depend on an environment property, the property must be explicitly provided via profile, POM, or command line:

```bash
./mvnw -Ddeployment.environment=staging clean package
```

The resource-processing plugin must receive the right property to produce outputs. When using an external cache or a plugin with its own incremental mechanism, verify that cache keys/stale-output checks account for that property.

### 15.1. Maven plugins and incremental behavior

Each Maven plugin has its own way of deciding what work to perform. Compiler plugins, resources plugins, generator plugins, or internal plugins may rely on timestamps, source roots, properties, or custom metadata to decide whether to reprocess.

If a custom plugin reads files, environment values, or external data without declaring/exposing them in parameters and stale-detection logic, the plugin may leave stale outputs behind. For internally developed plugins:

- Declare parameters for every configuration value affecting outputs.
- Explicitly define source roots, resource roots, and output directories.
- Track files/parameters that may change and force reprocessing when needed.
- Do not rely on undescribed machine-local state.
- Compare results between `clean` builds and incremental builds.

Maven `clean` typically deletes `target/`, helping expose stale outputs. However, `clean package` succeeding does not by itself prove plugin incremental behavior is correct; compare against non-clean builds after changing individual inputs.

### 15.2. Be careful with `skipTests` and profiles

Maven profiles, properties, and skip flags can change the set of work executed. If local runs execute `verify` with the `dev` profile while CI runs the `release` profile, outputs can differ even on the same commit.

Record active profiles and properties in build logs, and incorporate them into a reproducible release process. Do not compare two build results while ignoring profiles, JDKs, and Maven parameters.

## 16. How to investigate when a task is `UP-TO-DATE` but output is wrong

When suspecting a hidden input, investigate step by step rather than clearing caches or adding `always run` immediately.

### Step 1: Identify the wrong output and the task that produced it

Find the file or artifact with stale content. Identify which task owns that output and which tasks consume it.

### Step 2: Observe the task status

Run the build with detailed logging:

```bash
./gradlew generateAppConfig --info
```

Check whether the task was marked `UP-TO-DATE`, `FROM-CACHE`, `SUCCESS`, or `SKIPPED`. The status helps determine whether Gradle executed the action or reused outputs.

### Step 3: Try bypassing up-to-date checking

```bash
./gradlew generateAppConfig --rerun-tasks
```

If the output becomes correct after rerunning the task, the task may be missing an input or output declaration. This is a diagnostic test, not the final fix.

### Step 4: Try disabling the build cache

```bash
./gradlew generateAppConfig --no-build-cache
```

If the discrepancy occurs only when caching is enabled, inspect the task's cache key and inputs/outputs. `--no-build-cache` disables build cache usage for that invocation; it does not replace understanding up-to-date checking in the workspace.

### Step 5: Run a clean build

```bash
./gradlew clean generateAppConfig
```

If a clean build is correct while an incremental build is wrong, check which files or values changed since the previous run that the task is not tracking.

### Step 6: Compare each actual input

List every value read inside the task action:

- Properties and environment variables.
- Files and directories.
- Git revision and source tree state.
- Tool versions and arguments.
- Network responses or external state.
- Time, random seeds, locale, timezone.
- Outputs of other tasks.

Cross-check each item against the input declarations. Any value affecting the output that is not declared is a hidden-input candidate.

### Step 7: Fix the task model and re-verify

Declare inputs/outputs, wire producer to consumer, and set appropriate path sensitivity and cache policy. Then rerun incremental builds, clean builds, and cached builds across the supported scenarios.

## 17. Useful Gradle commands for diagnostics

| Command | Purpose |
|---|---|
| `./gradlew taskName --info` | Inspect why a task ran or was considered up-to-date at a more detailed log level. |
| `./gradlew taskName --rerun-tasks` | Force tasks to rerun to compare against incremental results. |
| `./gradlew taskName --no-build-cache` | Disable the build cache for a run to isolate cache reuse. |
| `./gradlew clean taskName` | Delete old outputs and execute the task. |
| `./gradlew taskName --dry-run` | View which tasks are scheduled without running actions. |
| `./gradlew dependencies --configuration runtimeClasspath` | Inspect the dependency graph of a configuration. |
| `./gradlew build --scan` | Create a build scan if allowed by the project/environment and the runner accepts the appropriate terms. |

`--rerun-tasks` and `clean` are useful for diagnosis, but should not be permanently added to every command to mask incremental issues. The goal is for tasks to run properly when inputs change and be skipped safely when inputs are genuinely unchanged.

`--refresh-dependencies` only asks Gradle to refresh the dependency cache according to resolution rules; it does not fix a custom task reading an environment variable or hidden file without declaring it.

## 18. Decision table when a hidden input is found

| Actual input | Suggested modeling approach | Considerations |
|---|---|---|
| Environment variable | Provider as `@Input` or `inputs.property`. | Do not log sensitive values; secrets must not arbitrarily become cacheable task inputs/outputs. |
| Gradle/system property | Pass resolved value into a task input. | Ensure different profiles/properties produce different fingerprints. |
| Config file | `@InputFile`/`inputs.file`. | Choose the right path sensitivity. |
| File set / directory | `@InputFiles`/`@InputDirectory` or file collection. | Track both contents and the file set. |
| Git commit SHA | Input property taken from the actual checked-out revision. | A branch name does not substitute for a commit SHA. |
| Tool version | Toolchain, tool classpath, or version property. | Track executable and arguments if invoking an external tool. |
| Remote content | Version/checksum/ETag or downloaded input file. | A URL does not represent content if responses change. |
| Current time | Remove from outputs or pass a fixed timestamp as an input. | Per-run timestamps reduce cacheability/reproducibility. |
| Random value | Seed declared as an input. | Record the seed to reproduce failures. |
| Another task's output | Use the producer's output Provider as the consumer's input. | Ensure task dependencies are inferred properly. |
| External side effect | Non-cacheable task; design explicit execution semantics. | Do not assume external outputs can be reused from cache. |

## 19. Common misconceptions

### "A task marked `UP-TO-DATE` means everything the task uses is unchanged"

No. It means only that the inputs and outputs tracked by Gradle satisfy up-to-date conditions. Values read implicitly by the task may have changed.

### "Declaring outputs is enough for correct incremental builds"

No. Without inputs, Gradle does not know when outputs need to be regenerated. Both sides must be modeled.

### "Disabling the build cache fixes all stale output bugs"

No. A task can still be marked up-to-date in the workspace. Distinguish cache reuse from up-to-date checking.

### "Using `--rerun-tasks` in CI is a long-term solution"

No. It forces re-execution, can mask incorrect input declarations, and slows builds down. Fix the task model so incremental behavior is correct.

### "`@Internal` makes Gradle ignore an unstable property without hurting correctness"

True only if that property does not affect outputs. If it does, marking it `@Internal` blinds Gradle to an important input.

### "If a task reads a URL, the URL alone is a sufficient input"

No. The content at the URL can change. Track version/checksum or fetched results under an appropriate policy.

### "Every task should be cacheable"

No. Tasks with side effects, external state dependencies, or non-deterministic outputs can be unsafe to cache. Cache a task only when inputs/outputs and determinism are fully modeled.

### "A passing clean build proves incremental builds are correct"

No. A clean build tests producing outputs from scratch. You also need incremental tests: change each input and confirm the right tasks rerun and outputs update.

## 20. Process for verifying incremental task correctness

For a custom task, you can test against this matrix:

| Action | Expected result |
|---|---|
| First run | Task executes and produces complete outputs. |
| Rerun with unchanged inputs | Task can be `UP-TO-DATE` or pulled from cache if applicable. |
| Change a declared input | Task reruns or fetches a cache entry matching the new input. |
| Change a file in an input directory | Task reruns if that file belongs to the input set. |
| Add or delete a file in an input directory | Fingerprint changes when the file set affects outputs. |
| Change a declared environment/property | Task produces outputs matching the new value. |
| Delete an output | Task reruns to recreate the missing output. |
| Run in another workspace with identical inputs | Cache is used only if path sensitivity and task semantics permit. |
| Run with cache disabled | Task still produces correct outputs from current inputs. |
| Run a clean build | All required outputs are regenerated from managed inputs. |

Not every task needs every type of input. Select the matrix rows based on factors that actually affect the task.

## 21. Practical example: fixing a task with a hidden input

Suppose the following task generates a file by environment without declaring the input:

```groovy
tasks.register('generateBanner') {
    outputs.file(layout.buildDirectory.file('generated/banner.txt'))

    doLast {
        def environment = System.getenv('APP_ENV') ?: 'dev'
        def output = layout.buildDirectory.file('generated/banner.txt').get().asFile
        output.parentFile.mkdirs()
        output.text = "Environment: ${environment}\n"
    }
}
```

Run once with `APP_ENV=dev`, then switch to `APP_ENV=production` and rerun. If Gradle marks the task `UP-TO-DATE`, the output may still say `dev` because the environment was not declared.

Fix it by using a Provider and declaring the property:

```groovy
def appEnvironment = providers.environmentVariable('APP_ENV').orElse('dev')
def bannerFile = layout.buildDirectory.file('generated/banner.txt')

tasks.register('generateBanner') {
    inputs.property('appEnvironment', appEnvironment)
    outputs.file(bannerFile)

    doLast {
        def output = bannerFile.get().asFile
        output.parentFile.mkdirs()
        output.text = "Environment: ${appEnvironment.get()}\n"
    }
}
```

After fixing:

1. Run with `APP_ENV=dev` and verify the output.
2. Rerun without changing the environment; the task can be up-to-date.
3. Switch to `APP_ENV=production`; the task must be evaluated as needing to rerun.
4. Rerun again without changing the environment; the output can be reused.
5. Run `clean` then build to verify the output is regenerated properly.

The example above uses a non-sensitive environment variable. Do not put passwords or tokens into output files or the build cache. If a task must authenticate with a service, design a separate way to retrieve secrets and avoid letting secrets appear in fingerprints, logs, or artifacts.

## 22. Conclusion

Incremental builds and the build cache are accurate only when tasks fully declare the values affecting outputs and the files they produce. Environment variables, system properties, files outside the project, Git revisions, tool versions, time, random seeds, network content, and outputs of other tasks can all become hidden inputs if an action reads them without putting them into the inputs model.

When a task is marked `UP-TO-DATE` or `FROM-CACHE` yet produces wrong outputs, distinguish the two mechanisms, perform controlled reruns, disable the cache to isolate the issue, and compare clean against incremental builds. Fix it properly by declaring inputs/outputs, wiring producer to consumer, and choosing suitable path sensitivity and cache policies. Do not use `--rerun-tasks`, `clean`, or `@Internal` to hide omitted inputs. A task can be reused safely only when the build tool knows all the factors determining its result.
