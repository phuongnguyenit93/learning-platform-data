# Injecting Services and Using ExecOperations and FileSystemOperations in Gradle Custom Tasks

## 1. Objectives

A custom Gradle task sometimes needs to run an external program, invoke a Java main class, copy files, synchronize directories, or clean up temporary files. Gradle provides two **public services** designed for that work:

- `ExecOperations` (`org.gradle.process.ExecOperations`): runs external processes via `exec { ... }` or Java processes via `javaexec { ... }`.
- `FileSystemOperations` (`org.gradle.api.file.FileSystemOperations`): performs file operations via `copy { ... }`, `sync { ... }`, `delete { ... }`, and `CopySpec`s.

With **service injection**, Gradle supplies required services via `@Inject`. The task receives **data** through `Property<T>`, `DirectoryProperty`, `RegularFileProperty`, and `ConfigurableFileCollection`, and uses the services inside `@TaskAction`. This structure establishes a clear boundary between configuration and execution, avoids accessing `Project` inside task actions, and supports the Configuration Cache better.

This lesson belongs to the **Custom Tasks** group of **Gradle Build Tool**, using **Groovy DSL** (`build.gradle`) and Java 17 examples. Use your project's Gradle Wrapper: `./gradlew` on Linux/macOS or `.\gradlew.bat` in Windows PowerShell. The Java/JDK running Gradle and the Java 17 toolchain must be compatible with the project's Gradle version.

After this lesson, you will be able to:

1. Explain why a service differs from task inputs/outputs.
2. Create an abstract task with constructor or getter injection.
3. Call `ExecOperations.exec` or `javaexec` with appropriate executables, args, classpath, stdout/stderr, and exit code handling.
4. Use `FileSystemOperations.copy`, `sync`, and `delete` safely, specifically avoiding accidentally deleting files in destinations.
5. Model inputs/outputs so Gradle can evaluate `UP-TO-DATE` and support the Configuration Cache.
6. Run examples yourself, inspect outputs, fix errors, and choose between built-in tasks and custom tasks.

## 2. What is service injection?

In Gradle, a task has two distinct categories of dependencies.

| Category | Examples | How to declare |
| --- | --- | --- |
| **Input/output data** | source file, target directory, String option, Java classpath | Managed properties and annotations `@Input`, `@InputDirectory`, `@OutputDirectory`, `@Classpath`... |
| **Execution capabilities** | `ExecOperations`, `FileSystemOperations`, `ProviderFactory` | Inject using `@Inject` on constructor or getter |

Services **are not data to fingerprint**. Do not place `@Input` on an `ExecOperations` getter, and never manually serialize services into caches. Data must be known to Gradle to decide **when** a task must run; services provide APIs to perform work **when the task runs**.

Typical flow:

~~~text
tasks.register('myTask', MyTaskType)
                |
                v
        TaskProvider<MyTaskType>
                |
    task realized by Gradle when needed
                |
                +--> inject @Inject services
                +--> configure task Properties
                |
                v
   Gradle resolves inputs/outputs/task graph
                |
                v
              EXECUTION
                |
                v
            @TaskAction
                |
                +--> ExecOperations.exec/javaexec
                +--> FileSystemOperations.copy/sync/delete
                |
                v
        Results, logs, and task status
~~~

**`tasks.register(...)` returns `TaskProvider<T>`**, a reference to a task that can be created/configured on demand. Do not call `tasks.register(...).get()` at the top level merely to obtain a Task instance when a Provider suffices. For task dependencies, `dependsOn(taskProvider)` is enough; Gradle resolves the relationship without forcing early realization. This is **task configuration avoidance**, independent of service injection.

**An injected service does not automatically make a task cacheable.** You still need complete inputs/outputs and deterministic behavior for Gradle to evaluate up-to-date checks or the Build Cache. If a task only prints to stdout, it may run every time it is requested even if a String input is declared.

## 3. Why not call `project.exec` or `project.copy` inside a task action?

Legacy code might look like:

