# Separating Policy, Mechanism, Services, and Task Side Effects in Gradle Plugin Development

A Gradle plugin might start with a few lines like `tasks.register("generateReport") { doLast { ... } }`. However, once the task must read files, enforce organizational rules, invoke an external tool, produce outputs, stay compatible with the build cache, and run reliably in CI, cramming everything into one closure becomes hard to test and maintain. A common mistake is handling all four concerns in the same place: deciding policy, computing data, invoking infrastructure, and mutating external state.

This Knowledge article belongs to the **Plugin Development** group of **Build Tool Gradle**, under the topic **"Separating Policy, Mechanism, Services, and Task Side Effects"**. The goal is to design a plugin along testable responsibility boundaries, rather than merely turning one long `doLast` into one long class.

Four core concepts:

1. **Policy:** What the organization or user wants — prefix, Java target, formatting standard, input source, output convention, and which values can be overridden.
2. **Mechanism:** The rules transforming inputs into results. A pure function like `render("Policy", "delta")` returning `"Policy: delta"` needs no Gradle, filesystem, or network.
3. **Services:** Infrastructure capabilities managed by Gradle, such as `FileSystemOperations`, `ExecOperations`, `WorkerExecutor`, `ProviderFactory`, `ObjectFactory`, and `BuildService`.
4. **Side effects:** Reading/writing files, spawning processes, sending network requests, publishing artifacts, updating external state. For a file-producing task, actual work happens during the **execution phase**, typically inside `@TaskAction`, based on declared input/output properties.

The hands-on deliverable is a **binary Gradle plugin written in Java 17**, built inside an included build `build-logic`. The plugin generates a report from a text file. Policy lives in a typed extension; mechanism is a Java 17 record; the task injects `FileSystemOperations` and writes the single output inside its action; `Plugin.apply(Project)` only registers and wires Providers. The article covers Groovy/Kotlin DSL, running `javac`/`java`, stdout, cache verification, and avoiding dangerous side effects.

## 1. Distinguishing the four parts by responsibility

| Part | Core question | Where it normally lives | Allowed to cause side effects during configuration? |
| --- | --- | --- | --- |
| **Policy** | What is desired? What limits/exceptions apply? | Extensions, conventions, settings policies | No |
| **Mechanism** | By what algorithm is data transformed? | Pure functions/classes, parsers, formatters | No |
| **Services** | Where do filesystem/process/worker capabilities come from? | Gradle-injected services | Injection alone causes no side effect |
| **Side effects** | When to read/write/call/publish? | Typed task actions, worker actions, or dedicated tasks | Yes, in the right lifecycle and scope |

Design flow:

```mermaid
flowchart TD
    U["Consumer build.gradle: chooses policy"] --> P["Plugin.apply: creates extension, declares defaults"]
    P --> W["Wires Providers into typed task inputs"]
    W --> X["@TaskAction scheduled by Gradle"]
    X --> M["Mechanism: pure data processing"]
    X --> S["Injected service: filesystem/process operations"]
    M --> O["Generated output at declared path"]
    S --> O
```

**A task does not strictly have to consist of four separate classes.** These are four concerns, not a rigid file template. For a task that only prints a greeting string, a single `tasks.register` suffices; for plugins shared across dozens of modules or containing complex custom tasks, separating them yields clear benefits.

### Defining quality by ease of change

- If changing the **prefix** from `Policy` to `Audit` requires no edits to read/write logic: policy is separated.
- If changing the separator from `:` to ` - ` requires no edits to the Gradle extension: mechanism is separated.
- If switching from copying a file to invoking a CLI requires no pure code to know the executable path: the service boundary is clean.
- If running `./gradlew help` generates no report because the task was not requested: side effects sit at the proper execution boundary.

## 2. Configuration phase vs. execution phase

Gradle starts a build, evaluates settings, and configures the project/task model before executing the task graph. During the **configuration phase**, plugins should register tasks, declare inputs/outputs, set defaults, and wire Providers. During the **execution phase**, Gradle decides whether task actions execute or are skipped via `UP-TO-DATE`/`FROM-CACHE` or other conditions.

Bad example placed directly in `build.gradle`:

```groovy
// Anti-pattern: mutating files while evaluating the build script.
def source = file('src/report/input.txt').text
def rendered = 'Policy: ' + source.trim()
file('build/generated/report/report.txt').text = rendered
```

That snippet reads/writes files even when running only:

```bash
./gradlew help
```

Problems:

- No task with `@InputFile`/`@OutputFile` for Gradle to fingerprint I/O.
- Configuration cache cannot safely be reused when configuration code causes side effects.
- IDE sync can unintentionally mutate workspace files.
- Build fails if the input file is missing even when that task was never requested.
- Impossible to distinguish an `UP-TO-DATE` task from a script secretly executing ahead of the task graph.

Better model:

```text
CONFIGURATION
  Plugin.apply(Project):
    create extension
    set conventions
    tasks.register(...)
    wire Providers -> task properties
    declare task inputs / outputs

EXECUTION
  Gradle selects generateReport
    validate inputs
    check up-to-date / build cache
    if work required:
      task @TaskAction:
        read sourceFile
        call pure ReportText.render(...)
        use FileSystemOperations.sync(...)
        write report.txt
```

`@TaskAction` does not mean the action **definitely runs on every invocation**. If Gradle evaluates the task as `UP-TO-DATE` or restores outputs from cache, the action is skipped; that is the desired behavior of a deterministic file generator.

## 3. Policy: configuring what should happen, not doing it itself

In a plugin, a policy might include:

```text
reportPolicy.prefix       = "Policy"
reportPolicy.sourceFile   = src/report/input.txt
task.outputDirectory     = build/generated/report/
output encoding          = UTF-8
report line ending       = LF
```

These lines describe a **contract**, not a request to open files immediately. A plugin can expose an extension with managed properties:

```java
public abstract class ReportPolicyExtension {
    public abstract Property<String> getPrefix();
    public abstract RegularFileProperty getSourceFile();
}
```

