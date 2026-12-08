# Configuring JavaExec, Exec, and External Tools in Gradle

A Java build does more than compile `.java` into `.class`. A project may need to run a Java program to validate data, invoke a code generator, run an analysis tool, convert assets, generate documentation, or run a non-Java command-line program. Gradle provides two primary task types for this work:

- **`JavaExec`**: launches **a new JVM** to run a Java main class/module with a Java runtime classpath, JVM arguments, system properties, and Java toolchain.
- **`Exec`**: launches **any OS executable**, such as `git`, `node`, `protoc`, `javac`, `java`, or an internal tool. Gradle does not automatically know its main class, classpath, or Java toolchain.

Both tasks **execute programs outside the Gradle daemon**, yet their configurations and responsibilities differ. Setting the wrong classpath, reading different environment variables, using a JDK from `PATH` instead of a toolchain, or spawning processes during the configuration phase can produce builds that only work on one machine.

This Knowledge article belongs to **Compilation and Resources** of **Build Tool Gradle**, focusing on "**Configuring JavaExec, Exec, and External Tools**". You will learn how to configure command lines, Java runtimes, working directories, environments, streams, exit statuses, and task wiring; understand interactions with `JavaCompile`, source sets, resources, incremental builds, configuration cache, and security; and practice running a **Java 17** program via **both `JavaExec` and `Exec`** to compare outputs.

## 1. First Distinguish Compile, Package, and Execute

In a typical Java project:

```mermaid
flowchart LR
    SRC["src/main/java"] --> C["compileJava"]
    RES["src/main/resources"] --> PR["processResources"]
    C --> CL["classes"]
    PR --> CL
    CL --> JAR["jar"]
    CL --> JE["JavaExec: run main class"]
    CL --> EX["Exec: invoke external program"]
```

- **`compileJava`** invokes the Java compiler to compile source code. It is **not** responsible for running `main(String[])`.
- **`processResources`** copies/processes main source set resources to their output directory.
- **`classes`** is a lifecycle task aggregating preparation of main classes and resources.
- **`jar`** packages outputs into a JAR. A plain JAR is not necessarily runnable via `java -jar` if it lacks `Main-Class` or runtime dependencies.
- **`JavaExec`** runs a Java main class in a new JVM; it does not compile Java merely because `mainClass` is set.
- **`Exec`** runs the specified executable; if that executable is `java`, you must supply `-cp`, main class, and JVM flags via `args` yourself.
- **The `application` plugin** pre-creates a `run` task of type `JavaExec`, configured via the `application` extension. There is no need to create a new task if your goal is simply running the application's main class with Application plugin defaults.

**Key takeaway:** `JavaExec` and `Exec` do not replace `compileJava` or `processResources`; they are **consumers** of prepared classes/resources, or producers of a new artifact if intentionally designed to generate data.

## 2. Comparing `JavaExec`, `Exec`, and Related APIs

| Goal | Suitable tool | What to supply |
| --- | --- | --- |
| Run `demo.Tool.main` with the main source set classpath | `tasks.register('...', JavaExec)` | `mainClass`, `classpath`, optionally `javaLauncher`, `args`, `jvmArgs`. |
| Run a standalone CLI like `git --version` | `tasks.register('...', Exec)` | `executable`/`commandLine`, arguments, working directory, environment. |
| Run a standard Java application | Application plugin and `run` | `application.mainClass`, runtime classpath, and Java toolchain config. |
| Spawn a process from inside a custom task's `@TaskAction` | Injected **`ExecOperations`** service | `exec { ... }` or `javaexec { ... }`, declaring the task's own inputs/outputs. |
| Run `javac` to compile a standard Java source set | `JavaCompile` created by the Java plugin | `java.toolchain`, compiler options, sources/classpath. |
| Only copy/filter resources | `Copy`/`ProcessResources` or Provider/file APIs | File collections, input/output directories; no need to spawn a process. |

**Do not confuse three similar names:**

1. **`JavaExec` task**: a Gradle task type in `org.gradle.api.tasks.JavaExec`.
2. **`Exec` task**: a Gradle task type in `org.gradle.api.tasks.Exec`.
3. **`ExecOperations`**: a service enabling custom tasks or plugins to execute processes **inside an action**, not an automatically registered task.

`project.exec { ... }` and `project.javaexec { ... }` appear in older tutorials, yet those APIs are deprecated in modern Gradle; in custom tasks use **injected `ExecOperations`**, and in ordinary build scripts use **registered `Exec`/`JavaExec` tasks**. Never invoke an external process at the top level of `build.gradle` just to "test a tool", as even `./gradlew help` would spawn processes during the configuration phase.

## 3. Common Parts of an External Command

A process is defined by:

```text
executable / JVM launcher
        + arguments
        + working directory
        + environment variables
        + standard input
        + standard output
        + standard error
        + exit code
```

These factors can determine the outcome even when source code has not changed.

### `executable` and `args`

With `Exec`:

```groovy
tasks.register('showGitVersion', Exec) {
    commandLine 'git', '--version'
}
```

This looks up `git` via OS/`PATH` resolution and passes **one argument** `--version`. This example **only runs when Git is installed and on `PATH`**. Stdout contains the machine's installed Git version, so no fixed version line can be promised.

Equivalent:

```groovy
tasks.register('showGitVersion', Exec) {
    executable = 'git'
    args '--version'
}
```

Remember:

- `executable` is **the program name or path**, not the entire command line concatenated into one string.
- `args` is passed as an **argument list**. An element like `'hello world'` remains **one argument**, not split into two.
- `commandLine 'git', '--version'` is right; `commandLine 'git --version'` makes Gradle search for an executable literally named **`git --version`**, causing an error.
- `JavaExec` already selects the Java executable via `javaLauncher`; in most cases you do not configure `java.exe` paths manually.

### Working Directory

Relative paths inside a child process are typically resolved against the process's **working directory**, not necessarily the directory your terminal happens to be in.

```groovy
tasks.register('showGitStatus', Exec) {
    workingDir = layout.projectDirectory.asFile
    executable = 'git'
    args 'status', '--short'
}
```

This example is only valid if the project directory sits inside a Git working tree and Git is available. **Do not treat empty stdout as an error**: `git status --short` prints nothing when the working tree is clean.

`workingDir` does not create directories automatically; pointing it at a nonexistent directory prevents the process from launching. In multi-project builds, `project.projectDir`, `rootProject.projectDir`, and the current shell directory can be three distinct locations.

### Environment

```groovy
tasks.register('showEnvironment', Exec) {
    executable = 'git'
    args '--version'
    environment 'TOOL_MODE', 'validation'
}
```

`environment` sets an environment variable for the **child process**. It does not turn `TOOL_MODE` into a Gradle project property and does not force that variable onto the Gradle daemon.

Do not indiscriminately modify the entire OS environment map just to set one variable. In CI, clarify which variables may pass to processes, which hold secrets, and which must be read via `Provider` so Gradle tracks task inputs.

### Standard Streams and Exit Codes

A process has:

- **stdin** (`standardInput`): data fed into the program.
- **stdout** (`standardOutput`): standard output.
- **stderr** (`errorOutput`): diagnostic/error stream.
- **exit code**: `0` usually means success; nonzero per each tool's contract.

Printing to stderr **does not automatically imply** a nonzero exit code. A compiler may print warnings to stderr while still succeeding. Conversely, a CLI may return a nonzero exit code while printing very little.

By default, `Exec` and `JavaExec` **fail the task when the process returns a nonzero exit code** (`ignoreExitValue=false`). Set `ignoreExitValue=true` only when you **explicitly inspect and handle** the exit status per the tool's contract; never use it to "turn red builds green".

## 4. `JavaExec`: Task for Running a Java Main Class