~~~groovy
tasks.register('copyOldWay') {
    doLast {
        // Anti-pattern: depends on Project when task runs.
        project.copy {
            from 'assets'
            into "$buildDir/copied"
        }
    }
}
~~~

There are multiple problems:

- The action accesses `Project` during the **execution phase**, violating Configuration Cache requirements.
- Task inputs and outputs are not clearly described via annotations/properties.
- Dynamic path variables and data sources can depend on mutable build script state.
- Someone running `help` should not produce outputs; if the copy call accidentally sat outside `doLast`, it would even execute during configuration.

The solution for custom tasks is **declaring data during configuration and executing via injected services inside `@TaskAction`**. If you simply need to copy files or run a single command, built-in `Copy`, `Sync`, `Exec`, `JavaExec`, or `Delete` tasks can be shorter and clearer than a custom task.

## 4. Two styles of `@Inject`: constructor and abstract getter

Services are supplied by Gradle **when Gradle instantiates the task** via `tasks.register`/plugins. Never instantiate tasks with `new TaskType()`.

### 4.1. Constructor injection

~~~groovy
import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.tasks.TaskAction
import org.gradle.process.ExecOperations

abstract class ShowJavaVersion extends DefaultTask {
    private final ExecOperations execOps

    @Inject
    ShowJavaVersion(ExecOperations execOps) {
        this.execOps = execOps
    }

    @TaskAction
    void showVersion() {
        execOps.exec { spec ->
            spec.commandLine('java', '-version')
        }
    }
}

tasks.register('showJavaVersion', ShowJavaVersion)
~~~

This is a **complete build script snippet demonstrating the task**, requiring the `java` executable on `PATH`. Running `./gradlew showJavaVersion` executes `java -version` **when the task runs**; the output version depends on the local JDK, and Java prints version output to stderr, so there is no fixed stdout to copy verbatim. If `java` is missing from `PATH` even when `JAVA_HOME` is set, the example can fail; for reliability, use Java toolchains and `JavaLauncher.executablePath`.

### 4.2. Abstract getter injection

~~~groovy
import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.file.FileSystemOperations
import org.gradle.api.tasks.TaskAction

abstract class CopySample extends DefaultTask {
    @Inject
    abstract FileSystemOperations getFileSystemOperations()

    @TaskAction
    void copyFiles() {
        fileSystemOperations.copy { spec ->
            spec.from('assets')
            spec.into('build/sample-copy')
        }
    }
}

tasks.register('copySample', CopySample)
~~~

Gradle generates the abstract getter implementation and returns the service. This snippet assumes an `assets` directory exists; it only demonstrates injection and **does not yet declare `@InputDirectory`/`@OutputDirectory`**, so it is not a final template for production tasks.

One task can inject **both services**:

~~~groovy
// Excerpt inside an abstract custom task:
@Inject
abstract ExecOperations getExecOperations()

@Inject
abstract FileSystemOperations getFileSystemOperations()
~~~

These are **two getters** inside a Gradle-managed class. Injected getters represent APIs/capabilities, not task inputs or outputs.

## 5. ExecOperations.exec: running external commands

`ExecOperations.exec(Action<ExecSpec>)` executes an executable with arguments. `ExecSpec` provides key options:

| API | Meaning |
| --- | --- |
| `commandLine('git', '--version')` | Selects executable and arguments |
| `executable = 'git'`, `args('status')` | Declares executable and arguments separately |
| `workingDir = directory` | Working directory of child process |
| `environment('KEY', 'value')` | Sets/overrides process environment variables |
| `standardOutput = outputStream` | Destination stream for stdout |
| `errorOutput = errorStream` | Destination stream for stderr |
| `standardInput = inputStream` | Input stream fed into process |
| `ignoreExitValue = true` | Does not automatically fail on non-zero exit code; must inspect result manually |

The method returns `ExecResult` to inspect exit value and verify success. By default, Gradle treats non-zero exit codes as failures. If ignored via `ignoreExitValue`, the task must explicitly handle exit codes.

Optional example requiring Git:

~~~groovy
import java.io.ByteArrayOutputStream
import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.tasks.TaskAction
import org.gradle.process.ExecOperations

