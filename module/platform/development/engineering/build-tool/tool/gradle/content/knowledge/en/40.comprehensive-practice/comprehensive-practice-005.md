# Creating a Code-Generation Task That Works Properly with Up-to-Date Checks and Build Cache

## 1. Practice Objectives

A Gradle code-generation task must do more than just create `GeneratedGreeting.java`. It must **fully declare everything that determines the content**, describe the **exact outputs**, **generate deterministic results**, and **wire the output to the compilation task** so Gradle can optimize without breaking correctness.

After this lesson under **Build Tool Gradle → Comprehensive Practice**, you will know how to:

1. Use `@Input Property<String>` to model input configuration and `@OutputDirectory DirectoryProperty` to model the generated source directory.
2. Write a `@CacheableTask` task type with `@TaskAction`, generating **UTF-8/LF** Java source deterministically, avoiding timestamps, absolute paths, and undeclared inputs.
3. Use `tasks.register`, Gradle `Provider`, and `sourceSets.main.java.srcDir(taskProvider)` so `compileJava` has the right **producer dependency**.
4. Build a Java 17+ app and JUnit tests consuming the **real generated** class, without copying fake files into `src/main/java`.
5. Distinguish `UP-TO-DATE` (local output reuse) from `FROM-CACHE` (restoring from the build cache).
6. Test changing input via `-Pgreeting=Hi`, updating output accurately and invalidating tasks properly.
7. Diagnose why a task always executes, misses the cache, produces a dependency warning, or leaves stale Java sources behind.
8. Understand file inputs, path normalization, `InputChanges`, Configuration Cache, remote build cache, and testing task types with TestKit.

The lab uses **Gradle Groovy DSL**, **Java 17+**, and a Gradle Wrapper (e.g., compatible version 9.9.0). The code is a single-module project you can create in your own workspace. Official Gradle documentation is listed at the end for API and version reference.

**Key takeaway:** an annotation does not “make a task safe” if you declare inputs/outputs incorrectly. A task returning `UP-TO-DATE` when the output source should have changed is even more dangerous than a slow task.

## 2. Task Lifecycle: Where Does Gradle-Generated Source Go?

```text
Gradle property:
-Pgreeting=Hello
      |
      | @Input Property<String> greeting
      v
:generateGreetingSource
  @CacheableTask / @TaskAction
      |
      | @OutputDirectory
      v
build/generated/sources/greeting/main/java/
  demo/generated/GeneratedGreeting.java
      |
      | SourceDirectorySet.srcDir(TaskProvider)
      | => Gradle infers dependency
      v
:compileJava
      |
      +--> :run => "Hello, Team!"
      |
      +--> :compileTestJava => :test
```

The generator writes a Java class with a method:

```java
package demo.generated;

public final class GeneratedGreeting {
    private GeneratedGreeting() {}

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

When changing `-Pgreeting=Hi`, the generated Java source becomes `return "Hi, " + name + "!";`, and `App.main` prints `Hi, Team!`.

The output path is a **source directory**, not Java `.class` files. `compileJava` compiles both `src/main/java` and the generated directory; compiler output resides in `build/classes/java/main`. Do not mix the generator's responsibility with the compiler's.

## 3. Distinguishing the Three Task Outcomes

| Outcome | Meaning | Does the task action run? | When can it appear |
| --- | --- | --- | --- |
| No suffix (task `SUCCESS`) | Task just executed successfully. | Yes. | First build, inputs/implementation changed, output missing with no cache entry. |
| `UP-TO-DATE` | Snapshots of inputs and outputs **in the workspace** are valid; no need to run. | No. | Second run with identical inputs, outputs intact. |
| `FROM-CACHE` | Gradle restores outputs from **local/remote build cache** with matching key. | No. | After clean/deleted outputs when a cache entry is warm. |
| `NO-SOURCE` | Task processes sources when no source files exist. | Usually no. | For example `processResources` when there are no resources. |
| `SKIPPED` | Skipped due to a condition/skip policy. | No. | `onlyIf` false or another condition. |
| `FAILED` | Task/validation/compiler encountered an error. | Depends on stage. | Invalid input, missing output permissions, broken Java source. |

**Up-to-date checks** work even when **the build cache is disabled**. They track workspace input/output snapshots. `@CacheableTask` only marks the task type as **eligible** for caching; for Gradle to look up/store cached outputs, `--build-cache` or `org.gradle.caching=true` must be enabled, and caching must not be disabled by validation/implementation issues.

`clean` deletes build outputs inside the project, **not the local build cache** in Gradle User Home. Thus after a cache entry exists, running `clean generateGreetingSource --build-cache` typically yields `FROM-CACHE` (if the key matches), not `UP-TO-DATE`.

**Do not confuse “incremental build” with `InputChanges`:** Incremental build in general avoids unnecessary work. The `InputChanges` API is for tasks processing individual added/modified/removed files within a single action. A task that only generates one Java file like this lesson **does not need** that API to get `UP-TO-DATE` and `FROM-CACHE`.

## 4. Input/Output Contract for the Generator

### 4.1. What is an input?

An input is **a value or file affecting the generated bytes**. This simple task only needs:

```groovy
@Input
abstract Property<String> getGreeting()
```

`Property<String>` is a Gradle managed property that can accept a `Provider` for lazy configuration. `@Input` tells Gradle to fingerprint the `Hello`/`Hi` value.

If a real generator also reads templates, schemas, flags, package names, generator tool versions, environment variables, or classpaths, you must declare **everything** affecting output:

| Input | Typical declaration | Warning |
| --- | --- | --- |
| Strings, numbers, booleans | `@Input Property<T>` | Do not read a different value inside TaskAction. |
| Template file | `@InputFile RegularFileProperty` | Add appropriate `@PathSensitive` for relocatable caching. |
| Schema directory | `@InputDirectory DirectoryProperty` | Tracks content and relative paths per normalization. |
| Set of schema files | `@InputFiles ConfigurableFileCollection` | Needs stable ordering when generating output; avoid filesystem enumeration order. |
| Generator classpath | `@Classpath` or `@CompileClasspath` | Depends on classpath semantics; do not ignore generator binary version. |
| Optional input | `@Optional` paired with input annotation | Missing/available cases must still have valid semantics. |
| Internal-only state not affecting bytes | `@Internal` when genuinely appropriate | Do not use `@Internal` to “hide” a real input. |

Gradle also tracks the task type/implementation/action classpath where possible. If implementation code changes, the build cache key or up-to-date validity can change even if the `Hello` value stays the same.

### 4.2. What is the output?

```groovy
@OutputDirectory
abstract DirectoryProperty getOutputDirectory()
```

All generated sources from **this single task** live inside:

```text
build/generated/sources/greeting/main/java/
```

Inside it is `demo/generated/GeneratedGreeting.java`. Each task owns **its own dedicated output directory**; do not declare all of `build/` as output, do not overwrite `src/main/java`, and do not let two tasks write to the same `build/generated/sources` directory.

`DirectoryProperty` is configured via `layout.buildDirectory.dir(...)`. This is a Gradle managed output, supporting tracking, caching, and carrying dependency metadata to consumers.

### 4.3. Identical inputs must generate identical bytes

For a task to be properly cacheable:

- Do not insert `Instant.now()`, random UUIDs, build numbers, or undeclared CI job IDs into generated source.
- Do not embed absolute project paths, usernames, hostnames, or secrets.
- Use **UTF-8** and consistent **LF** line endings, avoiding platform charset/line-ending differences.
- For multiple schema/template files, sort by relative path when rendering; do not rely on filesystem iteration order.
- If the generator invokes external tools, pin versions/arguments/toolchains and declare appropriate inputs.
- Do not read `System.getenv('PREFIX')` inside `TaskAction` without modeling it as an input; use Gradle Providers during configuration.
- For cross-machine caching, outputs must not depend on the working directory unless that path is an intentional input (usually omit it from output).

**`@CacheableTask` is a promise of reproducibility and relocatability.** A task with a flawed input model can restore stale source under a seemingly valid cache key.

## 5. Complete Java 17+ Project

### 5.1. Preparing the directory

```text
generated-source-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/App.java
    └── test/java/demo/AppTest.java

