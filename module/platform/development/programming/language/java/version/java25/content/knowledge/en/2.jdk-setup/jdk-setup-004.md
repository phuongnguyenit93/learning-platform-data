# Configuring Toolchains and Release Levels to Compile Java 25 Accurately

## 1. Context: “JDK 25 Is Installed” Does Not Mean the Project Compiles for Java 25

In a project spanning multiple developers and CI environments, the following situations frequently arise:

- The terminal shows `java --version` as 25, yet Gradle/Maven actually invokes a different `javac`.
- The IDE compiles cleanly, while CI fails with `release version 25 not supported`.
- Code compiles on a newer JDK while calling an API that does not exist in Java 25.
- An artifact runs on the developer machine but throws `UnsupportedClassVersionError` on the server.
- A build runs under JDK 25 yet still emits Java 21 bytecode due to an older release setting.

Therefore, **installed JDKs**, the **JVM running the build tool**, the **JDK used to compile**, the **release level (`--release`)**, and the **JVM executing the application** must be kept distinct.

The lesson **Configuring Toolchains and Release Levels to Compile Java 25 Accurately** belongs to the **JDK 25 Setup** chapter of module **JAVA_VERSION_JAVA25**. The module focuses on Java 25 capabilities that remain useful in modern Java, including compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, the KDF API, AOT cache, JFR, and evaluating JDK upgrade impact. This lesson establishes an **accurate compilation pipeline** for those topics.

It uses only configuration methods and tools **still applicable at the time of writing (November 27, 2026)**. Java 25 is an LTS release; even though Java 27 has launched, JDK 25 remains a common target for applications requiring a long support lifecycle. Primary examples use **finalized Java 25 features**, without requiring preview flags.

### 1.1. Expected Outcomes

Learners should be able to:

1. Inspect JDK 25 locally and distinguish `java` from `javac`, the Maven JVM, and the Gradle daemon JVM.
2. Use **Gradle Java toolchains** to select a Java 25 compiler and set `options.release = 25`.
3. Use the **Maven Compiler Plugin** with `release=25` alongside Maven Toolchains to select the compilation JDK independently of the JVM running Maven.
4. Compile directly with `javac --release 25` and run on Java 25.
5. Verify class file `major version: 69`, API compatibility, and that the test runtime uses the intended JDK.
6. Diagnose misconfigured toolchains, IDE/CI environment drift, and incompatible artifacts.

## 2. Five Java Configuration Layers to Separate

| Layer | Controls | Verification Command/Setting |
|---|---|---|
| **Installed JDKs** | JDKs present on the machine/runner | JDK folders, `java --version`, `javac --version` |
| **Build tool JVM** | JDK running the Gradle daemon or Maven | `./gradlew --version`, `mvn -version` |
| **Compilation toolchain JDK** | `javac`, `java`, `javadoc` set used for toolchain-aware tasks | `./gradlew javaToolchains`, Gradle `--info`, Maven toolchain logs |
| **Release target** | Allowed Java SE language, APIs, and class-file format | Gradle `options.release.set(25)`, Maven `<release>25</release>`, `javac --release 25` |
| **Execution JVM** | JDK/JRE running tests and deployed apps | Test Java version, `java --version` in container/server |

**Toolchain** and **release** complement each other:

- Choose **toolchain 25** to request a JDK 25 compiler/runtime even when the build tool starts on a different JDK.
- Choose **release 25** so the compiler enforces Java 25 syntax, Java SE 25 public APIs, and generates class files targeting Java 25.
- Run **tests and the application on Java 25 or a compatible JVM** to verify library linkage and runtime behavior.

Do not rely solely on `JAVA_HOME` or an IDE's “Project SDK” setting. They influence launch and fallback behavior, but do not replace explicit toolchain declarations in the build script.

### 2.1. Differences Between `--release`, `--source`, and `--target`