abstract class CheckGitVersion extends DefaultTask {
    @Inject
    abstract ExecOperations getExecOperations()

    @TaskAction
    void check() {
        def out = new ByteArrayOutputStream()

        def result = execOperations.exec { spec ->
            spec.commandLine('git', '--version')
            spec.standardOutput = out
            spec.ignoreExitValue = true
        }

        if (result.exitValue != 0) {
            throw new GradleException(
                'git failed: exit=' + result.exitValue)
        }
        logger.lifecycle('tool=' + out.toString('UTF-8').trim())
    }
}

tasks.register('checkGitVersion', CheckGitVersion)
~~~

If Git is on `PATH`, logs contain a line like `tool=git version ...`. Exact versions vary by environment; do not assert a specific stdout version number. If the OS **cannot start the executable**, it may throw an exception before returning an `ExecResult`.

**Do not assume Gradle invokes a shell automatically.** `commandLine('echo hello && date')` does not interpret `&&` as a shell script. Pass executable/arguments as separate elements. Only invoke `sh -c` or `cmd /c` when shell semantics are genuinely needed and quoting, portability, and untrusted input handling are addressed. In particular, never concatenate user-supplied content into shell commands.

## 6. ExecOperations.javaexec: running Java processes

`ExecOperations.javaexec(Action<JavaExecSpec>)` is used when a process needs to execute a Java main class. Parameter groups include:

- `classpath`: paths to classes/JARs needed to load the main class and dependencies.
- `mainClass`: fully qualified class name including package.
- `args`: arguments to `public static void main(String[] args)`.
- `jvmArgs`: JVM flags such as `-Xmx256m`, `--add-opens`.
- `systemProperty`: Java `-Dkey=value` inside the child JVM.
- `environment`: environment variables of the child process.
- `executable`: path to the Java executable used to launch.
- `standardOutput`/`errorOutput`: output and error streams.

Do not confuse `args('hello')` (application arguments) with `jvmArgs('-Xmx256m')` (JVM options). Also do not confuse `-Pperson=Lan` (Gradle project property) with a Java system property; the child program receives it only when the task **explicitly passes** it.

`ExecOperations.javaexec` is useful for custom tasks that must **orchestrate a Java process within a broader workflow**. If you only need to run a single main class, the built-in `JavaExec` task is usually simpler and already exposes APIs for these options.

### Java toolchains and the build JVM

A project may declare a Java 17 toolchain:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

However, a process launched by a custom task via `ExecOperations` does not automatically adopt the project's Java toolchain merely because the Java plugin is applied. If a specific JDK is required, **wire a `JavaLauncher` into a task property** and use its executable path. The Gradle Daemon JVM, the Java launcher running the child process, and the compilation JDK are related choices that can differ.

## 7. Complete demo: ExecOperations.javaexec + Java 17

Standalone example using **Groovy DSL**, built-in Java plugin, no external libraries. The project must have a valid Gradle Wrapper and JDK 17 detected by Gradle or supplied via a suitable toolchain resolver.

### 7.1. Project structure

~~~text
exec-service-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── Greeter.java
~~~

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'exec-service-demo'
~~~

### 7.3. `src/main/java/demo/Greeter.java`

~~~java
package demo;

public final class Greeter {
    private Greeter() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "stranger" : args[0];
        System.out.println("child.hello=" + name);
    }
}
~~~

This is a standalone Java program compilable on Java 17. You can test it directly with JDK 17:

~~~bash
javac -d out src/main/java/demo/Greeter.java
java -cp out demo.Greeter Minh
~~~

Verbatim stdout:

~~~text
child.hello=Minh
~~~

`Greeter.java` must match public class `Greeter` and reside in the `demo` package directory.

### 7.4. Complete `build.gradle`

~~~groovy
import javax.inject.Inject

import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Classpath
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.Nested
import org.gradle.api.tasks.TaskAction
import org.gradle.jvm.toolchain.JavaLanguageVersion
import org.gradle.jvm.toolchain.JavaLauncher
import org.gradle.process.ExecOperations

plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