After building once:
build/
└── generated/sources/greeting/main/java/
    └── demo/generated/GeneratedGreeting.java
```

You need **JDK 17+** and a compatible Gradle Wrapper generated from a trusted source. Generate the Wrapper with `gradle wrapper`/`gradle init` from a trusted Gradle installation; creating `build.gradle` alone **does not generate** Gradle Wrapper files. For untrusted repositories, inspect `gradle-wrapper.jar`, launcher scripts, and distribution checksums before running `./gradlew`.

### 5.2. `settings.gradle`

```groovy
rootProject.name = 'generated-source-lab'
```

### 5.3. Complete `build.gradle`

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    id 'application'
}

group = 'demo'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'demo.App'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

@CacheableTask
abstract class GenerateGreetingSource extends DefaultTask {
    @Input
    abstract Property<String> getGreeting()

    @OutputDirectory
    abstract DirectoryProperty getOutputDirectory()

    @TaskAction
    void generate() {
        String prefix = greeting.get()

        // The lab allows only ASCII letters, avoiding Java injection.
        if (!(prefix ==~ /[A-Za-z]{1,40}/)) {
            throw new GradleException(
                'greeting must contain 1..40 ASCII letters')
        }

        File javaFile = outputDirectory
            .file('demo/generated/GeneratedGreeting.java')
            .get()
            .asFile
        javaFile.parentFile.mkdirs()

        // Generate stable UTF-8 bytes with LF line endings.
        String source =
            'package demo.generated;\n' +
            '\n' +
            'public final class GeneratedGreeting {\n' +
            '    private GeneratedGreeting() {}\n' +
            '\n' +
            '    public static String greet(String name) {\n' +
            '        return "' + prefix + ', " + name + "!";\n' +
            '    }\n' +
            '}\n'

        javaFile.setText(source, 'UTF-8')
        logger.lifecycle('Generated GeneratedGreeting.java')
    }
}

def greetingProvider =
    providers.gradleProperty('greeting').orElse('Hello')

def greetingGenerator =
    tasks.register('generateGreetingSource', GenerateGreetingSource) {
        greeting.set(greetingProvider)
        outputDirectory.set(
            layout.buildDirectory.dir(
                'generated/sources/greeting/main/java'))
    }

// Pass the TaskProvider (producer), NOT just a String path.
sourceSets {
    main {
        java {
            srcDir(greetingGenerator)
        }
    }
}

tasks.named('test', Test) {
    useJUnitPlatform()
    systemProperty 'expectedGreeting', greetingProvider.get()
}
```

**Breakdown of each element:**

