# Debugging Build Logic and Plugins with an IDE in Gradle

**Parent Topic:** IDE and Diagnostics.  
**Scope:** Gradle build scripts, plugin application, task configuration, custom task execution, Gradle Daemon, IntelliJ IDEA, and IDEs capable of attaching a JVM debugger.

## 1. The Problem: Why Don't Breakpoints in a Java Application Stop Build Scripts?

When running a Java application, we usually set a breakpoint in `Main.main()` and click **Debug**. However, Gradle does more than compile Java: it evaluates `settings.gradle.kts`, `build.gradle.kts`, applies plugins, creates extensions, registers tasks, resolves providers, and executes custom task actions.

Certain bugs appear only in **build logic**:

- `./gradlew help` already fails without compiling a single line of application Java.
- A plugin in `build-logic` configures a task with wrong inputs, leading to incorrect test task results.
- `Plugin.apply(Project)` calls `Property.get()` too early before the module has a chance to override the default.
- `tasks.register(...)` is written properly, yet another plugin calls `TaskProvider.get()`, forcing eager configuration.
- A task action writes a file to the wrong path while Gradle tracks `@OutputFile`.
- `Provider.map` evaluates lazily only when its value is requested, so a breakpoint doesn't hit when expected.
- A `@TaskAction` breakpoint hits on the first run and skips on the next because the task is `UP-TO-DATE` or `FROM-CACHE`.
- The IDE uses a different Gradle JVM than the terminal, executing code with a different classpath, Gradle version, or JDK.
- TestKit spawns a nested Gradle build in a separate JVM from the JUnit test process, so clicking **Debug Test** misses breakpoints inside the plugin.
- `--debug` prints massive logs yet never opens a JDWP debugger.

**The right method:** first determine **which process and phase** the code runs in; then attach the **Gradle Daemon debugger** or the **forked Test/Application JVM debugger** for that code. For Gradle build logic, the most reproducible CLI approach is `-Dorg.gradle.debug=true`, then attaching the IDE to `localhost:5005`.

This lesson provides a complete example with Java 17, Gradle Kotlin DSL, an included build `build-logic`, a Java plugin, an extension, a custom task, and a JUnit test. It also covers IntelliJ IDEA, Eclipse, VS Code, TestKit, Workers, JDWP security, and troubleshooting.

## 2. Identify the Right JVM Before Setting Breakpoints

A Gradle invocation can involve multiple JVMs:

```text
Terminal / IDE
    |
    +-- Gradle Client JVM
           |
           v
       Gradle Daemon JVM
           |
           +-- settings.gradle.kts
           +-- build.gradle.kts
           +-- Plugin<Project>.apply()
           +-- Task configuration actions
           +-- Non-forked @TaskAction
           |
           +-- Java compiler/toolchain
           +-- Forked JUnit Test JVM
           +-- JavaExec/application JVM
           +-- Isolated worker JVM (if using processIsolation)
```

| Code You Want to Pause | JVM to Debug | Mechanism |
| --- | --- | --- |
| `settings.gradle.kts`, `build.gradle.kts` | Gradle Daemon | Gradle script debugger or `org.gradle.debug` |
| `Plugin.apply(Project)` | Gradle Daemon | Remote JVM attach |
| Task configuration lambda | Gradle Daemon | Remote JVM attach; task must be realized |
| `@TaskAction` running inside Gradle | Gradle Daemon | Remote JVM attach; task must execute |
| Application JUnit `@Test` | Forked Test JVM | `test --debug-jvm` or IDE Debug Test |
| `Main.main()` via `JavaExec` | Forked app JVM | `JavaExec` debug options / IDE app debugger |
| Build logic inside a TestKit functional test | Nested build JVM | TestKit `withDebug(true)` or debug nested JVM |
| Process-isolated Gradle Worker | Separate worker JVM | Configure JDWP on the worker process |
| Java compiler / annotation processor | Relevant compiler JVM | Depends on compiler fork/toolchain, not necessarily Daemon |

**Three distinct terms:** Client JVM launches the Gradle CLI; Daemon JVM executes most build logic; Java toolchain selects the compiler/test launcher per Gradle task. They **do not have to** be identical.

Inspect details:

```bash
./gradlew --version
./gradlew --status
./gradlew -q javaToolchains
```

`gradlew --version` reports the distribution and JVM details for that Gradle version; `javaToolchains` lists detected toolchains. The IDE may use a Gradle JVM from IDE settings, `org.gradle.java.home`, or Gradle Daemon JVM criteria different from terminal `JAVA_HOME`.

**`--no-daemon` does not guarantee there is no Daemon JVM.** Gradle can spawn a single-use Daemon if required JVM arguments differ from the client; do not rely on this flag to decide which process to attach to.

## 3. Gradle's Three Phases Explain When Breakpoints Can Hit

```text
Initialization:
  settings.gradle.kts, pluginManagement, includeBuild
             |
             v
Configuration:
  plugins { ... } -> Plugin.apply(Project)
  extensions.create(...)
  tasks.register(...) -> TaskProvider (not necessarily realized)
  task configuration lambda (when realized)
             |
             v
Execution:
  selected task graph
  skip / up-to-date / cache checks
  @TaskAction if actually executed
             |
             v
  generated file, report, compiled class
```

A breakpoint in `Plugin.apply()` hits when Gradle configures a project applying that plugin. A breakpoint inside `tasks.register("x", type, task -> { ... })` **does not necessarily** hit when only `help` runs, because Gradle defers task realization. A breakpoint in `@TaskAction` hits only when the task is requested and is not `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, or aborted by an earlier failure.

| Command | Plugin `apply` | Task Config | Task Action |
| --- | --- | --- | --- |
| `:app:help --no-configuration-cache` | Yes if `:app` is configured | Not necessarily | No |
| `:app:tasks --all` | Usually yes | May realize additional tasks to display | No |
| `:app:diagnosticReport` | Yes when configuration runs | Yes | Yes if task needs to execute |
| `:app:check` | Yes | Yes via dependency | Yes if task is invoked and needs to run |
| `:app:classes` | Yes | Not necessarily the report task | No |
| `:app:test` | Yes | Test task, not necessarily report task | Test JVM only; does not run report automatically |

**Try `./gradlew help --stacktrace` first.** If `help` already fails, focus on settings/configuration/plugins. If `help` passes while a custom task fails, focus on task configuration/action.

## 4. Standalone Sample Project: Included Build Containing a Binary Plugin

Directory tree:

```text
gradle-debug-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/java/org/example/build/
│       ├── DebugInfoExtension.java
│       ├── DiagnosticReportTask.java
│       └── DiagnosticPlugin.java
└── app/
    ├── build.gradle.kts
    ├── src/main/java/example/app/Main.java
    └── src/test/java/example/app/MainTest.java
