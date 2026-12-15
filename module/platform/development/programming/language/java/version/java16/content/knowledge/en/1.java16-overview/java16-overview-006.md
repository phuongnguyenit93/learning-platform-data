# Aligning the JDK Across IDE, Compiler, and Runtime Environment

> **Chapter:** Java 16 Overview  
> **Scope:** Explicitly configure which JDK is used by your IDE, Maven/Gradle, compiler, test runner, and application. Practical examples use a currently supported LTS JDK to compile against a Java 16 baseline; there is no need to keep an end-of-life Java 16 runtime as your default environment.

## Learning Objectives

After completing this lesson, you will be able to:

1. Recognize that an IDE, build tool, compiler, and runtime may each be using different JDKs.
2. Choose a vendor-supported LTS JDK as your primary development environment.
3. Align Project SDK, Maven/Gradle JVM, compiler toolchain, and application runtime.
4. Use `--release 16` to validate Java 16 syntax, APIs, and bytecode on a modern JDK.
5. Verify actual versions across terminal, IDE, CI, and containers.
6. Diagnose common failures caused by compiler and runtime mismatches.

## 1. Why Can One Project Involve Multiple JDKs?

A development machine may have multiple JDKs installed to serve different projects. An IDE can also run on its own Java runtime while the project compiles with another JDK and the application executes on a third runtime.

For example, a team might:

- Run IntelliJ IDEA on the runtime required by that IDE version.
- Open the project with Project SDK set to JDK 25.
- Run Maven or Gradle on JDK 25.
- Use a JDK 25 compiler toolchain while setting `--release 16`.
- Run unit tests and the application on JDK 25.
- Package a container with an approved LTS JDK runtime.

This is a valid configuration as long as each layer is explicitly declared and compatible. **Aligning JDKs does not mean every component must share the exact same version number**; what matters is knowing which component uses which JDK, why, and being able to verify it.

Java 16 was a non-LTS feature release and has reached end of updates. When learning finalized Java 16 features, use a currently supported LTS JDK (such as JDK 25 as of November 27, 2026) and set your baseline with `--release 16`. If a legacy system is genuinely forced to run on a Java 16 runtime, treat that as a migration constraint to plan around rather than making an unsupported runtime the default for new projects.

## 2. Distinguishing Where JDKs Are Configured

| Component | What It Determines | How to Verify |
| --- | --- | --- |
| **IDE runtime** | JVM used to launch the IDE itself and its plugins | Runtime info in the IDE's About/diagnostics dialog |
| **Project SDK / Installed JDK** | JDK the IDE uses for code analysis, completion, and project defaults | Project Structure, Java Build Path, or workspace settings |
| **Build tool JVM** | JVM executing the Maven or Gradle process | `mvn -version`, `gradle --version` |
| **Compiler toolchain** | JDK actually running `javac` during builds | Maven/Gradle toolchain config and build logs |
| **Language/API release** | Target language level, platform APIs, and bytecode version | `--release 16` or equivalent build property |
| **Test runtime** | JVM executing unit/integration tests | Test task/toolchain config and test process logs |
| **Application runtime** | JVM running the app locally, on a server, or in a container | `java --version` in the actual execution environment; process system properties |
| **Packaging JDK** | JDK providing tools to build runtime images or app packages | `jlink --version`, `jpackage --version`, and packaging pipeline |

Two commonly confused concepts:

- **Project SDK** tells the IDE which platform libraries and JDK to use when indexing and analyzing the project. It does not automatically ensure Maven/Gradle or CI use that same JDK.
- **`--release`** sets the compiler baseline. It does not select which JVM runs the application, nor does it replace test or production runtime configuration.

Flow diagram:

```mermaid
flowchart TD
    A["IDE and Project SDK"] --> B["Maven / Gradle JVM"]
    B --> C["Compiler toolchain JDK"]
    C --> D["--release 16"]
    D --> E["Class file major 60"]
    E --> F["Test runtime"]
    E --> G["Application runtime"]
    G --> H["Server / container / desktop"]
    I["JDK for packaging"] --> H
```

## 3. Choosing a Standard JDK for Your Team

Before configuring IDEs, define the project's standard JDK:

1. Select a vendor-maintained LTS JDK line that receives security patches.
2. Verify that frameworks, build plugins, libraries, servers, and deployment platforms support that JDK line.
3. Explicitly record both the build JDK and the minimum supported runtime.
4. Set the language/API level with `--release` if you need a baseline lower than the build JDK.
5. Update CI and container images to follow the same policy.

Example learning configuration:

| Component | Recommended Configuration |
| --- | --- |
| Primary JDK on machine | JDK 25 LTS from your chosen vendor |
| IDE runtime | Runtime supported by the IDE; may differ from Project SDK |
| Project SDK | JDK 25 |
| Maven/Gradle JVM | JDK 25 |
| Compiler toolchain | JDK 25 |
| Java release for this lab | `16` |
| Test runtime | JDK 25 |
| Application runtime | JDK 25 or an LTS line approved for the system |

With this setup, source code uses only Java SE language features and APIs available in Java 16, class files target major version 60, and tests/execution run on a modern runtime. This works well for learning and validating a Java 16 baseline without installing an end-of-life Java 16 runtime.

If a new project does not require Java 16 compatibility, set the release to the project's actual baseline instead of keeping `16` just because you are studying this module.

## 4. Verifying the JDK in the Terminal

First inspect the compiler and runtime resolved by your shell. Run the commands in the exact terminal you will use to build.

### Windows PowerShell

```powershell
java --version
javac --version
javap --version
mvn -version
gradle --version

Get-Command java, javac | Select-Object Name, Source
$env:JAVA_HOME
```

`Get-Command` shows which executable paths PowerShell resolves. `mvn -version` and `gradle --version` show which JVM the build tools use; these may differ from `java --version` if `JAVA_HOME`, wrappers, or daemons differ.

To set the JDK in the current PowerShell window (replace with your actual path):

```powershell
$env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-25"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java --version
javac --version
```

These commands affect only the current terminal session. For persistent settings, use Windows Environment Variables or your organization's workstation setup process, then open a new terminal to verify.

### Linux and macOS

```bash
java --version
javac --version
javap --version
mvn -version
gradle --version

command -v java
command -v javac
printf '%s\n' "$JAVA_HOME"
```

Set the environment for the current shell once you know the JDK path:

```bash
export JAVA_HOME="/path/to/jdk-25"
export PATH="$JAVA_HOME/bin:$PATH"

java --version
javac --version
```

`JAVA_HOME` points to the JDK root directory; `PATH` must contain `bin`. If multiple JDKs are installed, check all resolved paths before modifying shell startup files.

### Reading Process JVM Details

```bash
java -XshowSettings:properties -version
```

Check these properties:

- `java.version`: Java runtime version.
- `java.vendor`: distribution vendor.
- `java.home`: actual runtime directory.
- `java.vm.name`: JVM implementation name.
- `java.vm.version`: JVM implementation version.

This reports the JVM launched by `java`. To know what a server application or container process is using, inspect **inside that exact environment or process** rather than inferring from your development laptop.

## 5. Configuring the IDE

IDEs expose several JDK-related settings. Set Project SDK and language level to match your build configuration, and verify which JVM the IDE uses to invoke Maven or Gradle.

### IntelliJ IDEA

Check the equivalent settings in your project configuration:

1. **Project SDK:** select the standard JDK (e.g., JDK 25).
2. **Project language level:** match source requirements; if the project uses `--release 16`, pick the corresponding language level or let the IDE import it from Maven/Gradle.
3. **Module SDK:** ensure individual modules do not override Project SDK with an older JDK.
4. **Maven/Gradle JVM:** select the JDK that the build tool should use.
5. **Run configuration:** verify the JRE/JDK used to run the app and tests.

If a project is managed by Maven or Gradle, prefer syncing settings from the build file. Avoid custom IDE-only settings that compile differently from CI.

The IDE runtime is the JVM that launches IntelliJ and has its own requirements per IDE version. Do not swap the IDE's internal boot runtime just to change your project's JDK; change Project SDK or Maven/Gradle JVM in the proper settings.

### Eclipse

In Eclipse, inspect:

- **Installed JREs:** add the standard JDK (select the JDK root directory).
- **Java Build Path:** select the appropriate JRE System Library for the project.
- **Java Compiler:** set compliance/language level to match the project baseline.
- **Execution Environments:** map the Java environment required by the project to an installed JDK.
- **Run Configurations:** verify the JRE used when launching the application or tests.

Exact labels vary slightly by Eclipse version. If the project uses Maven or Gradle, also inspect toolchain configuration in the build file, since the IDE may re-import settings from it.

### Visual Studio Code

With Java extensions, check the JDK used for the Java language server and the runtimes configured for projects. For example, in workspace settings:

```json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-25",
      "path": "C:\\Program Files\\Eclipse Adoptium\\jdk-25",
      "default": true
    }
  ]
}
```

The path above is only an example; replace it with your actual JDK directory. The Java extension's runtime setting helps select the JDK for projects; the JDK that launches the language server has its own setting depending on the extension version. Maven/Gradle builds still need independent verification via wrappers and toolchains.

## 6. Aligning Maven

Two layers must be distinguished: **the JDK running Maven** and **the release level against which source code is compiled**.

### Checking the JVM Running Maven

Run:

```bash
mvn -version
```