1. `@CacheableTask` on the **task type** makes the task eligible for caching when build cache is enabled and validation passes.
2. `@Input Property<String>` tells Gradle that `prefix` affects the output source bytes.
3. `@OutputDirectory DirectoryProperty` tells Gradle the generator owns `build/generated/sources/greeting/main/java`.
4. `@TaskAction` is where files are generated; **never generate source during configuration phase** or inside `settings.gradle`.
5. Regex `[A-Za-z]{1,40}` constrains demo input to avoid injecting raw Java code via `"`, newlines, or semicolons. Production generators must properly escape Java string literals if supporting Unicode/special characters.
6. `javaFile.setText(source, 'UTF-8')` and explicit `\n` ensure identical output bytes on Windows/Linux for identical inputs.
7. `providers.gradleProperty('greeting').orElse('Hello')` provides a defaulted input; learners override it via `-Pgreeting=Hi`.
8. `tasks.register` instead of eager `tasks.create` configures the task lazily.
9. `sourceSets.main.java.srcDir(greetingGenerator)` passes a `TaskProvider` carrying both output and build dependency. The compiler does not have to guess who creates the file.
10. `java.toolchain=17` selects a JDK 17 compiler/test launcher per config, and `options.release=17` targets Java 17 API/bytecode. Toolchains require a matching installed JDK or provisioning config.
11. `test.systemProperty('expectedGreeting', ...)` ensures JUnit tests stay consistent when `-Pgreeting` changes. Reading the provider during **configuration** in this lab is intentional; `TaskAction` only reads managed task properties without accessing the Project/Gradle model.

**This is a complete `build.gradle` file**; do not paste later fragments with the same task name into the same project.

### 5.4. `src/main/java/demo/App.java`

```java
package demo;

import demo.generated.GeneratedGreeting;

public final class App {
    private App() {
    }

    public static String message(String name) {
        return GeneratedGreeting.greet(name);
    }

    public static void main(String[] args) {
        String recipient = args.length == 0 ? "Team" : args[0];
        System.out.println(message(recipient));
    }
}
```

Main source explicitly imports `demo.generated.GeneratedGreeting`. **Do not manually create `GeneratedGreeting.java` in `src/main/java`** — the goal is for Gradle to execute/restore the generator task prior to `JavaCompile`.

### 5.5. `src/test/java/demo/AppTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void supportsDefaultRecipient() {
        String prefix = System.getProperty(
                "expectedGreeting", "Hello");
        assertEquals(prefix + ", Team!", App.message("Team"));
    }

    @Test
    void supportsOtherRecipient() {
        String prefix = System.getProperty(
                "expectedGreeting", "Hello");
        assertEquals(prefix + ", Gradle!", App.message("Gradle"));
    }
}
```

Two JUnit Jupiter tests verify the generated behavior. With `-Pgreeting=Hi`, Gradle passes `expectedGreeting=Hi` to the Test JVM, so the tests remain meaningful rather than only passing on defaults.

### 5.6. First build run

Linux/macOS:

```bash
./gradlew clean test run --build-cache --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat clean test run --build-cache --console=plain
```

**Java main stdout only** with no arguments:

```text
Hello, Team!
```

Gradle also displays `generateGreetingSource`, `compileJava`, `test`, `run` tasks and other logs; this **is not the full Gradle transcript**. In a properly configured environment, both tests are expected to PASS; do not claim tests actually ran on the reader's machine.

Running with another recipient:

```bash
./gradlew -q run --args="Gradle" --build-cache
```

Java stdout:

```text
Hello, Gradle!
```

`run` is a `JavaExec`/app-running task, normally **not** cacheable like file-producing tasks. Seeing `run` print stdout does not prove `generateGreetingSource` executed; inspect the task outcome separately.

### 5.7. Exact generated source

Inspect on Linux/macOS:

```bash
cat build/generated/sources/greeting/main/java/demo/generated/GeneratedGreeting.java
```

PowerShell:

```powershell
Get-Content .\build\generated\sources\greeting\main\java\demo\generated\GeneratedGreeting.java
```

With `greeting=Hello`, exact content is:

```java
package demo.generated;

