# Verifying Behavior via Two Builds and Controlled Input Changes in Gradle

## 1. Why Must Incremental Builds Be Verified Experimentally?

A Gradle build succeeding on its first run does not prove the build declared inputs, outputs, and task relationships accurately. Bugs typically surface only when:

- No source changed, yet Gradle re-runs every task.
- An input file is edited, yet the task reports `UP-TO-DATE` and keeps stale output.
- A resource changes, yet all Java sources recompile.
- Output is deleted, yet the task fails to recreate it.
- A task uses an environment variable, config file, or version without declaring it as an input.
- Enabling the build cache causes `FROM-CACHE` results to be mistaken for fresh execution.
- A build script prints `"build finished"`, yet nobody knows whether bytecode or artifacts actually changed.
- `--rerun-tasks` is used to “verify fast builds,” making Gradle bypass the very up-to-date mechanism under test.
- Experiments run while an IDE, CI, or another process concurrently edits files, eliminating controlled isolation.
- Durations of two builds are compared without inspecting task outcomes or output bytes.

**The right methodology** is not merely running `./gradlew build` twice and concluding “the second run was faster.” You need an experimental sequence with **controlled initial conditions**, **exact execution commands**, **observed task outcomes**, **output byte checks**, and **changing one factor at a time**.

A standard protocol consists of:

1. **Run 1 — baseline:** run a clean build with fixed inputs; outputs are created.
2. **Run 2 — no changes:** run the exact same tasks, inputs, and Gradle/JDK; tasks with properly declared outputs normally report `UP-TO-DATE`.
3. **Run 3 — one controlled change:** edit **one declared input**, re-run, verify the affected task executes and outputs reflect the change.
4. **Run 4 — re-stabilize:** run once more with nothing changed; task returns to `UP-TO-DATE`.
5. **Negative/control cases:** edit a **non-input** file, change an input property, delete/edit outputs, and test build cache separately.
6. **Report:** record task name, outcome, input diff, output diff/hash, Gradle/JDK versions, flags, and limits of conclusions.

This lesson focuses on **Gradle incremental builds and up-to-date checking**. It also distinguishes them from **incremental task actions** using `InputChanges`, **Java incremental compilation**, **build cache**, and **configuration cache**.

## 2. Distinguishing Five Mechanisms Often Grouped as “Incremental Build”

| Mechanism | What Gradle Optimizes | Observable Sign | Prerequisites |
| --- | --- | --- | --- |
| **Up-to-date checking** | Skips executing task when inputs/outputs haven't changed | `UP-TO-DATE` | Task has properly modeled inputs/outputs and existing history |
| **Incremental task processing** | When task must run, processes only **changed files** | Task action runs; logs `ADDED`/`MODIFIED`/`REMOVED` if logged | `@Incremental`/`@SkipWhenEmpty` + `InputChanges` |
| **Incremental Java compilation** | `JavaCompile` compiles only affected sources/classes | `compileJava` runs yet compiler processes fewer sources | Java plugin, incremental compiler, source/classpath analysis |
| **Build cache** | Restores cacheable task outputs from a prior build | `FROM-CACHE` | Cacheable task + cache enabled + key match |
| **Configuration cache** | Reuses Gradle task graph/configuration | Message `configuration cache reused` | `--configuration-cache` and compatible build logic |

**Three completely different scenarios:**

- `:renderGreeting UP-TO-DATE`: action **did not run**, because Gradle believes existing outputs are already valid.
- `:renderGreeting` (no special label): action **executed**; the task itself may have done full work or processed only file deltas, depending on implementation.
- `:renderGreeting FROM-CACHE`: action **did not run** because Gradle restored outputs from the build cache.

A task that just executed **does not necessarily mean** it processed all inputs. An `UP-TO-DATE` task **does not mean** code was never compiled: it may have compiled on a prior run. And `FROM-CACHE` is not another name for `UP-TO-DATE`.

## 3. What Does Gradle Base `UP-TO-DATE` Decisions On?

Before a task runs, Gradle resolves declared inputs: normalized file contents/paths, properties, implementation, and related data. After a successful execution, Gradle stores input and output state. On the next run, if fingerprints match and declared outputs remain valid, the task can be skipped.

Example task:

```text
src/main/config/greeting.txt  --> renderGreeting --> build/generated/greeting.txt
          input file                                  output file
                 +---- prefix="MESSAGE=" @Input ----+
```

If input is `Hello Gradle`, prefix is `MESSAGE=`, and output already produced `MESSAGE=HELLO GRADLE`, the next unchanged run need not execute again.

| Event | Must Task Reprocess? | Why? |
| --- | --- | --- |
| First run, no output yet | Yes | No prior task output/history |
| Second run, unchanged | Usually no | Up-to-date check succeeds |
| Input file bytes changed | Yes | Input fingerprint changed |
| Declared `@Input` `prefix` changed | Yes | Input value changed |
| External `README` outside inputs changed | Usually no | Task does not depend on `README` |
| Declared output deleted | Yes, or restored from cache if enabled | Output no longer in valid state |
| Declared output content edited manually | Yes | Output fingerprint mismatch |
| Task implementation changed | Usually yes | Execution logic affects validity/cache key |
| File added outside input file tree | Usually no | File not in tracked inputs |
| Invoked with `--rerun-tasks` | Yes | Deliberately bypasses up-to-date checks |
| Invoked `clean` | Deletes outputs in build directory | No local outputs left for up-to-date check |
| Enabled `--build-cache` after `clean` | Can be `FROM-CACHE` | Valid output restored from cache |

**Important:** “Usually” reflects that Gradle checks additional factors: task implementation, compiler options, environment/toolchain, config inputs, Gradle version, previous execution history, and shared output correctness. Real conclusions must rest on logs and inspecting files from that exact build.

## 4. Scientific Conditions for a Clean Experiment

Before testing, prepare:

- **A dedicated checkout or sandbox**; never mutate a production repository arbitrarily.
- A real committed Gradle Wrapper (or generated once via installed Gradle), verified with `./gradlew --version`.
- JDK 17 available, compatible with project plugins/toolchain.
- Keep **identical working directory, task names, and flags** between Run 1 and Run 2.
- Do not edit build scripts, `gradle.properties`, JDK/toolchain, or dependency versions between baseline runs.
- Disable build cache in the initial up-to-date experiment: pass `--no-build-cache`.
- Do not pass `--rerun-tasks` in primary measurements.
- Do not let an IDE, formatter, or autogenerator edit the same inputs during testing.
- Change strictly one file/value at a time; record contents before and after.
- Do not compare absolute wall-clock seconds, since Gradle Daemon warm-up, filesystem, CPU, antivirus, and caches alter timing even for identical task graphs.

**Hypotheses to test:**

- H1: inputs/outputs unchanged ⇒ `renderGreeting` on Run 2 is `UP-TO-DATE`.
- H2: only `greeting.txt` changed ⇒ `renderGreeting` re-runs, output updates accordingly.
- H3: only `README` outside inputs changed ⇒ `renderGreeting` remains `UP-TO-DATE`.
- H4: only `prefix` changed ⇒ `renderGreeting` re-runs.
- H5: output deleted/edited ⇒ task must not falsely report `UP-TO-DATE`.
- H6: Java resource changes ⇒ `processResources` and `jar` are affected, while `compileJava` needs no recompilation if code/compiler classpath stayed unchanged.

Only when observations match hypotheses do you have strong evidence for **input/output declarations and task wiring**. Even then, it does not prove the entire monorepo has zero hidden inputs.

## 5. Complete Demo: A Custom Task with Clear Inputs/Outputs