This is a conceptual snippet; the full Java source with package/imports is in the lab. A consumer module chooses:

```groovy
reportPolicy {
    prefix.set('Policy')
    sourceFile.set(layout.projectDirectory.file('src/report/input.txt'))
}
```

Nothing is written to disk here. Changing `prefix` merely changes the **input value** flowing to the task.

### Convention alone is not enforcement

- `property.convention(valueOrProvider)`: supplies a default when the consumer has not set an explicit value.
- `property.set(valueOrProvider)`: sets a concrete value or Provider.
- `property.get()`: retrieves the value, best done only when genuinely needed rather than reading everything prematurely.
- `finalizeValue()`/`disallowChanges()`: manages lifecycle and mutability of properties under policies that demand it, though APIs should not be locked needlessly.

If an organization mandates Java 17, having a plugin set a Java 17 convention **does not guarantee** modules cannot override it. Enforcement requires tests/validation and an exception-handling process. Policy has an owner, an application scope, and conditions for change—not just a default string.

### Policy in the right scope

- Project-specific report settings: extension on `Plugin<Project>`.
- Plugin resolution repositories: `pluginManagement` in settings.
- External dependency repositories: `dependencyResolutionManagement` in settings.
- Gradle distribution: Wrapper.
- Java compiler version for Java modules: Java toolchain/compile task conventions.

Do not put settings-level policy inside a Project plugin expecting to modify settings that have already been evaluated.

## 4. Mechanism: pure for easy testing and reuse

A suitable mechanism for this lab takes **two strings**:

```text
render(prefix, input) -> output String
```

Example:

```java
public record ReportText(String prefix, String content) {
    public String render() {
        return prefix.strip() + ": " + content.strip();
    }
}
```

This is a mechanism snippet without validation/package; complete code is given in section 11. `record` is a Java feature valid in Java 17.

A good mechanism:

1. Receives all data affecting the result via parameters.
2. Never calls `project.getExtensions()` or the Gradle task model.
3. Never reads `System.getenv()`, current clock, or static global state unless passed explicitly as inputs.
4. Never writes to the filesystem, opens network connections, or spawns processes.
5. Produces stable results for identical inputs.
6. Throws meaningful exceptions on invalid inputs.
7. Can be tested with JUnit or a standalone Java `main` independently of Gradle.

**Not every helper can be pure.** Parsers needing streaming input, compilers reading source files, and very large generators may write directly to avoid consuming gigabytes of RAM. Even then, extract pure algorithm/validation parts from the I/O adapter where valuable, rather than labeling a side-effecting helper "pure".

## 5. Services: using Gradle-managed capabilities

| Service/API | Role | Notes |
| --- | --- | --- |
| `FileSystemOperations` | Copy, sync, delete files and directories | Operate only within task-owned scopes, especially for `sync`/`delete`. |
| `ExecOperations` | Run external executables/processes, including Java processes | Needs executable/version/args/env/exit-code policies. |
| `WorkerExecutor` | Isolated/parallel `WorkAction` execution | `WorkerParameters` must model inputs independently without capturing `Project`. |
| `ObjectFactory` | Create managed types/properties/objects | Used for extension/task models. |
| `ProviderFactory` | Lazy Gradle/environment/system properties | Lifecycle-safe input tracking/lazy values. |
| `ArchiveOperations` | Read/extract ZIP/TAR archives | Does not replace an archive-producing task. |
| `BuildService` | Manage bounded shared resources/state | Needs thread safety, registration, and proper lifecycle. |

Gradle supports **service injection**:

```java
@Inject
protected abstract FileSystemOperations getFileSystemOperations();
```

This is an abstract task getter annotated with `javax.inject.Inject`, instantiated by Gradle. **You never call `new FileSystemOperations()`** and should not use static singletons holding `Project` to share state across tasks.

Only when the task action actually calls:

```java
getFileSystemOperations().sync(spec -> {
    spec.from(source);
    spec.into(output.toFile());
});
```

does file synchronization occur. **Injecting a service is different from causing a side effect.**

Services help put I/O in the right lifecycle, yet **do not replace annotations**. If a task omits declaring input/output files, Gradle still lacks the full contract needed for caching.

## 6. Side effects: real work must have clear ownership

A task may read/write files, spawn processes, send HTTP requests, publish artifacts, or update external state. Distinguish:

| Task | Side effect | Should it be cached by output files? |
| --- | --- | --- |
| Generate deterministic report | Writes files under `build/generated` | Yes, if all inputs/outputs are declared. |
| Run code generator | Writes generated sources | Yes, if tool/version/inputs are stable. |
| Run scanner | Reads sources, creates report and status | Depends on semantics; must track inputs and outputs properly. |
| Publish Maven artifact | Pushes files to repository | Do not attach `@CacheableTask` reflexively; external side effect. |
| Deploy | Mutates server state | Needs dedicated idempotency/retry/credentials handling. |
| Send notification | HTTP request | Cannot treat sending as having happened just from a cached output. |

**Side effects are not inherently bad.** Build tools exist to transform inputs into outputs. Problems arise when side effects go undeclared, run in the wrong phase, write outside permitted bounds, or get unintentionally skipped by caching.

### Why does `sync` require special care?

`FileSystemOperations.sync` synchronizes the destination to match the source files and can **delete destination entries not present in the source**. Use it only for **an exclusive output directory owned by the task**, such as `build/generated/report`. Never `sync` into `src/`, the repository root, the home directory, or an output folder shared across multiple tasks.

## 7. Designing the task contract before writing @TaskAction

The lab's task will have:

```text
INPUTS
  prefix:         Property<String>        @Input
  sourceFile:     RegularFileProperty     @InputFile

OUTPUTS
  outputDirectory: DirectoryProperty     @OutputDirectory
    ├── source.txt
    └── report.txt

INFRASTRUCTURE
  FileSystemOperations                   @Inject
```

Key annotations:

