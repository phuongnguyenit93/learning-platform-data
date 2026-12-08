# Explicit Inputs and Hidden Inputs from the Machine Environment

A build task can be thought of as a function that transforms inputs into outputs. Given the same set of inputs, the task should produce the same result. Build tools rely on this principle to know when a completed task can be skipped or when results can be reused from the build cache.

Problems arise when a task reads additional data from the machine environment that is not declared in the build configuration. Gradle may see that all declared inputs remain unchanged and conclude the task is still valid, while the actual output ought to have changed. This is a bug caused by a **hidden input**. Understanding and properly declaring inputs makes builds predictable, fast, and consistent between local machines and CI.

## 1. Inputs and Outputs Determine Task State

### 1.1. The Input-Output Model

Imagine a task that generates a configuration file from a template:

```text
Template + environment name
             |
             v
      GenerateConfig
             |
             v
        config.txt
```

The task has two inputs: the template content and the environment name. The output is `config.txt`. This relationship can be expressed as:

\[
\text{output} = f(\text{template}, \text{environment})
\]

If either the template or the environment name changes, the output can change. If both stay the same and the task is deterministic, the previous result can still be used.

In Gradle, a task must describe the data it reads and the files it creates. Data described on the task is called **declared inputs** (explicit inputs). Files or directories created and managed by the task are declared as **outputs**.

### 1.2. What Does Gradle Use Inputs and Outputs For?

Gradle snapshots the state of a task's inputs and outputs to decide whether it needs to execute again. When a task has declared inputs and outputs, Gradle can compare the current state against the state from the previous run:

- If inputs have not changed and outputs still exist, the task can be marked `UP-TO-DATE`.
- If inputs have changed or outputs are no longer valid, the task needs to re-run.
- If the task is configured to use the build cache and caching conditions are met, Gradle can fetch saved outputs instead of executing the task.

The build cache relies on keys computed from factors such as the task implementation and normalized input state. When a matching entry is found, Gradle can restore the cached outputs. This is especially useful when multiple machines or multiple build runs require the same result.

Crucially, Gradle can only track data declared by tasks or plugins, along with information Gradle manages itself. It does not automatically know about everything arbitrary code reads from the operating system, user home directory, or the internet.

## 2. Explicit Inputs in Gradle

### 2.1. Declaring Input Types

Gradle provides annotations to describe the types of data a task uses. Common annotations include:

| Annotation | Data described | Examples |
|---|---|---|
| `@Input` | Scalar value or configuration value affecting output | Environment name, processing mode, format version |
| `@InputFile` | A single input file | Template, schema, source config file |
| `@InputFiles` | A collection of input files | Multiple data files to process |
| `@InputDirectory` | An input directory | Directory containing templates or source resources |
| `@Classpath` | Classpath used for execution or processing | Libraries needed by a processing tool |
| `@CompileClasspath` | Classpath used for compilation | Types and APIs needed at compile time |
| `@Nested` | A nested configuration object with its own input properties | Group of processing options |
| `@Optional` | Marks an input property that may not be provided | Optional supplemental config file |

Property types such as `Property<T>`, `RegularFileProperty`, `DirectoryProperty`, and `ConfigurableFileCollection` allow Gradle to manage values lazily, integrate with providers, and validate state appropriately.

For file inputs, consider how Gradle identifies paths. `@PathSensitive` paired with `PathSensitivity` specifies how much of the path affects fingerprinting:

- `ABSOLUTE`: the entire absolute path is taken into account.
- `RELATIVE`: relative paths within the declared scope are taken into account, independent of the project's absolute location.
- `NAME_ONLY`: only the file name is considered.
- `NONE`: only file contents are considered; the path has no effect.

Choose the level matching how the task uses the files. If the task depends on relative directory structure, do not ignore path information. If only file contents matter and file location has no significance, use an appropriate normalization level to increase cache reusability.