Typical `JavaExec` configuration:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.register('runTool', JavaExec) {
    dependsOn tasks.named('classes')

    mainClass = 'demo.Tool'
    classpath = sourceSets.main.runtimeClasspath

    args 'one', 'two'
    systemProperty 'demo.label', 'lab'
    jvmArgs '-Xmx128m'

    workingDir = layout.projectDirectory.asFile
}
```

This is an **illustrative build script snippet**; it runs only when the project has `src/main/java/demo/Tool.java` and `demo.Tool` defines `public static void main(String[])`. A complete example with source, resource, and outputs is presented in Section 8.

Line-by-line breakdown:

1. `plugins { id 'java' }`: adds Java source sets, configurations, and compilation tasks.
2. `java.toolchain`: requests the Java 17 toolkit for relevant Java tasks.
3. `tasks.register('runTool', JavaExec)`: **registers the task lazily**, without launching any JVM yet.
4. `dependsOn tasks.named('classes')`: ensures main classes/resources are prepared before running.
5. `mainClass = 'demo.Tool'`: fully qualified class name including package.
6. `classpath = sourceSets.main.runtimeClasspath`: classpath containing main source set output and runtime dependencies.
7. `args`: application arguments passed to `String[] args` of `main`.
8. `systemProperty`: a JVM system property for the **application JVM**, read via `System.getProperty`.
9. `jvmArgs`: JVM flags (e.g., heap sizing).
10. `workingDir`: working directory for the child JVM process.

**Writing only `classpath = sourceSets.main.output`** can omit runtime libraries used by the program. In projects declaring `implementation 'group:artifact:version'`, `sourceSets.main.runtimeClasspath` is usually the right configuration for Java tools needing all runtime dependencies.

### `JavaExec` and Java Toolchains

`JavaExec` has a **`javaLauncher`** property to pick a specific Java executable from a toolchain, avoiding accidental dependence on `java` on `PATH`:

```groovy
def java17 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(17)
}

tasks.register('runTool', JavaExec) {
    javaLauncher.set(java17)
    mainClass = 'demo.Tool'
    classpath = sourceSets.main.runtimeClasspath
    args 'one', 'two'
}
```

`javaToolchains` is provided by the Java plugin. Setting `javaLauncher.set(java17)` makes `JavaExec` use the executable from the **`Provider<JavaLauncher>`**, aligning with the Java 17 contract. `JavaExec` may receive a matching launcher convention from the Java plugin/toolchain; setting it explicitly in this lesson makes clear where the chosen Java comes from.

**Do not confuse `JavaLauncher` with `JavaCompiler`.** `JavaCompile` uses the compiler/toolchain; `JavaExec` launches a JVM. Sharing the Java 17 toolchain aligns source/bytecode with runtime, yet if a tool requires a different runtime, specify it explicitly.

### `JavaExec` Does Not Run Java Inside the Gradle Daemon

When `JavaExec` runs, Gradle launches a **separate Java process**. Calling `System.exit(7)` in `main` exits the child JVM with code 7; it must not be relied on to "exit the Gradle daemon". Gradle receives the exit status and marks the task succeeded or failed accordingly.

This is a major difference from a task with `doLast { SomeJavaClass.main(...) }` running inside the Gradle daemon directly: direct invocation shares classloader/process state, risks side effects, and provides no process isolation.

## 5. `Exec`: Task for Running Any OS Executable

```groovy
tasks.register('checkGit', Exec) {
    group = 'verification'
    description = 'Check that Git is available'

    executable = 'git'
    args '--version'
    workingDir = layout.projectDirectory.asFile
}
```

This task:

- Needs no Java source set.
- Depends on Git being discoverable on the machine running Gradle.
- Has no deterministic Git version output, since installed versions vary by machine.
- Returns the child process's exit status to Gradle.

Another case: running a Java main class using `Exec`.

```groovy
tasks.register('runJavaManually', Exec) {
    dependsOn tasks.named('classes')

    executable = 'java'
    args(
        '-cp',
        sourceSets.main.runtimeClasspath.asPath,
        'demo.Tool',
        'one',
        'two'
    )
}
```

This is a **non-standalone illustrative snippet**. It assumes `java` on `PATH` has the right version, `demo.Tool` exists, and `classes` is configured. Compared to `JavaExec`, you are building `java -cp ...` manually.

**Risk:** when Gradle `JavaCompile` uses a Java 17 toolchain while `PATH` points `java` to JDK 11, `Exec` can fail with `UnsupportedClassVersionError`. That is not a bug in Java 17 source or the Gradle compiler; it is a **Java runtime mismatching the compiler**.

### `Exec` Does Not Have `JavaExec`'s `mainClass`, `classpath`, or `javaLauncher`

Do not write:

```groovy
// Anti-pattern: Exec does not provide JavaExec DSL properties.
tasks.register('badExample', Exec) {
    mainClass = 'demo.Tool'
    classpath = sourceSets.main.runtimeClasspath
}
```

`Exec` understands only `executable` + `args`. To run Java, choose `JavaExec` or pass `-cp` and the main class as arguments to the `java` executable. Even in an `Exec` task running Java, you can still **obtain the Java executable path from the Java toolchain** via `javaToolchains.launcherFor(...).get().executablePath`; the full lab demonstrates this.

## 6. When to Use the `application` Plugin Instead of Creating a Custom `JavaExec`

If a project simply needs to run an application with a standard main class, the Application plugin is the natural choice:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
    applicationDefaultJvmArgs = ['-Ddemo.mode=normal']
}
```

Then:

```bash
./gradlew run
./gradlew installDist
./gradlew distZip
```

- `run` is a **`JavaExec`** task created by the Application plugin.
- `installDist` generates an install layout with start scripts and runtime libraries.
- `distZip` packages a distribution archive.
- `applicationDefaultJvmArgs` configures default JVM args for the application/start scripts per the plugin.

Create a **custom `JavaExec` task** when running a **different main class** (such as a schema validation tool), running an alternate mode, or organizing an explicit task pipeline without turning an internal utility into the main application.

Example:

```groovy
tasks.register('checkSchema', JavaExec) {
    mainClass = 'demo.SchemaChecker'
    classpath = sourceSets.main.runtimeClasspath
    args 'config/schema.json'
}
```

This snippet runs only if `demo.SchemaChecker` exists and `config/schema.json` is provided. Do not assume `run` and `checkSchema` share the same role: one serves end users, the other serves build/verification.

## 7. Java 17, Gradle's JVM, and `Exec`'s Executable Can All Differ

A build can simultaneously involve:

```text
Gradle daemon JVM:       JDK 21
JavaCompile compiler:    JDK 17 via toolchain
JavaExec child JVM:      JDK 17 via javaLauncher
Exec calling "java":     JDK 11 from PATH if unconfigured
```

The Wrapper pins the **Gradle distribution**; it **does not automatically pin the Java executable** invoked by `Exec` tasks. Java toolchains pin how Gradle chooses compilers/launchers for Java tasks; they do not modify `PATH` for arbitrary CLI commands.

How to check:

```bash
./gradlew --version
./gradlew javaToolchains
java -version
```

- `./gradlew --version` shows the Gradle version and the JVM environment running the invocation/daemon per that Gradle version.
- `javaToolchains` lists Java installations discovered by Gradle, helping locate JDK 17.
- `java -version` invokes `java` on your current shell `PATH`, which may differ from the toolchain.
- In CI, you can run the Gradle daemon on one compatible JDK while targeting JDK 17 for `JavaCompile`/`JavaExec`.

**Do not assume Gradle automatically downloads JDK 17.** Toolchain auto-download works only when a **valid toolchain resolver/provisioning plugin** is configured for your Gradle version. In this lab, having JDK 17 installed locally avoids relying on toolchain download mechanisms.

## 8. Runnable Lab: Running the Same Java 17 Tool via `JavaExec` and `Exec`

Goal: run a program using a **Java `record`** (confirming Java 17), reading a resource from the classpath, and reading application arguments, a JVM system property, and an environment variable. Then configure **two Gradle tasks** to produce identical output.

Prerequisites:

- JDK 17 discovered by Gradle.
- Gradle Wrapper compatible with Java 17; e.g., **Gradle 8.10.2**.
- No Maven Central access needed since the example uses only Java/Gradle core APIs.
- Use `./gradlew` on Linux/macOS and `gradlew.bat` on Windows.
- Root directory contains all files listed below.

### 8.1. Directory Tree

```text
external-tool-lab/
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
        ├── java/
        │   └── demo/
        │       └── Tool.java
        └── resources/
            └── demo/
                └── banner.txt
```

The Wrapper files must be real files generated by Gradle, not placeholder `gradle-wrapper.jar` stubs. For a new project without a Wrapper and with a compatible Gradle installed:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