- `@Input` for simple values like `String`/`boolean`.
- `@InputFile` for a single input file whose contents are snapshotted.
- `@InputFiles`/`@InputDirectory` for collections of files or input directories.
- `@OutputFile`/`@OutputDirectory` for actual outputs produced by the task.
- `@PathSensitive` to specify how an input file's path affects the cache key.
- `@CacheableTask` marks a task type as **eligible for output caching** when its behavior fits.
- `@TaskAction` marks the execution method.

**Do not declare `@Input String` holding a file path** when file contents actually determine the output; Gradle would see an unchanged path string even when the file contents changed.

### Choosing PathSensitivity based on behavior

In the lab, the task always renames the input file to `source.txt` in the output, and the mechanism does not inspect the original filename. Hence we can use:

```java
@InputFile
@PathSensitive(PathSensitivity.NONE)
public abstract RegularFileProperty getSourceFile();
```

`NONE` tells Gradle to focus on file contents without putting the path into the fingerprint. If you changed the task to copy the file under its **original name** or embed the filename in the report, `NONE` would no longer be accurate—use `NAME_ONLY` or declare the name as an `@Input`. For directory trees, `RELATIVE` is usually suitable because relative subpaths can affect generated layout.

Even with full annotations, a task must still **produce deterministic outputs** to be safely cacheable. Hidden network calls, current timestamps, or OS locale can still corrupt results if unmodeled.

## 8. Dividing roles across extension, task type, mechanism, and plugin

We will have four Java classes:

| File | Purpose | Gradle-aware? | Performs I/O? |
| --- | --- | --- | --- |
| `ReportPolicyExtension.java` | Policy config API: `prefix`/`sourceFile` | Yes, Property APIs | No |
| `ReportText.java` | Pure: text rendering | No | No |
| `GenerateReportTask.java` | Typed inputs/outputs, injected service, task action | Yes | Yes, inside action |
| `ReportPlugin.java` | Composition: create extension/register task/wire Providers | Yes | Writes no files |

Data flow diagram:

```mermaid
flowchart LR
    E["reportPolicy: prefix/sourceFile"] --> P["ReportPlugin.apply: wire Providers"]
    P --> T["GenerateReportTask inputs"]
    T --> R["ReportText.render()"]
    T --> S["FileSystemOperations.sync()"]
    R --> F["report.txt"]
    S --> O["source.txt"]
```

Separation can be verified directly: `ReportText` runs via `javac`/`java` without Gradle, while plugin/task classes must be compiled against the Gradle API.

## 9. Lab: Java 17 binary plugin in an included build

### Prerequisites

- Gradle Wrapper **8.10.2** or a compatible version.
- JDK **17** available for the Gradle daemon and Java compiler/toolchain. Because the plugin code uses a Java 17 `record`, Gradle must run on a new enough JVM to load the plugin class.
- No Maven Central or external libraries needed: `java-gradle-plugin` is a core Gradle plugin.
- Writable filesystem for build outputs.
- Use the committed Wrapper on CI; never hand-craft `gradle-wrapper.jar`.

### Directory tree

```text
policy-mechanism-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   └── report/
│       └── input.txt
└── build-logic/
    ├── settings.gradle
    ├── build.gradle
    └── src/
        └── main/
            └── java/
                └── demo/
                    └── buildlogic/
                        ├── ReportPolicyExtension.java
                        ├── ReportText.java
                        ├── GenerateReportTask.java
                        └── ReportPlugin.java
```

`build-logic` is an **independent included build**, not a regular subproject `:build-logic`. It has its own settings, compilation, and plugin registration.

### 9.1. Root settings.gradle

```groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'policy-mechanism-lab'
```

`pluginManagement.includeBuild` lets root `plugins {}` resolve the plugin ID from the included build. Do not write `include ':build-logic'` thinking it is the same mechanism.

### 9.2. Root build.gradle

```groovy
plugins {
    id 'demo.report-conventions'
}

reportPolicy {
    prefix.set('Policy')
    sourceFile.set(
        layout.projectDirectory.file('src/report/input.txt')
    )
}
```

Contains **policy configuration only**. Does not read inputs or write outputs in the script. `ReportPlugin` creates the `generateReport` task.

### 9.3. src/report/input.txt

```text
delta
```

Save as UTF-8; trailing newlines do not alter report content because the mechanism calls `strip()`. The `source.txt` copy preserves the input's exact bytes.

### 9.4. build-logic/settings.gradle

```groovy
rootProject.name = 'build-logic'
```

### 9.5. build-logic/build.gradle

```groovy
plugins {
    id 'java-gradle-plugin'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

gradlePlugin {
    plugins {
        reportPlugin {
            id = 'demo.report-conventions'
            implementationClass = 'demo.buildlogic.ReportPlugin'
        }
    }
}
```

`java-gradle-plugin` builds the binary plugin and provides the Gradle API classpath/descriptor registration and `gradlePlugin` DSL. `implementationClass` must match the Java package. If the plugin uses external libraries, add repositories/dependencies in **`build-logic`**, since an included build does not automatically inherit root's repositories/catalog.

### 9.6. Policy: ReportPolicyExtension.java

Path: `build-logic/src/main/java/demo/buildlogic/ReportPolicyExtension.java`.

```java
package demo.buildlogic;

import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;

public abstract class ReportPolicyExtension {
    public abstract Property<String> getPrefix();
    public abstract RegularFileProperty getSourceFile();
}
```

Gradle creates a managed abstract extension via `extensions.create`. This extension performs no filesystem I/O, knows nothing about `build/generated/report`, and does not decide when the task runs. It describes the **customization points** for consumers.

### 9.7. Mechanism: ReportText.java

Path: `build-logic/src/main/java/demo/buildlogic/ReportText.java`.