abstract class RunGreeter extends DefaultTask {
    @Input
    abstract Property<String> getPerson()

    @Classpath
    abstract ConfigurableFileCollection getProgramClasspath()

    @Nested
    abstract Property<JavaLauncher> getLauncher()

    @Inject
    abstract ExecOperations getExecOperations()

    @TaskAction
    void runChild() {
        String name = person.get()
        String javaExe = launcher.get().executablePath.asFile.absolutePath

        execOperations.javaexec { spec ->
            spec.executable = javaExe
            spec.classpath = programClasspath
            spec.mainClass.set('demo.Greeter')
            spec.args(name)
        }
    }
}

tasks.register('runGreeter', RunGreeter) {
    group = 'verification'
    description = 'Runs demo.Greeter through ExecOperations.'

    person.convention(
        providers.gradleProperty('person').orElse('Gradle')
    )

    programClasspath.from(sourceSets.main.runtimeClasspath)

    launcher.set(javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    })
}
~~~

**Explanation:**

1. `tasks.register('runGreeter', RunGreeter)` returns `TaskProvider<RunGreeter>`; Gradle can defer task realization.
2. `@Inject abstract ExecOperations` injects the service via getter, without declaring it as a task input.
3. `@Input Property<String> person` receives the default value or `-Pperson=...` through a Provider, avoiding eager reading during configuration.
4. `@Classpath ConfigurableFileCollection` connects to `sourceSets.main.runtimeClasspath`; the Java plugin provides compiled outputs as needed.
5. `@Nested Property<JavaLauncher>` points to the Java 17 toolchain and informs Gradle about the launcher details tied to the task.
6. `@TaskAction` reads only **the task's own properties**, obtains the executable from the launcher, and uses the `javaexec` service. It never needs `project` at execution time.
7. `spec.mainClass.set('demo.Greeter')` selects the main class, and `spec.args(name)` passes `name` into `args[0]` in Java.

### 7.5. Run commands and stdout

Linux/macOS:

~~~bash
./gradlew -q runGreeter
./gradlew -q runGreeter -Pperson=Lan
~~~

Stdout printed by `Greeter` for the first command:

~~~text
child.hello=Gradle
~~~

For the second command:

~~~text
child.hello=Lan
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q runGreeter
.\gradlew.bat -q runGreeter -Pperson=Lan
~~~

These lines are **output from the Java program**, excluding any messages Gradle, the JDK, or plugins might emit. The task only prints to the console and **declares no output files**, so it has no artifacts to store in the Build Cache.

Verify task creation/configuration and Configuration Cache:

~~~bash
./gradlew runGreeter --info
./gradlew runGreeter --configuration-cache
./gradlew runGreeter --configuration-cache
~~~

Do not expect every invocation to produce identical logs. A configuration model cache hit differs from a task `UP-TO-DATE` status; one successful run does not prove every plugin/task in a build is compatible.

## 8. FileSystemOperations: copy, sync, delete

Following the same injection pattern, `FileSystemOperations` provides file and directory operations.

| Method | Primary behavior | Notes |
| --- | --- | --- |
| `copy { from(...); into(...) }` | Copies source files to destination | Does not automatically delete extra files absent from source |
| `sync { from(...); into(...) }` | Synchronizes destination directory with source files | Can **delete extra files in destination**; only use task-owned destinations |
| `delete { delete(...) }` | Deletes specified files/directories | Can destroy real data if wrong path is chosen |
| `copySpec { ... }` | Creates a reusable copy configuration | Creating a CopySpec does not execute a copy |

These operations **perform work immediately when invoked**, so for regular custom tasks call them inside `@TaskAction` or worker actions, never directly at the top level of `build.gradle`. `@Inject` only determines how the service is obtained; it does not make calls lazy.

### How copy and sync differ when extra files exist

Suppose source `assets` contains `note.txt`, while destination `build/mirror` contains both `note.txt` and `orphan.txt`.

~~~groovy
// Excerpt inside @TaskAction of a task injecting FileSystemOperations:
fileSystemOperations.copy { spec ->
    spec.from(sourceDirectory.get().asFile)
    spec.into(destinationDirectory.get().asFile)
}
~~~