Run this **once** and commit the Wrapper to version control; in a team project that already has a Wrapper, never upgrade/downgrade the Gradle version without verifying compatibility.

### 8.2. `settings.gradle`

```groovy
rootProject.name = 'external-tool-lab'
```

### 8.3. `build.gradle` — Complete Groovy DSL

```groovy
plugins {
    id 'java'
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

// Provider for the same Java 17 launcher.
def java17 = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(17)
}

tasks.register('runViaJavaExec', JavaExec) {
    group = 'learning'
    description = 'Run demo.Tool with JavaExec'

    dependsOn tasks.named('classes')
    mainClass = 'demo.Tool'
    classpath = sourceSets.main.runtimeClasspath
    javaLauncher.set(java17)

    args 'one', 'two'
    systemProperty 'demo.label', 'lab'
    environment 'GRADLE_LESSON_CHANNEL', 'training'
    workingDir = layout.projectDirectory.asFile
}

tasks.register('runViaExec', Exec) {
    group = 'learning'
    description = 'Run the same Java main through a generic Exec task'

    dependsOn tasks.named('classes')

    // Exec by itself does not know Java toolchains.
    // Obtain the executable from the same JavaLauncher used by JavaExec.
    executable = java17.get().executablePath.asFile.absolutePath

    // Manually construct java -D... -cp ... MainClass appArgs
    args(
        '-Ddemo.label=lab',
        '-cp',
        sourceSets.main.runtimeClasspath.asPath,
        'demo.Tool',
        'one',
        'two'
    )
    environment 'GRADLE_LESSON_CHANNEL', 'training'
    workingDir = layout.projectDirectory.asFile
}
```

Explanation:

- The `java` plugin provides `sourceSets`, `compileJava`, `processResources`, and `classes`.
- `java.toolchain` and `options.release` target compilation to Java 17.
- `java17` is a **`Provider<JavaLauncher>`**; both tasks use the JDK 17 launcher.
- `runViaJavaExec` uses `mainClass`, `classpath`, `systemProperty`, and `args` with Java-aware semantics.
- `runViaExec` must manually assemble `java -Ddemo.label=lab -cp <classpath> demo.Tool one two` as an argument list.
- `sourceSets.main.runtimeClasspath.asPath` formats the classpath string with the OS-appropriate separator (`:` on Unix, `;` on Windows).
- `dependsOn classes` ensures `Tool.class` and resources are prepared before launching the process.
- `java17.get()` sits **inside the `Exec` task's configuration action**, fetching the executable path when the task is configured. For huge workflows or maximum laziness, you can design a typed custom task holding a `@Internal`/`Provider<JavaLauncher>` and execute via `ExecOperations` in the task action; never move executable lookups to the top level of every Gradle invocation.

**Technical note:** `Tool.java` has a resource dependency, so the classpath cannot be just `Tool.class`; Gradle's `runtimeClasspath` combined with `classes` ensures resources are available on the runtime classpath.

### 8.4. `src/main/java/demo/Tool.java`

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class Tool {
    private Tool() {
    }

    private record Context(String label, String channel) {
        String summary() {
            return "label=" + label + ";channel=" + channel;
        }
    }

    public static void main(String[] args) throws IOException {
        if (Arrays.asList(args).contains("--fail")) {
            System.err.println("tool-error=simulated");
            System.exit(7);
        }

        String banner;
        try (InputStream in =
                Tool.class.getResourceAsStream("/demo/banner.txt")) {
            if (in == null) {
                throw new IllegalStateException("Missing demo/banner.txt");
            }
            banner = new String(in.readAllBytes(), StandardCharsets.UTF_8)
                    .trim();
        }

        Context context = new Context(
                System.getProperty("demo.label", "unset"),
                System.getenv().getOrDefault(
                        "GRADLE_LESSON_CHANNEL", "unset")
        );

        System.out.println("banner=" + banner);
        System.out.println(context.summary());
        System.out.println("args=" + String.join(",", args));
        System.out.println("javaFeature=" + Runtime.version().feature());
    }
}
```

This is valid Java 17 code:

- **`record Context`** uses official Java 17 syntax.
- Resource `/demo/banner.txt` is loaded **from the classpath**, independent of working directory.
- `demo.label` is a **JVM system property**, passed via `systemProperty` in `JavaExec` or `-Ddemo.label=lab` in `Exec`.
- `GRADLE_LESSON_CHANNEL` is a process **environment variable**.
- `args` are application arguments.
- `Runtime.version().feature()` reports the **major version of the JVM running Java `main`**, distinct from the Gradle daemon JVM.
- `--fail` is an intentional test branch; normal task runs do not pass this argument.

### 8.5. `src/main/resources/demo/banner.txt`

Exact file contents:

```text
gradle-resource
```

The file may have a trailing newline; Java code calls `.trim()`, keeping stdout stable. Save the file in UTF-8.

### 8.6. Running Both Tasks via the Wrapper

```bash
./gradlew -q runViaJavaExec
./gradlew -q runViaExec
```

**Stdout printed by Java `main`** in **both commands** is:

```text
banner=gradle-resource
label=lab;channel=training
args=one,two
javaFeature=17
```

If you run **both tasks in a single invocation**:

```bash
./gradlew -q runViaJavaExec runViaExec
```

the two outputs appear consecutively, each printing the **four lines** above. Do not assume `JavaExec` and `Exec` run in parallel or fixed order without rules; Gradle decides execution order from the task graph and scheduling rules. If you need strict ordering for integration tasks, declare explicit dependencies/ordering relationships with clear rationale instead of relying on command-line task order in every situation.

On Windows PowerShell:

```powershell
.\gradlew.bat -q runViaJavaExec
.\gradlew.bat -q runViaExec
```

**Never run `java -cp src/main/java demo.Tool`** pretending to run a compiled class. Java source must be compiled; Gradle places `.class` files in `build/classes/java/main` and resources in `processResources` output.

### 8.7. Running the Java Code Independently via `javac`/`java`

To separate Gradle orchestration from the Java compiler/runtime, on Linux/macOS:

```bash
mkdir -p manual-classes/demo
javac --release 17 -d manual-classes src/main/java/demo/Tool.java
cp src/main/resources/demo/banner.txt manual-classes/demo/banner.txt
java -Ddemo.label=manual -cp manual-classes demo.Tool one two
```

**If** the machine uses Java 17 and `GRADLE_LESSON_CHANNEL` is unset in the shell, Java prints:

```text
banner=gradle-resource
label=manual;channel=unset
args=one,two
javaFeature=17
```

A direct run **does not automatically inherit** `environment 'GRADLE_LESSON_CHANNEL', 'training'` from the Gradle task. Likewise, `manual` came from your `-Ddemo.label=manual` flag, not `build.gradle`.

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes/demo | Out-Null
javac --release 17 -d manual-classes src/main/java/demo/Tool.java
Copy-Item src/main/resources/demo/banner.txt manual-classes/demo/banner.txt
java -Ddemo.label=manual -cp manual-classes demo.Tool one two
```

With manual commands, ensure `javac`/`java` on `PATH` are both JDK 17. The Gradle tasks in Section 8.3 selected their own `JavaLauncher`, making them independent of the terminal's `PATH`.

### 8.8. Verifying the `processResources` Step

```bash
./gradlew clean classes
```

Main outputs to verify:

```text
build/classes/java/main/demo/Tool.class
build/classes/java/main/demo/Tool$Context.class
build/resources/main/demo/banner.txt
```

These are the **expected output paths** of the Java plugin under the default build layout. `Tool$Context.class` is the nested record class. `classes` ensures both Java compilation and resource processing for the `main` source set.

If you delete `banner.txt` from `src/main/resources/demo`, Java still compiles successfully because the class does not need the resource at compile time. Yet when running `JavaExec`/`Exec`, the app throws `IllegalStateException("Missing demo/banner.txt")` and the Gradle task fails. This clearly illustrates that **successful compilation does not guarantee runtime resources are present**.

## 9. Kotlin DSL Version of the Lab

Replace **`settings.gradle`** with **`settings.gradle.kts`**:

```kotlin
rootProject.name = "external-tool-lab"
```