Uses **Gradle Kotlin DSL**, the Java plugin (for `clean` and `compileJava` later), and a custom text-processing task. The task uses official Gradle managed properties and annotations without needing third-party Gradle plugins.

### 5.1. Directory Tree

```text
incremental-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── data/
│   └── greeting.txt
├── src/
│   └── main/
│       ├── java/demo/Main.java
│       └── resources/banner.txt
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

Two exercises live in the same project while remaining **independent in task inputs**:

- `renderGreeting` depends only on `data/greeting.txt` and property `prefix`, creating `build/generated/greeting.txt`.
- Java plugin `compileJava`/`processResources`/`jar` use `src/main/java`/`src/main/resources`.

This lets you make a **controlled change** and observe unrelated tasks staying up-to-date.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "incremental-lab"
```

### 5.3. Complete `build.gradle.kts`

```kotlin
import java.nio.charset.StandardCharsets
import java.util.Locale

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
import org.gradle.api.tasks.JavaExec

plugins {
    java
}

group = "org.example"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

// Type can move to build-logic/buildSrc when reuse is desired.
@CacheableTask
abstract class RenderGreetingTask : DefaultTask() {

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val greetingFile: RegularFileProperty

    @get:Input
    abstract val prefix: Property<String>

    @get:OutputFile
    abstract val resultFile: RegularFileProperty

    @TaskAction
    fun render() {
        val inputText = greetingFile.get().asFile
            .readText(StandardCharsets.UTF_8)
            .trimEnd('\r', '\n')

        val rendered =
            prefix.get() + inputText.uppercase(Locale.ROOT) + "\n"

        val output = resultFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(rendered, StandardCharsets.UTF_8)

        logger.lifecycle("RENDER_GREETING_EXECUTED")
    }
}

tasks.register<RenderGreetingTask>("renderGreeting") {
    group = "verification"
    description = "Turns one controlled text input into a report"

    greetingFile.set(
        layout.projectDirectory.file("data/greeting.txt")
    )

    prefix.set(
        providers.gradleProperty("messagePrefix")
            .orElse("MESSAGE=")
    )

    resultFile.set(
        layout.buildDirectory.file("generated/greeting.txt")
    )
}

tasks.register<JavaExec>("runApp") {
    group = "application"
    description = "Runs the small Java 17 example"
    mainClass.set("demo.Main")
    classpath = sourceSets.main.get().runtimeClasspath
}
```

**Why is this a complete build script?**

1. `plugins { java }` creates Java compilation tasks, `classes`, `jar`, `check`, `build`, and `clean`.
2. `java.toolchain=17` selects the Java 17 compiler without requiring the machine to run the Gradle Daemon itself on JDK 17 if Gradle compatibility allows another JDK.
3. `@CacheableTask` lets the Gradle build cache store/restore task outputs when caching is enabled; it **does not enable caching by default**.
4. `greetingFile` is a `RegularFileProperty` with `@InputFile`; for a **single file**, `PathSensitivity.NONE` states the file path does not affect output content, appropriate since code reads only bytes.
5. `prefix` is `Property<String>` with `@Input`. Changing `prefix` must also re-run the task even if the file didn't change.
6. `resultFile` is `@OutputFile`; Gradle knows the file must exist and must not be altered unexpectedly.
7. `render()` reads only declared inputs and writes only declared output; output is deterministic for identical input bytes/prefix/implementation.
8. `Locale.ROOT` avoids locale-dependent uppercasing (especially for characters with special case rules).
9. `trimEnd('\r', '\n')` strips trailing newlines so output always ends with one `\n`; the demo uses a single-line input.
10. `logger.lifecycle(...)` is the **signal that the action actually ran**; when `UP-TO-DATE` or `FROM-CACHE`, the task action does not print this line.
11. `providers.gradleProperty("messagePrefix").orElse("MESSAGE=")` keeps the property lazy, enabling CLI `-PmessagePrefix=...` experiments.
12. `resultFile.set(layout.buildDirectory.file(...))` places output stably without hardcoding absolute paths.
13. `runApp` is a `JavaExec` task using the Java source set `runtimeClasspath`, requiring no runnable JAR.
14. `renderGreeting` **is not automatically part of `build`**. We invoke it directly to prove independence; if CI should run it with `build`, plugins/lifecycle must wire it explicitly per policy.

### 5.4. Initial Input File `data/greeting.txt`

```text
Hello Gradle
```

Save as **UTF-8 without BOM** with a trailing newline. If an editor creates CRLF, `trimEnd` yields the same logical content, yet differing file bytes can make Gradle detect an input change and rerun. That is proper behavior because the content fingerprint changed.

### 5.5. Java Source `src/main/java/demo/Main.java`

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream input =
                 Main.class.getResourceAsStream("/banner.txt")) {
            if (input == null) {
                throw new IOException("Missing banner.txt");
            }

            String banner = new String(
                input.readAllBytes(), StandardCharsets.UTF_8
            ).trim();

            System.out.println("BANNER=" + banner);
            System.out.println("SUM=" + Math.addExact(2, 3));
        }
    }
}
```

Uses Java 17-compatible APIs with no external libraries. `Main.class.getResourceAsStream` reads the **classpath resource** produced by Gradle `processResources`, rather than reading directly from the source directory at runtime.

### 5.6. Initial Resource `src/main/resources/banner.txt`

```text
Hello Resource
```

When running `runApp`, initial program stdout is:

```text
BANNER=Hello Resource
SUM=5
```

**These lines are solely stdout produced by `Main.main`**, not full Gradle console output. With `./gradlew -q runApp`, Gradle usually prints only app stdout and essential warnings; do not compare version-dependent console transcripts instead of checking actual outputs.

## 6. Experiment A — First Build Produces Output

Linux/macOS, at project root:

```bash
./gradlew --version
./gradlew clean renderGreeting --no-build-cache --console=plain
cat build/generated/greeting.txt
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean renderGreeting --no-build-cache --console=plain
Get-Content build\generated\greeting.txt
```

**Exact output of `build/generated/greeting.txt`**:

```text
MESSAGE=HELLO GRADLE
```

In Gradle output, look for:

```text
> Task :renderGreeting
RENDER_GREETING_EXECUTED
```

This is an **expected excerpt**, not the full log. Gradle may print `clean`, startup messages, deprecation notes, or actionable task counts.

**Data to record:**

- `data/greeting.txt` contains `Hello Gradle`.
- `messagePrefix` uses default `MESSAGE=`.
- Output file exists with exact single-line content.
- `renderGreeting` executed its task action, evidenced by `RENDER_GREETING_EXECUTED`.
- Build cache disabled via `--no-build-cache`.
- `compileJava` not needed because `renderGreeting` does not depend on the Java source set.

The first run after `clean` normally must run the action because outputs were deleted. If build outputs existed elsewhere or were restored by another Gradle mechanism, inspect the task graph and flags instead of drawing conclusions from runtime alone.

## 7. Experiment B — Re-run Identically Without Changing Any Input

**Do not run `clean` on Run 2. Do not edit inputs, outputs, build script, or Gradle flags.**

Linux/macOS:

```bash
./gradlew renderGreeting --no-build-cache --console=plain
cat build/generated/greeting.txt
```

PowerShell:

```powershell
.\gradlew.bat renderGreeting --no-build-cache --console=plain
Get-Content build\generated\greeting.txt
```

Expected outcome:

```text
> Task :renderGreeting UP-TO-DATE
```

Output file still contains:

```text
MESSAGE=HELLO GRADLE
```

**The verification point is not “the task was called again,” but that the action did not run**: `RENDER_GREETING_EXECUTED` does not appear on Run 2. Gradle still evaluates task state yet avoids executing `@TaskAction`.

If you do not get `UP-TO-DATE`:

1. Check if the command accidentally included `clean`, `--rerun-tasks`, or changed `-PmessagePrefix`.
2. Check if an IDE, antivirus, code generator, or script touched input/output files.
3. Run `--info` to read “Task ... is not up-to-date because ...”.
4. Check if buildscript/task implementation changed.
5. Verify annotated properties properly use `@InputFile`, `@Input`, `@OutputFile`.
6. Check if the output file was deleted or modified after Run 1.
7. Check for Gradle task validation problems; they can disable optimizations.

Do not use actionless lifecycle tasks like `build`/`check` as the yardstick. Lifecycle tasks may report differing statuses across Gradle versions; choose a **task with real declared outputs** for verification.

## 8. Experiment C — Change Strictly One Input and Re-run

Now change only `data/greeting.txt` from:

```text
Hello Gradle
```

to:

```text
Hello Java
```

Do not modify any other file. Differing string lengths make changes easy to detect even on filesystems with coarse timestamp resolution.

Linux/macOS:

```bash
printf 'Hello Java\n' > data/greeting.txt
./gradlew renderGreeting --no-build-cache --console=plain
cat build/generated/greeting.txt
```

PowerShell 5.1+:

```powershell
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) 'data\greeting.txt'),
    "Hello Java" + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