Read the Java version and Java home lines. That is the JVM running Maven. If it does not match your standard JDK:

1. Check `JAVA_HOME`.
2. Check which Maven executable is resolved.
3. Open a new terminal after changing environment variables.
4. Check Maven configuration in your IDE and CI.

### Setting the Java Release in `pom.xml`

With a `maven-compiler-plugin` version that supports `maven.compiler.release`:

```xml
<properties>
    <maven.compiler.release>16</maven.compiler.release>
</properties>
```

This property instructs the compiler to validate code against Java 16. Maven itself can still run on JDK 25. When using Maven Toolchains, the compiler plugin can receive a different JDK from the JVM running Maven; inspect build logs/toolchain selection to verify the actual compiler.

Do not inspect only `pom.xml` properties: compiler plugins, test plugins, annotation processors, and other plugins may have their own JDK requirements. Use plugin versions compatible with both the build JDK and the chosen release setting.

## 7. Aligning Gradle

Gradle can use one JDK for its daemon/build process and a separate toolchain for compilation or test execution. `gradle --version` reports the JVM Gradle is using; Java toolchains determine the JDK for toolchain-aware tasks.

Gradle Kotlin DSL example choosing JDK 25 as the toolchain and Java 16 as the release:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 16
}

tasks.withType<Test>().configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
```

In this example:

- JDK 25 is the compiler toolchain.
- `options.release = 16` locks language rules, platform APIs, and target bytecode.
- The test task uses a JDK 25 launcher.

If you have `JavaExec` tasks, configure their launcher explicitly when they require a specific runtime. Use a Gradle version that supports JDK 25 and check the daemon JVM; do not assume the daemon uses JDK 25 solely because Java toolchain 25 is declared.

To verify:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean test
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`. If `javaToolchains` is unavailable in your Gradle version, check task logs and Gradle's toolchain documentation for that version.

## 8. Aligning Test Runtime and Deployment Runtime

Successful compilation does not prove the application runs properly in the target environment. Verify the test JVM, local run JVM, and production/container JVM.

### Checking Inside the Application Itself

You can print runtime details on startup in diagnostic environments:

```java
public class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println("java.version = " + System.getProperty("java.version"));
        System.out.println("java.vendor  = " + System.getProperty("java.vendor"));
        System.out.println("java.home    = " + System.getProperty("java.home"));
        System.out.println("vm.name      = " + System.getProperty("java.vm.name"));
        System.out.println("vm.version   = " + System.getProperty("java.vm.version"));
    }
}
```

This reveals the actual runtime executing the process. In production applications, write these details only to startup logs or controlled diagnostic endpoints; do not expose internal system details publicly to end users.

### Checking Containers

The JDK on the host machine does not determine the runtime inside a container. An image may contain a different JRE/JDK, or a floating tag may have updated to a newer version. Inspect from inside the image:

```bash
docker run --rm --entrypoint java your-image:tag --version
```

In CI pipelines, use base images from an approved JDK line, check the version after building the image, and pin image digests when reproducible builds are required. Do not rely on ambiguous tags like `latest` in version-controlled environments.

### Alignment Verification Table

| Checkpoint | Expected Result in Example |
| --- | --- |
| Project SDK | JDK 25 |
| `mvn -version` or `gradle --version` | Build tool running on team-approved JDK |
| Compiler toolchain | JDK 25 |
| Compiler release | 16 |
| `javap -verbose` | `major version: 60` |
| Unit/integration tests | Configured test JVM, e.g., JDK 25 |
| Application/container runtime | Approved LTS JDK, e.g., JDK 25 |
| App `java.home` log | Points to the chosen actual runtime |

If production runtime must be a different version, explicitly document the difference and run tests on that exact version. Do not treat passing results on JDK 25 as sufficient proof for another runtime.

## 9. Diagnostic Workflow When JDKs Are Misaligned

When encountering "works in IDE, fails in Maven/CI" or "builds fine, fails in production," check in order:

1. Record `java --version` and `javac --version` in the terminal being used.
2. Record Java home from `mvn -version` or JVM info from `gradle --version`.
3. Verify Project SDK, module SDK, language level, and IDE run configurations.
4. Inspect Maven/Gradle toolchain and release target in the build files.
5. Inspect which JDK the test task actually uses.
6. Run `javap -verbose` on class files and inspect the dependency tree for libraries requiring a newer JDK.
7. Check `java --version` and `java.home` inside the actual server or container.
8. Run unit/integration tests on the minimum runtime the project claims to support.

Troubleshooting flow:

```mermaid
flowchart TD
    A["JDK mismatch error"] --> B["Verify java and javac"]
    B --> C["Verify Maven/Gradle JVM"]
    C --> D["Check IDE Project SDK and Run Config"]
    D --> E["Check toolchain and release"]
    E --> F["Check test runtime and dependencies"]
    F --> G["Verify runtime in server/container"]
    G --> H["Re-run tests on target environment"]
```