Replace **`build.gradle`** with **`build.gradle.kts`**:

```kotlin
plugins {
    java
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

val java17 = javaToolchains.launcherFor {
    languageVersion.set(JavaLanguageVersion.of(17))
}

tasks.register<JavaExec>("runViaJavaExec") {
    group = "learning"
    description = "Run demo.Tool with JavaExec"

    dependsOn(tasks.named("classes"))
    mainClass.set("demo.Tool")
    classpath = sourceSets.main.get().runtimeClasspath
    javaLauncher.set(java17)

    args("one", "two")
    systemProperty("demo.label", "lab")
    environment("GRADLE_LESSON_CHANNEL", "training")
    workingDir = layout.projectDirectory.asFile
}

tasks.register<Exec>("runViaExec") {
    group = "learning"
    description = "Run demo.Tool through Exec"

    dependsOn(tasks.named("classes"))
    executable = java17.get().executablePath.asFile.absolutePath
    args(
        "-Ddemo.label=lab",
        "-cp",
        sourceSets.main.get().runtimeClasspath.asPath,
        "demo.Tool",
        "one",
        "two"
    )
    environment("GRADLE_LESSON_CHANNEL", "training")
    workingDir = layout.projectDirectory.asFile
}
```

Kotlin has syntactic differences:

- `tasks.register<JavaExec>(...)` and `tasks.register<Exec>(...)` use generic type arguments.
- `sourceSets.main.get().runtimeClasspath` retrieves the `FileCollection` from the main `SourceSet`.
- `mainClass.set("demo.Tool")` and `javaLauncher.set(java17)` use the Property/Provider API.
- `options.release.set(17)` uses a Gradle Property in Kotlin DSL.
- `args(...)`, `environment(...)`, `systemProperty(...)` pass arguments using Kotlin function-call syntax.

Java source and resource files **stay unchanged**. With JDK/toolchain 17, expected stdout for both tasks remains the exact four lines in Section 8.6.

Do not keep both Groovy and Kotlin build scripts expecting Gradle to merge them. Pick one DSL for the lab or create two separate copies when comparing.

## 10. `args`, `jvmArgs`, System Properties: Three Distinct Parameter Types

Suppose a Java application reads:

```java
System.getProperty("demo.label")
System.getenv("GRADLE_LESSON_CHANNEL")
// And receives String[] args in main(String[] args)
```

With **`JavaExec`**:

```groovy
tasks.register('demo', JavaExec) {
    mainClass = 'demo.Tool'
    classpath = sourceSets.main.runtimeClasspath

    jvmArgs '-Xmx256m'
    systemProperty 'demo.label', 'lab'
    args 'one', 'two'
    environment 'GRADLE_LESSON_CHANNEL', 'training'
}
```

With **`Exec`** invoking Java:

```groovy
tasks.register('demoExec', Exec) {
    executable = 'java'
    args '-Xmx256m',
         '-Ddemo.label=lab',
         '-cp', sourceSets.main.runtimeClasspath.asPath,
         'demo.Tool',
         'one', 'two'
    environment 'GRADLE_LESSON_CHANNEL', 'training'
}
```

These two snippets are **not standalone**: they require the `java` plugin, `demo.Tool`, and `classes` prepared. With `Exec`, do not try to use `jvmArgs` as if it were `JavaExec`; `-Xmx` and `-D` flags must be passed as **arguments placed before the main class name** in the `java` command.

### Position of JVM Flags Matters

Correct command:

```bash
java -Xmx256m -Ddemo.label=lab -cp build/classes/java/main demo.Tool one two
```

This tells the JVM to parse `-Xmx`, `-D`, and `-cp`, then pass `one`, `two` to `main`.

If `-Ddemo.label=lab` is placed **after** `demo.Tool`:

```bash
java -cp build/classes/java/main demo.Tool -Ddemo.label=lab
```

then `-Ddemo.label=lab` becomes an **application argument**, not a JVM system property. In the lab code, `System.getProperty("demo.label","unset")` will return `unset` unless set elsewhere.

### Gradle Command-Line `-D` Does Not Automatically Pass Properties to the App JVM

```bash
./gradlew runViaJavaExec -Ddemo.label=from-gradle
```

Per Gradle's handling of command-line system properties, that flag targets the **Gradle invocation/JVM** and does not automatically override `systemProperty 'demo.label','lab'` configured on `JavaExec`. To pass a value into the child JVM, map it explicitly:

```groovy
tasks.register('runWithInput', JavaExec) {
    mainClass = 'demo.Tool'
    classpath = sourceSets.main.runtimeClasspath
    systemProperty(
        'demo.label',
        providers.gradleProperty('toolLabel').orElse('lab').get()
    )
}
```

This snippet illustrates sourcing from `-PtoolLabel=...`; it is not a full lab project, and calling `.get()` inside the configuration action resolves the property earlier than ideal. In modern custom tasks, **prefer `Provider` wiring** and perform mapping only when the task needs the value—either way, explicitly define the `toolLabel` input rather than relying on implicit `-D` forwarding from Gradle.

## 11. `JavaExec` with Java Modules, Main Class, and Classpath

With the Java 9+ module system, beyond `mainClass`, `JavaExec` may need `mainModule`, module-path, and related options when a project uses **JPMS**. Conceptual example:

```groovy
tasks.register('runModularTool', JavaExec) {
    mainModule = 'com.example.tool'
    mainClass = 'com.example.tool.Main'
    classpath = sourceSets.main.runtimeClasspath
}
```

This is an **illustrative snippet**; running it requires a `module-info.java` declaring the module and proper module path/runtime configuration. Never add `mainModule` to a regular classpath project merely to work around `ClassNotFoundException`.

### Main Class and Package Must Match

If the file:

```text
src/main/java/demo/Tool.java
```

contains:

```java
package demo;
public class Tool {
    public static void main(String[] args) {}
}
```

then the name used in `mainClass` is **`demo.Tool`**, not `Tool`, `demo/Tool`, or a path to `.java`. `JavaExec` does not infer the package if you supply a source file path.

### Classpath and Resource Classpath

`classpath = sourceSets.main.runtimeClasspath` normally supplies:

- Compiled `build/classes/java/main`.
- `build/resources/main` from `processResources`.
- Runtime library dependencies of the `main` source set.

Converting this manually into a list of paths or a single JAR file risks omitting resources or transitive dependencies. With `Exec`, converting the `FileCollection` via `.asPath` is required because the `java` executable expects a **classpath string** after `-cp`.

## 12. Executing Non-Java External Tools

Common examples: Git, Node, Python, `protoc`, OpenAPI generator. Gradle `Exec` can run them, yet **does not guarantee they are installed**:

```groovy
tasks.register('gitVersion', Exec) {
    executable = 'git'
    args '--version'
}
```

```groovy
tasks.register('nodeVersion', Exec) {
    executable = 'node'
    args '--version'
}
```

These examples are **syntactically valid tasks** when the tools exist on `PATH`. Version output varies by machine, so no fixed stdout should be documented. When a tool such as a compiler/`protoc` is wrapped by a dedicated Gradle plugin, consider the **ecosystem plugin** instead of building command lines by hand: plugins manage downloads, task dependencies, inputs/outputs, and cross-OS compatibility far better.

### "Tool on `PATH`" Is Not a Reproducible Contract

When two developers and CI have:

```text
Machine A: protoc 25.x
Machine B: protoc 27.x
CI:        protoc not installed
```

the exact same `tasks.register('generateProto', Exec) { executable = 'protoc' }` can produce different outputs or fail to run.

Options:

1. Install and pin tool versions in a managed environment.
2. Use container images with fixed toolchains.
3. Use a Gradle plugin that provisions tools by pinned version.
4. Resolve the tool from a dependency configuration with verified metadata/checksums and point `executable` to the resolved file.
5. Document OS/architecture requirements and verify `--version` before release builds.

**Never download and execute an unverified binary from an arbitrary URL inside `doLast`.** Running external programs is a supply-chain attack surface: enforce trusted sources, content verification, and minimal permissions.

## 13. Operating Systems, Quoting, and Shell Differences

Gradle `Exec` **does not launch a shell** to interpret pipes, wildcards, redirections, or shell operators when you supply only an executable and arguments.