.\gradlew.bat renderGreeting --no-build-cache --console=plain
Get-Content build\generated\greeting.txt
```

Use `WriteAllText` with UTF-8 without BOM instead of Windows PowerShell 5.1's default `Set-Content`, which can introduce unintended BOMs or encodings. Even on newer PowerShell versions defaulting to UTF-8, `WriteAllText` removes encoding ambiguity.

Expected outcome:

```text
> Task :renderGreeting
RENDER_GREETING_EXECUTED
```

Output file **must change** to:

```text
MESSAGE=HELLO JAVA
```

**Convincing proof requires both:**

- The task re-executed because a declared input changed.
- Output content reflects the **exact** new input without being stale.

Seeing the task execute **is not enough**: an action could run yet write stale output. Seeing output change **is not enough**: another process could have overwritten the file. Combine task outcome, input diff, and output content.

### 8.1. Run 4 — Unchanged After the Edit

```bash
./gradlew renderGreeting --no-build-cache --console=plain
```

Expected:

```text
> Task :renderGreeting UP-TO-DATE
```

Run 4 proves Gradle recorded the new input/output fingerprints after Run 3. If the task keeps running every time, look for an unstable input or output.

### 8.2. Standard Results Table

| Run | `greeting.txt` File | Prefix | Expected `renderGreeting` | Output File |
| --- | --- | --- | --- | --- |
| 1 | `Hello Gradle` | `MESSAGE=` | Executed | `MESSAGE=HELLO GRADLE` |
| 2 | Unchanged | Unchanged | `UP-TO-DATE` | `MESSAGE=HELLO GRADLE` |
| 3 | `Hello Java` | Unchanged | Executed | `MESSAGE=HELLO JAVA` |
| 4 | Unchanged | Unchanged | `UP-TO-DATE` | `MESSAGE=HELLO JAVA` |
| 5 | Unchanged | `NOTE=` | Executed | `NOTE=HELLO JAVA` |
| 6 | Unchanged | `NOTE=` | `UP-TO-DATE` | `NOTE=HELLO JAVA` |

**Note:** this table assumes caching is disabled and a single process uses the workspace. With build cache enabled, a run after losing output may report `FROM-CACHE` instead of executed.

## 9. Experiment D — Changing Non-file `@Input`

The task also has property `prefix`, marked `@Input`. Thus even when `data/greeting.txt` is unchanged, changing `prefix` must make the task re-run:

```bash
./gradlew renderGreeting -PmessagePrefix=NOTE= \
  --no-build-cache --console=plain
cat build/generated/greeting.txt
```

PowerShell:

```powershell
.\gradlew.bat renderGreeting -PmessagePrefix=NOTE= --no-build-cache --console=plain
Get-Content build\generated\greeting.txt
```

File result:

```text
NOTE=HELLO JAVA
```

Running again with the **same** `-PmessagePrefix=NOTE=`:

```text
> Task :renderGreeting UP-TO-DATE
```

If you subsequently **omit `-PmessagePrefix`**, the task input reverts to default `MESSAGE=`, so it normally re-runs and the output reverts to `MESSAGE=HELLO JAVA`.

This proves Gradle tracks **input values**, not only files. Similar behavior applies to compiler flags, target Java versions, environment variables declared via Providers, or task options affecting outputs.

**Do not place an important property in `System.getenv(...)` solely inside the task action** while forgetting `@Input`. If output depends on environment without Gradle knowing, up-to-date checking can skip a meaningful change.

## 10. Experiment E — Negative Control: Changing a Non-input File

After returning to default `MESSAGE=`, create/edit `README.md`, which the custom task **does not read**:

Linux/macOS:

```bash
printf 'Notes for incremental lab\n' > README.md
./gradlew renderGreeting --no-build-cache --console=plain
```

PowerShell:

```powershell
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) 'README.md'),
    "Notes for incremental lab" + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
.\gradlew.bat renderGreeting --no-build-cache --console=plain
```

Expect the task to remain `UP-TO-DATE`, **provided no extra plugin/configuration declared `README` as an input or altered task implementation/configuration**.

Avoid blindly passing `inputs.dir(projectDir)` on a custom task: it can turn every file in the project—including outputs, `README`, IDE caches, or Git metadata—into inputs. Unrelated edits will then cause cache misses and even output-in-input feedback loops.

**Rule:** narrow input scope reflects **all and only those values affecting output**. Too few inputs cause stale outputs; too many inputs cause unnecessary reruns.

## 11. Experiment F — Deleting or Tampering with Declared Output

The task also tracks `build/generated/greeting.txt` because it is declared `@OutputFile`. On a clean workspace after baseline stabilization, delete just that file:

Linux/macOS:

```bash
rm build/generated/greeting.txt
./gradlew renderGreeting --no-build-cache --console=plain
cat build/generated/greeting.txt
```

PowerShell:

```powershell
Remove-Item -LiteralPath build\generated\greeting.txt
.\gradlew.bat renderGreeting --no-build-cache --console=plain
Get-Content build\generated\greeting.txt
```

With build cache disabled, Gradle cannot mark the task `UP-TO-DATE` with a missing output; the action is expected to re-run and recreate the file.

Another test is **editing output bytes directly** and re-invoking the task. The task can re-execute because the output fingerprint mismatches. Never **manually edit production outputs to arbitrarily “trigger” a task**; this is solely a sandbox correctness test.

**Key takeaway:** if a task declares no output, Gradle lacks sufficient basis to skip work and verify output correctness. If a task generates multiple files yet declares only a subset, tracking/caching can make wrong decisions.

## 12. Java 17 Lab: Source Changes vs Resource Changes Have Different Effects

The custom task `renderGreeting` lets you observe a single clear input. Now use the **Gradle Java plugin** to test selective task graph reactions:

```text
src/main/java/demo/Main.java
        |
        v
     compileJava ------> build/classes/java/main/demo/Main.class
        |
        +--------+
                 |
src/main/resources/banner.txt
        |        |
        v        v
  processResources --> build/resources/main/banner.txt
                 |
                 v
               classes
                 |
                 v
                jar --> build/libs/incremental-lab-1.0.jar