For classpaths, use `@Classpath` or `@CompileClasspath` where appropriate instead of modeling an entire directory of JARs as a plain file collection. These annotations allow Gradle to normalize classpaths according to dependency semantics and avoid invalidating cache reuse due to differences that do not affect the result.

### 2.2. Declaring Outputs

Outputs must also be thoroughly described. Common annotations include:

| Annotation | Meaning |
|---|---|
| `@OutputFile` | Task creates or updates a single file |
| `@OutputFiles` | Task creates a collection of files |
| `@OutputDirectory` | Task creates or manages an output directory |

Outputs should reside in the project's `build/` directory if they are artifacts generated during the build. When `clean` runs, Gradle can remove build products in this directory according to plugin conventions.

Do not mistakenly declare a source file as an output. If a task both reads and overwrites the same file, reconsider the design to separate input data from output data. Misdescribing outputs can cause Gradle to compute task state incorrectly.

### 2.3. Example: A Task Generating a File from a Template and Environment Name

Suppose a project has `src/descriptor.template`:

```text
application.environment=${environment}
application.name=sample-service
```

We want to generate `build/generated/descriptor.txt`. The file contents depend on the template and the environment name. You can declare a task in `build.gradle` (Groovy DSL) as follows:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GenerateDescriptor extends DefaultTask {
    @Input
    abstract Property<String> getTargetEnvironment()

    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getTemplateFile()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        File template = templateFile.get().asFile
        File output = outputFile.get().asFile

        output.parentFile.mkdirs()
        String content = template.getText('UTF-8')
        output.setText(
            content.replace('${environment}', targetEnvironment.get()),
            'UTF-8'
        )
    }
}

tasks.register('generateDescriptor', GenerateDescriptor) {
    targetEnvironment.set(
        providers.gradleProperty('targetEnv').orElse('dev')
    )
    templateFile.set(
        layout.projectDirectory.file('src/descriptor.template')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/descriptor.txt')
    )
}
```

In this example:

- `targetEnvironment` is a scalar input annotated with `@Input`.
- `templateFile` is an input file annotated with `@InputFile`.
- `outputFile` is an output file annotated with `@OutputFile`.
- `@PathSensitive(PathSensitivity.RELATIVE)` specifies that the template path is evaluated by relative location, ensuring the result does not depend on the absolute checkout directory.
- `@CacheableTask` allows the task to participate in the build cache. This is valid only because the task is designed to produce deterministic output from its declared inputs.

You can run the task with the default environment:

```bash
./gradlew generateDescriptor
```

Or pass a different value via a Gradle project property:

```bash
./gradlew generateDescriptor -PtargetEnv=staging
```

When `targetEnv` changes from `dev` to `staging`, the `@Input` value changes. Gradle detects that the task has a new input and regenerates the output file accordingly.

## 3. Hidden Inputs from the Machine Environment

### 3.1. What Is a Hidden Input?

A hidden input is data that a task actually uses but does not declare in the task's input model. That data may reside outside the project or come from the current state of the machine.

For example, a task reads an environment variable directly:

```groovy
@TaskAction
void generate() {
    String environment = System.getenv('APP_ENV') ?: 'dev'
    // Use environment to generate the output file
}
```

Gradle sees the task code, yet if `APP_ENV` is not represented as an `@Input` property, the state of the environment variable does not become a declared task input. When the environment variable changes, Gradle may still see unchanged declared inputs and mark the task `UP-TO-DATE`, or find a cache entry produced under a previous environment value.

This is why a task can work locally on a developer's machine yet fail on CI, or succeed on the first run and keep stale output after the environment changes.

### 3.2. Common Sources of Hidden Inputs

| Data source | Examples | Risk if undeclared |
|---|---|---|
| Environment variables | `APP_ENV`, `LANG`, `PATH`, `JAVA_HOME` | Output depends on shell or runner machine configuration |
| System properties | `user.timezone`, `file.encoding`, properties passed via `-D` | Same source produces different results across runs |
| System time | `new Date()`, `Instant.now()` | File content changes depending on execution timestamp |
| Locale and timezone | `Locale.getDefault()`, `TimeZone.getDefault()` | Number, date, or text formatting differs |
| OS and architecture | Windows/Linux, x86_64/ARM64 | Paths, commands, and results depend on platform |
| Machine-installed tools | JDK, Node.js, compilers, or CLIs resolved via `PATH` | Different tool versions alter the output |
| User home directory | `user.home`, files in home directory | Build depends on user-specific account settings |
| Working directory | `user.dir`, checkout path | Results or cache depend on project directory location |
| External data | HTTP APIs, databases, files outside project | Content can change while fingerprint stays unchanged |
| Git state | Branch, commit id, tag | Artifacts vary with repository state |
| Random numbers | `Random`, random UUIDs | Same inputs yield different outputs |

This list does not mean every task must redeclare all of the values above. Built-in plugins or tasks may already model certain inputs—for instance, Java compile tasks manage the compiler and classpath according to toolchain configuration. You only need to declare data that your task's own logic actually uses and that Gradle does not already track.

### 3.3. Why Do Hidden Inputs Cause `UP-TO-DATE` Bugs?

Suppose a task generates a file containing the environment name by reading `APP_ENV` directly in the action:

```text
First run:
APP_ENV=dev
Declared input: template-v1
Output: environment=dev