| Option | Controls | Prevents Accidental Use of Newer JDK APIs? |
|---|---|---|
| `--release 25` | Syntax, Java SE 25 platform APIs, class-file target 25 | **Yes**, for platform APIs checked by `javac` |
| `--source 25` | Syntax/language rules | Does not restrict platform APIs by itself |
| `--target 25` | Class-file target | Does not restrict syntax or APIs by itself |
| Java toolchain 25 | Selects the Java 25 compiler/test toolset | Selects the JDK only; does not set cross-compile target if different |
| `JAVA_HOME` | Environment-dependent default launch JDK | No |

**Current recommendation:** for projects targeting Java 25, declare both **toolchain 25** and **release 25**. Do not treat `sourceCompatibility`/`targetCompatibility` alone as enough to guard API usage; `--release` is much safer. For libraries outside the JDK, still select compatible dependencies and run runtime tests: `--release` does not validate third-party dependency APIs.

## 3. Installing and Verifying JDK 25

### 3.1. Choosing a Current JDK Release

Install a maintained OpenJDK 25 distribution—such as Eclipse Temurin, Microsoft Build of OpenJDK, or Oracle JDK—according to your organization's licensing and security update policy. In CI, pick an approved vendor and record exact image versions/digests where high reproducibility is required.

Do not download only a **JRE** lacking a compiler and expect `javac` to work. A JDK must provide tools such as `java`, `javac`, `javap`, `jar`, and `jdeps`.

Java 25 launched in September 2025 as an LTS release. Prefer a vendor-supported `25.0.x` patch at install time rather than anchoring on initial GA `25.0.0`, which has since received fixes.

### 3.2. Verification on Linux/macOS

```bash
java --version
javac --version
command -v java
command -v javac
echo "$JAVA_HOME"
```

Expected output, for example:

```text
openjdk 25.0.x ...
javac 25.0.x
```

Here `25.0.x` is an illustrative version pattern, not literal output. If `java` and `javac` report different major versions, inspect `PATH` and where each binary resolves.

A shell session can select JDK 25 as follows (replace the path with your actual install directory):

```bash
export JAVA_HOME=/opt/jdks/jdk-25
export PATH="$JAVA_HOME/bin:$PATH"
java --version
javac --version
```

This change applies only to that shell session. For persistence, use your OS or runner environment configuration per project policy.

### 3.3. Verification on Windows PowerShell

```powershell
java --version
javac --version
Get-Command java
Get-Command javac
where.exe java
where.exe javac
$env:JAVA_HOME
```

To inspect an installed JDK without changing machine settings, invoke its executables by absolute path:

```powershell
& "C:\Dev\jdks\jdk-25\bin\java.exe" --version
& "C:\Dev\jdks\jdk-25\bin\javac.exe" --version
```

To switch the JDK **for the current PowerShell session only**:

```powershell
$env:JAVA_HOME = "C:\Dev\jdks\jdk-25"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
java --version
javac --version
```

These are sample paths, not default install locations. Ensure both `java` and `javac` come from JDK 25; `java --version` alone does not prove your project compiles with JDK 25.

## 4. Testing `javac --release 25` Directly

### 4.1. Standard Java Example Without a Build Tool

Create `src/demo/Hello25.java`:

```java
package demo;

public class Hello25 {
    public static void main(String[] args) {
        System.out.println("Java feature version: "
            + Runtime.version().feature());
    }
}
```

Compile with JDK 25:

```bash
javac --release 25 -d out src/demo/Hello25.java
java -cp out demo.Hello25
```

Output when executed on a Java 25 JVM:

```text
Java feature version: 25
```

`--release 25` targets Java 25; `-d out` places class files outside the source directory; `-cp out` tells the runtime where to locate `demo.Hello25`. If run on JDK 27, `Runtime.version().feature()` returns 27 even though the class file was compiled targeting Java 25. Hence the runtime must be verified separately.

### 4.2. Testing Finalized Java 25 Features

Java 25 **finalized** language features including compact source files and instance main methods (JEP 512), module import declarations (JEP 511), and flexible constructor bodies (JEP 513). They do not require `--enable-preview` in Java 25.

Example `HelloCompact.java`:

```java
void main() {
    IO.println("Compact Java 25 is ready");
}
```