```

This is a **conceptual diagram**, not an exact dependency list across every Gradle version. `jar` takes main source set outputs as inputs; Java/plugin wiring coordinates the corresponding compiler/resource producer tasks.

### 12.1. Baseline Java Build Run 1

```bash
./gradlew clean jar --no-build-cache --console=plain
./gradlew -q runApp
```

PowerShell:

```powershell
.\gradlew.bat clean jar --no-build-cache --console=plain
.\gradlew.bat -q runApp
```

When dependencies/toolchain are valid, `compileJava`, `processResources`, and `jar` generate their outputs. Stdout **of Java `Main`** is:

```text
BANNER=Hello Resource
SUM=5
```

`runApp` is a `JavaExec` task defined by the build script, **not the Java plugin's built-in `run`**. It uses `runtimeClasspath`, so it automatically gets the main source set's classes and resources.

### 12.2. Baseline Java Build Run 2, Unchanged

```bash
./gradlew jar --no-build-cache --console=plain
```

Expect work tasks with proper declared outputs like:

```text
> Task :compileJava UP-TO-DATE
> Task :processResources UP-TO-DATE
> Task :jar UP-TO-DATE
```

These are **selected task lines**, not a complete transcript. `classes`/`assemble` are lifecycle tasks and may show differing outcomes due to having no actions or Gradle version differences. Focus on the **work tasks** above.

### 12.3. Edit Only the Java Resource, Not the Source

Change only the content of `src/main/resources/banner.txt` to:

```text
Hello Updated
```

Linux/macOS:

```bash
printf 'Hello Updated\n' > src/main/resources/banner.txt
./gradlew jar --no-build-cache --console=plain
./gradlew -q runApp
```

PowerShell:

```powershell
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) 'src\main\resources\banner.txt'),
    "Hello Updated" + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
.\gradlew.bat jar --no-build-cache --console=plain
.\gradlew.bat -q runApp
```

**Selective expectations:**

| Task | Expected Outcome | Why |
| --- | --- | --- |
| `compileJava` | `UP-TO-DATE` | Java source and compile classpath unchanged |
| `processResources` | Executed | Resource content changed |
| `classes` | Lifecycle | Depends on compilation/resources outcomes |
| `jar` | Executed | JAR contents changed due to resource change |
| `runApp` | Executed when invoked | `JavaExec` runs the program; not a compile task |

Stdout from `Main.main`:

```text
BANNER=Hello Updated
SUM=5
```

**Do not conclude that a resource change must trigger Java compilation.** In the Java plugin baseline, resources belong to processed resource outputs and are not inputs to `compileJava`. If a real project generates Java sources from resources, uses annotation processors, or has extra task graph edges, dependencies can differ; inspect the graph rather than making absolute claims.

### 12.4. Edit Only Java Source, Not Resource

In `Main.java`, edit one line:

```java
// Before:
System.out.println("SUM=" + Math.addExact(2, 3));

// After:
System.out.println("SUM=" + Math.addExact(2, 4));
```

Run:

```bash
./gradlew jar --no-build-cache --console=plain
./gradlew -q runApp
```

Expected:

- `compileJava` executes because Java source changed.
- `processResources` stays `UP-TO-DATE` because `banner.txt` didn't change.
- `jar` executes because compiled class output changed.
- Java stdout changes to:

```text
BANNER=Hello Updated
SUM=6
```

**Careful:** the Java compiler may compile **only affected classes**, depending on dependency analysis. `compileJava` lacking `UP-TO-DATE` does not prove **every Java source file** was recompiled. That is the difference between **task-level incremental builds** and **incremental compilation inside `JavaCompile`**.

### 12.5. Re-run After the Java Change

```bash
./gradlew jar --no-build-cache --console=plain
```

`compileJava`, `processResources`, and `jar` will normally be `UP-TO-DATE` once inputs/outputs stabilize. If `jar` re-runs despite unchanged sources, inspect manifest metadata, generated files, archive timestamp/order settings, task inputs, and plugin logic instead of assuming `JavaCompile` always has a bug.

## 13. Distinguishing `UP-TO-DATE` and Build Cache in a Separate Test

After finishing the `--no-build-cache` experiments, you can test the build cache. Gradle build cache is disabled by default and can be enabled via `--build-cache` or `org.gradle.caching=true`; not every task is cacheable.

`RenderGreetingTask` is annotated `@CacheableTask`. One test sequence:

```bash
./gradlew renderGreeting --build-cache --console=plain
./gradlew clean --console=plain
./gradlew renderGreeting --build-cache --console=plain
```

If the cache saved the result, inputs/task implementation/cache key match, and Gradle's local cache is available, the run after `clean` can show:

```text
> Task :renderGreeting FROM-CACHE
```

However, **do not treat `FROM-CACHE` as guaranteed**:

- Task must be cacheable and caching not disabled.
- Build cache must be enabled and hold a matching entry.
- Inputs, implementation/classpath, and relevant environment must match.
- Cache entry must not have been evicted/cleaned up.
- Task output metadata must be valid.
- If Gradle detects an unsnapshottable classloader/implementation, caching may be disabled.
- Gradle may execute the task instead of `FROM-CACHE` on a cache miss.
- If output is still present and unchanged, the task can be `UP-TO-DATE` before needing a cache lookup.

In the main up-to-date experiments, always pass `--no-build-cache` to separate “task didn't run due to up-to-date state” from “task didn't run because it was restored from cache.”

### 13.1. `JavaCompile` and `Jar` Do Not Share the Same Cacheability

Per Gradle Build Cache docs, `JavaCompile` is a cacheable task type. `Jar`/`Copy` are typically packaging/copying operations and **are not cacheable by default** because running them locally is usually cheaper than restoring from cache. Therefore after `clean jar --build-cache` you may see `compileJava FROM-CACHE` while `jar` still executes.

**Never write a policy forcing every task to show `FROM-CACHE`.** The goal is correctness and sensible time savings, not a 100% cache hit rate achieved by blindly marking tasks cacheable.

### 13.2. Configuration Cache Does Not Replace Up-to-date

```bash
./gradlew renderGreeting --configuration-cache --no-build-cache
./gradlew renderGreeting --configuration-cache --no-build-cache
```

Configuration cache lets Gradle reuse the configured task graph when compatible. `renderGreeting` can still be `UP-TO-DATE`, yet that is a **different mechanism**. Never infer from `configuration cache reused` that compiled outputs were cached or that no task actions ran.

## 14. `--info`: Investigating Why Gradle Re-runs

When a task is not `UP-TO-DATE` despite expectations, run:

```bash
./gradlew renderGreeting --no-build-cache --info --console=plain
```

Common reason patterns:

- “Task has not declared any outputs despite executing actions”.
- “No history is available”.
- “Input property ... has changed”.
- “Output property ... file has been removed”.
- “Task ... is not up-to-date because ...”.
- Build script/task implementation classpath changed.
- Task property validation problem.

**These are illustrative message forms**; exact wording depends on Gradle version. Never grep solely for a fixed English string; locate the section reporting reasons for the exact task.

If a task has outputs yet is not optimized, check:

1. Is any getter missing `@Input`/`@Internal`?
2. Does the file input declare proper `@PathSensitive`/normalization?
3. Does the task read files outside `greetingFile`?
4. Is the output file outside the declared output property?
5. Does the task action have a side effect causing Gradle to skip state tracking?
6. Did a plugin add `outputs.upToDateWhen { false }`?
7. Does the task use `doNotTrackState`/`@UntrackedTask`?
8. Are there undeclared inputs from environment?
9. Is another task writing to the same output path?
10. Was a file generated by another task without a dependency/provider relationship?

**Do not use `--debug` unconditionally in CI handling secrets.** Debug logs can include configuration/repository details; prefer `--info` and redaction.

## 15. Incremental Action with `InputChanges`: When a Task Must Run, Which Files Are Processed?

The `renderGreeting` experiment above had **one input file**. Whenever that input changed, the task action processed it; it did not need `InputChanges`. For a task processing **thousands of files**, a different optimization is needed: the task still runs on changes, yet processes only added/modified/removed files.

Per Gradle, an **incremental task action**:

- Has an `InputChanges` parameter on the `@TaskAction` method.
- Declares at least one `@Incremental` or `@SkipWhenEmpty` file input.
- Uses `changes.getFileChanges(inputDir)` to receive `ADDED`, `MODIFIED`, `REMOVED`.
- Checks `changes.isIncremental`. When `false`, must process **all inputs** as a full rebuild.
- Manages outputs corresponding to deleted files to avoid stale files.
- When the task is `UP-TO-DATE`, the action **does not run**, so it prints no file changes.

### 15.1. Full Example: Incrementally Uppercasing Each File

This is an **additional task class** that can be inserted into `build.gradle.kts` after necessary imports, then registered as `uppercaseFiles`. It uses Gradle's Java/Kotlin APIs:

```kotlin
import java.io.File
import java.util.Locale
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileType
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.work.ChangeType
import org.gradle.work.Incremental
import org.gradle.work.InputChanges