Second run:
APP_ENV=prod
Declared input: template-v1
Expected output: environment=prod
```

Because `APP_ENV` was omitted, Gradle sees only that `template-v1` is unchanged and the previous output file still exists. The task may be skipped, leaving `environment=dev` even though the current run requires `prod`.

The problem becomes worse with the build cache. If the cache key omits data affecting the result, two different environments can share the same cache entry. Gradle may restore output produced in a previous environment even though that output is wrong for the current environment.

A task with fully declared inputs should maintain the following relationship:

```text
All data affecting the result
              |
              v
      Modeled as inputs
              |
              v
     Task input fingerprint
              |
              v
      UP-TO-DATE / cache
              |
              v
Output matches current inputs
```

## 4. Bringing Environment Data into the Input Model

### 4.1. Use Providers Instead of Reading Directly in the Task Action

Gradle provides `ProviderFactory` to read values from project properties, system properties, and environment variables. You can wire a provider to a property annotated with `@Input`.

For example, if CI supplies `APP_ENV`, you can configure:

```groovy
tasks.register('generateDescriptor', GenerateDescriptor) {
    targetEnvironment.set(
        providers.environmentVariable('APP_ENV').orElse('dev')
    )
    templateFile.set(
        layout.projectDirectory.file('src/descriptor.template')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/descriptor.txt')
    )
}
```

Here, the environment variable is wired to the value of `targetEnvironment`. Because the property has `@Input`, its value is tracked by Gradle as part of the task's state. If `APP_ENV` changes, Gradle can detect the change.

Common value sources:

```groovy
// Gradle project property: -PtargetEnv=staging
providers.gradleProperty('targetEnv')

// Process environment variable
providers.environmentVariable('APP_ENV')