Run in source-file mode on JDK 25:

```bash
java --source 25 HelloCompact.java
```

In Java 25, `java.lang.IO.println` is part of the standard API and `IO` is implicitly imported via `java.lang`. Note that older preview tutorials may show different I/O calls; this lesson uses the **finalized Java 25 syntax**.

Another example testing module imports (JEP 511):

```java
import module java.base;

public class JavaBaseImport {
    public static void main(String[] args) {
        List<String> names = List.of("Java", "25");
        System.out.println(String.join(" ", names));
    }
}
```

This compiles via `javac --release 25 JavaBaseImport.java`, because `import module java.base;` is a standard Java 25 feature. The directive brings exported public types of `java.base` into scope under Java rules, eliminating the need for `import java.util.List;` here.

**Important constraint:** if you lower the build target to `--release 21`, features **standardized in Java 25** are no longer permitted. Do not use `--enable-preview` to “patch over” incompatibility in production code that must run on Java 21.

### 4.3. Verifying the Class-File Version

For the compiled `demo.Hello25` class:

```bash
javap -verbose -classpath out demo.Hello25
```

Look for the line:

```text
major version: 69
```

According to the Java Virtual Machine Specification, class-file major version **69** corresponds to Java SE 25. Normal class files have minor version 0. If an application requires preview features, class files get minor version 65535 and require preview-enabled execution; that is **not the goal** of this setup.

| Class-File Major | Release | Meaning in This Context |
|---|---|---|
| 65 | Java 21 | Build is targeting 21 |
| 68 | Java 24 | Build is targeting 24 |
| **69** | **Java 25** | Correctly targets Java 25 |
| 70 | Java 26 | Build targets Java 26, off target |
| 71 | Java 27 | Build targets Java 27, off target |

A Java 21 JVM cannot load class files with major version 69. `UnsupportedClassVersionError` in that case indicates an outdated runtime JVM, **not** a bug in your Java 25 source code.

## 5. Gradle: Selecting Java 25 with Toolchains and Release

### 5.1. Checking Gradle Compatibility with Java 25

Per the **Gradle Compatibility Matrix**, Java 25 is officially supported for **toolchains starting in Gradle 9.1.0** and for **running Gradle on a Java 25 JVM starting in Gradle 9.1.0**. For projects targeting Java 25, use a project Gradle Wrapper at **Gradle 9.1+**, select compatible plugin versions, and verify in CI.

```bash
./gradlew --version
./gradlew -q javaToolchains
```

On Windows:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
```

`--version` shows the JVM running Gradle, which is **not enough to prove `JavaCompile` uses JDK 25**. The `javaToolchains` task shows which JDKs Gradle detects.

### 5.2. Gradle Kotlin DSL (`build.gradle.kts`)

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

Build commands:

```bash
./gradlew clean compileJava test
./gradlew compileJava --info
```

Explanation:

- `languageVersion = 25` tells Gradle to choose JDK 25 for toolchain-aware Java tasks.
- `options.release = 25` enforces Java 25 language, APIs, and bytecode in `javac`.
- The Gradle Java plugin generally propagates the selected toolchain to tests and javadoc; verify your actual build if custom Java tasks, Kotlin/Scala plugins, or separate test JVMs are configured.
- The build tool itself can run on a different JDK, while project code must still compile with JDK 25 as configured.

If your project already applies `java` or `java-library` via another plugin, avoid adding a duplicate `plugins { java }` block; place only the `java.toolchain` and `JavaCompile` configuration in the appropriate script.

### 5.3. Gradle Groovy DSL (`build.gradle`)

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
}
```

Both Kotlin and Groovy DSL configs express the same intent. Do not mix syntax from both DSLs in the same script.

### 5.4. When Gradle Cannot Find JDK 25

Gradle prefers a JDK 25 already discovered on the machine. **Automatic JDK downloading only works when a toolchain download repository/resolver is configured**; do not assume every runner can auto-download JDKs.

On compatible Gradle versions, one solution is configuring the Foojay resolver plugin in `settings.gradle.kts`:

```kotlin
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}
```

Or in `settings.gradle`:

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}
```

Follow your organization's network policies and approved JDK sources. Resolver plugins go in **settings**, not inside a module's `build.gradle.kts`. If your organization provisions JDKs internally or runners lack internet access, preinstall JDK 25 and configure approved paths rather than relying on dynamic downloads at build time.

To debug discovery, use Gradle properties like `org.gradle.java.installations.paths` or `org.gradle.java.installations.auto-detect` per toolchain docs. Avoid hard-coding a single developer's private path into version-controlled build scripts.

### 5.5. Checking Which JDK Gradle Actually Picks

```bash
./gradlew javaToolchains
./gradlew compileJava --info
./gradlew test --info
```

In `--info` output, inspect the compiler and test JVM paths/metadata when logged by Gradle, and compare against `javaToolchains`. Builds can serve tasks from cache or mark them `UP-TO-DATE`; to observe a real compile in a controlled check, modify source or pass `--rerun-tasks` deliberately.

**Keep distinct:**

- The JVM running the Gradle daemon (`./gradlew --version`).
- The compiler JVM selected by the Java toolchain.
- The JVM running tests and the application.
- The bytecode target via `options.release`.

At minimum verify both the compilation target **and** runtime; a line showing “Gradle running on Java 25” does not prove Java 25 bytecode.

## 6. Maven: Setting `release=25` and Selecting a JDK via Toolchains

The Maven Compiler Plugin forwards the `release` setting to `javac`. Maven Toolchains let a project compile with a specific JDK even when Maven itself launches on another JVM. Use both together on multi-JDK teams.

### 6.1. Current Configuration in `pom.xml`

The snippet below goes inside `<project>` in a POM (assuming groupId/artifactId/dependencies are already present). Plugin versions reflect official documentation at the time of writing:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                        <goal>select-jdk-toolchain</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <version>[25,26)</version>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>25</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Explanation:

- `maven.compiler.release=25` and `<release>25</release>` convey the same setting; both are shown for clarity in the POM, though **only one is necessary**. In real projects, pick a single consistent source—preferring the property when shared across modules.
- `maven-toolchains-plugin:select-jdk-toolchain` (introduced in 3.2.0, shown here with 3.3.0) scans installed JDKs and picks one matching `[25,26)`, i.e., any JDK 25.x without matching JDK 26.
- `maven-compiler-plugin` uses the toolchain-supplied JDK when properly toolchain-aware; `release=25` protects APIs and bytecode.
- `mvn -version` shows only the JDK **running Maven**, not which compiler is chosen. When a build toolchain is active, the compiler JDK may differ from the Maven runtime.

To avoid repetition in the POM, a cleaner variant is:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

while keeping the Compiler and Toolchains plugins as above and omitting `<configuration><release>25</release></configuration>` from the Compiler Plugin.

### 6.2. Discovering JDKs and Running a Maven Build

```bash
mvn -version

mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains

mvn --batch-mode clean verify
```

If the project includes the Maven Wrapper, prefer `./mvnw` or `mvnw.cmd` so developers and CI use the same Maven version. Discovery arrived in Maven Toolchains Plugin 3.2.0; for JDKs in non-standard paths, verify whether discovery finds them.

For diagnostics in permitted development environments, `mvn -X compile` reveals the selected compiler and toolchain. Debug logs may expose internal details, so never post full debug logs publicly.

### 6.3. When `~/.m2/toolchains.xml` Is Needed

The newer `select-jdk-toolchain` goal supports automatic JDK discovery. For environments where JDKs do not reside in standard locations, Maven continues to support `~/.m2/toolchains.xml` paired with the `toolchains:toolchain` goal.

Example `~/.m2/toolchains.xml` (substitute your real path and version):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>25.0.2</version>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/jdk-25.0.2</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

**Version note:** if the toolchain provides `25.0.2`, an exact match `25` in the legacy toolchain goal may **fail to match**. Use `[25,26)` to accept any `25.x` patch. `jdkHome` must point to the **JDK root directory**, not `bin/java`.

Legacy goal syntax compatible with `toolchains.xml`:

```xml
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
                <version>[25,26)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