```

Requirements: **JDK 17**, an official Java 17-compatible Gradle Wrapper, and Internet/Maven mirror to resolve the JUnit test dependency. Plugin code uses Gradle's core `java-gradle-plugin`. If a new project lacks a Wrapper, run `gradle wrapper` once using a real Gradle installation and commit the Wrapper files; never fabricate a dummy `gradle-wrapper.jar`.

### 4.1. Root `settings.gradle.kts`

```kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "gradle-debug-lab"
include(":app")
```

**Explanation:** `pluginManagement.includeBuild` lets modules apply plugin IDs from the included build. `build-logic` is not a `:build-logic` subproject of the main build.

### 4.2. Root `build.gradle.kts`

```kotlin
plugins {
    base
}
```

Root applies only the core `base` plugin; there is no diagnostic task at root. When debugging, use the full task path `:app:diagnosticReport` to avoid invoking a task on the wrong project.

### 4.3. `build-logic/settings.gradle.kts`

```kotlin
rootProject.name = "gradle-debug-build-logic"
```

The included build has its own standalone settings. IntelliJ/Eclipse must properly import/sync the included build so source lookup for plugin classes matches the bytecode loaded by Gradle.

### 4.4. `build-logic/build.gradle.kts`

```kotlin
plugins {
    `java-gradle-plugin`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

gradlePlugin {
    plugins {
        create("diagnostic") {
            id = "org.example.diagnostic"
            implementationClass = "org.example.build.DiagnosticPlugin"
            displayName = "Debuggable Gradle build logic"
            description = "Small plugin with a diagnostic report task"
        }
    }
}
```

`java-gradle-plugin` supplies the Gradle APIs and generates plugin descriptors. `implementationClass` must match the Java package and source. Toolchain 17 compiles the plugin code; the Gradle Daemon may run on a different JDK within compatibility limits.

### 4.5. `DebugInfoExtension.java`

File `build-logic/src/main/java/org/example/build/DebugInfoExtension.java`:

```java
package org.example.build;

import org.gradle.api.provider.Property;

public abstract class DebugInfoExtension {
    public abstract Property<String> getLabel();
}
```

Gradle generates an implementation for the abstract managed property when `extensions.create` is called. This is the plugin's typed DSL contract; modules use `debugInfo { label.set("...") }`.

### 4.6. `DiagnosticReportTask.java` — Breakpoint During Execution

File `build-logic/src/main/java/org/example/build/DiagnosticReportTask.java`:

```java
package org.example.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.GradleException;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class DiagnosticReportTask extends DefaultTask {

    @Input
    public abstract Property<String> getLabel();

    @OutputFile
    public abstract RegularFileProperty getReportFile();

    @TaskAction
    public void writeReport() throws IOException {
        // BREAKPOINT A: start of the task action.
        String label = getLabel().get().trim();

        if (label.isEmpty()) {
            throw new GradleException(
                "debugInfo.label must not be blank"
            );
        }

        Path report = getReportFile()
            .get().getAsFile().toPath();

        Files.createDirectories(report.getParent());
        Files.writeString(
            report,
            "label=" + label + "\n",
            StandardCharsets.UTF_8
        );

        getLogger().lifecycle(
            "DIAGNOSTIC_REPORT_EXECUTED label={}", label
        );
    }
}
```

Meaningful properties:

- `@Input`: Gradle fingerprints `label` and knows changing `label` can alter the output.
- `@OutputFile`: Gradle tracks the generated file and detects missing or modified outputs.
- `@CacheableTask`: outputs can be stored/restored by the build cache when inputs and implementation are valid.
- `@TaskAction`: code executed when the task actually runs.
- `getLabel().get()` sits inside the action, where the concrete value is meaningful.
- `Files.writeString` uses UTF-8 and writes only the declared output file.
- If `label` is whitespace-only, the task fails with the exact message in the code—an easy negative test to debug.

**Watch out:** if the task is `UP-TO-DATE` or `FROM-CACHE`, `writeReport()` does not run and Breakpoint A will not hit. Pass `--rerun-tasks --no-build-cache` when observing the action.

### 4.7. `DiagnosticPlugin.java` — Plugin and Task Configuration Breakpoints

File `build-logic/src/main/java/org/example/build/DiagnosticPlugin.java`:

```java
package org.example.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.tasks.TaskProvider;

public final class DiagnosticPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        // BREAKPOINT B: plugin is applied to the module.
        project.getPluginManager().apply("java-library");

        DebugInfoExtension ext =
            project.getExtensions().create(
                "debugInfo", DebugInfoExtension.class
            );

        ext.getLabel().convention(project.getName());

        TaskProvider<DiagnosticReportTask> report =
            project.getTasks().register(
                "diagnosticReport",
                DiagnosticReportTask.class,
                task -> {
                    // BREAKPOINT C: lazy task configuration.
                    task.setGroup("verification");
                    task.setDescription(
                        "Write a diagnostic report for a module"
                    );

                    task.getLabel().set(ext.getLabel());
                    task.getReportFile().set(
                        project.getLayout().getBuildDirectory()
                            .file("reports/diagnostics/report.txt")
                    );

                    task.getLogger().lifecycle(
                        "CONFIGURE diagnosticReport"
                    );
                }
            );

        project.getTasks().named("check").configure(
            task -> task.dependsOn(report)
        );

        project.getLogger().lifecycle(
            "APPLY diagnostic plugin to {}", project.getPath()
        );
    }
}
```

**Three specific locations:**

- **Breakpoint B** pauses when the plugin is applied. Inspect `project.getPath()`, the extension container, and plugin application.
- **Breakpoint C** pauses when the task instance is realized. Inspect `TaskProvider` wiring; it need not hit during `help`.
- **Breakpoint A** pauses inside `DiagnosticReportTask.writeReport()` when execution actually runs.

The code uses `tasks.register` and `TaskProvider`, avoiding `tasks.create`/`getByName` so tasks aren't realized eagerly. `ext.getLabel().convention(project.getName())` sets a default that modules can override with `set()`. `task.getLabel().set(ext.getLabel())` wires the **`Provider`** rather than eagerly reading a `String`—an essential detail when debugging lifecycle/ordering bugs.

### 4.8. `app/build.gradle.kts`

```kotlin
plugins {
    id("org.example.diagnostic")
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = 1
}