`copy` updates/transfers files from source to destination; it does not aim to remove `orphan.txt`. However:

~~~groovy
// Excerpt inside @TaskAction of a task injecting FileSystemOperations:
fileSystemOperations.sync { spec ->
    spec.from(sourceDirectory.get().asFile)
    spec.into(destinationDirectory.get().asFile)
}
~~~

`sync` is designed to make the destination mirror the source, so `orphan.txt` can be deleted. That is expected API behavior, not a bug. Therefore destinations should be dedicated directories under `layout.buildDirectory`, never the repository root or home directory.

For file deletion, an example inside a task action with a `temporaryDirectory` property:

~~~groovy
fileSystemOperations.delete { spec ->
    spec.delete(temporaryDirectory.get().asFile)
}
~~~

If you simply need to delete a directory, the built-in `Delete` task is usually sufficient:

~~~groovy
tasks.register('deleteMirroredAssets', Delete) {
    delete(layout.buildDirectory.dir('mirrored-assets'))
}
~~~

This task deletes **demo outputs under the build directory**, running only when invoked. Do not move file deletion logic into configuration.

## 9. Complete demo: FileSystemOperations.sync with inputs/outputs

This example is **independent of the Java demo in section 7**. It syncs `assets` to `build/mirrored-assets` and uses input/output annotations so Gradle tracks changes.

### 9.1. Structure

~~~text
files-service-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── assets/
    └── note.txt
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'files-service-demo'
~~~

`assets/note.txt`, saved as a single line with a trailing newline:

~~~text
Xin chào từ assets
~~~

### 9.2. `build.gradle`

~~~groovy
import javax.inject.Inject

import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.FileSystemOperations
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class MirrorAssets extends DefaultTask {
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getSourceDirectory()

    @OutputDirectory
    abstract DirectoryProperty getDestinationDirectory()

    @Inject
    abstract FileSystemOperations getFileSystemOperations()

    @TaskAction
    void mirror() {
        fileSystemOperations.sync { spec ->
            spec.from(sourceDirectory.get().asFile)
            spec.into(destinationDirectory.get().asFile)
        }
    }
}

tasks.register('mirrorAssets', MirrorAssets) {
    group = 'verification'
    description = 'Sync task-owned asset directory.'

    sourceDirectory.set(layout.projectDirectory.dir('assets'))
    destinationDirectory.set(
        layout.buildDirectory.dir('mirrored-assets')
    )
}
~~~

**Why are inputs/outputs declared this way?**

- `@InputDirectory` tells Gradle which file source the task reads; `@PathSensitive(PathSensitivity.RELATIVE)` describes how input file paths are evaluated.
- `@OutputDirectory` tells Gradle the task owns the **entire destination directory**, where files are added/removed during sync.
- `DirectoryProperty` wires locations from `ProjectLayout` during configuration while the task action resolves properties only when needed.
- `@Inject FileSystemOperations` provides sync capability without forcing the task action to reference `Project`.
- `tasks.register` ensures the task is realized only when requested or needed by the task graph.
- Inside `@TaskAction`, the service performs sync. If the task is skipped as `UP-TO-DATE`, the action is not invoked.

The `assets` directory must exist because `@InputDirectory` is a required input. If missing, Gradle reports a validation error rather than silently substituting a fake source.

### 9.3. Running and verifying

Linux/macOS:

~~~bash
./gradlew mirrorAssets
cat build/mirrored-assets/note.txt
./gradlew mirrorAssets
~~~

Output file content:

~~~text
Xin chào từ assets
~~~

If inputs/outputs have not changed, the second invocation usually reports the task `UP-TO-DATE`. That comes from input/output tracking; it differs from the Configuration Cache and Build Cache.

On Windows PowerShell:

~~~powershell
.\gradlew.bat mirrorAssets
Get-Content build\mirrored-assets\note.txt
~~~