## 10. Common Errors

| Symptom | Likely Cause | How to Resolve |
| --- | --- | --- |
| IDE accepts new syntax, terminal fails | Project SDK differs from JDK in `PATH` or build tool | Check `javac --version`, Project SDK, and Maven/Gradle JVM |
| `java --version` and `javac --version` differ | Executables come from two different JDKs | Check `PATH`, `JAVA_HOME`, and installation order |
| `mvn -version` shows a different JDK from terminal | Maven uses `JAVA_HOME` or an IDE-specific setting | Align Maven JVM and toolchain |
| Gradle daemon runs a different JDK from compiler toolchain | Daemon JVM and Java toolchain are separate settings | Check `gradle --version`, toolchain, and daemon configuration |
| `release version 16 not supported` | Compiler is too old or wrong `javac` invoked | Use a compiler from a JDK that supports release 16 |
| `NoSuchMethodError` at runtime | Runtime lacks API or dependency version conflict | Check API baseline and dependency tree |
| `UnsupportedClassVersionError` | Runtime cannot read dependency class files | Check dependency major versions and upgrade runtime or rebuild |
| Works locally, fails in container | Container uses a different runtime or native library | Inspect the image from inside and run tests in container |
| Tests run on a different JDK from the app | Test launcher or Run Configuration differs from deployment runtime | Explicitly declare test launcher and verify in logs |

## 11. Team Conventions for Keeping Configuration Consistent

For any Java project, document clearly in developer docs or build files:

- JDK vendor and major version used for builds.
- JDK JVM required to run Maven/Gradle.
- Compiler toolchain and release target.
- JDK/runtime used for unit and integration tests.
- Production/container runtime.
- Patch update cadence and version verification checks in CI.

Keep release configuration in version-controlled build files. Use Maven Wrapper or Gradle Wrapper to standardize build tool versions; wrappers do not install or enforce a JDK by themselves, so still configure JDK toolchains and CI environments explicitly.

Do not force IDE runtime, compiler, test, and production runtimes to be identical if there is a sound technical reason to separate them. Document each version's role explicitly and verify via commands and logs rather than relying only on GUI settings.

## 12. Practice Exercises

### Exercise 1 — Find Which JDK Is Invoked

On your machine, run `java --version`, `javac --version`, and `mvn -version` or `gradle --version`. Record paths and versions; explain why the results might differ.

### Exercise 2 — Configure a Java 16 Baseline

Choose a currently supported LTS JDK. Create a program using `record`, pattern matching for `instanceof`, and `Stream.toList()`. Configure `--release 16`, compile, and verify major version 60 with `javap`.

### Exercise 3 — Align IDE and Build Tool

Open a Maven or Gradle project in your IDE. Record the Project SDK, Maven/Gradle JVM, compiler toolchain, release target, and test runtime. Fix any setting that is ambiguous or inconsistent.

### Exercise 4 — Inspect a Container Runtime

Run `java --version` inside an application container image. Compare it with the JDK on your host machine and explain why the two environments can differ.

### Exercise 5 — Analyze a Failure

A project compiles on JDK 25 with `--release 16`, but CI runs tests on JDK 11 and fails while loading classes. Identify which configuration is misaligned, inspect bytecode/dependencies, and propose the appropriate fix.

## Official Documentation

- [The `javac` Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — compiler, `--release`, `--source`, and `--target`.
- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html) — guidance on migrating JDKs and compiling for older targets.
- [Maven Compiler Plugin — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — configuring release in Maven.
- [Maven Toolchains Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html) — selecting JDK toolchains for Maven plugins.
- [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — JDK selection for compiler, test, and Java execution tasks.
- [IntelliJ IDEA — SDKs](https://www.jetbrains.com/help/idea/sdk.html) — configuring SDKs for the IDE and project.
- [Eclipse — Java Build Path](https://help.eclipse.org/latest/index.jsp?topic=%2Forg.eclipse.jdt.doc.user%2Freference%2Fref-properties-build-path.htm) — configuring JRE System Library and build paths.
- [VS Code Java Runtime Configuration](https://code.visualstudio.com/docs/java/java-project) — configuring runtimes for Java projects.
- [Eclipse Temurin Downloads](https://adoptium.net/temurin/releases/) — download LTS JDKs by OS and architecture.

**Rule of thumb:** Standardize on a supported LTS JDK, and declare Project SDK, build tool JVM, compiler toolchain, release target, and runtimes separately. For Java 16 lessons, use a modern JDK with `--release 16`; then verify class files, test runtimes, and deployment environments to make sure every component runs the intended version.