debugInfo {
    label.set("app-team")
}
```

The module only configures `label`. The plugin encapsulates task registration and wiring to `check`. The JUnit BOM version is pinned as an example, not claimed as the latest. `maxParallelForks=1` keeps Test JVM debugging sessions straightforward.

### 4.9. Java Application `Main.java`

File `app/src/main/java/example/app/Main.java`:

```java
package example.app;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "PLUGIN_DEMO_APP";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

This is a Java application independent of the Gradle plugin. A breakpoint in `Main.main()` will not pause when running `./gradlew help`.

### 4.10. JUnit `MainTest.java`

File `app/src/test/java/example/app/MainTest.java`:

```java
package example.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class MainTest {

    @Test
    void applicationMessageIsStable() {
        assertEquals("PLUGIN_DEMO_APP", Main.message());
    }
}
```

The test contains one assertion so the forked Test JVM actually executes code. It does not directly test the Gradle plugin, since `Main.message()` is not a task action.

## 5. Running the Baseline: Verify Before Attaching a Debugger

From root `gradle-debug-lab`:

Linux/macOS:

```bash
./gradlew --version
./gradlew :app:diagnosticReport \
  --no-configuration-cache --no-build-cache --rerun-tasks \
  --console=plain
./gradlew :app:check --no-configuration-cache --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat :app:diagnosticReport --no-configuration-cache --no-build-cache --rerun-tasks --console=plain
.\gradlew.bat :app:check --no-configuration-cache --console=plain
```

In an invocation where the task action runs, the plugin may print:

```text
APPLY diagnostic plugin to :app
CONFIGURE diagnosticReport
DIAGNOSTIC_REPORT_EXECUTED label=app-team
```

These are **only the log lines emitted by the demo itself**, not the full Gradle output. `CONFIGURE` can print even when the task action is skipped; `DIAGNOSTIC_REPORT_EXECUTED` prints only when the action runs.

The output file `app/build/reports/diagnostics/report.txt` must contain exactly:

```text
label=app-team
```

Run the Java application after compiling:

```bash
./gradlew :app:classes
java -cp app/build/classes/java/main example.app.Main
```

PowerShell:

```powershell
.\gradlew.bat :app:classes
java -cp app\build\classes\java\main example.app.Main
```

Stdout of **Java Main**:

```text
PLUGIN_DEMO_APP
```

To verify the Java 17 source independently without Gradle:

```bash
mkdir -p manual-classes
javac --release 17 -d manual-classes \
  app/src/main/java/example/app/Main.java
java -cp manual-classes example.app.Main
```

This also outputs `PLUGIN_DEMO_APP`. It **does not prove the plugin ran properly**; it only verifies that `Main` compiles and runs on JDK 17.

## 6. Enabling the Remote Debugger Properly for the Gradle Daemon

Per official Gradle documentation:

```bash
./gradlew :app:diagnosticReport \
  -Dorg.gradle.debug=true \
  --no-configuration-cache \
  --no-build-cache \
  --rerun-tasks \
  --console=plain
```

PowerShell:

```powershell
.\gradlew.bat :app:diagnosticReport -Dorg.gradle.debug=true --no-configuration-cache --no-build-cache --rerun-tasks --console=plain
```

When `-Dorg.gradle.debug=true` is enabled, Gradle starts the build JVM with JDWP:

- By default the debugger listens on **port 5005**.
- By default the JVM **suspends** until the IDE attaches.
- The console may print a message like `Listening for transport dt_socket at address: 5005`.
- The terminal pausing is **expected behavior**; launch the IDE remote debug configuration targeting `localhost:5005`.
- Once attached, resume execution up to breakpoints B, C, or A.

**`--debug` is not `-Dorg.gradle.debug=true`.** `--debug` only raises log verbosity and can expose sensitive data.

### 6.1. Flags to Understand Precisely

| Flag | Role |
| --- | --- |
| `-Dorg.gradle.debug=true` | Opens the JDWP debugger on the Gradle Daemon |
| `--no-configuration-cache` | Forces configuration code to re-run; helps breakpoints in `apply()`/build scripts |
| `--no-build-cache` | Prevents restoring outputs from the build cache |
| `--rerun-tasks` | Forces selected task actions to execute instead of using up-to-date state |
| `--stacktrace` | Prints exception stacktraces if the build fails |
| `--info` | Adds diagnostics on task outcomes, phases, and resolution |
| `--console=plain` | Produces cleaner console transcripts |

`--rerun-tasks` **does not guarantee configuration code re-runs** when the configuration cache is reused. `--no-configuration-cache` and `--rerun-tasks` address **two different layers**.

### 6.2. Changing Port 5005 on Conflict

```bash
./gradlew :app:diagnosticReport \
  -Dorg.gradle.debug=true \
  -Dorg.gradle.debug.port=5006 \
  --no-configuration-cache --rerun-tasks
```

The IDE must attach to **5006**. Gradle also supports `org.gradle.debug.host`, `org.gradle.debug.server`, and `org.gradle.debug.suspend` per CLI docs. If you run:

```bash
./gradlew help \
  -Dorg.gradle.debug=true \
  -Dorg.gradle.debug.suspend=false
```

the Daemon will not wait for a debugger. However, it may finish executing `Plugin.apply()` **before you can attach**, missing Breakpoint B. While learning, keep the default suspend behavior.

### 6.3. Never Expose JDWP Over the Network

On Java 9+, Gradle debugging should default to loopback. There is an option `-Dorg.gradle.debug.host=*` to listen on all network interfaces, but **never use it carelessly**: JDWP is a debug interface that allows inspection and arbitrary execution inside the JVM. On shared machines, CI, or servers, use localhost or a controlled SSH tunnel.

Never commit `org.gradle.debug=true` into shared `gradle.properties`: CI/IDE builds will hang waiting for a debugger and time out.