// JVM system property: -Duser.timezone=UTC
providers.systemProperty('user.timezone')
```

You can use `orElse(...)` to provide a default value. Choose meaningful defaults that are consistent between local and CI builds; avoid silently falling back to a default that causes the build to generate the wrong deployment configuration.

### 4.2. Use Gradle Properties for Build Configuration

For non-secret configuration values, Gradle project properties are often an easy-to-control choice. Values can come from `gradle.properties`, `-P` flags, or CI configuration mechanisms.

Example:

```properties
# gradle.properties
targetEnv=dev
```

In CI, you can override it on the command line:

```bash
./gradlew generateDescriptor -PtargetEnv=staging
```

The advantage is that the build command clearly shows which configuration was used. When investigating an artifact, the team can inspect the build parameters instead of guessing hidden values from a machine's shell.

### 4.3. Pin Toolchains and Tool Versions

If a task depends on a JDK, compiler, or external tool, use appropriate toolchain or plugin mechanisms to select the tool deliberately.

Example Java toolchain configuration:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Toolchains allow Gradle to choose a JDK by requested version instead of relying completely on `JAVA_HOME` or the shell's default JDK. Built-in Java tasks can use toolchain information to manage compiler inputs. For custom tasks invoking an external program, carefully consider how to declare the executable, version, and arguments that affect the result.

Do not merely record a `PATH` entry and assume the tool version is pinned. Two machines can share the same command name while executing different binary versions. If a tool version affects the artifact, manage the tool version using a toolchain, plugin, or identifiable, verifiable dependency.

### 4.4. Handling Time, Locale, and Random Numbers

A task that embeds the current timestamp into a generated document will produce a different output on every run. There are three approaches depending on the goal:

- If the timestamp is unnecessary, omit it from the artifact so the output can be reproducible.
- If the timestamp must be preserved, pass it as an explicit `@Input`, such as a release timestamp supplied by CI. When the value changes, the task is treated as having a new input.
- If a reproducible build from the same source code is required, use a fixed time source managed in the release process instead of reading the machine clock inside the task.

Locale and timezone should also be pinned if output formatting must remain consistent. For random numbers, pass the seed as an `@Input` so the same seed yields the same sequence. If every run requires fresh results, the task must reflect that nature explicitly and not pretend its output can be reused from a prior cache entry.

### 4.5. Files Outside the Project and Network Data

If a task reads files outside the project directory, those files are still inputs even though they are not inside `src/`. Declare them using `@InputFile` or `@InputFiles` and provide the appropriate path. Consider path sensitivity so the fingerprint accurately reflects the path's significance.

For data fetched from an HTTP API or database, response contents can change even when the URL and source code do not change. You can split the workflow into two parts:

1. A step that fetches data with an explicit version or checksum and saves it as an input file.
2. A task that processes the fetched file, declares that file as an input, and produces deterministic output.

This approach allows the data-processing step to leverage incremental builds and the build cache. If a task directly queries a continuously changing service, treat it as an external stateful operation rather than assuming it is a pure task safe to cache.

## 5. Cases That Should Not Be Cached or Marked `UP-TO-DATE`

Not every task produces pure results solely from files and properties. Some tasks send notifications, deploy applications, update databases, publish artifacts, or mutate external system state. These operations have side effects that Gradle cannot replay simply by copying an output directory.

For tasks with side effects:

- Do not mark the task as cacheable if restoring output files does not reproduce the side effect.
- If the operation must execute whenever invoked, disable up-to-date checks with `outputs.upToDateWhen { false }`.
- Separate deterministic artifact creation from deployment or external transmission.
- Execute external operations only when explicitly requested by the user or pipeline.

For example, a task that packages a JAR is a suitable candidate for incremental builds and the build cache when all inputs are declared. A task that deploys the JAR to a server must be treated as an operation with side effects; restoring a log file from cache is no substitute for actually deploying.

### 5.1. Do Not Use `@Internal` to Hide an Input That Affects Results

`@Internal` is for properties that do not participate in a task's input/output fingerprint. If a value genuinely affects the generated content, marking it `@Internal` strips Gradle of the information needed to verify output validity.

For example, if `targetEnvironment` determines file content, it must be modeled as `@Input`. Do not mark it `@Internal` merely to avoid re-running the task.

Sensitive information such as tokens or passwords requires special handling. Never write secrets into output files, logs, or shareable artifacts. If a secret is only used to authenticate an external operation and does not alter artifact contents, design a separate authentication/deployment step that is uncached and not marked up-to-date. If a secret value genuinely determines output contents, revisit the data and security design before turning it into a fingerprinted or cached input.

## 6. Distinguishing Task-Declared Inputs from Plugin-Managed Inputs

You do not need to manually rewrite every environmental detail into every task. Standard Gradle plugins already model much of the necessary information. For example:

- The Java compile task manages source files, compile classpath, compiler options, and compiler/toolchain information according to its configuration.
- Resource processing tasks manage resource collections and configured filtering rules.
- Dependency configurations manage artifacts resolved from repositories.
- Plugin-provided tasks may already declare output directories or output files.

When using built-in tasks, read the task and plugin documentation before adding extra inputs or outputs. When writing custom tasks, list all data that the action actually reads. Avoid declaring extraneous values that do not affect the output, as they cause unnecessary task re-runs and reduce cache sharing.

## 7. Investigating a Task with Hidden Inputs

When you observe a task failing to re-run even though results should have changed, or CI receiving different outputs than a local machine, investigate in order:

1. Identify the task producing the problematic file or side effect.
2. Check which inputs and outputs the task declares.
3. Search inside the task action and called functions for reads of `System.getenv`, `System.getProperty`, system time, locale, external files, Git state, or network data.
4. Determine whether a plugin already manages that data.
5. If the data affects output and is unmanaged, turn it into an appropriately annotated property or redesign the task to remove the dependency.
6. Re-run the task and verify the output when the input value changes.

Commands that assist investigation:

```bash
# Show detailed information about tasks
./gradlew generateDescriptor --info