This is an **alternative** to the `select-jdk-toolchain` block in Section 6.1; normal builds do not need both goals registered.

### 6.4. Maven Tests Must Also Run on a Compatible JVM

Toolchains can supply Compiler, Surefire/Failsafe, and Javadoc when those plugin versions support them. Still, exact behavior depends on plugin versions and configuration, so **verify the test runtime explicitly**. If the compiler produces Java 25 classes while Surefire runs tests on Java 21, tests can fail with `UnsupportedClassVersionError`.

Do not conclude tests ran on 25 merely because Maven printed `BUILD SUCCESS`; multi-module builds can skip tests or run test forks on a different JDK. Add a test checking `Runtime.version().feature()` (Section 9) for clear proof.

## 7. Choices When a Team Has Multiple JDKs

### 7.1. Do You Need JDK 25 Itself or Java 25 Bytecode?

There are two distinct scenarios:

| Need | Recommended Setup |
|---|---|
| Develop, build, and test **directly on JDK 25** | Java toolchain `25` + release `25` + runtime/test JDK 25 |
| Use a newer compiler JDK while **emitting Java 25 artifacts** | Newer compiler toolchain supporting `--release 25` + release `25`; test on JDK 25 |

In this lesson, the goal is **setting up JDK 25**, so prefer the first scenario. Using JDK 27 with `--release 25` can emit Java 25-compatible bytecode, but it does not prove builds and tests were verified on a JDK 25 compiler and runtime.

Changes in compiler or annotation processors can alter build output. When high reproducibility is required, pin the JDK vendor/patch and approved build container image alongside the major version.

### 7.2. Separating Gradle Daemon JVM, Maven Runtime JVM, and Compiler JDK

Example workstation with two JDKs:

```text
JDK 21: runs certain system tools
JDK 25: compiles and tests the Java 25 project

Gradle >= 9.1:
  Gradle daemon: may run on JDK 21
  Java toolchain: requests JDK 25
  JavaCompile --release: 25
  Test JVM: verify directly

Maven:
  mvn -version: may show JDK 21
  Maven Toolchains: selects JDK 25
  Maven Compiler --release: 25
  Surefire JVM: verify config and runtime
```

**Do not mistake** an IDE running Gradle on JVM 21 for a bug: if the Gradle version supports it and tasks select the Java 25 toolchain, that can be intentional. The real bug is omitting toolchain config so the compiler accidentally falls back to default JVM 21.

### 7.3. IDE Settings

In IntelliJ IDEA, verify:

- **Project SDK**: set to JDK 25 for the project.
- **Gradle JVM**: JVM used to launch Gradle, compatible with the Gradle Wrapper.
- **Gradle toolchain**: declared in the build script; verify actual Gradle import/build behavior.
- **Language level**: derived from Gradle/Maven project import rather than treating IDE settings as the sole source of truth.
- **Run configuration**: confirm execution and test JVMs are set to Java 25.

For Maven, check the Maven runner JVM and Toolchains Plugin; if the IDE compiles via its own internal builder rather than Maven/Gradle, verify IDE compiler options match `--release 25`. On teams, **build scripts and CI define the build contract**, and the IDE should stay synced to them.

## 8. Distinguishing Finalized vs. Preview Features in Java 25

JDK 25 contains both **finalized** features and **preview** features. Use stable, supported features in a standard setup; preview features require a deliberate decision for experimental projects.

Notable features **finalized in Java 25**:

| Feature | Status in Java 25 | Requires `--enable-preview`? |
|---|---|---|
| Module Import Declarations (JEP 511) | Finalized | No |
| Compact Source Files and Instance Main Methods (JEP 512) | Finalized | No |
| Flexible Constructor Bodies (JEP 513) | Finalized | No |
| Scoped Values (JEP 506) | Finalized | No |
| Key Derivation Function API (JEP 510) | Finalized | No |