abstract class UppercaseFilesTask : DefaultTask() {

    @get:Incremental
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val inputDir: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @TaskAction
    fun convert(changes: InputChanges) {
        val targetRoot = outputDir.get().asFile

        // When no previous history exists or outputs were altered,
        // Gradle may request non-incremental processing.
        if (!changes.isIncremental) {
            targetRoot.deleteRecursively()
            targetRoot.mkdirs()
        }

        for (change in changes.getFileChanges(inputDir)) {
            if (change.fileType == FileType.DIRECTORY) continue

            val target = File(targetRoot, change.normalizedPath)

            if (change.changeType == ChangeType.REMOVED) {
                target.delete()
            } else {
                target.parentFile.mkdirs()
                target.writeText(
                    change.file.readText(Charsets.UTF_8)
                        .uppercase(Locale.ROOT),
                    Charsets.UTF_8
                )
            }

            logger.lifecycle(
                "FILE_CHANGE {} {}",
                change.changeType, change.normalizedPath
            )
        }
    }
}

tasks.register<UppercaseFilesTask>("uppercaseFiles") {
    inputDir.set(layout.projectDirectory.dir("docs/input"))
    outputDir.set(layout.buildDirectory.dir("docs/output"))
}
```

**Note when adding to the baseline:** the `import` group must be placed at the **top of `build.gradle.kts`**; do not paste the import block into the middle of plugin/task definitions in a Kotlin source file. You can move this class to `build-logic` or `buildSrc` when reusing across multiple modules. `renderGreeting` and `uppercaseFiles` operate independently.

**Demo limitations:** the task reads only text files in `docs/input`; it does not handle binary files. `deleteRecursively()` may only be used on an **`outputDir` owned exclusively by the task**—never point output at the project root or a shared directory to avoid accidental deletion. `@PathSensitive(RELATIVE)` preserves relative paths to map corresponding output files; on a multi-file input dir, `PathSensitivity.NONE` can prevent Gradle from identifying file paths as expected.

### 15.2. Experiment with Two Files

Create:

```text
docs/input/a.txt   -> apple
docs/input/b.txt   -> banana
```

Run:

```bash
./gradlew uppercaseFiles --no-build-cache --console=plain
./gradlew uppercaseFiles --no-build-cache --console=plain
```

On Run 1 (no history), `changes.isIncremental` is normally `false`, and Gradle reports each file as `ADDED` so the task processes everything. On Run 2 with nothing changed ⇒ task is `UP-TO-DATE`; `convert(...)` is not invoked.

Edit **only `docs/input/a.txt`** to `apricot` and run:

```bash
./gradlew uppercaseFiles --no-build-cache --console=plain
```

This time, if incremental state is valid, the action runs with `changes.isIncremental=true` and reported changes normally contain only `MODIFIED a.txt`. `b.txt` does not need reprocessing; `build/docs/output/b.txt` remains `BANANA`. If `b.txt` is deleted, input changes include `REMOVED b.txt` and the task deletes the matching output.

**Never guarantee every run sees strictly `MODIFIED`:** without execution history, if outputs were deleted/edited, non-file inputs changed, or task implementation changed, Gradle can force non-incremental execution and return all files as `ADDED`. That behavior is documented by the `InputChanges` API.

## 16. What Is Accurate Verification Without Relying on Timing?

A good experiment has an **oracle**, i.e., expectations verifiable by data:

| Experiment | Task Outcome Oracle | Output Oracle |
| --- | --- | --- |
| `renderGreeting` first run | Action executed | `MESSAGE=HELLO GRADLE` |
| Second run unchanged | `UP-TO-DATE` | Matches baseline |
| Change input to `Hello Java` | Action executed | `MESSAGE=HELLO JAVA` |
| Re-run unchanged | `UP-TO-DATE` | Matches Run 3 |
| Change `README.md` only | `UP-TO-DATE` | Unchanged |
| Change `messagePrefix` | Action executed | New prefix used |
| Delete output | Action executed when cache off | Output recreated |
| Java resource change | `processResources` and `jar` run | JAR/resource changed; `compileJava` usually up-to-date |
| Java source change | `compileJava` and `jar` run | Bytecode/Java output changed |
| Again after `clean` with cache hit | Can be `FROM-CACHE` | Output matches cache key |
| `uppercaseFiles` one file changed | Incremental action (if state valid) | Only related output changes |

**Do not use performance as your primary oracle.** A build taking 1.5 seconds vs 1 second does not prove task inputs/outputs were declared accurately. Conversely, a faster build with stale output is a serious bug.

### 16.1. Verifying Results by File Content

Bash:

```bash
test "$(cat build/generated/greeting.txt)" = "MESSAGE=HELLO JAVA"
```

PowerShell:

```powershell
if ((Get-Content -Raw build\generated\greeting.txt).Trim() -ne 'MESSAGE=HELLO JAVA') {
    throw 'Rendered greeting differs from the expected value'
}
```

**These two snippets apply only when the input is `Hello Java` and no custom prefix is active.** If you just ran with `-PmessagePrefix=NOTE=`, the expected string must change accordingly. Always record the actual state of inputs and flags alongside assertions.

### 16.2. Hashing to Distinguish Whether Outputs Changed

Linux:

```bash
sha256sum build/generated/greeting.txt
sha256sum build/libs/incremental-lab-1.0.jar
```

macOS can use `shasum -a 256`. Windows PowerShell:

```powershell
Get-FileHash build\generated\greeting.txt -Algorithm SHA256
Get-FileHash build\libs\incremental-lab-1.0.jar -Algorithm SHA256
```

Compare hashes after each step. However, differing SHA-256 values **prove only that bytes differ**, not why Gradle reran. And a task producing identical output bytes after re-running can still be valid when an input changed without altering the transformed output. Read inputs, task logs, and outputs together.

## 17. Change-Control Matrix to Avoid False Conclusions

| Variable | Keep Constant in Baseline? | When to Change? |
| --- | --- | --- |
| Gradle Wrapper version | Yes | Never change between baseline runs |
| JDK/toolchain | Yes | Test separately for compatibility if needed |
| Build script/plugin versions | Yes | Test separately for task implementation impact |
| Task names and flags | Yes | `-PmessagePrefix` only in dedicated test |
| Project path | Yes | Do not move project between baselines |
| File `data/greeting.txt` | Yes | Only in Run 3 |
| File `README.md` | Yes | Only in negative control |
| Output `build/generated/greeting.txt` | Yes after Run 1 | Only in output corruption test |
| File `src/main/resources/banner.txt` | Yes | Only in Java resource test |
| Java source `Main.java` | Yes | Only in Java source test |
| Build cache | Off in baseline | Test separately with `--build-cache` |
| Configuration cache | Optional, keep stable | Test separately to isolate mechanisms |
| Concurrent IDE/build processes | No | Should not exist during tests |

**One change at a time** ties causes to effects. If you simultaneously change resources, compiler args, Gradle Wrapper, and cache flags, you cannot tell which one made `JavaCompile` rerun.

## 18. Why Does `UP-TO-DATE` Sometimes Not Appear Even When Output Is Correct?

There are several legitimate reasons:

1. **Task has no declared outputs:** Gradle cannot prove old results are still valid.
2. **Task has unstable inputs:** unpinned timestamps, random IDs, environment values, or dynamic versions.
3. **Task implementation/classpath changed:** task action code is part of inputs.
4. **Output deleted/edited:** another process touched the declared output.
5. **Task configured with `outputs.upToDateWhen { false }`** or `doNotTrackState`.
6. **Overly broad file paths:** `inputs.dir(".")` turns logs, outputs, and editor files into inputs.
7. **Improper file path normalization:** identical bytes at different absolute paths while the task uses `ABSOLUTE` sensitivity.
8. **Multiple tasks writing to shared output:** Gradle cannot ensure exclusivity/correctness.
9. **Gradle/Java/plugin/tool versions changed:** impacts task implementation/input snapshots.
10. **Task validation warnings:** Gradle may disable optimizations if task properties are invalid.
11. **Depending on generated inputs without a task producer link:** task runs against inconsistent state.
12. **Used `--rerun-tasks` or ran `clean`** out of habit.
13. **File watcher / filesystem timestamp limitations:** when stat metadata hasn't changed, some edits are harder to detect; check bytes/mtime under controlled tests.
14. **Compilation task genuinely affected by transitive classpath change:** `JavaCompile` does not depend solely on the `.java` file itself.

### 18.1. `@InputFile` vs `@InputFiles`

- `@InputFile`: one single file; uses `RegularFileProperty`.
- `@InputFiles`: multiple files; uses `ConfigurableFileCollection`.
- `@InputDirectory`: a directory tree; uses `DirectoryProperty`.
- `@Classpath`: a classpath with order/ABI semantics.
- `@CompileClasspath`: Java compile classpath, enabling normalization that skips compile-irrelevant changes.
- `@Input`: non-file values like `prefix`, `targetVersion`.
- `@OutputFile`: output file; `@OutputDirectory`: output directory.
- `@Optional`: property may be absent; does not turn an invalid path into a valid file.

Picking the right annotation **matters more than adding lots of `dependsOn` calls**. Gradle needs to know not only which order tasks run in, but which inputs/outputs truly affect results.

### 18.2. `PathSensitivity`

| Value | When to Use? | Impact |
| --- | --- | --- |
| `NONE` | Single file where only bytes matter | Ignores file path |
| `RELATIVE` | Directory/file tree where relative paths are part of output mapping | Drops absolute root while keeping relative paths |
| `NAME_ONLY` | Only basename matters (fairly rare) | Can drop needed folder structure |
| `ABSOLUTE` | Result truly depends on absolute path (very restricted) | Easily causes cross-machine cache misses |

For `renderGreeting`, the name `data/greeting.txt` does not appear in output, so `NONE` is right. For `uppercaseFiles`, outputs preserve the relative structure of inputs, so `RELATIVE` is right.

## 19. Differences Among `--rerun-tasks`, `clean`, and `--refresh-dependencies`

| Command/Flag | What Does It Affect? | What Is It Used to Test? |
| --- | --- | --- |
| `--rerun-tasks` | Forces selected tasks to execute instead of up-to-date/cache | Testing code paths/actions, not measuring up-to-date |
| `clean` | Deletes Gradle build outputs | Creating a baseline with no local outputs; use intentionally |
| `--no-build-cache` | Disables reading/writing build cache | Separating `UP-TO-DATE` from `FROM-CACHE` |
| `--build-cache` | Enables task output caching | Testing cache hits when outputs are missing |
| `--refresh-dependencies` | Re-resolves/checks dependency metadata/artifacts per Gradle cache rules | Investigating dependency resolution, not forcing compile every run |
| `--offline` | Uses only cached dependency metadata/artifacts | Verifying offline availability, not incremental correctness |
| `--info` | Logs additional reasons for task execution/resolution | Investigating why a task reran |
| `--console=plain` | Plain console output | Recording task outcomes cleanly in CI |
| `--dry-run` | Simulates the task graph | Does not prove task actions or up-to-date actually run |
| `--configuration-cache` | Reuses Gradle configuration model | Testing configuration phase, distinct from build cache |
| `--scan` | Publishes a build scan (if approved) | Investigating timeline/task inputs; review data policy before uploading |

**Specifically:** running `./gradlew clean build` **every time** deletes outputs, preventing you from observing up-to-date checking across two builds in the same workspace. To establish a baseline, `clean` only **Run 1**; Run 2 must execute **without `clean`**.

**Also do not pass `--rerun-tasks` on Run 2** — it disables the exact mechanism you are trying to test.

## 20. Writing Automated Functional Tests with Gradle TestKit

For shared Gradle plugins with custom task classes, automate experiments using **Gradle TestKit**. TestKit uses `GradleRunner` to execute real Gradle builds inside a temporary project, where you can:

1. Create fixture `settings.gradle.kts` and `build.gradle.kts`.
2. Create initial input text.
3. Run task first time, assert `SUCCESS`.
4. Run task second time, assert `UP_TO_DATE`.
5. Change input text, re-run, assert `SUCCESS` and updated output.
6. Run again, assert `UP_TO_DATE`.
7. Delete output, re-run, and confirm output is restored/action ran properly.
8. Verify editing an untracked file does not re-run the task.
9. Test `--build-cache` in a **separate test** without mixing it into the up-to-date experiment.
10. Test `--configuration-cache` if the custom task/plugin must support it.

Test outline (this is a **fragment inside a test class**, not standalone without TestKit/JUnit setup):

```java
BuildResult first = runner.withArguments(
    "renderGreeting", "--no-build-cache"
).build();
assertEquals(
    TaskOutcome.SUCCESS,
    first.task(":renderGreeting").getOutcome()
);