```java
package demo.buildlogic;

import java.util.Objects;

public record ReportText(String prefix, String content) {
    public String render() {
        String p = Objects.requireNonNull(prefix, "prefix").strip();
        String c = Objects.requireNonNull(content, "content").strip();
        if (p.isEmpty() || c.isEmpty()) {
            throw new IllegalArgumentException(
                "Prefix and content must not be blank"
            );
        }
        return p + ": " + c;
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Expected two arguments: prefix content"
            );
        }
        System.out.println(
            new ReportText(args[0], args[1]).render()
        );
    }
}
```

Notable points:

- `record` demonstrates Java 17+ source.
- `render()` does not import `org.gradle.*`.
- Does not read `Project`, `Task`, `System.getenv()`, filesystem, clock, or network.
- Validation logic for null/blank values lives in the core.
- `main` is only an illustrative entry point for standalone Java execution; in production this can be replaced by JUnit tests.

To change the separator from `": "` to `" - "`, edit only `ReportText.render()`, without changing any Gradle service interface.

### 9.8. Typed task: GenerateReportTask.java

Path: `build-logic/src/main/java/demo/buildlogic/GenerateReportTask.java`.

```java
package demo.buildlogic;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import javax.inject.Inject;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.DirectoryProperty;
import org.gradle.api.file.FileSystemOperations;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.OutputDirectory;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GenerateReportTask extends DefaultTask {

    @Input
    public abstract Property<String> getPrefix();

    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    public abstract RegularFileProperty getSourceFile();

    @OutputDirectory
    public abstract DirectoryProperty getOutputDirectory();

    @Inject
    protected abstract FileSystemOperations getFileSystemOperations();

    @TaskAction
    public void generate() throws IOException {
        File source = getSourceFile().get().getAsFile();
        Path output = getOutputDirectory().get().getAsFile().toPath();

        String content = Files.readString(
            source.toPath(), StandardCharsets.UTF_8
        );
        String rendered = new ReportText(
            getPrefix().get(), content
        ).render();

        Files.createDirectories(output);

        // Destination is solely this task's exclusive output.
        // Input filename is normalized to source.txt.
        getFileSystemOperations().sync(spec -> {
            spec.from(source);
            spec.into(output.toFile());
            spec.rename("^.*$", "source.txt");
        });

        Files.writeString(
            output.resolve("report.txt"),
            rendered + "\n",
            StandardCharsets.UTF_8
        );
    }
}
```

Let us examine it layer by layer:

**Task model:**

- `@Input Property<String> prefix`: policy value tracked by Gradle.
- `@InputFile RegularFileProperty sourceFile`: file contents are snapshotted.
- `@PathSensitive(NONE)`: source filename/path is excluded from output semantics since the copy is always renamed to `source.txt` and the report reads only contents.
- `@OutputDirectory outputDirectory`: the task owns the entire output directory.
- `@CacheableTask`: allows participation in the build cache when the full contract is deterministic.

**Services:**

- `@Inject FileSystemOperations` for Gradle-managed copy/sync operations.
- Never instantiate the service with `new`.
- The service getter is called only from the action.

**Mechanism:**

- `new ReportText(prefix, content).render()` handles string formatting without knowing Gradle.

**Side effects:**

- `Files.readString` reads the declared input when the action runs.
- `FileSystemOperations.sync` synchronizes the output directory.
- `Files.writeString` creates `report.txt` using UTF-8 and fixed LF.
- No calls to `project.getExtensions()` or the mutable Gradle Project model during execution.

### Why run sync before writeString?

`sync` leaves only the `source.txt` copy inside the output directory, removing leftover files from previous runs before the action writes new ones; then `report.txt` is written. This works because **the entire `build/generated/report` directory belongs exclusively to this task**. If multiple tasks shared an output folder, `sync` could delete another task's files; define clear output ownership instead of copying patterns without considering scope.

### A prerequisite for using @CacheableTask

If the task adds code printing the current timestamp, reading an undeclared environment variable, or fetching HTTP content not modeled as an input, `@CacheableTask` becomes dangerous because Gradle treats two runs as having identical inputs even though real outputs differ. The annotation is a **promise of deterministic output**, not magic that makes code deterministic.

### 9.9. Orchestration: ReportPlugin.java

Path: `build-logic/src/main/java/demo/buildlogic/ReportPlugin.java`.

```java
package demo.buildlogic;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class ReportPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        ReportPolicyExtension extension =
            project.getExtensions().create(
                "reportPolicy", ReportPolicyExtension.class
            );

        extension.getPrefix().convention("Policy");
        extension.getSourceFile().convention(
            project.getLayout().getProjectDirectory()
                .file("src/report/input.txt")
        );

        project.getTasks().register(
            "generateReport", GenerateReportTask.class,
            task -> {
                task.setGroup("documentation");
                task.setDescription(
                    "Generate a deterministic text report"
                );

                task.getPrefix().set(extension.getPrefix());
                task.getSourceFile().set(extension.getSourceFile());
                task.getOutputDirectory().set(
                    project.getLayout().getBuildDirectory()
                        .dir("generated/report")
                );
            }
        );
    }
}
```

`Plugin.apply(Project)` executes during plugin configuration. It **may use the Project API during the configuration phase** to create extensions and register tasks; the rule is **never carrying the Project model into task actions**. The task receives values via already-wired Gradle Providers, so it never goes back to the extension at execution time.

`tasks.register` performs lazy task registration, distinct from calling `task.generate()` or writing outputs inside `apply`. `layout.buildDirectory.dir("generated/report")` is a Provider-based path scoped to the consumer project, not an absolute path tied to a specific machine.

### 9.10. Why must the plugin ID be declared?

`java-gradle-plugin` generates plugin marker/descriptor information from `gradlePlugin { plugins { ... } }`. The root build applies:

```groovy
plugins {
    id 'demo.report-conventions'
}
```

With a typo in the ID, mismatched `implementationClass`, or missing `pluginManagement.includeBuild` in root settings, Gradle reports plugin not found or a class loading error. Inspect registration/build logic before adding random repositories to root.

## 10. Running the lab with the Gradle Wrapper

### 10.1. Initialize the Wrapper if not present yet