To observe `sync` removing extra files, **only inside the demo destination** create `build/mirrored-assets/orphan.txt` and rerun. The task runs because the output directory changed; `sync` deletes `orphan.txt` because it is absent from source. Never test this on destinations containing important data.

Run with Configuration Cache:

~~~bash
./gradlew mirrorAssets --configuration-cache
./gradlew mirrorAssets --configuration-cache
~~~

Gradle can store and then reuse configuration when configuration inputs stay unchanged and no issues occur. Check Gradle's messages to confirm. `@Inject` helps a task use services cleanly, yet does not guarantee every other plugin is Configuration Cache compatible.

## 10. Task relationships, inputs/outputs, and caching

### TaskProvider and dependencies

If `prepareAssets` simply needs `mirrorAssets` to run beforehand:

~~~groovy
tasks.register('prepareAssets') {
    dependsOn(tasks.named('mirrorAssets'))
}
~~~

`tasks.named('mirrorAssets')` returns a `TaskProvider`, letting Gradle establish dependencies without calling `get()` to force early realization. `prepareAssets` is a lifecycle task without actions. For consumers actually reading `mirrorAssets` outputs, wire the **output Provider** into the consumer's input so Gradle infers data dependencies.

### Inputs/outputs are not decorative

When using external tools or `FileSystemOperations`:

- `@Input` for options like target environment or arguments affecting results.
- `@InputFile`, `@InputDirectory`, `@InputFiles` for files read.
- `@Classpath` for runtime/compiler classpaths when Java processes depend on them.
- `@OutputFile` or `@OutputDirectory` for generated data.
- `@Nested` for sub-models like `JavaLauncher` when needed.
- `@PathSensitive` for how file paths are fingerprinted.

The goal is for Gradle to know **how inputs change outputs**. Service injection does not declare this for you.

If an external tool produces outputs, consider declaring the tool's version/path as an input because switching tools can alter outputs even for identical source files. Undeclared side effects outside declared outputs invalidate up-to-date checks/caching. Do not mark `@CacheableTask` unless certain the task is deterministic, outputs are fully declared, and results are reusable.

### Three distinct mechanisms

| Mechanism | What does it optimize? |
| --- | --- |
| **Task configuration avoidance** | Skips realizing/configuring unnecessary tasks |
| **Configuration Cache** | Stores/restores configuration state to skip reconfiguring |
| **Up-to-date checking / Build Cache** | Decides whether a task must run, or reuses stored results based on inputs/outputs |

A Configuration Cache hit **does not** mean `runGreeter` is skipped; a console-printing task has no declared output files. Conversely, `mirrorAssets` can be `UP-TO-DATE` while still running configuration if Configuration Cache is disabled.

## 11. Executing at the right time

Calls to `execOperations.exec`, `execOperations.javaexec`, `fileSystemOperations.copy`, `sync`, and `delete` **do work when invoked**. Calling them at the top level of a build script, inside a task configuration action, or during plugin `apply` executes them at **configuration time**, even when running `./gradlew help`.

Specifically, modern Gradle warns against or disallows running external processes during configuration via `ProcessBuilder`, `Runtime.exec`, Groovy `execute()`, or `ExecOperations.exec` with the Configuration Cache. If you genuinely need to **read process output as a configuration input**, consider `providers.exec { ... }.standardOutput.asText` or an appropriate `ValueSource`; that is a different problem from **running a task with side effects**.

Never move deployments, file deletions, artifact publishing, or mutating API calls into Provider transformers. Those must belong to explicit tasks/operations with clear execution authority, inputs/outputs, and failure behavior.

## 12. Security and portability

`ExecOperations` executes binaries with the privileges of the Gradle process:

1. Never concatenate untrusted input into shell commands; use argument lists.
2. Never print secrets/tokens/passwords to logs or expose them in command-line args visible in process listings when safer alternatives exist.
3. Do not assume `git`, `bash`, or `cmd.exe` exist on every runner; select executables per OS or define valid toolchains.
4. If a process requires environment variables, declare only needed ones explicitly; avoid blindly overwriting the entire environment.
5. Handle tool timeouts and exit codes properly. `ignoreExitValue=true` cannot recover from a missing executable.
6. When outputs must be reproducible, pin tool versions and manage dependencies on environment/time/network.

