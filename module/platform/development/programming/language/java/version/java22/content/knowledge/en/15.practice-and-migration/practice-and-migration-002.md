# Aligning the JDK of the IDE, javac, java, and Build Tools for Each Exercise

## 1. Objectives and Scope

A Java exercise may run in an IDE yet fail in the terminal, or compile yet fail to run. Before fixing your algorithm, you need to determine **which program is using which JDK**. Installing a new JDK is not enough for all tools to switch to it automatically.

In the **Practice and Migration** chapter of the Java 22 module, this lesson helps you:

- Choose a practice version before writing code.
- Check the actual paths of `java`, `javac`, and the JVM running the build tool.
- Align the IDE, compiler, test JVM, and application JVM.
- Use toolchains and `--release` in their proper roles.
- Reproduce the same configuration on another machine or CI and diagnose version mismatch errors.

We study Java 22 knowledge that remains usable in modern Java. The running example uses the **unnamed variable `_` in `catch`**, a feature that became permanent in Java 22 and remains in Java 25. This lesson does not require enabling preview. See [Oracle's summary of Java language changes by release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html).

**Practice convention:** the default configuration uses JDK 25, compiles for Java 25, and runs on Java 25. This serves as a concrete modern baseline so that examples remain consistent; when a project chooses another baseline, update it according to the project's version contract. The optional `--release 22` branch only illustrates preserving Java 22 compatibility for a finalized feature; it does not require making JDK 22 the default environment.

The Java, POM, and Gradle files below are templates for **a standalone practice project**. Choose either Maven or Gradle for the project; do not put both into the same exercise.

## 2. Understanding the Version Layers Before Aligning

| Component | What It Determines | Evidence to Inspect |
| --- | --- | --- |
| JDK running the IDE or language server | Runs the development tooling | IDE/extension runtime info |
| Project SDK and module SDK | Platform libraries and project environment inside the IDE | Project/module settings |
| Language level | Syntax the IDE parses and allows | Project configuration after importing the build |
| `javac` or compiler toolchain | The compiler actually invoked | Compiler path and build log |
| `--release` | Language level, platform APIs, and output class format | Effective compiler configuration |
| JVM running Maven or Gradle | Executes plugins, build scripts, and build orchestration | Wrapper `--version` or `-v` |
| JVM running tests | Executes the application's tests | Toolchain/launcher and logs from tests |
| JVM running the application | Loads and executes output classes | `java.home`, `java.version` in the application |

For simple exercises, picking the same major version for the compiler, tests, and application reduces the number of variables to inspect. However, the JVM running the build tool can differ from the compiler toolchain if the combination is supported by the tool and configured explicitly. Maven can select a build JDK different from the JDK running Maven; Gradle likewise separates the build JVM from task toolchains. See [Maven Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html) and [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html).

Distinguish these two examples:

```text
Default practice exercise:
IDE project SDK 25 → compiler JDK 25 → release 25 → run/test Java 25

Compiling for Java 22 compatibility:
IDE project SDK 25, language level 22
                   → compiler JDK 25 → release 22 → run on Java 25
```

The second example does not prove the application has been tested on Java 22. It only shows that the compiler targets level 22; to commit to supporting a Java 22 runtime, you must run tests on that runtime and verify dependencies and related behaviors.

## 3. Locking Down the Version Contract for Each Exercise

Before starting, record the following values from the project configuration or lesson requirements:

| Property | Default Template in This Lesson |
| --- | --- |
| Compiler JDK | 25 |
| Target release | 25 |
| Application runtime | 25 |
| Test runtime, if present | 25 |
| Preview | Disabled |
| Build tool | Version pinned by Wrapper and compatible with the chosen JDK |

Distinguish between **major version** and **patch update**. `25.0.x` all belong to major 25, but reproducing a specific result may also require recording the vendor, patch version, operating system, and architecture. A toolchain configuration specifying only major 25 does not lock down all of those details.

Do not infer the running JDK version from the lesson folder name, repository name, or IDE SDK label alone. Rely on the effective configuration and paths reported by the tools.

## 4. Checking the Terminal: JAVA_HOME and PATH Are Different Inputs

### 4.1. Collecting Evidence in PowerShell

Run in the terminal you will use to build:

```powershell
$env:JAVA_HOME
Get-Command java -All | Select-Object CommandType, Name, Source, Definition
Get-Command javac -All | Select-Object CommandType, Name, Source, Definition
where.exe java
where.exe javac
java --version
javac --version
```

`Get-Command` detects aliases or functions with the same name as well. `where.exe` lists executables found via Windows path resolution. If the two commands point to different installations, fix executable selection before touching source code.

`JAVA_HOME` should point to the **JDK root directory**, such as `C:\Java\jdk-25`, where `bin\java.exe` and `bin\javac.exe` reside. `PATH` typically needs `C:\Java\jdk-25\bin`. The `JAVA_HOME` value should not include quotes and should not end with `\bin`.

Setting `JAVA_HOME` does not automatically change the executable found by `java` in the terminal. An older `PATH` entry, a version-manager shim, or an alias may still take precedence.

### 4.2. Selecting a JDK in the Current Terminal Session

Replace the path below with the JDK installed on your machine:

```powershell
$practiceJdkPath = 'C:\Java\jdk-25'

if (-not (Test-Path -LiteralPath "$practiceJdkPath\bin\java.exe")) {
    throw 'java.exe for the practice JDK was not found'
}
if (-not (Test-Path -LiteralPath "$practiceJdkPath\bin\javac.exe")) {
    throw 'javac.exe for the practice JDK was not found'
}

$env:JAVA_HOME = $practiceJdkPath
$env:Path = "$practiceJdkPath\bin;$env:Path"

& "$practiceJdkPath\bin\java.exe" --version
& "$practiceJdkPath\bin\javac.exe" --version
java --version
javac --version
```

The two invocations using absolute paths confirm the intended installation. The final two invocations check how the terminal resolves the commands. If the results differ, revisit `Get-Command`; do not assume modifying `PATH` overrides aliases or functions.

The changes above apply only to this PowerShell process and child processes spawned afterward. An IDE opened earlier will not pick up the new environment from this terminal. After editing OS-level environment variables, open a new terminal and restart the IDE when needed.

On Bash or Zsh, perform the equivalent steps:

```bash
export JAVA_HOME=/path/to/jdk-25
export PATH="$JAVA_HOME/bin:$PATH"
command -v java
command -v javac
java --version
javac --version
```

Terminal commands verify only the terminal. IDEs and build tools may have separate JDK selections.

## 5. Understanding --release Properly

With JDK 25, the following command compiles for Java 25:

```powershell
javac --release 25 -encoding UTF-8 -d out src/main/java/lab/JdkAlignmentDemo.java
```

`--release` controls the language level, the referenced platform APIs, and the target class file version. It does not install a JDK, switch the JVM running the application, or alter third-party library versions. You cannot use a JDK 21 compiler to request `--release 25`. The list of releases supported by a compiler appears in `javac --help`. See [the javac command specification](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).

If an exercise uses only permanent features already present in Java 22, JDK 25 can compile the same source for release 22:

```powershell
javac --release 22 -encoding UTF-8 -d out22 src/main/java/lab/JdkAlignmentDemo.java
```

Choose `22` only when that is the compatibility target of the exercise. If the source uses a feature or API newer than 22, the compiler must report an error in this mode. Keep the `release` setting in the build file rather than relying on manual CLI flags.

Think in terms of three independent questions:

| Question | Input to Inspect |
| --- | --- |
| Who compiles? | JDK compiler/toolchain |
| For what target level? | `--release` |
| Who executes the result? | Java launcher/runtime |

Maven also recommends using the `maven.compiler.release` property to express the target Java level. See [Maven's guide on targeting Java](https://maven.apache.org/guides/mini/guide-java-target.html).

## 6. Verification Program Using a Permanent Java 22 Feature

Create `src/main/java/lab/JdkAlignmentDemo.java` in the practice project:

```java
package lab;

import java.util.List;

public class JdkAlignmentDemo {
    public static void main(String[] args) {
        int expectedFeature = args.length == 0 ? 25 : Integer.parseInt(args[0]);
        int actualFeature = Runtime.version().feature();

        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.home=" + System.getProperty("java.home"));

        if (actualFeature != expectedFeature) {
            throw new IllegalStateException(
                    "Expected Java " + expectedFeature + ", got " + actualFeature);
        }

        int accepted = 0;
        int rejected = 0;

        for (String input : List.of("22", "invalid", "25")) {
            try {
                Integer.parseInt(input);
                accepted++;
            } catch (NumberFormatException _) {
                rejected++;
            }
        }

        if (accepted != 2 || rejected != 1) {
            throw new IllegalStateException("Unexpected validation result");
        }

        System.out.println("accepted=" + accepted + ", rejected=" + rejected);
    }
}
```

This checks whether inputs can be parsed, so the `catch` block only needs the exception type and does not need to keep the exception object. `_` expresses that intent; the value of `_` cannot be read inside the block. This syntax is a permanent feature of Java 22 and does not require `--enable-preview` on JDK 22 or 25. See [unnamed variables and patterns in the Java 25 documentation](https://docs.oracle.com/en/java/javase/25/language/unnamed-variables-patterns.html).

Compile and run directly from the project root directory:

```powershell
javac --release 25 -encoding UTF-8 -d out src/main/java/lab/JdkAlignmentDemo.java
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
java -cp out lab.JdkAlignmentDemo
if ($LASTEXITCODE -ne 0) { throw 'Verification run failed' }
```

The output must show `java.version` in major 25, `java.home` pointing to the expected installation, and the final line:

```text
accepted=2, rejected=1
```

The program reports only the executing runtime; it does not by itself confirm which JDK compiled the class. To check the compiler, you still need the `javac` path and toolchain log.

Inspect the compiler output further:

```powershell
javap -verbose -classpath out lab.JdkAlignmentDemo |
    Select-String 'minor version|major version'
```

Release 25 normally yields `major version: 69`; release 22 yields `major version: 66`. Normal classes in this example have minor version 0. Preview-dependent classes follow separate minor version rules; do not interpret the major version as proof of the compiler vendor or patch update. See [the class file format in the JVM Specification](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html).

If compiled into `out22`, you can run the output on Java 25:

```powershell
java -cp out22 lab.JdkAlignmentDemo 25
```

The argument `25` is the expected runtime, not the release used to compile. If you have a dedicated Java 22 runtime for compatibility checks, run it using the absolute path to that runtime and pass `22`.

## 7. Maven Branch: Pinning Toolchain and Release

### 7.1. POM for the Practice Exercise

This template uses Maven 3.9.x via the project Wrapper. Plugin versions are written explicitly so that the example has a deterministic configuration; they do not express a requirement to always use the newest versions.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example</groupId>
    <artifactId>jdk-alignment-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <practice.jdk>25</practice.jdk>
        <maven.compiler.release>25</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-toolchains-plugin</artifactId>
                <version>3.3.0</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>toolchain</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <toolchains>
                        <jdk>
                            <version>${practice.jdk}</version>
                        </jdk>
                    </toolchains>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <forkCount>1</forkCount>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

The `toolchain` goal selects the toolchain in the `validate` phase, before compilation. Configuring the plugin without an execution will not run this goal automatically in the lifecycle. See [maven-toolchains-plugin:toolchain](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchain-mojo.html).

### 7.2. Mapping the JDK on Each Machine

With the explicit toolchain mechanism in the template above, place the mapping in `toolchains.xml` under the user account's `.m2` directory. On Windows, the default location is typically `%USERPROFILE%\.m2\toolchains.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>25</version>
        </provides>
        <configuration>
            <jdkHome>C:\Java\jdk-25</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Replace `jdkHome` with the actual path. The `<version>25</version>` label is declared by the person writing the configuration; verify that the executables at `jdkHome` actually belong to JDK 25. Do not treat that label as a substitute for `java --version` and `javac --version`.

The POM holds project requirements; `toolchains.xml` holds machine-local installation paths. Do not put personal paths into a shared POM. See [declaring and selecting Maven toolchains](https://maven.apache.org/plugins/maven-toolchains-plugin/usage.html).

### 7.3. Verifying with the Wrapper

If the project already has the Maven Wrapper:

```powershell
.\mvnw.cmd -v
.\mvnw.cmd clean verify
if ($LASTEXITCODE -ne 0) { throw 'Maven build failed' }
java -cp target/classes lab.JdkAlignmentDemo
```

On Linux/macOS, use `./mvnw`. If no Wrapper exists yet, you can perform initial checks with an installed `mvn`, but pin the Maven version according to project conventions before sharing results across machines or CI.

Read the output by role:

- `mvnw -v` shows the JVM running Maven.
- The build log must show the matching toolchain and selected JDK path.
- `maven.compiler.release` determines the target release.
- The `java -cp ...` command at the end uses whatever Java the terminal resolves; inspect the `java.home` printed by the program.

By default, Surefire can use Maven's JDK toolchain to launch the test JVM. If the project specifies `<jvm>`, `<jdkToolchain>`, or a non-forking configuration, cross-check those settings; the example above uses forking so tests get their own JVM. Only toolchain-aware plugins honor that selection. See [Surefire and Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains.html).

The template adds no unit test framework. Therefore, a passing `verify` with no tests is **not** evidence that a test JVM ran. For exercises with tests, verify that tests actually executed and log `java.home` and `java.version` from inside a test when runner verification is needed.

When diagnosing Maven configurations inherited from parent POMs or profiles, inspect the effective POM and debug logs:

```powershell
.\mvnw.cmd help:effective-pom
.\mvnw.cmd -X test
```

Inspect the effective configuration rather than looking only at a single property you just edited. Do not share raw debug logs if they contain internal paths or configuration details unnecessary for the recipient.

## 8. Gradle Branch: Distinguishing Daemon JVM and Task Toolchains

### 8.1. Choosing a Compatible Wrapper

The JDK running Gradle and the JDK used to compile have separate compatibility requirements. Published support milestones:

| JDK | Gradle Version Supporting Toolchain | Gradle Version Able to Run on That JDK |
| --- | --- | --- |
| 22 | 8.7 | 8.8 |
| 25 | 9.1.0 | 9.1.0 |

These are minimum milestones related to Java, not recommendations to stay on those earliest Gradle versions indefinitely. Choose a project-approved Wrapper version, check accompanying plugins, and consult the [official compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html).

### 8.2. build.gradle.kts for the Practice Exercise

The template below selects major 25 for the compiler, the `Test` task runtime, and the `JavaExec` task runtime:

```kotlin
import org.gradle.api.tasks.JavaExec
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

plugins {
    application
}

val practiceJdk = 25
val practiceRelease = 25

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(practiceJdk))
    }
}

val practiceCompiler = javaToolchains.compilerFor {
    languageVersion.set(JavaLanguageVersion.of(practiceJdk))
}

val practiceLauncher = javaToolchains.launcherFor {
    languageVersion.set(JavaLanguageVersion.of(practiceJdk))
}

tasks.withType<JavaCompile>().configureEach {
    javaCompiler.set(practiceCompiler)
    options.release.set(practiceRelease)
    options.encoding = "UTF-8"
}

tasks.withType<Test>().configureEach {
    javaLauncher.set(practiceLauncher)
}

tasks.withType<JavaExec>().configureEach {
    javaLauncher.set(practiceLauncher)
}

application {
    mainClass.set("lab.JdkAlignmentDemo")
}

tasks.register("showPracticeJdk") {
    doLast {
        println("gradle.java.home=" + System.getProperty("java.home"))
        println("compiler=" + practiceCompiler.get().executablePath)
        println("launcher=" + practiceLauncher.get().executablePath)
    }
}
```

The compiler and launcher are wired explicitly so each role is visible in this lesson. See [configuring Gradle Java tasks](https://docs.gradle.org/current/userguide/building_java_projects.html). The `application` plugin provides the `run` task for launching the main class; see [Gradle Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html).

Run from the project root directory containing the Gradle Wrapper:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat showPracticeJdk
.\gradlew.bat clean build run --info
if ($LASTEXITCODE -ne 0) { throw 'Gradle build or run failed' }
```

On Linux/macOS, use `./gradlew`. Distinguish the launcher/daemon JVM info in `--version`, the list of detected JDKs in `javaToolchains`, and the JDK selected for tasks in `showPracticeJdk` or task logs. Having a JDK in the detected list does not mean tasks selected that JDK.

Gradle must locate a JDK that satisfies the requirement. If none is found, install or configure the JDK location, or use the project's configured toolchain provisioning mechanism. Declaring `JavaLanguageVersion.of(25)` does not imply every machine will download a JDK automatically without additional configuration.

If a project has no tests, the `test` task may report `NO-SOURCE`; in that case, no test JVM executed code. For projects with tests, verify that tests actually run and inspect the runtime from inside the tests. See [Java Plugin tasks](https://docs.gradle.org/current/userguide/java_plugin.html).

### 8.3. When the Daemon or Custom Settings Cause Unexpected Results

After switching JDKs, check IDE JVM settings, `org.gradle.java.home`, and daemon JVM criteria if the project uses that feature. Task toolchains do not automatically switch the JVM running the daemon.

You can stop the daemon of the active Gradle version and rebuild to eliminate confusion while diagnosing:

```powershell
.\gradlew.bat --stop
.\gradlew.bat --version
.\gradlew.bat clean build run --info
```

Stopping the daemon does not fix a misconfigured JDK path. Locate the effective selection, fix it, and re-verify the task paths.

## 9. Aligning the IDE with the Build Configuration

### 9.1. IntelliJ IDEA

Check the configuration layers matching how you run the exercise:

1. Add the actual JDK to the IDE's SDK list; select the JDK root directory.
2. Select Project SDK 25 and let practice modules inherit it unless an exercise requires otherwise.
3. Select the language level matching the target release and disable preview for this exercise.
4. In Run/Debug configurations for the application and tests, verify the selected JRE/JDK.
5. Reload the project from Maven or Gradle after changing the build file.

Project SDK and module SDK are separate settings; a module can retain an old SDK even after the Project SDK changes. See [IntelliJ IDEA SDK configuration](https://www.jetbrains.com/help/idea/sdk.html).

For Maven, also check **JDK for importer** and **Maven Runner JRE**. The JVM used to import or run Maven goals does not by itself prove the compiler selected the right toolchain. See [Maven integration in IntelliJ IDEA](https://www.jetbrains.com/help/idea/maven-support.html).

For Gradle, check **Gradle JVM**, select the project Wrapper, and keep build/run/test execution consistent. In this lesson, using Gradle to build and run tests adheres to the declared task configuration. If using a separate IDE runner, check that runner's runtime separately. See [IntelliJ IDEA Gradle settings](https://www.jetbrains.com/help/idea/gradle-settings.html).

Exact names or locations of some settings may vary across IDE versions; match by the roles above. The runtime used to launch the IDE itself may be managed separately by the IDE and does not need to be changed merely to switch a project's JDK.

### 9.2. Visual Studio Code

Use **Java: Configure Java Runtime** to inspect project runtimes. You can map installed JDKs in the appropriate user or workspace settings:

```json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-25",
      "path": "C:/Java/jdk-25",
      "default": true
    }
  ]
}
```

`default: true` applies to Java folders not managed by a build tool. For Maven/Gradle projects, you still must update `pom.xml` or the Gradle build and re-import. The JDK running the language server is a separate configuration layer; check the extension's requirements if that layer fails. See [managing Java projects in VS Code](https://code.visualstudio.com/docs/java/java-project).

After configuring, run `JdkAlignmentDemo` via the IDE Run button and via the Wrapper in the terminal. Compare `java.home`, major version, and the small business output in the example. If the two differ, you have evidence to locate a runner using an unexpected JDK.

## 10. Preview: Enable Only When an Exercise Actually Requires It

A feature that was in preview in Java 22 may have different syntax or APIs once finalized. For modern exercises, use the permanent form at the target release and drop preview flags if no preview features remain in use.

Rules to remember:

- Preview is tied to a specific release.
- The compiler using preview must belong to that exact release; do not use JDK 25 with `--enable-preview --release 22` to reproduce Java 22 preview features.
- A program depending on preview must have preview enabled at runtime and in all relevant runners; enabling it in the IDE or compiler alone is insufficient.
- For `_` in this example, preview must remain off.

See [Oracle's rules for compiling and running preview features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html). Do not use `--enable-preview` as a catch-all fix for unfamiliar syntax errors.

## 11. Symptom-Based Diagnosis

| Symptom | Hypothesis to Check | Verification or Fix Step |
| --- | --- | --- |
| `java` is 25 but `javac` is 21 | The two commands point to different installations | Inspect `Get-Command -All`, `PATH`, and absolute paths |
| `release version 25 not supported` | The actual compiler does not yet support release 25 | Inspect compiler toolchain and `javac --help`; switch to the contracted compiler |
| `UnsupportedClassVersionError` | The runtime is loading a class compiled for a newer version than it supports | Inspect the class name in the error; compare executing JVM and class file, including dependencies |
| IDE flags `_` as an error while Wrapper builds | IDE language level, SDK, or analyzer is unsuitable | Check SDK, language level, IDE Java version support, then reload the build |
| IDE runs fine but terminal fails | Terminal resolves a different Java than the Run configuration | Compare `java.home` across both runs |
| Maven reports no matching toolchain | POM requirement does not match machine JDK mapping | Inspect `toolchains.xml`, version labels, and actual `jdkHome` |
| Gradle cannot find toolchain | Required JDK is missing or undetected | Inspect `javaToolchains`, JDK location, and toolchain provisioning config |
| Gradle fails before compile phase after changing Java | Wrapper or plugin is incompatible with the build JVM | Check the compatibility matrix and daemon JVM |
| Tests fail with class version error while main runs | Test JVM and application JVM differ | Inspect Surefire/Gradle Test launcher or IDE test runner |
| `NoSuchMethodError` after a successful build | Runtime API or dependency versions do not match | Inspect method/class in error, target release, and actual classpath |
| `verify` or `build` passes with no test JVM evidence | No tests exist, tests were skipped, or excluded | Check executed test count and log runtime from inside tests |

These are starting hypotheses, not strict one-to-one mappings. For instance, `UnsupportedClassVersionError` can originate from a plugin built with a newer Java than the JVM running Maven/Gradle, before the compiler touches application code. Identify the failing process and class before changing configuration.

## 12. Repeatable Workflow for Each Exercise and CI

1. **Read exercise requirements:** identify finalized features, target release, and runtimes to verify.
2. **Select the compiler JDK:** configure a toolchain instead of relying on whichever JDK happens to be first on `PATH`.
3. **Check the terminal:** record version info and the `java` and `javac` paths needed for reproducibility.
4. **Check the Wrapper:** confirm the build tool version and the JVM running it are compatible.
5. **Align the IDE:** Project/module SDK, language level, build JVM, and Run/Debug runners.
6. **Run a clean build once after changing contracts:** avoid drawing conclusions from stale classes; use separate output directories when testing multiple releases with `javac`.
7. **Run actual verification:** compile the lesson feature, run main, run tests if present, and inspect the runtime from that process itself.
8. **Repeat with the Wrapper outside the IDE:** passing only inside the IDE does not prove another machine can build.

On CI, apply the exact same contract as on local machines: provide the expected JDK, use the committed Wrapper, configure toolchains, and run the same verification commands. When using build or runtime containers, inspect the JDK inside each container; the host JDK does not govern the runtime inside them.

Keep version requirements in shared build files, and keep JDK install locations in machine or CI environment configuration. When two machines share the same major version yet behave differently, add vendor, patch version, architecture, dependencies, and launch configuration to your diagnostic evidence.

## 13. Practice Exercise and Completion Criteria

Follow these steps in sequence in your practice project:

1. Run the terminal checks, recording `JAVA_HOME` and the paths of both executables.
2. Compile and run `JdkAlignmentDemo` directly with release 25.
3. Choose Maven or Gradle, apply the template configuration, and build with the Wrapper.
4. Run again via the IDE; compare `java.home` against the terminal run.
5. Compile the same source with `--release 22` into a separate `out22` directory and inspect the major version with `javap`.
6. Run the `out22` build on Java 25 and explain why the runtime is still 25.
7. Trigger a controlled failure by running on Java 25 while passing expected runtime 22: `java -cp out22 lab.JdkAlignmentDemo 22`. The program must report a runtime mismatch; run again expecting 25 to finish.

You meet the criteria when you can identify:

- Which JDK and path the compiler actually used.
- Where the target release is defined in the build file.
- Whether the build tool JVM and application JVM match the contract.
- How the test JVM is selected, and whether tests actually executed.
- How the IDE derives configuration from the build and how to spot a separate runner using another JDK.
- Why the `_` example runs without enabling preview.

The goal is a practice project with clear configuration verified per process. When switching exercises or upgrading JDKs, repeat this workflow rather than continuing to rely on an unverified environment.