A machine with a compatible Gradle installed can generate the Wrapper once:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

Then commit the real Wrapper files and always run `./gradlew` or `gradlew.bat`. Never fabricate a fake `gradle-wrapper.jar` or arbitrarily bump versions between verification runs.

### 10.2. Linux/macOS

```bash
./gradlew help
./gradlew generateReport --console=plain
cat build/generated/report/source.txt
cat build/generated/report/report.txt
```

Contents of `source.txt`:

```text
delta
```

Contents of `report.txt`:

```text
Policy: delta
```

Note that those two lines are **file contents read by `cat`**, **not stdout printed directly by the Gradle task**. `GenerateReportTask.generate()` has no `println` calls; Gradle logs also include task status/summary depending on environment.

### 10.3. Windows PowerShell

```powershell
.\gradlew.bat help
.\gradlew.bat generateReport --console=plain
Get-Content build/generated/report/source.txt
Get-Content build/generated/report/report.txt
```

Output shown by the two `Get-Content` commands is still `delta` and `Policy: delta`. `report.txt` contains an LF newline from `"\n"` in Java, even though PowerShell displays newlines differently.

### 10.4. Changing policy without changing mechanism

Change the **prefix value** in root `build.gradle`:

```groovy
reportPolicy {
    prefix.set('Audit')
    sourceFile.set(layout.projectDirectory.file('src/report/input.txt'))
}
```

Re-run `./gradlew generateReport`; expected `report.txt` content:

```text
Audit: delta
```

Because `prefix` is declared `@Input` on the task, Gradle detects the new value and updates the output. This **replaces** the old block; do not append a second block with the same purpose and rely on override order.

### 10.5. Changing sourceFile

If `src/report/input.txt` changes to:

```text
omega
```

with `prefix` still `Audit`, the next report content is:

```text
Audit: omega
```

The `source.txt` copy contains the new input. You do not need to change paths or Java sources to switch from `delta` to `omega`: that is **input data**.

### 10.6. Invalid input cases

If the input file is missing, Gradle reports a validation error for the required `@InputFile`. If the file contains only whitespace or the prefix is blank, `ReportText.render()` throws `IllegalArgumentException`. This failure is intentional, not a reason to return an empty report and mark the task successful.

## 11. Running the mechanism via javac/java without Gradle

`ReportText.java` imports no Gradle API, so it can be compiled standalone with JDK 17 on PATH:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -encoding UTF-8 -d manual-classes \
    build-logic/src/main/java/demo/buildlogic/ReportText.java
java -cp manual-classes demo.buildlogic.ReportText Policy delta
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac --release 17 -encoding UTF-8 -d manual-classes build-logic/src/main/java/demo/buildlogic/ReportText.java
java -cp manual-classes demo.buildlogic.ReportText Policy delta
```

**Exact stdout**:

```text
Policy: delta
```

This proves the pure mechanism runs, yet **does not prove Gradle plugin/task wiring works**. To test service injection, task execution, and the build cache, run the Wrapper build or Gradle TestKit.

Do not pass `GenerateReportTask.java` alone to `javac` with only the Java Standard Library on the classpath expecting it to compile: that class uses `org.gradle.api.*` and requires the Gradle API classpath provided by `java-gradle-plugin`.

## 12. Kotlin DSL also works with the same Java binary plugin

Keep the four Java source files unchanged. If the project uses Kotlin DSL, swap the script files accordingly:

Root `settings.gradle.kts`:

```kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "policy-mechanism-lab"
```

Root `build.gradle.kts`:

```kotlin
plugins {
    id("demo.report-conventions")
}