# Force tasks to re-run to compare behavior
./gradlew generateDescriptor --rerun-tasks

# Disable the build cache for one run to isolate cache issues
./gradlew generateDescriptor --no-build-cache

# Delete build outputs and regenerate
./gradlew clean generateDescriptor
```

`--rerun-tasks` and `--no-build-cache` are diagnostic tools. They help confirm that stale results came from up-to-date state or cache, but they do not fix a missing input model. After diagnosing, fix the input declarations or how the task obtains its data.

## 8. Principles for Writing Reproducible Tasks

A well-designed task should follow these principles:

- **Declare everything affecting the output.** Values, files, classpaths, and environment settings must be modeled explicitly if the task uses them.
- **Declare all outputs.** Gradle needs to know which files or directories the task creates to manage state and cleanup.
- **Keep actions deterministic.** The same set of inputs should yield the same outputs. Avoid reading the clock, random numbers, or mutable services unless intentional.
- **Manage tooling.** Pin JDK/toolchains and external tool versions when they affect artifacts.
- **Choose appropriate file normalization rules.** Absolute paths, relative paths, or file contents alone should be considered according to the input's actual semantics.
- **Separate side-effecting operations.** Creating an artifact and deploying an artifact are two tasks with different characteristics.
- **Do not cache sensitive data.** Secrets should never become artifact contents or be distributed via the build cache.
- **Verify on CI.** Use the same tool versions and configuration rules to catch dependencies on local developer machines.

## 9. Case Study Exercise

A `generateVersionInfo` task creates `build/generated/version.txt`. Inside its action, the task reads:

```groovy
String branch = 'git branch --show-current'.execute().text.trim()
String user = System.getProperty('user.name')
String timestamp = new Date().toString()
```

It then writes these three values to the file. Analyze:

1. Which data items are actual inputs to the task?
2. Which data items can vary between two machines even with identical source code?
3. If the branch changes yet the task is still marked `UP-TO-DATE`, what could be the cause?
4. If the timestamp changes on every run, can the task use up-to-date checks and the build cache effectively?
5. Can `user.name` be replaced with an explicit configuration property?
6. If this file is only for displaying build metadata, should a personal username be included in a distributed artifact?

A good design direction is to identify clearly which values actually belong in the artifact. Branch or commit ID can be supplied by CI as a project property or environment variable and wired into an `@Input`. Timestamps can come from a fixed release timestamp if reproducible builds are needed. Personal usernames are usually unnecessary in artifacts and should be removed.

When reading or writing a Gradle task, try stating it as a sentence: "Which data does this task read, which files does it produce, and what external state does it depend on?" If something affects the result yet you cannot point to where it is declared, that is a sign to revisit the input/output model before enabling incremental builds or the build cache.