Wrong example:

```groovy
tasks.register('badGit', Exec) {
    commandLine 'git status --short'
}
```

Gradle will try to find an executable whose filename contains spaces. Correct example:

```groovy
tasks.register('goodGit', Exec) {
    executable = 'git'
    args 'status', '--short'
}
```

Another example:

```groovy
args 'a file with spaces.txt'
```

This is **a single argument**; Gradle does not split it on spaces. You do not add extra quotes inside the argument `'"a file with spaces.txt"'`; embedded quotes would become **literal characters in the value** passed to the tool.

### Use a Shell Only When Shell Syntax Is Truly Needed

A script like:

```bash
echo hello | tr a-z A-Z
```

uses a shell **pipe**, not a single executable. If Bash is required on Unix systems, you can invoke `bash` with `-c`, whereas Windows needs a different shell mechanism. However, that is **environment-dependent** with no cross-platform guarantee.

**Prefer** breaking work into tasks/processes with explicit inputs and outputs, or using Java/Gradle file APIs instead of shell pipes for simple tasks. Avoid interpolating user input into `bash -c`: unvalidated/unquoted input causes **command injection**.

### How Do Windows and Unix Differ?

| Aspect | Linux/macOS | Windows |
| --- | --- | --- |
| Wrapper script | `./gradlew` | `gradlew.bat`, in PowerShell usually `.\gradlew.bat` |
| Classpath separator | `:` | `;` |
| Shell syntax | `sh`/`bash` | `cmd.exe`/`PowerShell` |
| Executable extension | Usually no `.exe` | Usually `.exe`/`.bat` |
| Path case-sensitivity | Usually case-sensitive | Usually case-insensitive, filesystem-dependent |
| Permissions | Executable requires execute bit | Typically governed by different permission mechanisms |

In the Java 17 lab, `java17.get().executablePath.asFile.absolutePath` yields the Java executable for the **current OS's toolchain**, and `sourceSets.main.runtimeClasspath.asPath` uses the OS-matching classpath separator. Using `Provider`/`FileCollection` APIs is far less error-prone than hardcoding `bin/java` or `:`.

## 14. Input/Output Streams: When a Tool Needs Stdin or Must Capture Stdout

Some tools read input from stdin. Gradle `Exec`/`JavaExec` can configure `standardInput`, `standardOutput`, and `errorOutput`. For non-interactive tasks, be explicit about where the tool reads data from and writes data to.

**Never rely on interactive terminal stdin** in CI. If a tool prompts for a password or Enter, the pipeline hangs or fails.

An example **inside a custom task action** using `ExecOperations` to capture output:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.tasks.TaskAction
import org.gradle.process.ExecOperations
import javax.inject.Inject

abstract class ProbeGitTask extends DefaultTask {
    @Inject
    abstract ExecOperations getExecOperations()

    @TaskAction
    void probe() {
        def stdout = new ByteArrayOutputStream()
        def stderr = new ByteArrayOutputStream()

        def result = execOperations.exec {
            executable = 'git'
            args '--version'
            standardOutput = stdout
            errorOutput = stderr
            ignoreExitValue = true
        }

        if (result.exitValue != 0) {
            throw new GradleException(
                'git --version failed: ' + stderr.toString('UTF-8').trim()
            )
        }

        println stdout.toString('UTF-8').trim()
    }
}

tasks.register('probeGit', ProbeGitTask)
```

This is a **snippet** you can add to a `build.gradle` in a project with a compatible Gradle version and Git on `PATH`; it does not depend on the lab's Java source. Stdout shows the machine's actual Git version, so **there is no fixed expected version**.

Key points to learn:

- `ExecOperations` is **injected** by Gradle into the custom task.
- The process runs inside `@TaskAction`, not during the configuration phase.
- `standardOutput` and `errorOutput` are captured separately using action-local streams.
- `ignoreExitValue=true` is used **solely to inspect** `result.exitValue`; the task still fails on nonzero exit codes by throwing `GradleException`.
- For tools emitting huge output, buffering everything in `ByteArrayOutputStream` consumes RAM; stream to a managed output file/stream when appropriate.
- Never log stdout/stderr unconditionally if the tool can emit secrets/tokens.

In a periodic verification task, merely printing Git's version creates no cacheable output file. The task can run whenever requested; do not mark `probeGit` cacheable merely because it uses `ExecOperations`.

### Configuring Stdin

If a tool reads from stdin, you can supply an `InputStream`. For Gradle tasks supporting incremental builds, model that data as a **task input** and open the stream at execution time, ensuring proper stream closure. Never open a `FileInputStream` for large data at the top level of a script and retain it across configuration cache or multiple invocations.

An easier, safer approach is **passing file paths via `args`**, letting Gradle/Custom Task track input files with `@InputFile` while the tool opens the file itself.

## 15. Exit Codes: Do Not Mask Process Failures

The lab includes a `--fail` branch designed to exit with code 7:

```java
if (Arrays.asList(args).contains("--fail")) {
    System.err.println("tool-error=simulated");
    System.exit(7);
}
```

You can add a failure-testing task to the **lab's `build.gradle`**:

```groovy
tasks.register('runExpectedFailure', Exec) {
    dependsOn tasks.named('classes')
    executable = java17.get().executablePath.asFile.absolutePath
    args(
        '-cp',
        sourceSets.main.runtimeClasspath.asPath,
        'demo.Tool',
        '--fail'
    )
}
```

When running:

```bash
./gradlew runExpectedFailure
```

The Java child prints to stderr:

```text
tool-error=simulated
```

Then Gradle **marks the task failed** because the process exited with code 7. **Do not treat `BUILD FAILED` as fixed Java stdout**, since that message comes from Gradle while Java printed only `tool-error=simulated`.

### When Should `ignoreExitValue` Be Used?

Suppose a tool is documented to return:

- `0`: check passed.
- `1`: valid differences found to report.
- `2`: invalid input error.

In that case, you can set `ignoreExitValue=true`, read `ExecResult.exitValue`, and handle each code accurately inside a custom task. Yet that must be a **documented contract** of the tool, not applied blindly to every CLI.

When a build step genuinely fails—such as a Java compile failure or a security scanner unable to run—**never "fix" it with `ignoreExitValue=true` to keep builds green**. That creates CI false positives.

### Failing to Launch a Process vs. Returning Nonzero

- **Executable not found / permission denied / bad working dir:** process never launched successfully; this is a **startup failure**.
- **Executable ran and exited with code 7:** process ran and reported failure.
- **Tool hangs:** process never exited; inspect interactive stdin, network, or timeout policies.
- **Tool exits 0 with wrong results:** inspect artifacts/outputs/semantic validation, not just return codes.

When errors occur, log the command **with secrets scrubbed**, tool version, working directory, exit status, stdout/stderr, and task dependencies to diagnose.

## 16. Task Dependencies: Run Tools Only After Inputs Are Ready

`JavaExec` needs a classpath containing classes and resources, so the lab uses:

```groovy
dependsOn tasks.named('classes')
```

Another option is using a `FileCollection`/`Provider` with **inferred task dependencies**, provided you know which provider types carry producer metadata. Converting task outputs to plain path strings too early can strip inferred dependencies.

**Never assume "I ran `./gradlew compileJava` yesterday"** so the tool task always has ready inputs. Clean CI or another developer's workspace may lack `build/classes` or `build/resources`.

### `dependsOn` and `mustRunAfter` Differ

```groovy
tasks.named('runViaJavaExec') {
    dependsOn tasks.named('classes')
}
```

`dependsOn` **adds a task dependency**: running `runViaJavaExec` pulls `classes` into the graph.

```groovy
tasks.named('runViaJavaExec') {
    mustRunAfter tasks.named('classes')
}
```

`mustRunAfter` governs **ordering only when both tasks are already in the graph**; it **does not add `classes`**. Replacing `dependsOn` with `mustRunAfter` can cause clean builds to run without prepared resources.

`finalizedBy` attaches cleanup when a task needs teardown actions; it likewise does not replace producer–consumer dependencies on `classes`.

### Tool Tasks Producing Outputs Must Declare Artifacts Properly

A CLI invoked via `Exec` might write a file:

```text
build/generated/config.json
```

For Gradle incremental/caching features to work soundly, model:

- **Input files**: declared via `@InputFile`, `@InputFiles`, or `inputs.file(...)` appropriately.
- **Input parameters**: declared via `@Input` or `inputs.property(...)`.
- **Output file/dir**: declared via `@OutputFile`, `@OutputDirectory`, or `outputs.file(...)`/`outputs.dir(...)`.
- **Task dependencies**: downstream tasks consume a **`Provider` of the producer output**, rather than hardcoding paths.
- **Working directory/env/tools**: if they affect output, include them in input contracts or managed tool/versioning.

**Note:** an `Exec` task that only prints to console usually has **no output file** for Gradle to consider `UP-TO-DATE`; do not force caching onto tasks meant to run every time, such as sanity checks.

## 17. Avoiding Cycles When Using `JavaExec` to Generate Sources/Resources for the Same Source Set

A subtle design flaw:

1. You place a Java generator inside `src/main/java`.
2. Task `generateResources` of type `JavaExec` **depends on `classes`** to run the generator.
3. You configure `processResources` to depend on `generateResources` so it copies the generated file.
4. Yet `classes` already depends on `processResources`.

You just created a cycle:

```text
classes -> processResources -> generateResources -> classes
```

Gradle will report a **circular dependency**. Never work around this by disabling task checks; the task graph model itself is wrong.

Sound redesigns:

- **Separate the generator into its own source set** (`codegen`), compile generator sources independently, and then generate outputs for main resources.
- **Separate the generator into an included build / plugin / standalone tool artifact** built ahead of time.
- **Use `Copy`/`Sync`/`ProcessResources`** when the task merely transforms/copies files without needing Java execution.
- **Attach generated output directories via `Provider`** to source sets/downstream tasks so Gradle knows who creates each file and when.
- **Never make a generator depend on the very resources it produces.**

In the Section 8 lab, `JavaExec`/`Exec` only **reads** the existing classpath and is not wired as a producer for `processResources`, so no such cycle arises.

### Integrating Tools into the Compilation Pipeline Cleanly

A well-structured generator follows this chain:

```text
generator sources / tool artifact
        ↓