## 7. IntelliJ IDEA: Setting the Three Breakpoints on the Right Targets

### 7.1. Preparing Source Lookup

1. Open the **root project `gradle-debug-lab`**.
2. Let IntelliJ import via the Gradle Wrapper and wait for **Gradle Sync** to finish.
3. Open `build-logic/src/main/java/org/example/build/DiagnosticPlugin.java` and `DiagnosticReportTask.java`.
4. Verify the IDE treats the source files as belonging to the included build, not unattached plain text files.
5. Set breakpoints:
   - **B:** first line inside `DiagnosticPlugin.apply`.
   - **C:** inside the `task -> { ... }` lambda in `tasks.register`.
   - **A:** `String label = getLabel().get().trim();` inside `writeReport()`.
6. Check **Settings → Build, Execution, Deployment → Build Tools → Gradle** to confirm the active Gradle JVM and Wrapper.

If a breakpoint displays as "unverified", check IDE import/sync, compiled classpath, and plugin ID/class matching before altering business logic.

### 7.2. Creating a Remote JVM Debug Configuration

In IntelliJ IDEA:

1. **Run → Edit Configurations**.
2. Add **Remote JVM Debug** / **Remote** with **Attach to remote JVM**.
3. **Host**: `localhost`.
4. **Port**: `5005`, unless `org.gradle.debug.port` was changed.
5. Name it `Gradle Daemon diagnostics` and save.
6. Run `./gradlew :app:diagnosticReport -Dorg.gradle.debug=true --no-configuration-cache --no-build-cache --rerun-tasks` in the terminal.
7. While the terminal waits, click **Debug** on the remote configuration.
8. Inspect the Debug tool window: frames, variables, breakpoints, and stepping.

Do not confuse **Debug Main** with **Attach Remote JVM**. `Main.main()` runs in the application JVM; Gradle plugin code runs in the Gradle Daemon.

### 7.3. Observing Breakpoint B (`apply`)

Inspect:

- `project.getPath()`: expected `:app`.
- `project.getName()`: `app`.
- Plugin Manager and Extensions before and after `extensions.create`.
- `ext.getLabel()` after `convention(project.getName())`.
- Gradle stack frames involved in plugin application.
- Why `java-library` gets applied.

**Avoid using Evaluate Expression to call `Configuration.resolve()` or `TaskProvider.get()` casually.** Those methods can trigger side effects or force task realization, mutating the exact state you are trying to debug.

### 7.4. Observing Breakpoint C (Task Configuration)

Inspect:

- `task.getPath()`: `:app:diagnosticReport`.
- `task.getLabel()` receiving the `Provider` from the extension rather than converting to `String` prematurely.
- `task.getReportFile()` pointing into the module's build directory.
- The task configuration action running only when the task is realized.
- If `help` also triggers this lambda, search for eager calls such as `tasks.all`, `getByName`, `TaskProvider.get()`, or task inspection code.

Breakpoints in task configuration do not prove the task action executed.

### 7.5. Observing Breakpoint A (Task Action)

Inspect:

- `getLabel().get()` and the result of `trim()`.
- `getReportFile().get().getAsFile()`.
- Logic throwing `GradleException` when `label` is blank.
- Directory creation and UTF-8 file write steps.
- The lifecycle log line printed after the output is written.

If the action breakpoint does not pause, check the task outcome and `--rerun-tasks`. **`UP-TO-DATE` or `FROM-CACHE` is not a debugger failure.**

### 7.6. Built-in IntelliJ Gradle Script Debugging

IntelliJ IDEA also provides **Gradle Run/Debug Configurations** and, in supported versions, a **Gradle Debug** tab with **Debug Gradle scripts**. Breakpoints in `build.gradle.kts` can be managed directly by the IDE.

Some gutter or context-menu test shortcuts **disable script debugging** for speed. If a breakpoint in Kotlin DSL fails to hit, open the Gradle run/debug configuration and check Debug Gradle scripts.

**Do not assume** clicking Debug on a `Test`/`JavaExec` task in the Gradle tool window debugs `Plugin.apply()`; the IDE may target the task's forked JVM instead. Remote JDWP Daemon attach keeps the distinction unambiguous.

Reference: [IntelliJ IDEA — Work with Gradle tasks](https://www.jetbrains.com/help/idea/work-with-gradle-tasks.html).

## 8. Eclipse, VS Code, and Other IDEs

### 8.1. Eclipse/Buildship

In Eclipse with Buildship:

1. Import the project as a Gradle project.
2. If included build sources do not appear, configure source lookup or import the included build appropriately.
3. Place breakpoints in `DiagnosticPlugin.java` or `DiagnosticReportTask.java`.
4. Run the Gradle debug command from the terminal (Section 6).
5. Open **Run → Debug Configurations → Remote Java Application**.
6. Set host `localhost`, port `5005`, and appropriate project/source lookup.
7. Click **Debug** and resume to breakpoints.

If the IDE says `Source not found`, the cause is typically a missing source attachment or compiled class/version mismatch—not Gradle JDWP failing.

### 8.2. VS Code Java Debugger

With the Java Debugger extension and properly imported project sources, an attach config in `.vscode/launch.json` looks like:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "type": "java",
      "request": "attach",
      "name": "Attach Gradle Daemon",
      "hostName": "localhost",
      "port": 5005
    }
  ]
}
```

This is a configuration **for the Java debugging extension**, not a Gradle file. Creating it alone does not fix plugin source lookup; Java language/project tooling must recognize the compiled classes.

### 8.3. IDE-Agnostic Rules

Every IDE follows the same model:

- Launch the Gradle build with JDWP debugging enabled.
- Know which JVM and port are listening.
- Attach to the right process.
- Ensure source files match the compiled class/version.
- Set breakpoints on an actually executed code path.
- Do not expect the Daemon debugger to automatically debug forked child processes.

## 9. Debugging a Controlled Real Failure

In `app/build.gradle.kts`, temporarily change:

```kotlin
debugInfo {
    label.set("   ")
}
```

Run:

```bash
./gradlew :app:diagnosticReport \
  -Dorg.gradle.debug=true \
  --no-configuration-cache --no-build-cache --rerun-tasks \
  --stacktrace --console=plain
```

When the debugger pauses at Breakpoint A, step over:

```java
String label = getLabel().get().trim();