Other Java 25 features remain in **preview/incubator/experimental** status and may change in later JDK releases. They are outside this standard setup lesson.

If a team decides to evaluate a *preview feature* of JDK 25 specifically, enable it consistently at **both compile and runtime**:

```bash
# Use only for approved preview experiments.
javac --enable-preview --release 25 MyPreviewExperiment.java
java --enable-preview MyPreviewExperiment
```

Do not enable `--enable-preview` unconditionally across an entire deployed Java 25 project, as preview specifications can change and preview class files carry special loading constraints. Do not carry over preview instructions from Java 21–24 once a feature is finalized or withdrawn—for example, **String Templates** was withdrawn from Java and must not be included in Java 25 upgrade exercises.

## 9. Verifying Test Runtime and Class-File Target

### 9.1. Writing a Runtime Contract Test

In a project using JUnit Jupiter, add a test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class JavaRuntimeContractTest {

    @Test
    void testsRunOnJdk25() {
        assertEquals(25, Runtime.version().feature(),
            "Test JVM must be JDK 25 per project contract");
    }
}
```

This test helps catch multi-JDK drift in CI/IDEs. It requires **exactly 25**, fitting this exercise. If a project intentionally tests both 25 and 27, adjust the assertion to reflect that matrix rather than keeping `==25` when multi-JVM testing is the goal.

### 9.2. Checking Class Files After Gradle

For `demo.Hello25` compiled via the Java plugin:

```bash
./gradlew clean compileJava

javap -verbose \
  -classpath build/classes/java/main \
  demo.Hello25
```

Look for `major version: 69` in the output. On Windows:

```powershell
.\gradlew.bat clean compileJava
javap -verbose -classpath build\classes\java\main demo.Hello25 |
  Select-String "major version"
```

Run `javap` from JDK 25. Adjust `-classpath` if your project defines custom source sets or output directories.

### 9.3. Checking Class Files After Maven

```bash
mvn --batch-mode clean compile
javap -verbose -classpath target/classes demo.Hello25
```

After packaging a JAR, verify the resulting artifact actually contains the newly compiled classes. In a multi-module Maven project with a parent POM and child modules, place release/toolchain settings where modules actually inherit and apply them—never inspect one module and assume all others target 25.

### 9.4. Guarding Against Accidental Java 26/27 API Usage

Compiling with `--release 25` on a newer compiler restricts Java SE APIs to level 25. A negative test should fail when code calls a Java SE API introduced only in 26/27. Do not invent a fictional or removed API just to test this; look up an actual post-25 API in official documentation if you need such a check.

Beyond `--release`, you must still verify third-party libraries, build plugins, and annotation processors support Java 25. The compiler cannot verify dependency runtime compatibility from your application's class-file major version alone.

## 10. Setting Up Java 25 in CI

A build is reliable only when developer machines and CI share the same contract. Example **GitHub Actions** workflow using `actions/setup-java@v6` (current documentation as of 2026), selecting Temurin JDK 25 and building with the Gradle Wrapper:

```yaml
name: Build with JDK 25

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - name: Install JDK 25
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '25'
          cache: gradle

      - name: Verify runtime and Gradle
        run: |
          java --version
          javac --version
          ./gradlew --version
          ./gradlew javaToolchains

      - name: Compile and test
        run: ./gradlew clean test