reportPolicy {
    prefix.set("Policy")
    sourceFile.set(
        layout.projectDirectory.file("src/report/input.txt")
    )
}
```

`build-logic/settings.gradle.kts`:

```kotlin
rootProject.name = "build-logic"
```

`build-logic/build.gradle.kts`:

```kotlin
plugins {
    `java-gradle-plugin`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

gradlePlugin {
    plugins {
        create("reportPlugin") {
            id = "demo.report-conventions"
            implementationClass = "demo.buildlogic.ReportPlugin"
        }
    }
}
```

Keep `src/report/input.txt` and the Java sources unchanged. Both Groovy and Kotlin DSL versions must produce a report containing `Policy: delta` once the plugin resolves, JDK 17 is available, and the task runs cleanly.

**Do not keep both `settings.gradle` and `settings.gradle.kts` simultaneously** expecting Gradle to merge configurations; keep one source of truth per build. A Java binary plugin can be consumed from either Groovy or Kotlin DSL without duplicating the mechanism.

## 13. Provider wiring instead of reading Project from @TaskAction

A clean data path:

```text
Consumer:
  reportPolicy.prefix.set("Policy")
          ↓
Plugin.apply:
  task.getPrefix().set(extension.getPrefix())
          ↓
Task:
  @Input Property<String> getPrefix()
          ↓
@TaskAction:
  getPrefix().get()
          ↓
ReportText.render(...)
```

`Property.set(Provider)` links values via the Gradle Provider API. The plugin does not call `extension.getPrefix().get()` early and store it in a mutable static field.

Illustrative anti-pattern:

```java
@TaskAction
public void runBadly() {
    // Do not use in lab: fetches mutable Project model during execution.
    var extension = getProject()
        .getExtensions()
        .getByType(ReportPolicyExtension.class);
}
```

This is a snippet, not a standalone class. The Configuration Cache may reject this kind of Project model access inside task actions. Instead, declare an input property on the task and configure it **inside `Plugin.apply`**.

### When is Project valid to use?

`Project` is completely valid inside `Plugin.apply(Project)` to register extensions/tasks and obtain `layout`. The rule is not "never use `Project`," but rather **"never carry the mutable Project model into task execution/worker actions"**. The phase context determines which APIs belong.

## 14. Configuration cache and build cache are two distinct things

| Mechanism | What it caches | Goal |
| --- | --- | --- |
| **Configuration cache** | Serialized compatible build model configuration | Cuts settings/build-script configuration cost on subsequent invocations. |
| **Task output build cache** | Outputs of a cacheable task for an input/implementation fingerprint | Avoids re-running the action when equivalent outputs exist. |
| **UP-TO-DATE** | Compares input/output snapshots against execution history | Skips the action when workspace outputs need no regeneration. |

Testing the configuration cache:

```bash
./gradlew generateReport --configuration-cache --console=plain
./gradlew generateReport --configuration-cache --console=plain
```

If the configuration cache is supported and configuration inputs are unchanged, Gradle can reuse the cached configuration. Do not hardcode fixed summary log strings: they depend on Gradle version, cache validity, and other plugins.

Testing the build cache:

```bash
./gradlew clean generateReport --build-cache --console=plain
./gradlew clean generateReport --build-cache --info --console=plain
```

The second run **can** report `FROM-CACHE` if a valid cache entry exists; otherwise the task executes. Inspect the report file to ensure the artifact is accurate rather than treating a `FROM-CACHE` line as proof that code has no hidden inputs.

### Why is @CacheableTask appropriate in the lab?

- `prefix` is `@Input`.
- Source content is `@InputFile`.
- Output directory is declared.
- Mechanism is deterministic, reading no network/clock/randomness.
- Output file uses UTF-8 and fixed LF.
- The service operates inside the task's exclusively owned output directory.

However, `@CacheableTask` is **not suitable** for tasks sending emails, deploying, or publishing merely because they declare `@Input`. Those operations mutate external state; skipping them via cache causes wrong behavior.

## 15. Avoiding hidden inputs and overlapping outputs

A hidden input is anything that alters output without Gradle knowing, e.g.:

```java
String stamp = java.time.Instant.now().toString();
String env = System.getenv("REPORT_MODE");
```

If the task embeds these in the report without declaring them, identical Gradle task inputs can yield different outputs. To keep outputs reproducible, avoid them or model them as explicit Providers/task inputs. If data comes from a changing network source, it is no longer a simple deterministic file task.

Overlapping outputs:

```text
task A -> build/generated/report/
task B -> build/generated/report/
```

If both declare the same `@OutputDirectory` and task A uses `sync`, A can wipe out B's outputs. Separate them:

```text
task A -> build/generated/report-a/
task B -> build/generated/report-b/
```

Then wire downstream consumers via the producer's Providers rather than hardcoding paths that might not exist yet.

## 16. When an input is generated by another task

In a real pipeline, a report may read a schema generated by `generateSchema`. Architecturally:

```text
generateSchemaTask
  @OutputFile -> Provider<RegularFile> schema.json
                          ↓
generateReportTask
  @InputFile <- provider of schema.json
                          ↓
  @OutputDirectory report/
```

When a task input is wired to an output Provider carrying producer metadata, Gradle infers the appropriate task dependency. Turning a Provider into an absolute-path string too early can strip away producer–consumer metadata.

An explicit snippet:

```groovy
tasks.named('generateReport') {
    dependsOn tasks.named('prepareReportInput')
}
```

Use only when `prepareReportInput` actually exists. `dependsOn` adds the task to the graph; `mustRunAfter` only constrains ordering if both tasks are already in the graph and does not replace a producer dependency.

## 17. ExecOperations when the side effect is a process

If a task must invoke an external tool rather than doing pure file manipulation, inject:

```java
@Inject
protected abstract org.gradle.process.ExecOperations getExecOperations();
```

Example call inside an appropriate `@TaskAction`:

```java
getExecOperations().exec(spec -> {
    spec.executable("git");
    spec.args("--version");
});
```

This is a **snippet** that runs only when Git is on PATH. Version stdout varies by environment; never assert a fixed version string. A production task also needs working directory, tool version/provisioning, argument validation, stdout/stderr handling, and exit status checks.

Never invoke an external tool directly inside `Plugin.apply(Project)` to grab a version and save it in a static global field; doing so forces even `./gradlew help` to spawn processes.

### Choosing JavaExec when running a Java main class

If a plugin needs to run a Java main class with an existing classpath/toolchain, use the `JavaExec` task type or `ExecOperations.javaexec` inside a custom task action. Never assemble a long shell command string from untrusted inputs. Pass CLI arguments as a list instead of concatenating strings into `sh -c`/`cmd /c`.

## 18. WorkerExecutor for heavy work and BuildService for shared resources

`WorkerExecutor` is helpful when a task processes thousands of independent work items and wants Gradle to manage isolation/parallel execution. Each `WorkerAction` receives `WorkParameters` with typed values/file properties; **never** pass a mutable `Project` object or `Configuration` into `WorkerParameters`.

`BuildService` fits when multiple tasks need to share a connection pool, throttle parallel usage, or manage a lifecycle-bound resource. However:

- Shared state must be thread-safe.
- Tasks still need proper input/output contracts.
- A service does not automatically make external state deterministic.
- Never use static singletons to replace Gradle-managed services just for convenience across tasks.

For a single-file report like the lab, **neither WorkerExecutor nor BuildService is needed**. This is an intentional design choice: use just enough capability, avoiding over-engineering the plugin merely to showcase every API.

## 19. Testing along boundaries

| Test level | Target | Recommendation |
| --- | --- | --- |
| Pure unit | `ReportText.render()` from `Policy` + `delta` gives `Policy: delta` | JUnit or `javac`/`java`. |
| Extension/provider | Default policy and overrides propagate accurately | Gradle TestKit fixture. |
| Task output | `source.txt`, `report.txt` exist in right directory with right content | TestKit/Gradle command + file assertions. |
| Configuration cache | No mutable `Project` model access inside action | Run `--configuration-cache` twice. |
| Build cache | Task output restores cleanly when inputs are unchanged | `--build-cache` and clean rebuild. |
| Security | Does not delete outside output dir, logs no secrets | Fixture with controlled paths. |
| Cross-platform | Paths, Java 17, UTF-8/LF, permissions | Linux/Windows CI if required by project. |

**Gradle TestKit** lets you test plugins with `GradleRunner` using a project fixture: write temporary settings/build scripts, apply the plugin, run tasks, and assert filesystem outputs. This is essential when sharing a plugin across multiple projects.

Do not unit-test the mechanism alone and declare the plugin complete: wrong plugin ID registration, broken Provider wiring, or missing task annotations will still fail in real execution.

### A set of smoke test commands

```bash
./gradlew --version
./gradlew help --configuration-cache
./gradlew generateReport
./gradlew generateReport --configuration-cache
./gradlew clean generateReport --build-cache
```

With input `delta` and prefix `Policy`, verify the output file content is `Policy: delta`. Task logs can vary across runs due to UP-TO-DATE/caching, so do not hardcode all task statuses.

## 20. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing files inside `apply(Project)` | `help`/IDE sync causes side effects | Move I/O to task action. |
| `@TaskAction` reads `getProject().getExtensions()` | Depends on Project model at execution, breaks configuration cache | Wire extension Provider to typed `@Input`. |
| Calling `new FileSystemOperations()` | Service is Gradle-managed, not user-instantiated | Inject service via `@Inject`. |
| Writing output outside `@OutputFile/Directory` | Gradle cannot track the file | Declare proper output property. |
| Reading source file yet declaring path string `@Input` | Input contents change without invalidating cache key | Use `RegularFileProperty` + `@InputFile`. |
| Using `PathSensitivity.NONE` even when output keeps filename | Cache key ignores input affecting output | Adjust sensitivity or normalize output name. |
| Two tasks share an output directory | File conflicts; `sync` can delete the other task's outputs | Assign exclusive ownership. |
| Putting `@CacheableTask` on a deploy task | External state is not updated when task is skipped | Design separate execution/idempotency policy. |
| Hidden `Instant.now()` or env read inside action | Output changes without Gradle seeing an input change | Avoid or declare as input. |
| Plugin ID fails to resolve | Wrong included build/registration/package | Check `pluginManagement.includeBuild` and `gradlePlugin`. |
| Plain `javac` reports missing `org.gradle.*` | Missing Gradle API classpath | Compile plugin with Gradle `java-gradle-plugin`. |
| Java 17 task code on Java 11 daemon | Incompatible plugin class version | Use compatible Gradle/JDK. |
| Test only checks that task printed a message | Does not prove output file is right | Assert file contents and task behavior. |
| Calling `project.exec` inside task action | Legacy API/mutable `Project` access, caching issues | Inject `ExecOperations`. |
| Eager task creation in plugin | Slow configuration, realizes unneeded tasks | Use `tasks.register` and `configureEach`. |
| Syncing into root/`src` | Can wipe out sources/data | Sync only task-owned output directory. |
| Using global static state | Races/cross-build contamination | Use Providers/properly lifecycle-scoped `BuildService`. |
| Monolithic giant plugin | Hard to isolate policies and test | Split extensions/capabilities by role, not mechanically. |

## 21. Workflow for refactoring a task mixing multiple responsibilities

Suppose a legacy task looks like:

```groovy
tasks.register('legacyReport') {
    doLast {
        def prefix = project.findProperty('reportPrefix') ?: 'Policy'
        def source = file('src/report/input.txt').text.trim()
        new File('build/report.txt').text = prefix + ': ' + source
    }
}
```

This is an **illustrative anti-pattern**, not to be used as the main lab because inside the action it reads the `Project` model, lacks input file annotations, and does not use Gradle output property APIs.

### Step 1 — sketch the contract

```text
policy: reportPrefix
inputFile: src/report/input.txt
outputFile: build/report.txt
mechanism: normalize + concat
side effect: read source + write result
```

### Step 2 — extract policy into an extension

Create a managed `prefix` property with a default and clarify where consumers override it. Put no file-writing logic inside the extension.

### Step 3 — extract the pure mechanism

Write a function taking `String prefix` and `String input` and returning `String report`. Add unit tests for empty/null inputs.

### Step 4 — build the typed task

Add `@Input`, `@InputFile`, and `@OutputFile/Directory`. The task action reads only declared getters, calls the pure mechanism, and writes outputs within its owned boundary.

### Step 5 — inject infrastructure

If only creating a text file, Java `Files.writeString` may suffice; if needing `sync`/copy/delete, inject `FileSystemOperations`. If invoking a CLI, inject `ExecOperations`. Do not inject every service just because a plugin is large.

### Step 6 — wire Providers in the plugin

`Plugin.apply` creates the extension, sets conventions, and calls `tasks.register`. Never call `.get()` early to freeze values into static constants or read files.

### Step 7 — test behavior before and after

Compare contents, output paths, task dependencies, UP-TO-DATE/cache/configuration cache behavior—not just line counts. Ensure no files are written when running only `help`.

## 22. Security risks in side effects

A Gradle plugin runs with the privileges of the developer or CI account. Therefore:

- Never pass secrets in CLI arguments or print them to logs.
- Never download and execute binaries from unverified URLs.
- Never run shell commands built from unvalidated/unescaped user input.
- Never call `FileSystemOperations.delete` or `sync` on paths outside the task's owned output.
- Never write secrets into outputs of cacheable tasks, as they can enter local/remote build caches.
- Never sneak publish/deploy operations into a task expected to be a file generator.
- Never open network connections during configuration just to "check version."
- When spawning processes, control executable path, args, environment, exit status, and stderr.
- When calling remote APIs, design idempotency keys, timeouts, retries, auditing, and access control.
- When using shared services/Worker API, avoid static mutable state and data races.

Separating pure mechanisms from side effects also makes security reviews easier: pure code cannot unexpectedly delete files or open network connections, while infrastructure actions stay concentrated at testable task/worker boundaries.

## 23. Pre-merge review checklist

1. Is **Policy** clearly scoped and owned, with defaults/overrides documented?
2. Does the extension use `Property`/file properties instead of hard-to-track mutable fields?
3. Is the mechanism tested independently without needing a Gradle `Project`?
4. Is any output-affecting data from environment/clock/network controlled?
5. Does the task have accurate `@Input`/`@InputFile`/`@OutputFile` or `@OutputDirectory` annotations?
6. Does `PathSensitivity` reflect whether filenames/paths affect outputs?
7. Does each output directory have a single exclusive task owner?
8. Are services injected via Gradle `@Inject` with the proper lifecycle?
9. Does `Plugin.apply` only configure/register without causing unintended I/O?
10. Does `@TaskAction` avoid accessing the mutable `Project` model?
11. Does `@CacheableTask` match the task's semantics and determinism?
12. Are task dependencies wired via Providers or `dependsOn` where needed?
13. Have `--configuration-cache` and `--build-cache` been verified?
14. Are Java bytecode/toolchains compatible with the Gradle JVM and plugin consumers?
15. Are there TestKit/CI clean-build checks verifying artifact contents?
16. Could the operation accidentally delete sources or expose secrets?
17. Does documentation distinguish file output contents from Gradle stdout?

## 24. Self-check exercises with answers

**Q1.** How does policy differ from mechanism?

**Answer:** Policy specifies what values/rules to apply; mechanism transforms inputs into outputs without re-deciding policy.

**Q2.** Why shouldn't the report be generated inside `Plugin.apply(Project)`?

**Answer:** `apply` runs in the configuration phase; writing files there executes even during `help`, bypassing task input/output tracking.

**Q3.** Which annotation marks `prefix` as a task input?

**Answer:** `@Input` on the `Property<String>` getter.

**Q4.** Which property type should a source file use?

**Answer:** `RegularFileProperty` with `@InputFile` and appropriate `PathSensitivity`.

**Q5.** When using `@Inject FileSystemOperations`, has the file been copied yet?

**Answer:** No. Injection supplies the service; side effects happen when `@TaskAction` invokes `sync`/`copy`.

**Q6.** Why can `ReportText.java` run via plain `javac`?

**Answer:** It uses only the Java Standard Library and `record`, importing no Gradle APIs.

**Q7.** Exact stdout of `java -cp manual-classes demo.buildlogic.ReportText Policy delta`?

**Answer:**

```text
Policy: delta
```

**Q8.** Does `generateReport` print `Policy: delta` directly?

**Answer:** No. The task writes to `report.txt`; `cat`/`Get-Content` displays the file's contents.

**Q9.** Why must `sync` target an exclusive output directory?

**Answer:** `sync` can delete entries not present in the copy source; targeting `src/` or a shared folder deletes unrelated files unintentionally.

**Q10.** Does `@CacheableTask` guarantee always getting `FROM-CACHE`?

**Answer:** No. Caching must be enabled, a matching entry must exist, and all input/implementation fingerprints must align.

**Q11.** Does the Configuration Cache store output files like the Build Cache?

**Answer:** No. The Configuration Cache stores the configuration model; the Build Cache stores outputs of cacheable tasks.

**Q12.** Why not read the extension via `getProject()` inside `@TaskAction`?

**Answer:** It depends on the mutable `Project` model at execution time, risking Configuration Cache incompatibility; use typed task properties instead.

**Q13.** Is `PathSensitivity.NONE` always right when output contains the source filename?

**Answer:** No. The filename affects output, so it must contribute to task input semantics.

**Q14.** How should an input file generated by another task be wired?

**Answer:** Through the producer's output Provider or explicit task dependency when appropriate, never relying on stale files left on disk.

**Q15.** What must `ReportPlugin` declare in the Gradle plugin build?

**Answer:** Plugin ID and implementation class via `gradlePlugin { plugins { ... } }` from `java-gradle-plugin`.

**Q16.** How does root resolve the plugin from `build-logic`?

**Answer:** `pluginManagement { includeBuild('build-logic') }` in settings.

**Q17.** When an external executable must run, which service fits?

**Answer:** `ExecOperations`, or using an `Exec`/`JavaExec` task depending on the case.

**Q18.** Does a 1 KB report task necessarily need `WorkerExecutor`?

**Answer:** No. `WorkerExecutor` helps when handling many work items or requiring isolation/parallelism.

**Q19.** Why shouldn't a deploy task have `@CacheableTask` just because it has inputs?

**Answer:** Deployment mutates external state; skipping the action on a cache hit would skip the business operation.

**Q20.** What is the best sign the four concerns are cleanly separated?

**Answer:** Changing policy needs no mechanism edits, pure mechanism is tested in plain Java, injected services handle infrastructure, and side effects occur only in execution with explicit inputs/outputs.

## 25. Official references

- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): configuration vs. execution, typed tasks, and `@TaskAction`.
- [Gradle — Services and Service Injection](https://docs.gradle.org/current/userguide/service_injection.html): `FileSystemOperations`, `ExecOperations`, `WorkerExecutor`, and `@Inject`.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, up-to-date checks, and producer/consumer.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): file sensitivity, task modeling, deterministic tasks.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): `@CacheableTask`, cache keys, and output caching.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): avoiding `Project` model access in task actions.
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): managed properties, lazy values, Provider wiring.
- [Gradle — Implementing Gradle Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): binary plugin lifecycle.
- [Gradle — Java Gradle Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin` and registration.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): plugin resolution from included builds.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): organizing `build-logic`.
- [Gradle — TestKit](https://docs.gradle.org/current/userguide/test_kit.html): functional tests for custom plugins.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning distributions locally and in CI.

**Conclusion:** In a Gradle plugin, **extensions/conventions express policy**, **pure classes/functions implement mechanism**, **Gradle-injected services supply capabilities**, and **task actions perform side effects** within declared input/output boundaries. `Plugin.apply` should focus on building the model and wiring Providers rather than doing filesystem/network I/O. Separating these responsibilities makes tasks independently testable, more compatible with the configuration cache, build cache, and CI, reduces the risk of spawning processes or deleting files out of scope, and clarifies root causes whenever policy or behavior changes.