BuildResult second = runner.withArguments(
    "renderGreeting", "--no-build-cache"
).build();
assertEquals(
    TaskOutcome.UP_TO_DATE,
    second.task(":renderGreeting").getOutcome()
);

// Change only the input file in the temporary project directory.
Files.writeString(
    tempDir.resolve("data/greeting.txt"),
    "Hello Java\n",
    StandardCharsets.UTF_8
);

BuildResult third = runner.withArguments(
    "renderGreeting", "--no-build-cache"
).build();
assertEquals(
    TaskOutcome.SUCCESS,
    third.task(":renderGreeting").getOutcome()
);
```

**Requirements to run as a real test:** `runner` must be `GradleRunner.create()` configured with `withProjectDir(tempDir.toFile())` and `withPluginClasspath()` when testing a plugin; import `BuildResult`, `TaskOutcome`, and JUnit assertions; provide a complete task class/plugin fixture; ensure `tempDir` is an existing directory. `GradleRunner.withArguments` replaces arguments on each call rather than appending; the snippet above illustrates intent rather than a standalone full test class.

In build cache tests, do not assert `FROM_CACHE` if the task is not cacheable, the local cache is empty, or cache loading is disabled. Verify caching only after populating a cache entry and deleting output in the sandbox.

## 21. Checklist for a Well-Built Custom Gradle Task

- [ ] Task has accurate and complete inputs, without reading hidden environment or files outside the input model.
- [ ] Task has complete declared outputs, writing solely to files/dirs it owns.
- [ ] Task action is deterministic given identical inputs; if not, document why caching is disallowed.
- [ ] `@InputFile`/`@InputDirectory` use proper types and sensible path sensitivity.
- [ ] `@Input` covers flags/properties that actually affect output.
- [ ] Files produced by other tasks are wired via `Provider`/`TaskProvider`, not hardcoded path strings.
- [ ] Baseline Run 1 after `clean` produces exact output.
- [ ] Re-running with unchanged inputs reports `UP-TO-DATE`.
- [ ] Editing **strictly one input** re-runs the task and updates output properly.
- [ ] Running once more reports `UP-TO-DATE` with the new fingerprints.
- [ ] Editing an unrelated file does not cause unintended reruns.
- [ ] Changing an input property re-runs the task.
- [ ] Deleting/modifying output does not produce a false `UP-TO-DATE`.
- [ ] If using `InputChanges`, declares `@Incremental` and handles `ADDED`/`MODIFIED`/`REMOVED`.
- [ ] When `changes.isIncremental=false`, processes all inputs without leaving stale outputs.
- [ ] Enables `@CacheableTask` only when inputs/outputs are deterministic and complete.
- [ ] Has separate build cache tests; does not demand `FROM-CACHE` from every `Copy`/`Jar` task.
- [ ] Has Gradle TestKit or CI smoke tests for important tasks.
- [ ] Uses `--info` logs on unexpected reruns instead of hiding causes with `--rerun-tasks`.
- [ ] Pins Gradle Wrapper and JDK/toolchains consistently when comparing results.
- [ ] Avoids `clean` on the second build when measuring up-to-date.
- [ ] Draws conclusions only after comparing both task outcomes and output contents/hashes.
- [ ] Never puts secrets, absolute machine paths, or random timestamps into cacheable outputs.
- [ ] Has CI gates checking actual outputs, not just a `BUILD SUCCESSFUL` line.
- [ ] In multi-module builds, checks only tasks truly tied to the changed input.

## 22. Common Measurement and Diagnostic Mistakes

| Symptom | Possible Cause | Verification Direction |
| --- | --- | --- |
| Run 2 `renderGreeting` still runs | Input/implementation/output changed; no history; flags differ | `--info`, compare SHA-256 of inputs/outputs |
| Run 2 task `UP-TO-DATE` yet wrong output | Important input undeclared; old task produced wrong output | Inspect action and complete input model; negative test |
| Edited input yet task doesn't run | File not declared as input or excluded by file tree filter | Check `@InputFile`/`@InputFiles`/includes |
| Editing `README` reruns task | Overly broad inputs, such as project root dir | Narrow input scope |
| Resource file edited yet `compileJava` runs | Generated source/compiler classpath/task implementation affected | `--info` and actual dependency graph |
| Resource file edited yet `jar` falsely up-to-date | `jar` lacks proper processed resource output | Inspect Java plugin/`sourceSets`/packaging |
| `java -cp` doesn't see banner | Added only classes dir, missing `build/resources/main` | Add resource output to classpath |
| `FROM-CACHE` appears while measuring up-to-date | Build cache enabled, local output missing | Pass `--no-build-cache`, keep output |
| `NO-SOURCE` on `compileJava` | No Java sources matching source set | Check `src/main/java` and `sourceSets` |
| `SKIPPED` | `onlyIf`, explicit skip/conditional logic | Read task condition and task graph |
| Task re-runs after `clean` | Old output was deleted | Expected; avoid `clean` between baselines |
| `--rerun-tasks` reruns every task | Flag intentionally disables up-to-date | Omit flag in experiment |
| `--refresh-dependencies` doesn't force `JavaCompile` | Affects resolution cache, not direct task execution | Use the right tool for the goal |
| Java source changed yet no jar output seen | Ran `classes` instead of `jar`, or output at different path | Invoke `jar` and inspect `build/libs` |
| Task action not called yet output exists | `UP-TO-DATE` or `FROM-CACHE` | Check task outcome and file content |
| Gradle reports `UP-TO-DATE` after timestamp-only touch | Bytes/fingerprint unchanged, optimization may skip | Compare content hashes; timestamps aren't always inputs |
| Running two builds in two workspaces gives different outcomes | No local execution history yet; paths/toolchains differ | Test same workspace first, then test cache relocatability |
| Cache hit yet wrong output | Hidden input, nondeterministic output, or cache key missing data | Complete inputs, invalidate cache until fixed |
| Incremental file processor leaves deleted files | Missing `ChangeType.REMOVED` handling | Delete mapped output, test removal |
| `InputChanges.isIncremental=false` after edit | No history/output deleted/non-file input changed | Handle full rebuild properly |
| Task always runs due to mutable timestamp | Build action writes current timestamp into tracked input/output | Remove volatile data or model properly |
| Multiple tasks write to output dir | Overlapping outputs make tracking unreliable | Partition separate outputs per task |
| Configuration cache reused yet task reruns | Two distinct optimization mechanisms | Check both config-cache and task outcomes |
| Flaky test case | IDE/daemon/antivirus/concurrency modifying files during run | Isolated sandbox, one change at a time |
| Task validation disables optimizations | Wrong getter annotations, missing nested annotations, wrong `@Internal` | Fix Gradle task validation warnings |

### 22.1. Practical Debugging Sequence

```bash
./gradlew --version
./gradlew renderGreeting --no-build-cache --info --console=plain
./gradlew jar --no-build-cache --info --console=plain
./gradlew tasks --all
./gradlew jar --dry-run
```

Use `--dry-run` to inspect the graph, **never** as proof of incremental execution. When a task behaves unexpectedly, read the **reason** in `--info` and compare input/output snapshots instead of looking solely at `BUILD SUCCESSFUL`.

## 23. Exercises for Self-practice

### Exercise 1 — Increasing Input Property Complexity

Add `Property<Boolean>` named `trimWhitespace` to `RenderGreetingTask` with `@Input`; when true trim, when false preserve whitespace (define normalization clearly). Run twice with the same value, toggle the property with `-P...`, and verify the action reruns. Do not add a property to the task DSL and forget to use it in the action/annotation.

### Exercise 2 — Confirming an Unnecessary Input

Add `inputs.file("README.md")` to the task, run it, then edit `README`. Observe the task rerunning even though the output transform ignores `README`. Remove the erroneous declaration. This illustrates why **overly broad** declared inputs slow builds down.

### Exercise 3 — Spotting a Hidden Input

Temporarily write a task action reading `System.getenv("BUILD_LABEL")` into the report without declaring `@Input`, then change the env value between two builds. Observe the stale result that can occur. Fix it via `providers.environmentVariable("BUILD_LABEL")` wired to an `@Input Property<String>`. Do not promote this exercise into production build logic before adding tests.

### Exercise 4 — Distinguishing Cache and Up-to-date

Use `--build-cache`, populate the cache, `clean`, and build again. Check whether `FROM-CACHE` or a cache miss occurs. Record conditions and Gradle/JDK versions; do not assume `FROM-CACHE` must appear.

### Exercise 5 — Java Source and Resource

Run `jar` twice; edit only `banner.txt`, confirming `compileJava` is up-to-date while `processResources`/`jar` run. Next edit Java source and confirm `compileJava` runs. Inspect `jar tf build/libs/incremental-lab-1.0.jar` to confirm class and resource are present.

### Exercise 6 — Incremental Task with 3 Files

Use `uppercaseFiles` with `a.txt`/`b.txt`/`c.txt`. After the baseline run, edit one file, add one file, and delete one file in separate runs. Observe `InputChanges` and corresponding outputs; also test a `changes.isIncremental=false` run by deleting the task-owned output directory.

## 24. Self-check Questions

1. **What does it indicate when Run 2 with unchanged inputs reports `UP-TO-DATE`?** Gradle sees valid inputs/outputs per the task model and skips running the action.
2. **Can an `UP-TO-DATE` task create a new output on the current run?** No, the action was skipped; the output must already exist from a prior run (or a different outcome like `FROM-CACHE` restored it).
3. **Why does running `clean build` on both runs defeat the experiment?** `clean` deletes local outputs before each build.
4. **Is `--rerun-tasks` suitable for verifying incremental up-to-date checks?** No; it forces tasks to re-run.
5. **What does `--no-build-cache` help achieve?** Rules out outputs being fetched from the build cache.
6. **Does having an input change make the task run prove correctness?** Not yet; you must verify the output result is accurate.
7. **What does `@InputFile` describe?** A file whose bytes/path normalization affect output.
8. **What is `@OutputFile` used for?** Lets Gradle know the output exists and fingerprint/reuse it.
9. **When is `PathSensitivity.NONE` appropriate?** A single file whose location does not affect the transformation result.
10. **When is `PathSensitivity.RELATIVE` appropriate?** A file tree whose relative paths matter for output mapping.
11. **When a Java resource changes, must `compileJava` run?** Not in the baseline if Java sources and classpath haven't changed.
12. **When `compileJava` runs, does the compiler compile every source file?** Not necessarily; incremental compilation can process only the affected subset.
13. **Does `FROM-CACHE` mean the action ran?** No, outputs were restored.
14. **Does a task action using `InputChanges` run when `UP-TO-DATE`?** No.
15. **What does `InputChanges.isIncremental=false` mean?** Delta cannot be trusted; all inputs must be processed in full mode.
16. **Editing a non-input `README` makes the task rerun—what do you suspect?** Overly broad input scope or changed implementation/env.
17. **Should deleting output make the task rerun?** Yes, or restore from cache if enabled and present.
18. **Should a task with no declared outputs be expected to report `UP-TO-DATE`?** Normally no.
19. **Do two builds taking 3 seconds and 2 seconds prove incrementality?** No; you need task outcomes and input/output evidence.
20. **Does `configuration cache reused` prove a build cache hit?** No; they are two different caches.
21. **Why keep the same Gradle Wrapper/JDK between baselines?** Avoids changing tool implementation/compiler inputs.
22. **Why is a negative control needed?** To confirm unrelated files aren't accidentally acting as inputs.
23. **What is `--info` used to check?** Reasons Gradle considers a task out-of-date or missing inputs/outputs.
24. **Is checking `BUILD SUCCESSFUL` alone sufficient?** No, tasks could skip falsely or emit stale outputs.
25. **What is a proper conclusion for this lesson?** “With fixed inputs, outputs, and task implementation, Run 2 of `renderGreeting` is `UP-TO-DATE`; when only `greeting.txt` changes, the task runs and output matches,” rather than “every Gradle build is always fast.”

## 25. Conclusion and Experiment Report Checklist

A concise yet complete report should include:

- **Environment:** Gradle Wrapper version, Java version/toolchain, OS, checkout/commit.
- **Task under test:** path, type, declared inputs/outputs.
- **Commands:** exact flags, presence/absence of `clean`, `--no-build-cache`.
- **Baseline input:** bytes/contents and hashes if needed.
- **First build:** task execution evidence + output path/contents.
- **Second build:** `UP-TO-DATE` evidence and unchanged outputs.
- **Controlled change:** exact filename/property, before/after content.
- **Third build:** executed/cache labels and accurate output update.
- **Fourth build:** `UP-TO-DATE` after the change.
- **Negative control:** unrelated file changed while task stayed up-to-date.
- **Output invalidation:** deleted/modified output properly detected by Gradle.
- **Java split check:** resource changes vs source changes, expected tasks.
- **Cache check:** `FROM-CACHE` separated from `UP-TO-DATE`.
- **Risks:** external hidden inputs, overlapping outputs, nondeterministic task actions.
- **Conclusions:** claims grounded in evidence; unverified items stated explicitly.

Example verifiable conclusion statement:

> For `renderGreeting`, after `clean` the action ran and generated `MESSAGE=HELLO GRADLE`. Leaving inputs unchanged on Run 2, Gradle marked it `UP-TO-DATE`. Changing only `data/greeting.txt` to `Hello Java` caused the task to re-execute, updating output to `MESSAGE=HELLO JAVA`. On the subsequent unchanged run, the task returned to `UP-TO-DATE`. The experiment ran with `--no-build-cache`, so results did not rely on cache restoration.

That is a **specific, reproducible** conclusion. Do not extrapolate that every task in a system is incremental from testing a single task.

## 26. Key Takeaways

- **Two consecutive unchanged builds** form the basic test to observe `UP-TO-DATE`.
- **One controlled input change** verifies Gradle invalidates the right task.
- **Inspect both task outcomes and output bytes**, not merely duration or `BUILD SUCCESSFUL`.
- **Never run `clean` across both baseline runs**, never pass `--rerun-tasks`, and do not mix build cache into the primary up-to-date test.
- **`@InputFile`, `@Input`, `@OutputFile` express the contract** Gradle uses for fingerprinting.
- **Java resource changes differ from Java source changes**: `processResources` and `compileJava` have separate inputs.
- **`UP-TO-DATE` differs from `FROM-CACHE` and from incremental `InputChanges` actions**.
- **When a task runs incrementally**, it can still process only changed files using `@Incremental` and `InputChanges`.
- **`--info` reveals why reruns happened**, whereas `--dry-run` shows only the task graph with no execution proof.
- **A good build is correct first and fast second**: optimizations are worthless if outputs are stale or inputs are missing.

## Official Documentation

- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, fingerprints, up-to-date checks, invalidation, and task states.
- [Gradle — Incremental Builds Advanced](https://docs.gradle.org/current/userguide/incremental_builds.html): task dependencies/outputs, incremental work, file change tracking, and history.
- [Gradle — Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `@Input`, `@InputFile`, `@OutputFile`, managed properties, task implementation.
- [Gradle — Advanced Tasks](https://docs.gradle.org/current/userguide/custom_tasks.html): `InputChanges`, `@Incremental`, non-incremental mode, file changes.
- [Gradle — Task Optimization Basics](https://docs.gradle.org/current/userguide/gradle_optimizations.html): `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED` task outcomes.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): opt-in caching, `@CacheableTask`, cache keys, `JavaCompile` vs `Copy`/`Jar`.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `compileJava`, `processResources`, `classes`, `jar`, and Java source sets.
- [Gradle — InputChanges API](https://docs.gradle.org/current/javadoc/org/gradle/work/InputChanges.html): `getFileChanges`, `isIncremental`, and change types.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): file path normalization and output contracts.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration model vs build cache and task output reuse.
- [Gradle — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html): reading `--info` and why tasks are not up-to-date.