public final class GeneratedGreeting {
    private GeneratedGreeting() {}

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

If `greeting=Hi`, only the greeting Java string constant differs:

```java
public static String greet(String name) {
    return "Hi, " + name + "!";
}
```

The second fragment is **an excerpt of a single method**, not a standalone Java class. Both byte outputs are generated from the same deterministic task template, differing only in the tracked input.

### 5.8. Task graph: compiler automatically depends on generator

```bash
./gradlew compileJava --dry-run --console=plain
```

The lab's task graph must include `:generateGreetingSource` before `:compileJava`:

```text
:generateGreetingSource
          |
          v
:compileJava
          |
          v
:classes => :run / :test / :jar ...
```

`--dry-run` inspects the task graph; it **does not execute task actions** and does not prove Java compiled or tests pass. Run `compileJava` without `--dry-run` on a clean checkout to verify actual wiring.

### 5.9. Why does `sourceSet` need a `TaskProvider`?

Correct snippet in `build.gradle`:

```groovy
sourceSets {
    main {
        java {
            srcDir(greetingGenerator)
        }
    }
}
```

Gradle recognizes `greetingGenerator` as the **producer task** of the directory input for the Java source set. When the compiler, sources JAR (if enabled), or tooling reads the source set, the task dependency is inferred via the output file collection.

Anti-pattern:

```groovy
// Wrong if specifying only a path without producer/build dependency.
sourceSets {
    main {
        java {
            srcDir('build/generated/sources/greeting/main/java')
        }
    }
}
```

In the broken example, the compiler knows the directory but does not know **which task must create it first**. The build may accidentally pass on a developer machine that already has generated files, then fail on clean CI or when Gradle runs in parallel. Explicit `builtBy` or `dependsOn` may be needed when a specialized API does not accept a `TaskProvider`, but **passing the producer output/task provider directly** is best; `mustRunAfter` is only an ordering rule and does not add the task to the graph.

`srcDir(...)` **adds** a source directory; assigning `srcDirs = [...]` can **replace** all directories and accidentally drop `src/main/java`.

## 6. Experiment Suite on Task Outcomes

The results below are **conditional expectations**, not claims of execution on a specific CI runner. Outcomes can differ if the cache is already warm, implementation changed, cache entries were evicted, or plugin policies disable caching.

### 6.1. First run: action executes and cache warms

```bash
./gradlew clean generateGreetingSource \
  --build-cache --console=plain
```

If no cache entry exists for this input/implementation yet, the task action runs and `logger.lifecycle` prints:

```text
Generated GeneratedGreeting.java
```

Typical task outcome:

```text
> Task :generateGreetingSource
```

Once the task succeeds, Gradle can store outputs in the local build cache. If the cache was already warm, even this run may show `FROM-CACHE`. To observe the first-run action reliably, run with `--no-build-cache` on a clean workspace and enable caching on the next invocation to warm it.

### 6.2. Same workspace with no changes

```bash
./gradlew generateGreetingSource \
  --build-cache --console=plain
```

Expected:

```text
> Task :generateGreetingSource UP-TO-DATE
```

The action **does not** run, so `Generated GeneratedGreeting.java` does not appear from the task. This is not `FROM-CACHE`.

### 6.3. Clean outputs while cache remains

Once a valid cache entry exists:

```bash
./gradlew clean generateGreetingSource \
  --build-cache --console=plain
```

Expected:

```text
> Task :generateGreetingSource FROM-CACHE
```

`clean` deleted the local output; cache restoration puts the source back into `build/generated/...` without running `TaskAction`. If the task still executes, check `--info` to see why there was a cache miss or caching was disabled instead of assuming the task is broken.

### 6.4. Changing tracked input to `Hi`

```bash
./gradlew generateGreetingSource \
  -Pgreeting=Hi --build-cache --console=plain
./gradlew -q run -Pgreeting=Hi --build-cache
```

**Java main stdout**:

```text
Hi, Team!
```

`generateGreetingSource` will not be `UP-TO-DATE` relative to the `Hello` output; if a `Hi` cache entry already exists it may be `FROM-CACHE`, otherwise it executes to generate the new Java file. Run tests:

```bash
./gradlew test -Pgreeting=Hi --build-cache --console=plain
```

Because the Test JVM receives `expectedGreeting=Hi`, both assertions can pass when the generated class and compiler wiring are right.

### 6.5. Running `Hi` a second time, then switching back to `Hello`

```bash
./gradlew generateGreetingSource -Pgreeting=Hi \
  --build-cache --console=plain
./gradlew generateGreetingSource -Pgreeting=Hello \
  --build-cache --console=plain
```

The first command is typically `UP-TO-DATE` (after the prior `Hi` run). The second command is no longer `UP-TO-DATE` relative to `Hi` output; if the `Hello` cache entry exists it becomes `FROM-CACHE`, otherwise the task re-executes. **The cache key incorporates inputs**, not just the task name `generateGreetingSource`.

### 6.6. Disabling cache while remaining `UP-TO-DATE`

```bash
./gradlew clean generateGreetingSource \
  --no-build-cache --console=plain
./gradlew generateGreetingSource \
  --no-build-cache --console=plain
```

The second run can be `UP-TO-DATE` even without build cache, because local input/output fingerprints match. `--no-build-cache` does not disable up-to-date checks.

### 6.7. Forcing the action to run to test repeatability

```bash
./gradlew generateGreetingSource \
  --rerun-tasks --no-build-cache --console=plain
```

`--rerun-tasks` forces tasks in the graph to execute; `--no-build-cache` excludes cache restoration from the experiment. Use this to verify the generator produces identical bytes for identical inputs rather than merely restoring from cache. Do not turn on `--rerun-tasks` for every CI run and expect `UP-TO-DATE`.

### 6.8. Invalid input must fail

```bash
./gradlew generateGreetingSource \
  -Pgreeting=Hello123 --no-build-cache --console=plain
```

The task action is **expected to FAIL** with the message:

```text
greeting must contain 1..40 ASCII letters
```

The failure is intentional: the lab's regex allows ASCII letters only, preventing users from injecting quotes/Java code fragments into the generated string literal. A production generator supporting Unicode/punctuation must **properly escape Java string literals** or use a safe model/templating engine.

## 7. Checking Cache Keys and Hidden Inputs

### 7.1. Up-to-date snapshots

Gradle tracks fingerprints of:

- Tracked input property names/values.
- Input file contents/normalized paths when tasks use file inputs.
- Task implementation/actions/classpath that Gradle can track.
- Output files/directories and local state after a successful run.

Without declared outputs, Gradle generally cannot skip a task via up-to-date checks. If outputs are declared yet the task writes **outside** the output directory, Gradle can cache incomplete data and return wrong results. Also never declare a huge shared directory across multiple tasks.

### 7.2. Build cache key

The cache key is not just a hash of `GeneratedGreeting.java` or `-Pgreeting` alone. It involves the task implementation, names/values of tracked inputs, classpath/plugin/Gradle implementation, and output property names. The same value `Hello` can legitimately miss the cache after editing task code or upgrading Gradle/plugins.

Gradle only caches tasks permitted by policy. `@CacheableTask` is an opt-in on the task type; a custom type is not automatically cacheable just from having inputs/outputs. `outputs.cacheIf` exists for conditional cacheability, though for an always-deterministic task type `@CacheableTask` is clearer.

### 7.3. Hidden input counterexample

```groovy
// COUNTEREXAMPLE: TaskAction has an untracked input.
@TaskAction
void generate() {
    String prefix = System.getenv('GREETING_PREFIX')
    // ...write generated source based on prefix...
}
```

If the environment changes while the Gradle task declares no input, Gradle can report `UP-TO-DATE`/`FROM-CACHE` even when output should change. The proper model is `providers.environmentVariable('GREETING_PREFIX')` wired into an `@Input Property<String>` during task configuration, or avoiding environment variables altogether when unneeded.

**Similarly:** `new Date()`, randomness, locale, git SHA, current branch, network responses, or undeclared files can all be hidden inputs. If they affect output, declare them; for volatile values that are hard to control, it is better to design the generator not to depend on them.

### 7.4. Path normalization for file inputs

If using templates/schemas, add a getter as an **additional fragment** like below (not a standalone class):

```groovy
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity

@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
abstract RegularFileProperty getTemplateFile()
```

To make it runnable, add the getter to the task class, configure `templateFile`, read template contents inside `TaskAction`, and update output logic. `RELATIVE` helps when workspace directories differ while relative paths/contents match; `ABSOLUTE` can prevent cross-machine cache reuse; `NAME_ONLY` can be dangerous when two folders contain identically named files with different semantics.

A file input belonging to a **compiler classpath** is usually suited to `@Classpath`/`@CompileClasspath` rather than generic `@InputFiles`, depending on generator semantics.

### 7.5. Do not embed the output location

The output property is the **write destination**, not necessarily a logic input. When a generator writes the absolute output directory into a comment or Java constant, identical inputs across two workspaces produce different bytes, breaking relocatability:

```groovy
// COUNTEREXAMPLE: avoid embedding absolute paths into Java source.
String path = outputDirectory.get().asFile.absolutePath
```

The lab avoids this; it writes only fixed package/class/method names and the declared prefix.

## 8. Output Ownership and Stale Files

In the lab, the generator **always writes one fixed file**, so overwriting the same file suffices. A real generator reading a list of schemas can change the set of outputs:

```text
Run 1 inputs: User.yaml, Order.yaml
Outputs: User.java, Order.java

Run 2 inputs: User.yaml
Correct output: User.java
Bug: User.java, Order.java (stale)
```

If `Order.java` is removed from schemas yet remains in the generated directory, `compileJava` may still compile an obsolete class. An `@OutputDirectory` does not automatically know domain mappings of which file should be deleted.

Solutions:

1. Each generator task owns a **dedicated output dir**.
2. On full-regeneration action execution, delete **only the directory owned by the task**, then regenerate the full output set.
3. Or implement incremental mapping with `InputChanges`, handling `REMOVED` to delete corresponding files.
4. For complex generators, write a deterministic manifest file inside the output, compare previous/new output sets, and clean obsolete files.
5. Never delete outputs in the **configuration phase**; side effects could run during `./gradlew help` and break Configuration Cache.
6. Never delete a parent directory containing outputs of **other tasks**.
7. With temporary staging, verify platform-specific atomic moves/permissions and ensure temp files do not leak out of the declared output model.

Gradle's snapshot behavior on `@OutputDirectory` has nuances regarding externally added files. Do not rely on “Gradle will automatically clean up every stray file” to keep a source set clean. **The task action must create and manage the entire output set accurately.**

## 9. `InputChanges` Is Optional, Not a Prerequisite for Caching

A task with `@Input` and `@OutputDirectory` can achieve `UP-TO-DATE`/`FROM-CACHE` without `InputChanges`. When processing 10,000 schema files, an incremental action can save work by regenerating only modified files:

```groovy
// FRAGMENT for a different task type, not yet a runnable class.
@Incremental
@PathSensitive(PathSensitivity.RELATIVE)
@InputFiles
abstract ConfigurableFileCollection getSchemas()

@TaskAction
void generate(InputChanges changes) {
    changes.getFileChanges(schemas).each { change ->
        // ADDED/MODIFIED: regenerate corresponding output.
        // REMOVED: delete stale corresponding output.
        // Non-incremental fallback: process all source schemas.
    }
}
```

Requires importing `InputChanges`, `@Incremental`, file types/changes, configuring schemas, declaring the output directory, and implementing the full algorithm. Do not paste this fragment into the lab's class which already has a `@TaskAction`, because that represents **a different task model**.

For a very simple generator, full regeneration when inputs change is sufficient; this optimization does not automatically preserve correctness unless removed files, schema renames, and non-incremental fallback are tested.

## 10. Configuration Cache and Dependency Cache Are Not Build Cache

| Mechanism | What is reused? | Primary signal |
| --- | --- | --- |
| Up-to-date state | Valid local task outputs and input/output fingerprints. | `UP-TO-DATE`. |
| **Build Cache** | Cached task outputs keyed by implementation/inputs. | `FROM-CACHE`. |
| **Configuration Cache** | Configured task graph/model across invocations. | “Reusing configuration cache” if supported. |
| **Dependency Cache** | Maven/Gradle artifacts and remote metadata downloads. | Fewer dependency downloads; no task becomes `FROM-CACHE` solely from dependency download reuse. |

You can test Configuration Cache separately:

```bash
./gradlew generateGreetingSource \
  --configuration-cache --build-cache --console=plain
./gradlew generateGreetingSource \
  --configuration-cache --build-cache --console=plain
```

The lab's `TaskAction` uses only managed properties/File APIs/Gradle logger, never accessing `project.file`, `project.version`, or `gradle.taskGraph` inside the action. This pattern is Configuration-Cache-friendly; however, the entire build/plugins/Gradle version must still be compatible, and any reported problems must be resolved properly.

`--configuration-cache` **does not fix** a task missing an input, nor does it mean outputs were restored from the Build Cache. `compileJava` and `run` have different semantics.

## 11. Debugging a Task That Always Runs or Never Hits Cache

Starting command:

```bash
./gradlew generateGreetingSource \
  --build-cache --info --console=plain
```

`--info` reveals why a task was not `UP-TO-DATE` or why caching was disabled/missed/hit depending on the Gradle version. `--debug` is more verbose and may contain paths/credentials in logs; do not paste it directly into public issues if company code is sensitive.

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| Executes every time | Task has no declared outputs. | Add `@OutputDirectory`/`@OutputFile`, check task validation. |
| Executes every time | Outputs modified/deleted by another tool. | One task per dir; check cleanup tools/IDE/CI. |
| Executes every time | Hidden input/clock/randomness in generator. | Convert to tracked input or remove. |
| Caching disabled | Missing `@CacheableTask` or validation/implementation tracking issue. | Read `--info`, fix task type/model. |
| Not `FROM-CACHE` after clean | Cache disabled/missed, entry not warm, different key, or evicted. | Warm with same inputs, enable cache, check task implementation. |
| `-Pgreeting=Hi` but generated Java still has `Hello` | Prefix not actually wired to `@Input`. | Use `greeting.set(provider)`, avoid hidden env reads. |
| `compileJava` does not wait for generator | Naked source path lacks producer dependency. | `srcDir(generatorTaskProvider)`. |
| Compiler cannot find `GeneratedGreeting` | Output path/package mismatch or generator did not run. | Check `demo/generated/GeneratedGreeting.java`, inspect task graph. |
| Java source changed but compiled class unchanged | Wrong compiler source path/input wiring or generated bytes unchanged. | Inspect source file, `compileJava` outcome, and cache/input snapshots. |
| Old generated file still remains | Input file set shrank but task did not clean obsolete outputs. | Full regenerate or `InputChanges.REMOVED`. |
| Cache differs across OSes | Encoding/newlines/absolute path/locale leakage. | UTF-8/LF, stable sort, normalized path inputs. |
| Compile task `FROM-CACHE` while generator `UP-TO-DATE` | Two tasks have separate snapshots/cache keys. | Normal behavior. |
| Test task fails when prefix changes | Hard-coded `Hello` expected in JUnit. | Pass `expectedGreeting` from the same Gradle property. |
| `run` still executes | `JavaExec` is not an output-cacheable task. | Check generator task outcome, not `JavaExec` stdout. |
| Configuration Cache fails | Task action or plugin misuses `Project`/Gradle model. | Managed properties, build report, and supported plugin APIs. |
| Two tasks overlap outputs | Shared output dirs cause races and cache invalidation. | Separate directory per generator. |
| Build cache contains secrets | Generator writes tokens/credentials into source. | Never put secrets in outputs; restrict remote cache access. |

**Do not** manually edit Gradle internal state in `.gradle/` to force an outcome. Change inputs or build conditions in a controlled way.

## 12. Checking Bytes to Prove Determinism

A clean task outcome alone is not enough. A sound cacheable generator must:

- Produce the exact file path/package/class signature.
- Produce identical **bytes** from identical inputs when the **action actually executes**.
- Change bytes accurately when `-Pgreeting` changes.
- Produce no files outside its declared outputs.
- Embed no date/time/path/secret into the bytes.
- Have compilation/tests consume the real generated source.
- After `clean` + warm cache, yield a restored file with the exact same bytes as a valid execution run.

### 12.1. SHA-256 on Linux

```bash
sha256sum \
  build/generated/sources/greeting/main/java/demo/generated/GeneratedGreeting.java
```

macOS:

```bash
shasum -a 256 \
  build/generated/sources/greeting/main/java/demo/generated/GeneratedGreeting.java
```

Windows PowerShell:

```powershell
Get-FileHash .\build\generated\sources\greeting\main\java\demo\generated\GeneratedGreeting.java -Algorithm SHA256
```

Do not fabricate an expected SHA: actual bytes/source line endings must be measured after generation on a real machine. This is a deterministic output test, **not** `verification-metadata.xml` for Maven dependencies.

### 12.2. Two workspaces / two machines

1. Check out the same commit with verified Wrapper/JDK/plugin settings.
2. Configure the same `-Pgreeting=Hello`.
3. **Disable cache** and **force the task action to run** on both:
   `./gradlew generateGreetingSource --no-build-cache --rerun-tasks`.
4. Compute SHA-256 of the generated file and compare bytes.
5. If they differ, investigate hidden inputs, locale/encoding, sorting, paths/tool versions.
6. After confirming output equality, test local/remote Build Cache to verify `FROM-CACHE` when outputs are cleaned.

**Do not** simply restore the same cache entry onto two machines and declare the generator cross-platform deterministic: in that case the generator may not even have run on one of the machines.

## 13. Local and Remote Build Cache on CI

Enable cache per invocation:

```bash
./gradlew test --build-cache
```

Or in `gradle.properties`:

```properties
org.gradle.caching=true
```

Disable cache for one invocation:

```bash
./gradlew test --no-build-cache
```

A remote cache can share outputs across developers/CI nodes; therefore correctness and security matter more than hit rate:

- **Trusted CI writers**, developer/untrusted PR readers per policy; prevent untrusted code from pushing poisoned artifacts into a shared trusted cache.
- HTTPS/auth, scoped permissions, retention, and quotas.
- Never cache generated files containing passwords, tokens, customers, or personal data.
- Reproducible outputs/path normalization and version pinning.
- Cache misses are not automatically bugs; they can stem from task implementation/Gradle/JDK/plugin version or input changes.
- Dependency locking/verification and Gradle Wrapper validation protect **different inputs** and cannot be replaced by Build Cache.

**Distinction:** a Build Cache key identifies task execution state to reuse **outputs**; dependency verification checks checksums/PGP signatures of **downloaded dependencies**; a dependency lockfile pins resolved **versions**. A `FROM-CACHE` label does not prove all dependencies underwent security review.

## 14. Functional Testing with Gradle TestKit

When a generator is packaged as a convention/binary plugin in `buildSrc`, `build-logic`, or a plugin project, write TestKit functional tests:

1. Create a temp project, apply the plugin, run `generateGreetingSource`, assert `TaskOutcome.SUCCESS` and source content.
2. Run again unchanged, assert `TaskOutcome.UP_TO_DATE`.
3. Warm an isolated build cache, clean outputs, run again, assert `TaskOutcome.FROM_CACHE`.
4. Change input and assert new Java source content/key/outcome.
5. Delete an input schema and assert stale outputs are cleaned up.
6. Compile generated source from a clean checkout and run tests.
7. Move the project to a different path to test relocatability.
8. Test Configuration Cache reuse if the plugin advertises compatibility.

A fragment inside a **Gradle plugin TestKit test** (not a standalone class):

```java
import org.gradle.testkit.runner.BuildResult;
import org.gradle.testkit.runner.TaskOutcome;

// result is a BuildResult returned by GradleRunner.build().
TaskOutcome outcome = result.task(":generateGreetingSource")
        .getOutcome();

if (outcome != TaskOutcome.UP_TO_DATE) {
    throw new AssertionError("Expected task UP-TO-DATE");
}
```

The `result` variable only exists after the test invokes `GradleRunner`. Do not copy this fragment into the lab's `src/test/java/demo/AppTest.java`; app tests verify generated Java behavior, whereas TestKit tests verify Gradle task behavior.

## 15. Design Mistakes to Avoid

| Anti-pattern | Why it is wrong | Alternative |
| --- | --- | --- |
| Generator written in `doLast` without declared outputs | No proper snapshots/caching. | Typed task with `@Input`/`@OutputDirectory`. |
| `@CacheableTask` while output uses `Instant.now()` | Same input yields multiple outputs; broken caching. | Generate deterministic bytes. |
| Task action reads hidden env/system properties | Input changes fail to invalidate properly. | Providers + tracked `Property`. |
| Multiple generators sharing one output directory | Output overlap/races. | One directory per task. |
| Generating source into `src/main/java` | Overwrites committed sources, hard to clean. | `build/generated/sources/...`. |
| Using only `srcDir('build/generated/...')` | Carries no producer dependency. | `srcDir(taskProvider)`. |
| `mustRunAfter(generator)` instead of dependency | Does not pull generator into the graph. | Model output/input relationship. |
| Only `dependsOn(generator)` without declared outputs | Ordering may work, caching still breaks. | Declare outputs and pass `TaskProvider`. |
| Generated Java interpolates arbitrary raw user input | Risks injection/compile failure. | Validate/escape Java literals. |
| Platform charset/line endings | Identical inputs yield different bytes across OSes. | UTF-8/LF. |
| Generator forgets to clean stale files | Compiler sees Java classes no longer in schema. | Full regenerate or `InputChanges` handling. |
| Using `@Internal` for source-affecting property | Gradle does not fingerprint that input. | `@Input`. |
| Disabling cache yet expecting `FROM-CACHE` | Caching is actually disabled. | Enable `--build-cache` when testing restore. |
| Running `clean` yet expecting `UP-TO-DATE` | Local outputs are gone. | If cache is warm, `FROM-CACHE` can occur. |
| `--rerun-tasks` in every speed test | Forces execution, masking optimizations. | Use only when verifying correctness separately. |
| Seeing `run` `SUCCESS` and assuming generator isn't cached | `JavaExec` differs from the generator. | Check `:generateGreetingSource` outcome. |
| Putting secrets into generated source/cache | Risks leakage via source/JAR/remote cache. | Never generate secrets; protect CI/cache. |

## 16. Practice Exercises

**Exercise 1:** Which annotation does a task type need to cache outputs? **`@CacheableTask`**, when deterministic/relocatable.

**Exercise 2:** `greeting` value changes the Java source; how is it declared? **`@Input Property<String>`**.

**Exercise 3:** How is the generated source directory declared? **`@OutputDirectory DirectoryProperty`**; path under `layout.buildDirectory`.

**Exercise 4:** Task runs a second time with unchanged inputs/outputs; what is expected? **`UP-TO-DATE`**.

**Exercise 5:** After `clean`, when cache already holds `Hello`, what can the task return? **`FROM-CACHE`**.

**Exercise 6:** Does `--no-build-cache` automatically disable `UP-TO-DATE`? **No**.

**Exercise 7:** What does `-Pgreeting=Hi` make Java main stdout become? **`Hi, Team!`**.

**Exercise 8:** Why do JUnit tests use `expectedGreeting`? To test the new input accurately rather than hard-coding `Hello`.

**Exercise 9:** Why is `srcDir(greetingGenerator)` better than hard-coding a path? It preserves the producer task dependency.

**Exercise 10:** Is it good for a generator task to write Java source during the configuration phase? **No**; use `TaskAction` during execution.

**Exercise 11:** What if the generator reads a template without declaring `@InputFile`? Gradle can falsely mark the task `UP-TO-DATE` when the template changes.

**Exercise 12:** To share cache cross-machine, what should file inputs have? Appropriate path normalization (often `RELATIVE` for templates), without embedding absolute paths.

**Exercise 13:** Is `InputChanges` required to observe `FROM-CACHE`? **No**.

**Exercise 14:** Schema `Order` was deleted, `Order.java` remains. How to fix? Clean up stale outputs or handle `InputChanges.REMOVED`.

**Exercise 15:** What do two generators writing to the same folder cause? Output overlap/incorrect caching/races.

**Exercise 16:** Why is `--rerun-tasks --no-build-cache` useful? It forces the real action to generate outputs to verify deterministic bytes.

**Exercise 17:** Same cache entry restored on two machines, hashes match: is that enough to prove the generator is deterministic? **Not yet**; you must run the action on both.

**Exercise 18:** Does the cache key contain only the scalar `greeting`? **No**, it also includes implementation/classpath/tracked inputs and output property names.

**Exercise 19:** Gradle outputs `UP-TO-DATE` yet Java source doesn't match the new schema; what to inspect? Check hidden inputs, generated output cleanup, and wiring/task snapshots.

**Exercise 20:** Should untrusted PRs push to the shared release CI remote cache? **Not by default**; access controls are needed to prevent cache poisoning.

### Lesson Completion Checklist

- [ ] Code `GenerateGreetingSource` with `@CacheableTask`, `@Input`, `@OutputDirectory`, and `@TaskAction`.
- [ ] Task uses managed providers/properties; no hidden clock/env/network reads.
- [ ] Java source generated deterministically in UTF-8/LF under a unique output directory.
- [ ] `compileJava` depends automatically on the generator via sourceSet `TaskProvider`.
- [ ] App imports the generated package/class; clean build needs no pre-existing generated files.
- [ ] Both JUnit tests PASS with input `Hello` and with input `Hi`.
- [ ] Second run in the same workspace achieves `UP-TO-DATE`.
- [ ] After `clean` with warm cache, achieves `FROM-CACHE`.
- [ ] Changing prefix properly invalidates the task, output bytes, and Java stdout.
- [ ] No stale generated classes, output overlaps, or secret leakage.
- [ ] Cache misses diagnosed via `--info`; do not mistake every miss for a bug.
- [ ] If packaged as a plugin, TestKit tests cover outcomes, deterministic outputs, and relocatability.

## 17. Official Documentation

- **Gradle Incremental Build:** input/output snapshots, `@Input`/`@OutputDirectory`, and task dependency inference: https://docs.gradle.org/current/userguide/incremental_build.html
- **Gradle Build Cache:** `--build-cache`, `@CacheableTask`, cache keys, local/remote cache: https://docs.gradle.org/current/userguide/build_cache.html
- **Gradle Best Practices for Tasks:** unique outputs, lazy providers, cacheable tasks, tracked inputs: https://docs.gradle.org/current/userguide/best_practices_tasks.html
- **Gradle Implementing Custom Tasks:** managed properties, task types, `@TaskAction`: https://docs.gradle.org/current/userguide/implementing_custom_tasks.html
- **Gradle Advanced Tasks:** `InputChanges`, `@Incremental`, `PathSensitivity`, removed file handling: https://docs.gradle.org/current/userguide/custom_tasks.html
- **Gradle Building Java & JVM Projects:** source sets, `srcDir` vs `srcDirs`, `compileJava`: https://docs.gradle.org/current/userguide/building_java_projects.html
- **Gradle Lazy Configuration:** `TaskProvider` and producer→consumer wiring: https://docs.gradle.org/current/userguide/lazy_configuration.html
- **Gradle Optimizations:** `UP-TO-DATE` vs `FROM-CACHE` semantics: https://docs.gradle.org/current/userguide/gradle_optimizations.html
- **Gradle Build Cache Debugging:** cache misses, up-to-date prerequisites, `--info` diagnostics: https://docs.gradle.org/current/userguide/build_cache_debugging.html
- **Gradle Configuration Cache:** task action constraints and Providers: https://docs.gradle.org/current/userguide/configuration_cache.html
- **Gradle TestKit:** functional tests for custom plugin tasks: https://docs.gradle.org/current/userguide/test_kit.html
- **Gradle Java Testing:** JUnit Platform, Java 17 toolchain/test task: https://docs.gradle.org/current/userguide/java_testing.html

**Conclusion:** A proper Gradle code-generation task does more than emit a Java file. It must **fully declare inputs/outputs**, produce deterministic/relocatable bytes, keep a unique output directory, and wire a **`TaskProvider`** into the source set so the compiler knows its producer. When local inputs/outputs are unchanged, Gradle can report **`UP-TO-DATE`**; when local outputs are cleaned while cache is warm and keys match, Gradle can report **`FROM-CACHE`**. The lab using Java 17+, JUnit, and `-Pgreeting` allows verifying everything via generated source, stdout, JUnit tests, task outcomes, and real SHA-256 digests — not merely a `BUILD SUCCESSFUL` line.