if (label.isEmpty()) {
    throw new GradleException(
        "debugInfo.label must not be blank"
    );
}
```

After `trim()`, the value is an empty string. Exact business error:

```text
debugInfo.label must not be blank
```

The console also includes Gradle's exception banner and stacktrace, so the block above represents only **the message from our demo code**, not the full build output. The task fails before writing the file; if an old `report.txt` remains on disk, do not mistake it for fresh output from the failing run.

After inspecting, restore `label.set("app-team")`. Never commit fake failures or debug instrumentation into a real repo.

### 9.1. The Mistake of Calling `Property.get()` Too Early

An anti-pattern:

```java
// DO NOT change the plugin to this code:
String now = ext.getLabel().get();
task.getLabel().set(now);
```

If `ext.getLabel().get()` is resolved right when the plugin is applied, the module likely has not run `debugInfo { label.set("app-team") }` yet. The plugin sees only the convention `app` and misses the override. The right pattern is:

```java
task.getLabel().set(ext.getLabel());
```

Pass the `Provider` so Gradle resolves the value at execution time. Debugger Evaluate Expression can also accidentally force `get()`; distinguish **passive observation** from **mutating or resolving the Gradle model**.

## 10. Why Breakpoints Don't Hit: Four Distinct Kinds of Skipping

### 10.1. Plugin Was Never Applied

If Gradle reports:

```text
Plugin [id: 'org.example.diagnostic'] was not found
```

Gradle never called `DiagnosticPlugin.apply()`, so Breakpoint B cannot hit. Verify `settings.gradle.kts` has `pluginManagement.includeBuild("build-logic")`, the plugin ID and `implementationClass` match, Java sources compile, and Gradle resolution/IDE sync succeeded.

### 10.2. Task Was Never Realized

`tasks.register(...)` is lazy; calling only `:app:help` may skip realizing the task so Breakpoint C never hits. Invoke `:app:diagnosticReport` directly instead of switching the plugin to eager APIs just "to hit the breakpoint".

### 10.3. Task Is Up to Date or Restored from Cache

If `diagnosticReport` already produced the report and inputs are unchanged, Gradle reports `UP-TO-DATE`. With build cache enabled and a cache hit, it reports `FROM-CACHE`. Neither invokes `@TaskAction`. Use `--no-build-cache --rerun-tasks` to observe the action in a sandbox; drop those flags for normal runs.

### 10.4. Configuration Cache Reuse

With `--configuration-cache` enabled and a cache hit, `Plugin.apply` and build script configuration code do not re-run. When debugging configuration, pass `--no-configuration-cache`.

**Do not use a flag targeting the wrong layer:** `--rerun-tasks` does not replace `--no-configuration-cache`, and `--no-configuration-cache` does not force an up-to-date task action to execute.

## 11. Debugging JUnit Tests Differs from Debugging Gradle Plugins

The demo includes `MainTest.java`. To debug test code:

```bash
./gradlew :app:test \
  --tests example.app.MainTest \
  --debug-jvm \
  --no-configuration-cache --no-build-cache --rerun-tasks
```

`Test`'s `--debug-jvm` opens a JDWP debugger on the **forked test JVM** and suspends, defaulting to port 5005. Attach the IDE to that port and set breakpoints in `MainTest.applicationMessageIsStable()` or `Main.message()`. **Do not expect `DiagnosticPlugin.apply` to pause** in the test JVM debugger.

For `JavaExec` tasks, `JavaExec` supports a similar debug mode; the debugger attaches to the application process, not the Gradle Daemon.

### 11.1. Why Not Enable Both Debuggers on the Same Port?

If you enable both simultaneously:

```text
-Dorg.gradle.debug=true
--debug-jvm
```

the Daemon and the forked Test JVM can both attempt to bind a JDWP listener on port 5005, causing a port conflict or attaching to the wrong process. Use Daemon JDWP for plugins and the Test JVM debugger for JUnit code. If you need both at once, configure **two distinct ports**.

### 11.2. Custom Test Debug Port via Kotlin DSL

An optional snippet (not needed for the baseline) in `app/build.gradle.kts`:

```kotlin
tasks.named<Test>("test") {
    debugOptions {
        enabled.set(true)
        port.set(5007)
        server.set(true)
        suspend.set(true)
    }
}
```

`JavaDebugOptions` exposes Gradle `Property` getters (`enabled`/`port`/`server`/`suspend`), so Kotlin DSL uses `.set(...)`. The IDE then attaches to port 5007 of the Test process. **Never leave `debugOptions.enabled` true by default in CI**: tests will hang waiting for an IDE and time out. Multiple test forks can also conflict on the port; keep `maxParallelForks=1` for simple debugging sessions.

Source: [Gradle — Testing Java and JVM projects](https://docs.gradle.org/current/userguide/java_testing.html).

## 12. Debugging Gradle TestKit Functional Tests

A Gradle plugin should include functional tests using Gradle TestKit. When a test calls `GradleRunner.build()`, the Tooling API normally executes a **nested build in a separate process**. Therefore, running **Debug** on the JUnit test method **does not automatically** pause inside plugin code executed by that nested build.

Gradle provides:

- `GradleRunner.withDebug(true)`.
- System property `-Dorg.gradle.testkit.debug=true` on the JVM running `GradleRunner`.

TestKit snippet (**not a full runnable JUnit test class**; requires fixture, imports, and Gradle TestKit setup):

```java
BuildResult result = GradleRunner.create()
    .withProjectDir(testProjectDir)
    .withPluginClasspath()
    .withArguments(
        "diagnosticReport",
        "--no-build-cache",
        "--rerun-tasks"
    )
    .withDebug(true)
    .build();