`FileSystemOperations.sync/delete` can destroy data:

1. Use dedicated task-owned destinations, preferring paths under `layout.buildDirectory`.
2. Never sync into the repository root, home directory, shared folders, or directories owned by other tasks.
3. For empty sources, check the exact sync behavior of your Gradle version/operation; never rely on vague assumptions about deletions.
4. For user-supplied paths, validate directory boundaries and permissions before running destructive operations.
5. If certain files must remain in the destination, use `SyncSpec` preserve mechanisms when appropriate or redesign the output layout.

## 13. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Could not start process ...` | Missing executable, wrong `PATH`, permissions, or working dir | Check OS/JDK/tool path and execution permissions |
| Process exits non-zero | Tool failed; Gradle fails by default | Inspect stderr/command args; only ignore exit code with explicit handling |
| `&&` or pipe fails to execute | `exec` does not invoke a shell automatically | Pass executable and args separately; use a controlled shell only if necessary |
| Child JVM uses wrong Java version | `JavaLauncher` not wired for custom `javaexec` | Use toolchains and `launcher.executablePath` |
| `ClassNotFoundException` | Wrong `mainClass` or runtime classpath missing outputs | Verify package/classpath and compile dependencies |
| `-Pperson` never reaches Java app | Gradle project property does not automatically become Java args | Wire Provider into `@Input Property` and pass via `spec.args` |
| `project.copy` triggers Configuration Cache problem | Accessing Project during task execution | Inject `FileSystemOperations` and use task properties |
| `project.exec` triggers Configuration Cache problem | Accessing Project during task execution | Inject `ExecOperations`; move process execution into `@TaskAction` |
| Extra files in destination remain | `copy` does not delete stale files | Use `sync` only when destination is task-owned |
| Important files deleted | Used `sync` or `delete` with wrong path | Restrict output scope, verify paths/permissions before running |
| Task runs despite unchanged inputs | Missing output declarations or modified outputs | Add proper `@OutputFile`/`@OutputDirectory` |
| Build writes files even when running `help` | Side effect placed in configuration | Move into task action |
| Task cannot find source files | `@InputDirectory` mispointed or upstream task hasn't created files | Check source, dependencies, and provider wiring |
| Log lacks expected stdout | Tool writes to stderr or stream was redirected | Check `standardOutput`, `errorOutput`, encoding |
| Output differs on CI | Tool version, OS, JVM, or environment differs | Pin versions, pass explicit flags/paths, verify inputs |

When diagnosing, verify **whether the task actually ran**, then inspect executable/JDK, classpath, args, workingDir, environment, stdout/stderr, exit code, and inputs/outputs in turn. An external process failing does not mean service injection failed.

## 14. Practice exercises

### Exercise A: comparing the two injection styles

Replace the abstract getter `@Inject ExecOperations` in `RunGreeter` with constructor injection:

~~~groovy
private final ExecOperations execOps

@Inject
RunGreeter(ExecOperations execOps) {
    this.execOps = execOps
}
~~~

Then use `execOps.javaexec { ... }` inside the task action. This is a **snippet replacing the getter**; do not paste both simultaneously without updating call sites. Both approaches receive the Gradle-supplied service.

### Exercise B: distinguishing copy and sync

In the file demo project, create an extra file under `build/mirrored-assets` and run `mirrorAssets`. Observe `sync` removing the file missing from source. Next, in a **copy of the demo**, swap `sync` for `copy` using a separate test destination to see extra files remain untouched.

### Exercise C: passing configuration from Gradle into a Java process

Run:

~~~bash
./gradlew -q runGreeter -Pperson=Hoa
~~~

Stdout from `Greeter`:

~~~text
child.hello=Hoa
~~~

Explain the path: Gradle property `-Pperson` → Provider → task's `@Input Property<String>` → `spec.args(name)` → Java main's `args[0]`.

### Exercise D: separating JVM args from app args

Inside `execOperations.javaexec`, add:

~~~groovy
spec.jvmArgs('-Xmx128m')
spec.systemProperty('demo.mode', 'training')
~~~

This is an **additional snippet** inside the `javaexec` closure. `-Xmx128m` caps the child JVM heap, while `-Ddemo.mode=training` is read via `System.getProperty("demo.mode")`. Do not pass `-Xmx128m` via `spec.args` expecting JVM heap size to change.

### Exercise E: Configuration Cache, task graph, and outputs

Run inside each demo's respective project root:

~~~bash
./gradlew runGreeter --configuration-cache
./gradlew runGreeter --configuration-cache
~~~

And in the file demo project:

~~~bash
./gradlew mirrorAssets --configuration-cache
./gradlew mirrorAssets --configuration-cache
~~~

Observe logs for Configuration Cache creation/reuse, Java app output, and `UP-TO-DATE` status of the file task. Remember these are **two independent projects**, not four commands runnable inside one incomplete project.

### Exercise F: choosing built-in tasks vs custom tasks

For a requirement to simply "copy assets from A to B", try built-in `Copy` or `Sync`. For a requirement to "read metadata, run a Java tool, inspect exit code, transform outputs, and process files across multiple steps", a custom task with service injection and typed inputs may fit better. Choose architecture based on testable behavior, not API count.

## 15. Checklist when reviewing custom tasks

1. Is the task created by Gradle via `tasks.register`/plugins, returning `TaskProvider` without premature `.get()`?
2. Is `@Inject` placed on constructors or abstract getters for public services within supported scopes?
3. Do values used by the task have proper `@Input`, `@InputDirectory`, `@Classpath`, `@Nested`, and do outputs have `@OutputFile`/`@OutputDirectory`?
4. Does `@TaskAction` avoid accessing `Project`/`Gradle`/`Settings`? If accessed, wire via properties instead.
5. Do external processes, copy, sync, and delete run during execution rather than configuration?
6. Are tool command, JVM version, args, workingDir, environment, stdout/stderr, and exit behavior deterministic?
7. Are `sync`/`delete` destinations task-owned and safe to mutate or delete?
8. Are tool versions and inputs affecting outputs declared so builds are reproducible?
9. Is Build Cache output needed; if so, have outputs and determinism been designed properly?
10. Has `--configuration-cache` been run at least twice and any problem reports addressed?

## 16. Key takeaways

- `@Inject` allows Gradle to supply services to a task; injected getters/constructors **differ from task inputs**.
- `ExecOperations.exec` runs external commands; `ExecOperations.javaexec` runs Java processes and does not automatically apply the Java toolchain unless you pass the appropriate launcher/executable.
- `FileSystemOperations.copy` copies files, `sync` synchronizes and may delete extra files, and `delete` removes specified targets. Only mutate destinations you own.
- `@TaskAction` is where work happens; configuration wires `Property`/file locations/task dependencies.
- `tasks.register` returns `TaskProvider` and supports configuration avoidance; never force `get()` when only a task reference is needed.
- Injecting services does not automatically make a task up-to-date, cacheable, or completely Configuration Cache compatible; input/output metadata and proper behavior determine that.
- Use built-in `Copy`/`Sync`/`Exec`/`JavaExec`/`Delete` when sufficient; write custom tasks when custom workflows or validation are required.

## Official References

- [Gradle User Manual — Services and Service Injection](https://docs.gradle.org/current/userguide/service_injection.html): `@Inject` mechanism, public services, and Groovy examples.
- [Gradle API — ExecOperations](https://docs.gradle.org/current/javadoc/org/gradle/process/ExecOperations.html): `exec`, `javaexec`, and process results.
- [Gradle API — FileSystemOperations](https://docs.gradle.org/current/javadoc/org/gradle/api/file/FileSystemOperations.html): `copy`, `sync`, `delete`.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): Project access during execution, processes during configuration, and service injection.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `DefaultTask`, task actions, input/output annotations.
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): `TaskProvider`, `tasks.register`, and on-demand execution.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Copy`/`Sync` and file paths.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): JavaLauncher and selecting JDKs.