compile generator (if written in Java)
        ↓
generateResource (JavaExec/Exec, @InputFiles, @OutputDirectory)
        ↓
processResources or consumer sourceSet
        ↓
classes / jar
```

If a generator requires the main classes themselves to run, revisit the architecture: you may need two distinct build stages, or the generator should not be producing artifacts required by those same main classes in one cycle.

## 18. `ExecOperations` in Custom Tasks and Modern Plugins

When building a plugin, rather than asking users to configure a raw `Exec` task directly, you usually want a **typed task** with explicit inputs/outputs invoking the tool inside `@TaskAction`.

Typical pattern:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction
import org.gradle.process.ExecOperations
import javax.inject.Inject

abstract class ExternalToolTask extends DefaultTask {

    @Input
    abstract Property<String> getToolArgument()

    @Inject
    abstract ExecOperations getExecOperations()

    @TaskAction
    void runTool() {
        execOperations.exec {
            executable = 'git'
            args '--version'
        }
    }
}
```

This is an **API illustration snippet**, not a complete plugin: `toolArgument` is not yet wired into actual arguments or given a convention/value; do not copy it assuming Gradle tracks real command inputs. A fuller example calling Git and handling `ExecResult` is in Section 14.

**For production custom tasks**, ensure:

1. Every property affecting the invocation is declared and actually used.
2. Task actions read **task properties**, never accessing `project.extensions` or Project configuration at execution time.
3. Tool version/executable paths are managed explicitly.
4. File inputs/outputs carry proper annotations, with no output files omitted from snapshots.
5. No arbitrary capturing of `Project`/`Configuration`/Gradle models inside actions.
6. Configuration cache and up-to-date/build cache behavior are tested appropriately.
7. If tool outputs depend on OS/locale, cache portability boundaries reflect that.

### `ExecOperations.javaexec`

This service also offers **`javaexec`** taking a `JavaExecSpec`, enabling custom tasks to invoke a Java process **from inside a task action** instead of using a separate `JavaExec` task. It does not turn the action into a `JavaExec` task automatically; you still declare the custom task's inputs, outputs, and dependencies.

**Never spawn processes inside a task constructor** or inside plugin `apply(Project)` merely because the service is accessible. Expensive work belongs in the execution phase unless configuration-time work is genuinely justified and obeys performance/cache rules.

## 19. Configuration Cache: Prefer Task Actions, `Provider`, and Standard APIs

An antipattern:

```groovy
// Avoid: process executes immediately during configuration phase.
def externalVersion = "git --version".execute().text
println externalVersion
```

Whenever Gradle evaluates `build.gradle`, the external command runs — even for `./gradlew help`. This slows builds, hurts reproducibility, and breaks configuration cache compatibility because filesystem/environment/process state is read outside task input models.

Another antipattern:

```groovy
tasks.register('badProbe') {
    doLast {
        // Risks configuration-cache violations by accessing Project.
        project.exec {
            commandLine 'git', '--version'
        }
    }
}
```

Besides `project.exec` being deprecated in modern Gradle, accessing the `project` model inside actions breaks configuration cache isolation. **Use a typed task + injected `ExecOperations`**, or register an `Exec` task directly.

### Helpful Guidelines

- **Do not run processes during plugin application or build script evaluation** unless strictly necessary.
- **Avoid calling `.get()` eagerly on `Provider` at top level** just to display an external tool version. In the lab, `Exec` resolves `JavaLauncher` inside the configuration action when the task is realized; do not mistake it for a fully lazy task implementation.
- **Use `tasks.register`** instead of eager `tasks.create` wherever possible.
- **Use `javaLauncher`** for `JavaExec`, and `ExecOperations` for custom tasks.
- **Declare task inputs/outputs** so Gradle manages incremental behavior.
- **Never store passwords in arguments/logs** or snapshot inputs without a security policy.
- **Test with `./gradlew <task> --configuration-cache`** and read actual errors instead of assuming every API is cache-safe.

`Exec` and `JavaExec` **do not make every invocation cacheable automatically**. Without declared outputs, Gradle executes them every time; with full input/output modeling, up-to-date checks apply, while build caching also requires deterministic actions/outputs and explicit cacheability.

## 20. Performance and Testability of External Tools

Spawning external processes has overhead:

1. Process creation and runtime initialization (JVM startup can be costly).
2. Reading files/classpaths; potentially downloading artifacts if tools reside in the dependency graph.
3. CPU/RAM consumption outside the Gradle daemon.
4. Potential blocking on network or file locks.
5. Potential nondeterministic outputs.

Not every simple operation should spawn a process:

- Copying files: use `Copy` or `Sync`.
- Basic file deletion/copying/moving: use Gradle file APIs with appropriate task types rather than shell scripts.
- Compiling Java: use the Java plugin / `JavaCompile`.
- Running a real Java CLI: use `JavaExec`.
- Invoking a real non-JVM executable: use `Exec` or `ExecOperations`.

### When Should You Use the Worker API Instead of `Exec`?

The Gradle Worker API executes work in isolation and in parallel within Gradle's model (with selectable classloader/process isolation). It does not replace every CLI: if you already have a standalone native executable, `Exec` is the direct tool.

If you write a custom Gradle plugin processing thousands of files with your own Java/Kotlin code, consider the Worker API for proper scheduling and isolation. Do not pull in the Worker API just to run `git --version`.

### Reducing Drift Between Local and CI

- Pin the Gradle Wrapper.
- Pin the Java toolchain for `JavaExec`.
- Pin tool versions and installation sources for `Exec`.
- Use explicit classpath/`workingDir`/`args`/`environment`.
- Define inputs/outputs, task dependencies, and verification tasks.
- Use stdout and exit codes as **evidence**, not merely "the command ran".
- Use `--info` for diagnostic logs, scrubbing any secrets before sharing.

## 21. Security When Invoking External Executables

Child processes inherit filesystem/network access under the privileges of the user running Gradle. Thus Gradle `Exec` represents **real code execution capability**, not harmless configuration.

### Avoiding Command Injection

Never interpolate untrusted data into shell commands:

```groovy
// Anti-pattern: commandLine is a shell string interpolating arbitrary input.
def untrusted = providers.gradleProperty('filename').orNull
// Never pass untrusted directly into "sh -c" via string interpolation.
```

That snippet warns of the scenario; the core principles are:

- Prefer `executable` + **an `args` list**; no shell is needed to pass arguments to an executable.
- Validate file paths, option names, and user-supplied values.
- Use a shell only when pipes/redirections/globs are genuinely required, with OS-appropriate quoting/escaping.
- Never allow untrusted users to pick arbitrary executables on CI builds without strict policy.

Using an argument list **reduces shell injection risk**, yet does not stop every dangerous behavior if an executable accepts sensitive flags or untrusted input paths.

### Secrets and Logging

- Avoid passing passwords directly in CLI arguments if the tool supports a secret file, credential store, or safer stdin; CLI arguments appear in process listings and logs.
- Be careful with `--info`, `--debug`, and process-launch exceptions; paths and arguments can appear in logs.
- Never print all environment variables while troubleshooting.
- Manage CI secrets/Gradle properties under clear policies and never commit tokens to version control.
- Check permissions of external executables/scripts; never run binaries downloaded from unverified sources.

### Output Files and Paths

Never accept arbitrary output paths from untrusted inputs allowing a tool to overwrite files inside the source repo or credentials. Use `layout.buildDirectory` for generated outputs, validate paths, and declare `@OutputFile`/`@OutputDirectory`. When cleaning up, delete only the task's own output—never run recursive shell deletes on paths built from unvalidated inputs.

## 22. Common Errors: From Symptom to Root Cause

| Symptom | Typical cause | Resolution |
| --- | --- | --- |
| `Could not find or load main class demo.Tool` | Wrong `mainClass`/package or classpath lacks `build/classes` | Check package, `classes` task, `sourceSets.main.runtimeClasspath`. |
| `NoClassDefFoundError` | Main class present yet runtime classpath misses libraries | Use `runtimeClasspath`, not just classes directory. |
| `UnsupportedClassVersionError` | `Exec` runs an older JDK than compiled bytecode | Use `JavaExec` `javaLauncher` or `Exec` executable from the right JDK. |
| `No matching toolchains found` | Missing JDK or toolchain resolver | Install or provision matching JDK, inspect `javaToolchains`. |
| `A problem occurred starting process` | Executable missing/not executable, wrong `PATH` or `workingDir` | Check absolute path, file permissions, OS, and `workingDir`. |
| `finished with non-zero exit value` | Tool ran and reported failure | Inspect stdout/stderr/exit code; do not blindly set `ignoreExitValue`. |
| `Could not find method mainClass()` on `Exec` | Used `JavaExec` DSL inside an `Exec` task | Switch to `JavaExec` or pass `java -cp ... Main` via `args`. |
| `JavaExec` runs yet resource is missing | Depended only on `compileJava` or classpath missed `processResources` | Use `classes` and main `runtimeClasspath`. |
| `generate` task hits circular dependency | Generator needs main classes while producing inputs for `processResources` | Extract independent generator source set/build; proper Producer/Consumer model. |
| `git` works on laptop yet fails in CI | CLI not installed / different `PATH` / different tool version | Pin tool, install in runner image, or use provisioning plugin. |
| Tool receives `-Ddemo.label=lab` as app arg | Placed `-D` after main class in `Exec` `args` | Put JVM flags before main class or use `systemProperty` in `JavaExec`. |
| Tool reads wrong file | Working directory differs from expected root | Set `workingDir` and use Gradle file APIs / absolute paths appropriately. |
| Filenames with spaces break command | Misquoted or split arguments incorrectly | Use an argument list, one element per argument. |
| Windows cannot find `sh` | Command relies on a Unix shell | Use a cross-platform executable or controlled OS-specific command. |
| `--fail` exits 7 yet task passes | `ignoreExitValue=true` without checking result | Set proper failure policy; handle `ExecResult` explicitly. |
| Gradle CLI differs from IDE run | IDE uses different Java `PATH`/working dir/classpath | Run the same Gradle task via Wrapper; check `JavaLauncher` and env. |
| Task runs every time even though files didn't change | Task lacks meaningful input/output tracking | Declare actual inputs/outputs or accept task is intentionally always-run. |
| Configuration cache error in task action | Touches `project` model / `project.exec` at execution time | Use injected `ExecOperations` and typed task properties. |
| Tool runs during `./gradlew help` | External command invoked at configuration time | Move into an `Exec` task or `@TaskAction`. |
| CI hangs waiting for input | Interactive CLI missing stdin | Run in non-interactive mode or provide managed input. |

### A Short Diagnostic Checklist

1. **Can the tool even launch?** Check executable, permissions, and `workingDir`.
2. **Is it the right tool/JDK version?** Check Wrapper, Gradle JVM, `JavaLauncher`, and `PATH`.
3. **Are argument boundaries right?** Inspect the `args` list, not a single joined string.
4. **Are classpath and resources right?** Check Java source sets, `classes`, and `runtimeClasspath`.
5. **Are task dependencies right?** Did producer tasks run before the tool?
6. **Are environment and JVM properties scoped to the right process?** `-P`, `-D`, `systemProperty`, and `environment` target different layers.
7. **What was the child exit code?** Do not inspect only stderr.
8. **Are task inputs/outputs accurate?** Check for stale generated outputs.
9. **Are any processes running during configuration phase?** If so, move them to task execution.
10. **Are there OS or CI differences?** Use `Provider`/file paths and controlled tool provisioning.

## 23. Layered Verification Using the Gradle Wrapper

In the Section 8 lab:

```bash
./gradlew --version
./gradlew javaToolchains
./gradlew tasks --group learning
./gradlew classes --dry-run
./gradlew clean classes
./gradlew -q runViaJavaExec
./gradlew -q runViaExec
```

What to observe:

- `--version`: Gradle distribution and JVM.
- `javaToolchains`: whether JDK 17 is detected.
- `tasks --group learning`: both tasks registered by Gradle.
- `classes --dry-run`: expected task graph, **without executing actions**.
- `clean classes`: builds classes/resources from clean sources.
- `runViaJavaExec`: program executes via `JavaExec`.
- `runViaExec`: program executes via `Exec` using the same toolchain launcher.

For deeper logging:

```bash
./gradlew runViaExec --info --console=plain
./gradlew runViaJavaExec --stacktrace --console=plain
```

`--info` helps inspect commands/executables, though you must **scrub secrets before sharing logs**. `--stacktrace` is helpful when tasks fail due to Gradle configuration or process exit status. Do not hardcode task counts, build durations, or status lines, as they vary with cache state and Gradle versions.

### When to Use `--rerun-tasks`?

```bash
./gradlew runViaJavaExec --rerun-tasks
```

This forces task actions to re-run instead of using normal up-to-date decisions; it will not locate a missing tool on `PATH` or fix a broken classpath. Useful during diagnostics to check if caching hides stale data, but avoid running it reflexively every time.

`--refresh-dependencies` applies only to **dependency metadata/artifact resolution** when tool or project dependencies change; it does not redownload a `git` binary or fix file permissions.

## 24. Designing a Maintainable External-Tool Workflow

A production task should never be just:

```groovy
tasks.register('generate', Exec) {
    commandLine 'some-tool', '--input', 'input.json', '--output', 'out.json'
}
```

This is an **illustrative antipattern** with a fictional tool; do not copy to run. It lacks version policy, declared inputs/outputs, managed output directories, and any guarantee the tool exists in CI.

A well-designed workflow requires:

1. **Tool version pinned** or packaged/distributed through a trusted mechanism.
2. **Inputs in meaningful paths** tracked by Gradle.
3. **Outputs under `layout.buildDirectory`**, declared by the task.
4. **Executables/arguments configured with Gradle `Provider`/`Property`**, never arbitrary shell strings.
5. **Consumer tasks taking a `Provider` of producer outputs** rather than reading files that might not exist yet.
6. **If the tool is Java**, use `JavaExec` and `JavaLauncher`; otherwise use `Exec`/`ExecOperations`.
7. **Explicit tool exit-code policy**, never masking failures.
8. **CI running the same Wrapper/tasks** in an environment with the proper tool.
9. **Logs free of secrets**, never executing untrusted binaries.
10. **A small test task** using fixed fixtures, verifying output files or stdout without relying on wall-clock time, OS quirks, or arbitrary network calls.