```

`testProjectDir` must contain a **consumer build fixture** applying the plugin ID and configuring `debugInfo`. `withPluginClasspath()` supplies the plugin-under-test classpath provided by `java-gradle-plugin`. In the IDE, debugging the JUnit functional test in debug mode enables breakpoints inside build logic via TestKit's debug mechanism.

### 12.1. Checklist When the TestKit Debugger Fails to Hit

- Did you run **Debug** on the JUnit functional test rather than plain Run Test?
- Is `withDebug(true)` called on the exact `GradleRunner` instance?
- Does the consumer fixture apply the right plugin ID?
- Are plugin sources and compiled classpath matching versions?
- Did the nested build execute the task/report rather than skipping as `UP-TO-DATE`?
- Can the TestKit distribution be resolved from cache or Internet?
- Is the Gradle version in `withGradleVersion(...)` compatible with the plugin and JDK?
- Are multi-process/parallel tests attaching to the wrong process?
- Did you inspect TestKit output errors rather than only the JUnit wrapper?
- Does IDE Java source lookup point to `build-logic`?

**`withGradleVersion(...)` selects the Gradle distribution for the TestKit nested build**, not a different OS or JVM. If a bug occurs only on Windows, test on a Windows CI runner; TestKit on Linux alone cannot replace an OS matrix.

Source: [Gradle — Testing Build Logic with TestKit](https://docs.gradle.org/current/userguide/test_kit.html).

## 13. Debugging Gradle Kotlin DSL and Precompiled Script Plugins

`*.gradle.kts` files are Kotlin scripts compiled and evaluated by Gradle. IntelliJ supports setting breakpoints inside scripts when Gradle script debugging is supported; a Java plugin class is not strictly required.

Additional snippet for `app/build.gradle.kts`:

```kotlin
tasks.register("scriptGreeting") {
    // Breakpoint in configuration action.
    val text = providers.gradleProperty("message")
        .orElse("Hello from Kotlin DSL")

    doLast {
        // Breakpoint in execution action.
        logger.lifecycle(text.get())
    }
}
```

Run:

```bash
./gradlew :app:scriptGreeting \
  -Dorg.gradle.debug=true \
  --no-configuration-cache --rerun-tasks