```

This assumes an executable `gradlew` script and Gradle Wrapper 9.1+ are committed. For Maven Wrapper projects, replace the build step with `./mvnw --batch-mode verify` and `cache: maven` while keeping the JDK 25 setup step.

Alternatively, CI can run inside an organization-approved JDK 25 container image without dynamic JDK downloads. Either way, record build metadata: JDK vendor/version, build-tool version, artifact SHA/checksum, and test results.

### 10.1. Common CI Pitfalls

- Setting `java-version: '25'` while the Gradle Wrapper is too old to understand JDK 25 toolchains.
- Running Maven under JDK 21 without toolchains, preventing the Compiler Plugin from using `--release 25`.
- Deploying a class-version-69 artifact into a Java 21 container runtime.
- Upgrading the runner JDK without upgrading test plugins or annotation processors, causing failures on valid code.
- Passing solely due to stale build caches; verify outputs and metadata rather than only job status.

If testing multiple runtimes while shipping for Java 25, parameterize the matrix over intended target JVMs while keeping the compile target at 25. A **Java 25-only** project does not need to pretend it supports Java 21.

## 11. Common Troubleshooting Table

| Symptom | Possible Cause | Check and Resolution |
|---|---|---|
| `error: release version 25 not supported` | Active `javac` is older than JDK 25 | Check `javac --version`, Maven/Gradle toolchains, and selected compiler |
| `No matching toolchains found` (Gradle) | Gradle cannot find JDK 25 or no resolver is configured | Run `javaToolchains`, install JDK 25, or configure download resolver |
| Gradle fails to start on JDK 25 | Outdated Gradle Wrapper | Upgrade to Gradle 9.1+ per compatibility matrix and compatible plugins |
| `mvn -version` shows JDK 21 while compiling 25 | Can be valid when Maven Toolchains select JDK 25 | Check toolchain logs and output bytecode |
| Maven `toolchain not found` | No matching JDK, wrong version range, or missed by discovery | Check discovered JDKs/`toolchains.xml`; use `[25,26)` for any 25.x |
| `UnsupportedClassVersionError` at runtime | Runtime JVM too old to load major 69 classes | Run on JVM 25+ or compile for a lower target if genuinely required |
| Build succeeds yet `major version: 65` | Release target is still 21 or stale output remains | Check `release`, script inheritance, rebuild, and `javap` |
| IDE passes while CLI fails | IDE uses a different SDK/JDK than build tool or mismatched toolchains | Align IDE import/build with Wrapper/POM and Java 25 toolchain |
| Compilation passes but tests crash | Test JVM/plugin incompatible with Java 25 | Check test runner JVM, plugin versions, and `Runtime.version().feature()` |
| Java 26/27 APIs compile despite target 25 | Missing `--release 25`; only bytecode target was set | Add `options.release` / `maven.compiler.release` and recompile |
| `JAVA_HOME` points to 25 yet `javac` differs | `PATH` prioritizes another JDK; Gradle/Maven selects another toolchain | Trace actual executable and configure toolchains |
| `--enable-preview` demanded for finalized Java 25 feature | Code or build uses older preview syntax or lower source level | Switch to finalized Java 25 syntax; enable preview only when truly needed |

### 11.1. Short Diagnostic Flowchart

```mermaid
flowchart TD
    A[Java 25 build fails] --> B{javac/toolchain version >= 25?}
    B -->|No| C[Install/select JDK 25, update Gradle/Maven]
    B -->|Yes| D{Is release target 25?}
    D -->|No| E[Set --release 25, fix POM/build script]
    D -->|Yes| F{Compile outputs class major 69?}
    F -->|No| G[Check task/module, cache, and output]
    F -->|Yes| H{Does test/runtime support class major 69?}
    H -->|No| I[Switch test/production JVM to 25+]
    H -->|Yes| J[Check dependencies, APIs, and app logic]