In larger Java applications, this belongs in a plugin / convention plugin: one place defines tool inputs/outputs/versions while modules simply declare files to process. That is far more maintainable than copying `commandLine` and disparate `dependsOn` blocks into every module.

## 25. Self-Check Exercises with Answers

**Question 1.** What is the core difference between `JavaExec` and `Exec`?

**Answer:** `JavaExec` specializes in running a JVM main class with `mainClass`, `classpath`, `javaLauncher`, and `jvmArgs`. `Exec` runs an arbitrary executable with raw arguments; running `java` via `Exec` requires passing classpath and main class manually.

**Question 2.** Does `./gradlew compileJava` succeeding guarantee `./gradlew runViaJavaExec` will work?

**Answer:** No. Runtime could lack resources, runtime libraries, the main class, or a matching `JavaLauncher`. Full classpath and task dependencies are required.

**Question 3.** Why did the lab use `dependsOn tasks.named('classes')` instead of just `compileJava`?

**Answer:** `classes` covers preparing both main classes and resources, ensuring `Tool` can read `demo/banner.txt` from the classpath.

**Question 4.** Can `JavaExec` configured with `sourceSets.main.runtimeClasspath` access transitive JAR dependencies?

**Answer:** Yes. `runtimeClasspath` includes main source set outputs plus resolved runtime dependencies.

**Question 5.** When `Exec` invokes `java`, is `javaLauncher` a built-in property on `Exec` like on `JavaExec`?

**Answer:** No. `Exec` has `executable`/`args`; to use the right JDK, extract the path from a toolchain `JavaLauncher` or design an appropriate custom task.

**Question 6.** Which is more reliable when invoking Java 17 from `Exec`: `executable='java'` or a path from `javaToolchains.launcherFor(...)`?

**Answer:** The `JavaLauncher` path from the toolchain, because `java` on `PATH` may point to a different JDK.

**Question 7.** Why can `commandLine 'git --version'` fail?

**Answer:** It may be interpreted as an executable name containing a space; the right syntax is `commandLine 'git', '--version'` or `executable='git'; args '--version'`.

**Question 8.** Is `args 'hello world'` one argument or two arguments?

**Answer:** One argument containing a space; Gradle passes an argument list rather than splitting strings on whitespace like a shell parser.

**Question 9.** Is `jvmArgs '-Xmx256m'` for `JavaExec` or `Exec`?

**Answer:** `JavaExec`. When invoking `java` via `Exec`, pass `'-Xmx256m'` as an argument to the executable placed before the main class.

**Question 10.** If `Exec` places `-Ddemo.label=lab` after `demo.Tool`, what does Java `main` receive?

**Answer:** It becomes an application argument instead of a JVM system property; to set a system property, place `-D` before the main class.

**Question 11.** If the Gradle daemon runs on JDK 21, must `JavaExec` also run on JDK 21?

**Answer:** No. `JavaExec` can use a JDK 17 `JavaLauncher`; the Gradle daemon JVM and child JVM are separate processes.

**Question 12.** What is the identical standard output of `runViaJavaExec` and `runViaExec` in the lab?

**Answer:**

```text
banner=gradle-resource
label=lab;channel=training
args=one,two
javaFeature=17
```

**Question 13.** Why doesn't `runViaExec` automatically know about `demo.Tool`?

**Answer:** `Exec` does not understand Java classpaths or main classes; the build script must manually supply `-cp`, `runtimeClasspath`, and the main class name via `args`.

**Question 14.** What does `workingDir` on `Exec` control?

**Answer:** Sets the child process's working directory; relative file paths used by the tool are resolved from here.

**Question 15.** Does `environment 'GRADLE_LESSON_CHANNEL','training'` turn `GRADLE_LESSON_CHANNEL` into a Gradle project property?

**Answer:** No. It sets only the child process's environment; project properties are read via mechanisms like `providers.gradleProperty`.

**Question 16.** A process exits with code 7; why does the Gradle task normally fail?

**Answer:** Default `ignoreExitValue=false` causes Gradle to treat nonzero exit codes as failures. That is the desired behavior when a tool fails.

**Question 17.** Should you set `ignoreExitValue=true` so CI stays green?

**Answer:** No. Enable it only when you read/inspect `ExecResult.exitValue` and classify statuses according to the tool's contract.

**Question 18.** A CLI prints `git --version`; can you promise stdout will always be `git version 2.50.0`?

**Answer:** No. Output depends on the installed Git version and OS; document that stdout is dynamic.

**Question 19.** Why is running `"git --version".execute()` at the top level of `build.gradle` an antipattern?

**Answer:** The process runs during the configuration phase, even for `help`; it slows builds, hides task inputs, and breaks configuration cache compatibility.

**Question 20.** A custom task needs to launch a process in `@TaskAction`; which API is usually appropriate?

**Answer:** Inject `ExecOperations` and call `exec { ... }` or `javaexec { ... }`, along with proper task inputs/outputs.

**Question 21.** Can `mustRunAfter(classes)` replace `dependsOn(classes)` to guarantee classes are compiled?

**Answer:** No. `mustRunAfter` does not pull `classes` into the task graph, whereas `dependsOn` does.

**Question 22.** Why can a `JavaExec` generator depending on `classes` while acting as a prerequisite of `processResources` fail?

**Answer:** It creates the cycle `classes → processResources → generateResources → classes`; isolate the generator source set/build or redesign the pipeline.

**Question 23.** If an external tool reads a source file to produce a report, is declaring `outputs.file` alone enough for accurate incremental builds?

**Answer:** No. You must also declare inputs, parameters, tool version/semantics, and task dependencies; outputs must genuinely be produced by the tool.

**Question 24.** Does `--refresh-dependencies` re-download the `git` binary on `PATH`?

**Answer:** No. It refreshes dependency metadata/artifacts resolved by Gradle, not external OS executables.

**Question 25.** To debug `UnsupportedClassVersionError` in an `Exec` call to Java, what should you compare?

**Answer:** Java bytecode compile target/JDK, the `Exec` Java executable, and the `JavaLauncher`/toolchain. Do not assume the bug lies in source code.

## 26. Official Gradle Documentation Sources

- [Gradle — JavaExec DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html): `mainClass`, `classpath`, `args`, `jvmArgs`, `javaLauncher`, system properties, and streams.
- [Gradle — Exec DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Exec.html): `executable`, `commandLine`, `args`, `workingDir`, `environment`, `standardInput`, `standardOutput`, `errorOutput`, `ignoreExitValue`.
- [Gradle API — ExecOperations](https://docs.gradle.org/current/javadoc/org/gradle/process/ExecOperations.html): calling `exec` and `javaexec` via injected service.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, `compileJava`, `processResources`, `classes`, `runtimeClasspath`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): `JavaToolchainService`, `JavaLauncher`, and distinguishing Gradle's JVM from Java toolchains.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run` task of type `JavaExec` and application distributions.
- [Gradle — Writing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `@TaskAction`, task properties, Gradle services.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs, up-to-date checks, and task wiring.
- [Gradle — Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): Provider API, file properties, and lazy configuration.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): isolating task execution from the `Project` model and unsafe task-action APIs.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): running the exact same Gradle distribution locally and in CI.
- [Gradle — Sharing Outputs Between Projects](https://docs.gradle.org/current/userguide/how_to_share_outputs_between_projects.html): producer task and consumer `Provider` pattern instead of hardcoded output paths.

**Final Takeaway:** **`JavaExec`** runs a JVM main class with classpath/toolchain support; **`Exec`** runs any executable with explicit arguments, environment, and working directory; **`ExecOperations`** lets custom tasks spawn processes during the execution phase. To make external tools reliable in a Java project, **pick the right Java launcher/tool version**, **wire `classes` and resources in proper order**, **declare inputs/outputs for file-generating work**, **handle exit codes intentionally**, and **avoid configuration-phase side effects**. Use the Wrapper and a Java 17 toolchain to minimize differences across IDEs, terminals, and CI; never trade safety and reproducibility for an unchecked shell command string.