```

The breakpoint in the `tasks.register` lambda hits only when the task is realized; the `doLast` breakpoint hits only when the task action runs. Do not run `help` and expect the `doLast` breakpoint to pause.

### 13.1. `buildSrc`, Included Builds, and Published Plugins

| Build Logic Source | Where Code Lives | What to Verify for Debugging |
| --- | --- | --- |
| `buildSrc` | `buildSrc/src/main/...` | Gradle builds/populates classpath automatically; IDE imported sources |
| Included `build-logic` | Separate build via `pluginManagement.includeBuild` | Plugin ID/implementation class and proper composite build import |
| Precompiled `*.gradle.kts` plugin | `src/main/kotlin/*.gradle.kts` | Matching Kotlin script compiled class and source lookup |
| Binary Java/Kotlin plugin | `Plugin<Project>` / task classes | Exact version match between source and bytecode/JAR |
| Published plugin | Maven / Plugin Portal artifact | Source JAR / attachment matching exact release version |

A breakpoint in plugin source version N will not pause if the build actually resolves compiled release N-1. Check Gradle resolution and IDE import before wiping caches randomly.

### 13.2. `ProjectBuilder` Tests Differ from `GradleRunner`

A unit test using `ProjectBuilder` executes the plugin model closer to regular JVM test code; Debug JUnit can pause directly in invoked plugin methods. A functional test using `GradleRunner` requires understanding TestKit nested-build mode (Section 12). Never use a simple unit test as proof that a plugin task action works properly in a real Gradle build.

## 14. When Plugins Use the Worker API, Breakpoints Can Live in Another JVM

`WorkerExecutor` provides isolation modes:

- `noIsolation()`: runs inside the Gradle process with shared context.
- `classLoaderIsolation()`: runs inside the Gradle process with an isolated classloader.
- `processIsolation()`: runs in a **separate worker JVM**.
- `Exec` and `JavaExec` also launch external/forked processes.

If the code to debug runs inside a **process-isolated `WorkAction`**, attaching a debugger to the Gradle Daemon will not debug the worker JVM. Configure debug JVM args on the worker fork and attach to the **worker process** on its own port per your Worker API / Gradle version. Do not pass `-Dorg.gradle.debug=true` expecting every child process to inherit JDWP.

### 14.1. Note on `JavaCompile`

`compileJava` may use a Java compiler toolchain or incremental compiler. An annotation processor runs inside the compiler context rather than the Java application JVM; debugging `Main.main` will not catch compile-phase annotation processor bugs. Check compiler invocation, toolchain, fork behavior, and corresponding plugin/compiler options.

**Do not equate:** Java toolchain picking JDK 17 ≠ the JVM running the Gradle Daemon being 17. Those choices can be independent.

## 15. Observing Providers Without Turning Debugging Into a Side Effect

Gradle `Provider`/`Property` defers value retrieval:

```java
task.getLabel().set(ext.getLabel());
```

This is proper wiring; the module can call `debugInfo { label.set("app-team") }` after the plugin is applied. If rewritten as:

```java
// Anti-pattern: reading too early.
String early = ext.getLabel().get();
task.getLabel().set(early);
```

the module may not have overridden the convention yet, so the task sees `app` instead of `app-team`. That is a logic bug, not a debugger quirk.

In IDE Evaluate Expression, avoid calling:

- `TaskProvider.get()` when the task doesn't need realization yet.
- `Configuration.resolve()` when dependency resolution isn't intended.
- `Files.writeString(...)`, external processes, or network calls.
- `Project.afterEvaluate(...)` mutations.
- `Provider.map(...)` with side effects (which should never be used anyway).

Prefer inspecting variables directly at the call site, reading Gradle `--info` logs, and placing breakpoints in `@TaskAction` where `Property.get()` is meaningful. If you add temporary diagnostic loggers, never print tokens or secrets, and remove instrumentation after fixing.

## 16. Troubleshooting Breakpoints That Do Not Hit

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Terminal hangs forever after `org.gradle.debug=true` | Daemon is suspended | Attach IDE to the right host/port |
| IDE reports `Connection refused` | JDWP not listening or wrong port | Check terminal/port, restart remote attach |
| Port 5005 already in use | Another JVM/debugger listening | `org.gradle.debug.port=5006` + update IDE |
| Breakpoint in `apply` does not hit | Plugin not applied or config cache reused | Check plugin ID, `--no-configuration-cache` |
| Task config breakpoint does not hit | Task not realized | Request exact task path |
| Task action breakpoint does not hit | Task up-to-date, cached, or skipped | `--no-build-cache --rerun-tasks` |
| Java `Main` breakpoint does not hit | Attached to Daemon while `Main` runs in forked app JVM | Debug the app process |
| JUnit breakpoint does not hit | Attached to Daemon instead of Test JVM | Use `--debug-jvm` |
| TestKit plugin breakpoint does not hit | Nested build runs in separate JVM | `GradleRunner.withDebug(true)` |
| Source lookup cannot find class | IDE hasn't imported included build | Reload Gradle, check source attachments |
| Unverified breakpoint | Source differs from compiled bytecode | Check class/JAR/`build-logic` version |
| Failure at plugin resolution | Plugin never loaded/applied | Check settings `pluginManagement` and descriptors |
| `@TaskAction` still misses while debugging | Task not in task graph | Check `:app:diagnosticReport`/`:app:check` |
| `--no-daemon` does not help | Single-use daemon may still spawn | Use proper Gradle Daemon JDWP |
| `--debug` prints logs yet IDE never pauses | JDWP not enabled | Use `-Dorg.gradle.debug=true` |
| CI hangs when using debugger | `suspend=true` with no IDE attached | Never leave debug enabled in CI |
| Windows remote debugger wrong host | IDE and terminal in different contexts | Check localhost / container port forwarding |
| TestGradle/IDE Gradle differs from CLI | Different Gradle JVM/Wrapper/toolchain | Compare `gradlew --version` and IDE Gradle settings |
| Stale task report remains after failed build | Failed before write; old file not deleted | Do not treat stale output as success |
| Debugger pauses in old code version | Stale compiled plugin output | Sync/rebuild included build, check classpath |

Port inspection:

```bash
lsof -nP -iTCP:5005 -sTCP:LISTEN
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 5005 -State Listen
```

No output from the port check may simply mean Gradle isn't listening yet. When remote debugging a container/VM, use secure tunneling/forwarding; never expose a debug port publicly.

## 17. CLI/IDE Differences: Reproduction Checklist

When the terminal passes yet the IDE fails:

1. Did the IDE open the proper root containing `settings.gradle.kts`?
2. Does Gradle import use the Wrapper or a custom distribution?
3. Does the IDE Gradle JVM differ from terminal `JAVA_HOME`?
4. Do `org.gradle.java.home` or Daemon JVM criteria override it?
5. Is IDE offline mode enabled with a missing JUnit cache?
6. Does the IDE inject init scripts or use different tool window settings?
7. Does the IDE enable Configuration Cache while the CLI disables it?
8. Is the IDE running JUnit via the IntelliJ runner or the Gradle runner?
9. Is `build-logic` synced with accurate source classpaths?
10. Are build script/plugin dependencies resolving different versions?
11. Is a stale Gradle Daemon running with different JVM args?
12. Are task names or working directories different?

Run the same command via the Gradle Wrapper CLI first for a baseline. If the CLI also fails, use `--stacktrace --info` and remote JDWP. If only the IDE fails, fix IDE settings before changing plugin code.

**Build Scan** can assist with task graph and environment diagnostics, provided organizational policy allows publishing data externally. Scans do not replace an interactive debugger when inspecting local variables.

## 18. Re-Running Without Debugging to Confirm the Fix

Once you understand the offending variable or function:

1. Restore `debugInfo { label.set("app-team") }`.
2. Remove temporary `org.gradle.debug`/`--debug-jvm` from run configurations.
3. Remove enabled `debugOptions` or unnecessary instrumentation scripts.
4. Run `./gradlew :app:check --stacktrace`.
5. Verify `app/build/reports/diagnostics/report.txt` contains `label=app-team`.
6. Re-run the same task without editing inputs and observe `UP-TO-DATE` when outputs/history remain valid.
7. If the plugin promises Configuration Cache support, run `:app:check --configuration-cache` twice and inspect the problems report.
8. If plugin APIs were fixed, add a unit or functional regression test.
9. Run tests on the organization's supported JDK/Gradle versions.
10. Review `git diff` to ensure no debug ports, disabled tests, hardcoded paths, or secrets are committed.

**Never disable caching or configuration checks permanently just because the debugger needed a code path to re-run.** Those are temporary diagnostic tools, not build logic architecture.

## 19. Self-Practice Exercises

### Exercise 1 — Three Breakpoints

Set B in `Plugin.apply`, C in the task registration lambda, and A in `@TaskAction`. Run `:app:help` and `:app:diagnosticReport` separately with configuration cache off; record which breakpoints hit and why.

### Exercise 2 — Blank Label Failure

Change `label.set("   ")`, launch the Daemon debugger, inspect before/after `trim()`, and verify `GradleException`. Restore a valid label.

### Exercise 3 — Omitting `--rerun-tasks`

Run the task once to generate the report, then re-run under the debugger without `--rerun-tasks` and explain why the action breakpoint may not hit. Retry with `--rerun-tasks`.

### Exercise 4 — Configuration Cache Reuse

Run `:app:diagnosticReport --configuration-cache` twice; on cache reuse, test a breakpoint in `apply()`. Re-run with `--no-configuration-cache` and compare.

### Exercise 5 — Debugging the JUnit JVM

Run `:app:test --tests example.app.MainTest --debug-jvm`, attach the IDE, and pause in `MainTest.java`. Explain why this is not the Gradle Daemon debugger.

### Exercise 6 — TestKit

Create a functional test with a consumer fixture; compare regular IDE Debug Test against `GradleRunner.withDebug(true)`. Inspect task outcomes and breakpoints.

### Exercise 7 — Port Conflicts

Move Gradle debug from 5005 to 5006 and update the IntelliJ remote configuration. Keep JDWP off public networks.

### Exercise 8 — Eager Evaluation

Experiment with replacing the Provider wiring with eager `ext.getLabel().get()` in a sandbox copy. Inspect values in `apply` and in the action; then restore `task.getLabel().set(ext.getLabel())`.

### Exercise 9 — Stale Plugin Classpath

Edit a message string in the plugin Java source, sync/rebuild the included build, and debug again. Verify the IDE pauses in the updated code and matches the right plugin ID.

### Exercise 10 — Debugging by Phase

Introduce one error in `settings.gradle.kts`, one in `Plugin.apply`, and one in `@TaskAction` (one at a time). Use `help`, `diagnosticReport`, and `--stacktrace` to classify each by phase before attaching a debugger.

## 20. Self-Check Questions

1. **In which JVM do Gradle Java plugins typically run?** The Gradle Daemon.
2. **Which flag enables the Daemon debugger?** `-Dorg.gradle.debug=true`.
3. **What is the default port?** 5005.
4. **Does the Daemon wait for the IDE by default when debugging is enabled?** Yes, `suspend` defaults to true.
5. **Does `--debug` enable JDWP?** No, only verbose logging.
6. **Why don't `apply` breakpoints hit on Configuration Cache reuse?** Configuration code is skipped.
7. **How do you temporarily disable Configuration Cache?** `--no-configuration-cache`.
8. **Why might `@TaskAction` not hit?** The task is `UP-TO-DATE`, `FROM-CACHE`, or `SKIPPED`.
9. **How do you force the task action to run for observation?** `--no-build-cache --rerun-tasks`.
10. **Does `tasks.register` always configure the task immediately?** No.
11. **What can calling `TaskProvider.get` at configuration time cause?** Eager task realization.
12. **How do you debug JUnit tests?** `--debug-jvm` or IDE Debug Test.
13. **Does the Daemon debugger automatically debug the test JVM?** No.
14. **Does a TestKit nested build share the JUnit JVM by default?** No.
15. **What is the TestKit debug API?** `withDebug(true)` / `org.gradle.testkit.debug=true`.
16. **Does Java toolchain 17 force the Daemon to run Java 17?** Not necessarily.
17. **Does `--no-daemon` guarantee running in the client JVM?** No.
18. **Why shouldn't you bind debug host `*` carelessly?** JDWP security exposure.
19. **If a plugin ID fails to resolve, will an `apply` breakpoint hit?** No.
20. **If the IDE reports "Source not found", what should you inspect?** Source attachments and compiled class/version mapping.
21. **Does `:app:test` run `diagnosticReport` automatically in the demo?** No; `:app:check` depends on `report`.
22. **Is the Daemon debugger enough for a Worker using `processIsolation`?** No, it has its own worker JVM.
23. **Is calling `resolve()` in Evaluate Expression harmless?** No; it can trigger side effects.
24. **Should you re-run with normal caches enabled after debugging?** Yes, to verify correctness and performance.
25. **What does a properly fixed bug require?** Reproduction, regression test, verified output, and a clean diff.

## 21. Acceptance Checklist

- [ ] Correctly classified initialization, configuration, or execution failure.
- [ ] Identified Gradle Wrapper version, Gradle JVM, and application/test JVM.
- [ ] IDE properly imported root and included `build-logic` sources.
- [ ] Breakpoint placed against the real compiled class/version.
- [ ] Ran the proper task path `:app:diagnosticReport`.
- [ ] Distinguished `Plugin.apply`, lazy task config, and `@TaskAction`.
- [ ] Used `org.gradle.debug=true` rather than confusing it with `--debug`.
- [ ] IDE attached to the proper `localhost:5005` or configured port.
- [ ] Did not expose the debugger to a public network.
- [ ] Debugged config phase with `--no-configuration-cache` where needed.
- [ ] Debugged action phase with `--no-build-cache --rerun-tasks` where needed.
- [ ] Did not disable task checks or quality gates just to hit a breakpoint.
- [ ] Avoided calling `Provider`/`TaskProvider` methods with side effects unnecessarily.
- [ ] Used `--debug-jvm` for the forked test JVM, not the plugin JVM.
- [ ] Used TestKit `withDebug(true)` when debugging nested functional builds.
- [ ] Recognized Worker API `processIsolation` runs in a separate JVM.
- [ ] Checked source mapping and stale classpaths when breakpoints are unverified.
- [ ] Verified the blank-label negative test and `GradleException` message.
- [ ] Verified exact output `label=app-team` in the report.
- [ ] Restored invalid labels and removed temporary debug flags.
- [ ] Did not commit JDWP suspend port settings in Gradle project properties.
- [ ] Ran standard Gradle verification and checked for regressions.
- [ ] Verified Configuration Cache compatibility if required by the project.
- [ ] Added a regression test for the discovered bug.

## 22. Key Takeaways

- **Gradle build logic normally runs inside the Gradle Daemon**, not the Java application or JUnit JVM.
- **`-Dorg.gradle.debug=true` + Remote Attach `localhost:5005`** is the primary, IDE-independent approach.
- **`--debug` is only a log level**; `--debug-jvm` targets test/application forks.
- **`Plugin.apply` belongs to configuration**, while **`@TaskAction` belongs to execution** and can be skipped by Gradle.
- **`TaskProvider`/`Provider` are lazy**: avoid altering behavior with premature `get()` calls just to observe values.
- **Configuration cache, up-to-date checks, and build cache** can all explain why a breakpoint fails to hit.
- **TestKit `withDebug(true)`** handles nested Gradle builds running outside the test JVM.
- **When tasks fork processes or workers**, debug the specific child JVM; the Daemon debugger does not follow automatically.
- **Keep JDWP local and disable it after debugging**; CI should never suspend waiting for an IDE.
- **Close out by verifying outputs and regression tests**, not merely observing the debugger pause.

## Official Documentation

- [Gradle — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html): debugging build logic with `org.gradle.debug`, port 5005, logs.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `org.gradle.debug.host`, `port`, `suspend`, `server`.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): debug/Daemon JVM properties.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): client/daemon JVM and single-use daemons.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, and execution.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `TaskProvider`, `named`, realization.
- [Gradle — Developing Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): binary plugins and Gradle API.
- [Gradle — Java Gradle Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): `java-gradle-plugin` and descriptors.
- [Gradle — Testing Build Logic with TestKit](https://docs.gradle.org/current/userguide/test_kit.html): `GradleRunner.withDebug(true)`.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `--debug-jvm`, `Test.debugOptions`.
- [Gradle — Worker API](https://docs.gradle.org/current/userguide/worker_api.html): process/classloader/no-isolation.
- [Gradle — JavaDebugOptions API](https://docs.gradle.org/current/javadoc/org/gradle/process/JavaDebugOptions.html): typed debug options for forked JVMs.
- [IntelliJ IDEA — Gradle Tasks](https://www.jetbrains.com/help/idea/work-with-gradle-tasks.html): Gradle script/run/debug features.
- [IntelliJ IDEA — Run/Debug Gradle Configuration](https://www.jetbrains.com/help/idea/run-debug-gradle.html): IDE run/debug settings.
- [IntelliJ IDEA — Gradle Integration](https://www.jetbrains.com/help/idea/gradle.html): Gradle JVM and Wrapper settings.