```

What matters is inspecting **which compiler was chosen**, **which release flag was passed**, and **which JVM runs the artifact**, rather than blindly tweaking `JAVA_HOME` without evidence.

## 12. Verifiable Hands-On Exercises

### Task A — Setup and Direct Compilation

1. Install a supported patched JDK 25 and record `java --version` and `javac --version`.
2. Create `src/demo/Hello25.java` as shown in Section 4.
3. Run `javac --release 25 -d out src/demo/Hello25.java`.
4. Run `java -cp out demo.Hello25` using JVM 25.
5. Verify major **69** via `javap -verbose -classpath out demo.Hello25`.
6. Test compact source syntax `void main()` with `IO.println` on Java 25 **without enabling preview**.

### Task B — Gradle Toolchain and Release

1. Use Gradle Wrapper **9.1+**.
2. Configure Java toolchain 25 and `options.release.set(25)`.
3. Run `javaToolchains` and `compileJava --info`.
4. Run `JavaRuntimeContractTest` to verify the test JVM.
5. Run `javap` on the class file in `build/classes/java/main` and save the output.

### Task C — Maven Toolchains and Release

1. Configure Maven Compiler Plugin `release=25`.
2. Use Maven Toolchains Plugin to select JDK 25.x and inspect discovery output.
3. Run `mvn --batch-mode clean verify`.
4. Verify the compiler JVM, test runtime, and `target/classes/demo/Hello25.class`.
5. Explain why `mvn -version` does not need to display Java 25 when Maven runs on another JDK while the toolchain uses 25.

### Task D — Intentional Misconfiguration Check

In an experimental copy of the project:

- Change `options.release` from 25 to 21 while keeping Java 25 code: identify the syntax/API error.
- Run a major-69 class on a Java 21 JVM: explain `UnsupportedClassVersionError`.
- Temporarily remove the toolchain while running the build on JDK 21: explain why `release 25 not supported` occurs.
- Restore the valid config, rebuild, and record the before/after delta.

Never run destructive tests on production branches or strip organizational configs. Perform these checks in a lab copy.

## 13. Acceptance Checklist

| Check | Passing Evidence |
|---|---|
| Installed JDK | Target `java` and `javac` report version 25.x |
| Compatible build tool | Gradle Wrapper ≥9.1 or compatible Maven and plugins |
| Compiler toolchain | Gradle/Maven selects JDK 25 for Java compilation |
| Release target | `options.release=25` or Maven Compiler `release=25` |
| Class-file version | `javap` prints `major version: 69` |
| Runtime test | `Runtime.version().feature()==25` test passes in lab |
| Stable Java 25 syntax | `void main()` + `IO.println` and module import compile without preview |
| API contract | No Java 26/27 APIs when targeting 25; dependencies checked |
| CI | Runner uses JDK 25, proper Wrapper/POM, build/test pass |
| IDE | IDE imports aligned build config and runs tests on target JVM |
| Artifact deployment | Production JVM supports at least class major 69 and compatible libraries |
| Evidence | Saved logs for versions, compile task, tests, and class-file inspection |

Learners complete this lesson when they can provide **three independent pieces of evidence**: JDK/compiler selected is Java 25, actual release target is 25, and class files/runtime behave compatibly—and explain why setting `JAVA_HOME` or bytecode target alone is insufficient.

## 14. Official References and Update Scope

All references below describe tools and APIs still in active use in modern Java; verify your exact tool and JDK releases when applying them:

- [Oracle JDK 25 — `javac` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, compilation model, and platform API enforcement.
- [Oracle — Preparing for Migration](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html): recommendation for `--release` over `-source`/`-target` when cross-compiling.
- [Java Virtual Machine Specification 25 — Chapter 1](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-1.html): class-file major version 69.
- [Oracle — Java SE 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): JEP 511, 512, and 513 finalized in Java 25.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): official Java 25 support in Gradle starting at 9.1.0.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): toolchains, `options.release`, and resolver setup.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): distinction between toolchain and release target.
- [Maven Compiler Plugin — Setting `--release`](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html): `maven.compiler.release` and the compiler plugin.
- [Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains): Maven toolchains, `toolchains.xml`, and plugin compatibility.
- [Maven Toolchains Plugin — `select-jdk-toolchain`](https://maven.apache.org/plugins/maven-toolchains-plugin/select-jdk-toolchain-mojo.html): JDK discovery and version ranges.
- [GitHub Actions — `setup-java`](https://github.com/actions/setup-java): CI setup for JDK 25, current action version, and Maven/Gradle caching.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/): Java 25 LTS and supported patches.
- [Oracle — Preview Language Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): enabling preview when genuinely needed, contrasted with finalized Java 25 features.

*Update scope: November 27, 2026.* Example versions of Gradle/Maven plugins and GitHub Actions reflect documentation verified as of this date. When updating a real build, consult compatibility matrices, plugin release notes, and your organization's JDK distribution policy before bumping versions; never carry forward obsolete JDK configuration workarounds just because legacy projects used them.
