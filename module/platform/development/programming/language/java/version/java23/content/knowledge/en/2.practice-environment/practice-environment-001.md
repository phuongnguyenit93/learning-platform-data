# Checking JDKs across Terminal, IDE, Build Tools, and Tests

## 1. Objectives and Scope of the Practice Lab

In the **Practice Environment** chapter of the `JAVA_VERSION_JAVA23` module, this lesson helps you prove **which JDK is actually compiling, generating documentation, and running the application or tests**, instead of looking only at a single `JAVA_HOME` value. This is especially important when trying improvements introduced around Java 23 such as **Markdown Javadoc (JEP 467)**, default **annotation processing** changes, tooling, and evolving preview features.

After completing this lesson, you should be able to:

1. Read and cross-check **`java`, `javac`, `javadoc`, `jar`, `javap`, `jshell`** from the terminal; locate the actual binaries via `PATH` and `JAVA_HOME`.
2. Distinguish between the **JDK running the IDE itself**, **Project/Module SDK**, **Run/Debug JRE**, **Gradle JVM**, **Maven runner/toolchain**, and **test JVM**.
3. Use a **dependency-free Java program** to log the version, vendor, runtime path, and JVM process; detect mismatches early using assertion checks.
4. Compile with **`--release 23`**, inspect **class-file major 67**, and verify Markdown Javadoc with the `///` syntax available since JDK 23.
5. Know when a build uses a different compiler JDK than the JVM running Maven/Gradle; configure Gradle Java Toolchains and Maven Toolchains properly.
6. Prove that **tests actually ran on the intended JDK**, not merely that test sources compiled; build a verification checklist for CI/CD and deployment runtimes.
7. Avoid confusing standard APIs with preview/incubator features, detect annotation processors that did not run, and establish an upgrade path to a supported JDK.

> **Status as of November 2026:** **JDK 23 is a non-LTS release and has passed its regular public update cycle**. Use it to study Java 23 changes in an environment that does not handle secrets or production traffic; in real-world work, choose a **vendor-supported JDK** (for example, Java 25 LTS) and repeat all verification checks. **JEP 467 — Markdown Documentation Comments** was delivered as a standard feature in **Java 23** and still applies on newer JDKs **without `--enable-preview`**. By contrast, the **Class-File API in Java 23 was in second preview (JEP 466)** and became final in Java 24 (JEP 484): simply changing the JDK can change compiler flags and APIs. Always note the feature release when evaluating stability.

**Knowledge scope:** This is a guide for verification and building a repeatable workflow, **not** a guide for continuing to run an end-of-life runtime in production. The Windows/macOS/Linux paths in examples are illustrative; substitute your actual JDK folders and wrappers rather than blindly copying user names or paths.

## 2. Six JDK Layers That Are Commonly Confused

```text
                        DEVELOPER / CI MACHINE
  +----------------------------------------------------------+
  | OS, CPU, PATH, JAVA_HOME                                 |
  |   |                                                      |
  |   +--> Terminal `java`, `javac`, `javadoc`               |
  |   |          |                                           |
  |   |          +--> Application launched directly from shell |
  |   |                                                      |
  |   +--> IDE bootstrap runtime (IDE/JBR/JDT process)       |
  |              |                                           |
  |              +--> Project SDK / language level           |
  |              +--> Run/Debug JVM                          |
  |              +--> IDE JUnit/Test JVM                     |
  |              |                                           |
  |              +--> Maven or Gradle (build JVM)            |
  |                        |                                 |
  |                        +--> Compiler JDK / toolchain     |
  |                        +--> Test JDK / test runner       |
  +----------------------------------------------------------+
                         |
                         v
         Packaged runtime / container / production service
         may be a DIFFERENT JDK and a different module graph
```

| Layer | What does it control? | Best way to observe |
|---|---|---|
| **Terminal launcher** | Determines which `java` and `javac` executables the shell finds | `command -v`, `Get-Command`, `where.exe`, `java -version`, `javac -version` |
| **IDE bootstrap JDK** | Runs the IDE itself or the language server | IDE About / runtime details; **do not** assume this is the Project SDK |
| **Project/Module SDK** | IDE code completion, syntax highlighting, compiler configuration | Project Structure / Java Build Path / Java Runtime UI |
| **Build JVM** | Runs Maven Core or the Gradle daemon and plugins | `mvn -version`, `./gradlew --version` |
| **Compiler toolchain** | Runs `javac`, chooses language/API/class-file target | Toolchain config + compiler logs + `javap -verbose` |
| **Run/Test JVM** | Executes the app and JUnit/test runner/Gradle Test/Surefire fork | **Print `System.getProperty("java.home")` inside that exact process** |
| **Production/runtime image** | Runs the packaged artifact, possibly via `jlink`, container, or service | Process command line + probe and runtime metadata |

A single build can have **Maven running on JDK 25, the compiler using JDK 23, and tests running on JDK 21**. That is not always a bug—for example, a project may intentionally cross-compile and test; **the bug is when the team does not know or has not verified that configuration**. Do not assume `mvn -v` determines the JDK of `javac` when toolchains are configured.

### 2.1. Version Names to Record Explicitly

| Field | Example | Meaning |
|---|---|---|
| `java.version` | `23.0.x` | Java feature/update version of the JVM |
| `java.vendor` | Oracle, Eclipse Adoptium, Azul, ... | Vendor; support, cryptography, and runtime packaging depend on the vendor |
| `java.home` | Path to JDK or custom runtime | The **actual** runtime directory of the process |
| `java.vm.name` | OpenJDK 64-Bit Server VM | VM implementation, not the Java language level |
| `Runtime.version().feature()` | `23` | Running feature release |
| `java.class.version` | `67.0` on Java 23 | Maximum standard class-file format recognized by the VM |
| `JAVA_HOME` | Path in environment | Only an **environment variable**; does not prove Java commands come from there |
| `--release 23` | Compiler option | Restricts source/API/class-file target; **does not choose which JDK runs the compiler** |

**Important distinction:** `java.class.version` represents the class format version, whereas `java.version` is the JVM release. `java.class.version=67.0` on Java 23 does **not** mean `java.version=67`.

## 3. Terminal Checks by Operating System

### 3.1. Linux / macOS — Shell Commands

```bash
# Check the first executables found on PATH:
command -v java
command -v javac
command -v javadoc
command -v jar
command -v javap
command -v jshell

# Check versions; note that java and javac can differ:
java --version
javac --version
javadoc --version
jar --version
javap -version

# JVM properties of the launcher actually running:
java -XshowSettings:properties -version

# JAVA_HOME is only for cross-checking, not a conclusion:
printf 'JAVA_HOME=%s\n' "${JAVA_HOME:-<not set>}"
```

On Linux, inspect symlinks after locating the launcher:

```bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
```

`readlink -f` is commonly available on Linux (GNU coreutils), **not an option available out of the box on all macOS systems**. On macOS, also run:

```bash
/usr/libexec/java_home -V
type -a java
type -a javac
```

`java_home -V` lists the JDKs detected by macOS; it **does not guarantee** that a service, IDE, or Gradle is using one of the JDKs on that list. When you need to pinpoint the exact runtime, use an **absolute path**:

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
```

Only run the commands above when `JAVA_HOME` **is set**, points to a full JDK, and contains `bin/java`/`bin/javac`. If your shell caches previously hashed executable paths, the shell lookup/cache can become stale after editing `PATH`; open a new terminal or refresh the shell's command cache, then check again.

### 3.2. Windows PowerShell

```powershell
$env:JAVA_HOME
Get-Command java -All | Select-Object Name, Source
Get-Command javac -All | Select-Object Name, Source
where.exe java
where.exe javac

java --version
javac --version
javadoc --version
java -XshowSettings:properties -version
```

**`where.exe`, not just `where`:** In PowerShell, `where` can be an alias for `Where-Object`, whereas `where.exe` searches executables along PATH.

Cross-check Java in `JAVA_HOME`:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version
```

If `$env:JAVA_HOME` is empty, that only indicates **the variable is not configured**, not that Java is missing. If the default launcher on PATH is JDK 21 while `JAVA_HOME` points to JDK 23, the two commands will return different outputs: fix PATH priority, IDE/build configuration, or select an absolute path, then re-run the probe.

### 3.3. Record a Baseline Before Changing Configuration

A minimal record might look like:

```text
OS/CPU:                         <OS + arch>
Terminal java binary:           <absolute path>
Terminal javac binary:          <absolute path>
java --version:                 <vendor, full build>
javac --version:                <version>
JAVA_HOME:                      <path or unset>
JVM java.home:                  <path>
java.class.version:             <67.0 on Java 23>
Target version of application:  <23 or another release>
IDE project SDK / Run JRE:      <paths>
Build tool JVM / toolchain:     <paths>
Test JVM / test reports:        <paths>
```

**Do not dump all environment variables** (they may contain tokens or secrets). Collect only JDK data and properties needed for diagnostics; avoid placing private machine data in public tickets.

## 4. The `JdkFingerprint` Program: Evidence from the Running JVM Itself

Create **`JdkFingerprint.java`** in your personal lab directory:

```java
import java.lang.management.ManagementFactory;
import java.util.Optional;

public final class JdkFingerprint {

    private static void show(String key) {
        System.out.printf("%-23s = %s%n", key,
                System.getProperty(key, "<not available>"));
    }

    public static void main(String[] args) {
        System.out.println("=== JVM process fingerprint ===");
        System.out.println("Feature release: "
                + Runtime.version().feature());

        show("java.version");
        show("java.runtime.version");
        show("java.vendor");
        show("java.home");
        show("java.vm.name");
        show("java.vm.version");
        show("java.class.version");
        show("os.name");
        show("os.arch");
        show("file.encoding");

        System.out.println("JAVA_HOME env: "
                + Optional.ofNullable(System.getenv("JAVA_HOME"))
                        .orElse("<unset>"));
        System.out.println("Command: "
                + ProcessHandle.current().info().command()
                        .orElse("<not exposed>"));
        System.out.println("JVM process ID: "
                + ManagementFactory.getRuntimeMXBean().getPid());

        String expected = System.getProperty("expected.java.feature");
        if (expected != null) {
            int required = Integer.parseInt(expected);
            int actual = Runtime.version().feature();
            if (actual != required) {
                throw new IllegalStateException(
                        "Wrong runtime JDK feature: expected "
                                + required + ", got " + actual);
            }
            System.out.println("Feature check: PASS (" + actual + ")");
        }
    }
}
```

**Uses only standard Java SE APIs**; no preview, incubator, or external libraries. `ProcessHandle.info().command()` may be hidden by policy or OS; do not treat `<not exposed>` as an error. If you prefer not to log the PID, remove the PID line; the purpose of the lab is to identify the JVM, **not to collect sensitive data**.

### 4.1. Compiling and Running from the Terminal on JDK 23

```bash
javac --release 23 -d out JdkFingerprint.java
java -cp out -Dexpected.java.feature=23 JdkFingerprint
```

**Expected:** output shows feature `23`, `java.class.version=67.0`, and `Feature check: PASS (23)` if the process is truly JDK 23.

Note option ordering: `-Dexpected.java.feature=23` is a **Java launcher option**, placed **before the class name**. If you run:

```bash
java -cp out -Dexpected.java.feature=25 JdkFingerprint
```

on a JVM 23 runtime, the program intentionally throws `IllegalStateException`; this is a way to catch **a test/runtime mismatch against the target**.

On a newer supported JDK, pass the expected version matching that runtime, e.g., Java 25:

```bash
java -cp out -Dexpected.java.feature=25 JdkFingerprint
```

A standard Java 23 class file (major 67, non-preview) can run on a compatible newer JVM, **but that does not prove all application APIs, dependencies, or agents are compatible**.

### 4.2. Do Not Confuse the Source Launcher with a Separate Compiler

When running:

```bash
java JdkFingerprint.java
```

The Java source-file launcher **compiles and runs using the JDK of the `java` command itself** in the mode supported by that JDK; it does not necessarily use the `javac` found on the terminal PATH. Therefore, to confirm the JDK of **each tool**, you still must check both `java --version` and `javac --version`, and inspect the target class file when building a project.

## 5. Verifying Java 23 Class Files and Markdown Javadoc

### 5.1. Class-File Version 67 as a Compiler Output Check

After compiling `JdkFingerprint`:

```bash
javap -verbose -classpath out JdkFingerprint
```

Look near the top of the output:

```text
minor version: 0
major version: 67
```

- Java 21 → major **65**.
- Java 22 → major **66**.
- **Java 23 → major 67**.
- Java 24 → major **68**.
- Java 25 → major **69**.
- Java 27 → major **71**.

**If the compiler runs on JDK 25 with `--release 23`**, standard output must still produce class-file major **67**, and the compiler also restricts APIs to Java SE release 23. This verifies the **class target**, not that the compiler process itself ran on JDK 23.

For a class file that actually uses **Java 23 preview features**, the class header can be **major 67 / minor 65535**; it only runs on JVM 23 with `--enable-preview`. Enabling preview on Java 25 will not make JVM 25 accept a 67.65535 class. **Preview does not need to be enabled to use `///` Markdown Javadoc syntax**.

On PowerShell, you can filter the output:

```powershell
javap -verbose -classpath out JdkFingerprint |
    Select-String 'minor version|major version'
```

Watch out for **multi-release JARs**: a JAR can hold class variants under `META-INF/versions/<release>/`. Do not inspect a single file in an archive and conclude the entire artifact has the same class target. For fat/nested JARs, inspect inner JARs and test on the actual runtime.

### 5.2. Markdown Javadoc Lab — Standard Feature Since JDK 23

**JEP 467** allows using **consecutive `///` lines** to write Markdown Javadoc. Create **`MarkdownDoc23.java`**:

```java
/// # JDK Verification API
///
/// Sample class using **Markdown documentation comments**
/// from **JDK 23**, without requiring `--enable-preview`.
///
/// - Run `java --version` to verify the launcher.
/// - Compare `java.home` inside the application process itself.
public final class MarkdownDoc23 {

    /// Returns the feature release number of the current JVM.
    ///
    /// @return e.g. `23` when running on JDK 23
    public static int feature() {
        return Runtime.version().feature();
    }
}
```

Use **`javadoc` from JDK 23+**:

```bash
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 \
    MarkdownDoc23.java
```

On Windows PowerShell, write it on **a single line** instead of using `\` for line continuation:

```powershell
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 MarkdownDoc23.java
```

Inspect `docs/index.html` and the page for `MarkdownDoc23`. Headings, emphasis, and lists should render properly. If an older `javadoc` is used, `///` will not be recognized as Markdown documentation comments; **having a newer `java` and `javac` does not guarantee `javadoc` is the same version**.

**Note:** This is a feature **delivered in Java 23 and still used in modern JDKs**, unlike APIs that were still in preview in Java 23 such as Class-File API JEP 466 (final in Java 24 JEP 484). Choose your toolchain based on the feature you intend to use, not just because "the machine has Java 23."

## 6. Inside the IDE: At Least Four Places Where Different JDKs Can Be Selected

### 6.1. IntelliJ IDEA

An IDE typically has its **own runtime to run the IDE** (for example, **JetBrains Runtime**). Do not infer from Help → About that the Project SDK or application JVM matches that runtime.

| Location in IntelliJ IDEA (menu names may vary) | Meaning | How to verify |
|---|---|---|
| **Help → About / Runtime** | JVM running the IDE UI | Not identical to the project's Java |
| **File → Project Structure → SDKs / Project SDK** | JDK registered/selected for the project | Version and absolute path of the SDK |
| **Project Structure → Modules / Language level** | Module SDK / language level | May differ from Project SDK and build-tool `--release` |
| **Run → Edit Configurations → JRE** | JVM running a Java Application / Run configuration | Run `JdkFingerprint` via Run and check `java.home` |
| **Run/Debug Configuration for tests** | JVM IntelliJ's runner uses for JUnit | Run a JUnit test in the IDE and check output |
| **Settings → Build Tools → Gradle → Gradle JVM** | JVM running the **Gradle daemon** | Compare with `./gradlew --version` in IDE/terminal |
| **Build and run using / Run tests using** | Choose IDE runner or Gradle | The two options can have different JDK/test behavior |
| **Settings → Build Tools → Maven → Runner JRE** | JVM running Maven when invoking Maven goals | Check Maven console; toolchains may still select separate compiler/test JDKs |

**Mandatory exercise:** run `JdkFingerprint` using the **Run** button in the IDE, using **Debug**, and from the integrated terminal. Record `java.home`, `java.vendor`, and `java.version` for each path. If they differ, **that is the result of separate configurations**, not a JDK bug.

When working with Gradle/Maven projects, prefer configuring the JDK in **build scripts and toolchains** so the IDE and CI stay aligned. Overriding the JRE in a Run Configuration only changes that execution path; **it does not automatically change the compiler for the whole project**.

### 6.2. Eclipse IDE

Places to check when using Eclipse and JDT:

1. **Window → Preferences → Java → Installed JREs**: registered JDKs/JREs and workspace default.
2. **Java → Installed JREs → Execution Environments**: EE mappings such as JavaSE-23 to matching JDKs; do not treat "compatible" as a 100% guarantee for new features/APIs.
3. **Project → Properties → Java Build Path → Libraries**: the **project's** JRE System Library.
4. **Project → Properties → Java Compiler**: compiler compliance/source level; this **does not automatically determine the Run JVM**.
5. **Run → Run Configurations → JRE** and **JUnit Run Configuration → JRE**: the version running the application and tests.
6. If the project uses **m2e** or **Buildship**, verify Maven/Gradle Java toolchains and JVMs **in addition to** the Eclipse Java Build Path settings.

Run both a Java Application and a JUnit test that print the fingerprint. If the Eclipse ECJ compiler supports a different language level than the installed `javac`, evaluate the JDT/IDE version and full build rather than toggling `compliance=23` to mask compiler/plugin errors.

### 6.3. Visual Studio Code with Java Extensions

For **VS Code Java** (e.g., Language Support for Java by Red Hat):

- Open **Command Palette → Java: Configure Java Runtime** to view the Java runtimes for the workspace/project.
- `java.configuration.runtimes` can declare **multiple Java execution environments** for project targets, which do not necessarily match the terminal PATH.
- `java.jdt.ls.java.home` is the JDK that launches the **Java Language Server**, **not necessarily the JDK that runs the application**. The legacy `java.home` setting is deprecated in the Red Hat Java extension; do not recommend it for new setups.
- Java Test Runner / Run Configuration and Maven/Gradle extensions also have **separate runtime settings**; run the probe/test directly inside VS Code to verify.
- The integrated terminal may inherit environment variables from when VS Code started. After changing `JAVA_HOME`/PATH, reopen the terminal or restart the relevant component to clear cached/old state.

**Do not hardcode a minimum JDK version for the language server** from an outdated guide: extension requirements can change across updates. Check the compatibility of your current extension and **do not treat the tooling JDK as the default for your app target**.

### 6.4. IDE Matrix You Must Be Able to Document

| Action | Where is it configured in the IDE? | Evidence |
|---|---|---|
| IDE UI / language server | IDE About / language-server settings | Version/runtime reported by the IDE |
| Editor/Project SDK | Project SDK / Module SDK / Execution Environment | Absolute JDK path |
| Java Run | Run/Debug config JRE | `JdkFingerprint` printing `java.home` |
| Javadoc | IDE Javadoc config or build task | Running tool JDK; HTML rendered from `///` |
| Build | Gradle JVM / Maven Runner, toolchains | Build logs + compiler class header |
| Unit tests | IDE/Gradle/Maven test runner JDK | Assertion/print inside the test JVM |

**Verification must rely on the running process JVM**, not merely screenshots of Settings.

## 7. Maven: The JVM Running Maven Differs from the Compiler/Test Toolchain

### 7.1. Check Which JDK Is Launching Maven

```bash
mvn -version
mvn help:effective-pom
```

`mvn -version` typically shows the Java version and Java home of the **Maven process**. That line **does not prove** that `maven-compiler-plugin`, `maven-surefire-plugin`, or `maven-javadoc-plugin` use that same JDK if Maven Toolchains are configured.

From Maven Toolchains Plugin 3.2.0+, installed JDKs can be auto-discovered; for example, using a publicly documented plugin version:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

This output is a **list of candidates**, not confirmation that a toolchain has been selected for build or tests. Only actual selection via toolchain configuration and compiler/Surefire logs counts as proof.

### 7.2. Configuring `toolchains.xml` and Maven Compiler/Surefire

Example **`~/.m2/toolchains.xml`** file—replace `/path/to/jdk-23` with the real JDK 23 path in your **lab** environment:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>23</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/jdk-23</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

This is a **user-prepared file** on the personal machine, not a substitute for shared project JDK configuration. Discovered toolchain versions may be recorded as `23.0.x`; when matching requirements, a **version range** such as `[23,24)` is often more reliable than an exact `"23"` token match.

Example **configuration snippets inside `pom.xml`** (not a complete POM):

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>23</release>
                <jdkToolchain>
                    <version>[23,24)</version>
                </jdkToolchain>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <forkCount>1</forkCount>
                <jdkToolchain>
                    <version>[23,24)</version>
                </jdkToolchain>
                <systemPropertyVariables>
                    <expected.java.feature>23</expected.java.feature>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**How to interpret this:**

- `<release>23</release>` sets language/API/bytecode target 23; **it does not select the compiler executable**.
- Compiler `jdkToolchain` selects a JDK 23 matching the requirements, even if the Maven CLI runs on another JVM.
- Surefire `jdkToolchain` gives tests their own JVM, with `forkCount=1` to demonstrate forked tests; `expected.java.feature` lets test assertions detect when tests run on the wrong JDK.
- The Maven plugin versions above are published and functional at the time of writing; in real projects, **use versions approved and security-updated by your organization**, rather than pinning indefinitely.
- JUnit Jupiter dependencies must also be configured via dependencies/BOM; the Surefire plugin **does not provide test sources or JUnit annotations by itself**.
- If `toolchains.xml` does not exist, a non-matching JDK configuration can fail the build: **that is the right signal so CI does not silently switch JDKs**, rather than falling back arbitrarily.

Verify with:

```bash
mvn -version
mvn -B clean verify
```

**Important note since JDK 23:** annotation processing **no longer auto-discovers/runs processors on the classpath unless explicitly configured**. If the project uses Lombok, MapStruct, Dagger, AutoValue, etc., you must configure `annotationProcessorPaths`, `-processor`, or the plugin-supported mechanism. Run a clean build and verify newly generated sources instead of relying on stale outputs from an earlier build.

### 7.3. The IDE Maven Runner Does Not Replace Toolchains

IntelliJ, Eclipse/m2e, or VS Code may invoke Maven using **a separate JDK**. Consequently, `mvn -version` in the terminal and the Java version shown in the IDE Maven console may differ. Toolchains specify the JDK for **toolchain-aware plugins**, but **do not guarantee every Maven plugin** honors them; verify compiler, test, javadoc, and any plugins that spawn Java separately.

## 8. Gradle: Wrapper, Daemon JVM, Toolchain, and Test JVM

The Gradle compatibility matrix lists **Gradle 8.10** as the first milestone supporting **Java 23 for toolchains and running Gradle**. By late 2026, choose a **maintained Gradle release suited to the JDK in use**: to run the Gradle daemon on JDK 25, the matrix requires **Gradle 9.1.0+**; for JDK 27 it requires **9.8.0+**. **Pinning 8.10 for production is not recommended** merely because you are studying Java 23.

Check using the project's Wrapper:

```bash
./gradlew --version
./gradlew -q javaToolchains
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
```

- `./gradlew --version`: shows the Gradle version and the JVM of the **Gradle launcher/daemon** depending on version output; compare against the IDE Gradle JVM.
- `javaToolchains`: lists discovered Gradle toolchains and metadata. **Discovery does not mean a task has selected** that toolchain.
- When a project provides a Gradle Wrapper, prefer the **Wrapper** over a global `gradle`; do not run `gradle` from another version on PATH and compare results.

Example **`build.gradle.kts`** for a Java 23 lab (snippet for an existing Java project):

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(23))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
}

tasks.withType<Test>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(23))
    })

    useJUnitPlatform()
    systemProperty("expected.java.feature", "23")
    testLogging {
        events("passed", "failed", "skipped")
        showStandardStreams = true
    }
}
```

**If using JUnit Jupiter:** compatible JUnit dependencies are needed via Gradle `testImplementation`/`testRuntimeOnly` or the project's version catalog. This snippet does not add those dependencies automatically. A Gradle Java toolchain normally configures compilation, test, and javadoc tasks; explicitly setting `javaLauncher` helps learners identify the **JVM running tests**.

**Distinguish three things:**

1. **Gradle Wrapper version**: must be compatible with the daemon's runtime.
2. **Gradle daemon JVM**: can run Java 25 even when `java.toolchain` selects JDK 23.
3. **Java compiler/test launchers**: the toolchain picks the JDK matching `languageVersion`; individual tasks or plugins can still override it. **Print the fingerprint inside the test** to verify.

In an IDE, if **Run tests using IntelliJ** is chosen instead of Gradle, the Gradle `Test` task configuration may **not** be used. Re-run tests via both paths if your team actively uses both.

## 9. Verifying the JVM Actually Running JUnit/Tests

### 9.1. JUnit Test Printing the JVM Fingerprint and Asserting Feature Release

In a project with **JUnit Jupiter** and a suitable Java test runner, create **`src/test/java/JdkRuntimeTest.java`**:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

public class JdkRuntimeTest {

    @Test
    void testsRunWithExpectedJdk() {
        String expected = System.getProperty("expected.java.feature");
        assertNotNull(expected,
                "Pass -Dexpected.java.feature in the TEST JVM");

        int actual = Runtime.version().feature();

        System.out.println("TEST JVM feature = " + actual);
        System.out.println("TEST java.home = "
                + System.getProperty("java.home"));
        System.out.println("TEST java.vendor = "
                + System.getProperty("java.vendor"));
        System.out.println("TEST java.vm.name = "
                + System.getProperty("java.vm.name"));

        assertEquals(Integer.parseInt(expected), actual,
                "The tests were started by a different JDK");
    }
}
```

This uses the **JUnit 5/6 Jupiter API**, not a standalone file compiled by `javac` without adding the JUnit library to the test classpath. By late 2026, **JUnit 6** is the current line with a Java 17+ baseline and works for a Java 23 lab. Example dependency declarations (use an approved patch release, do not pin indefinitely):

**Maven — snippet in `pom.xml`:**

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>6.0.0</version>
    <scope>test</scope>
</dependency>
```

**Gradle Kotlin DSL — snippet in `dependencies` of `build.gradle.kts`:**

```kotlin
testImplementation("org.junit.jupiter:junit-jupiter:6.0.0")
testRuntimeOnly("org.junit.platform:junit-platform-launcher:6.0.0")
```

This is an illustrative version **that has been released and works with Java 23**. In real projects, check JUnit/JVM compatibility and your organization's dependency management/BOM to select an appropriate updated release. Gradle requires `useJUnitPlatform()`, and Maven requires a Surefire version supporting JUnit Platform; the examples in Sections 7–8 configure the corresponding settings.

### 9.2. Running JUnit from Maven and Gradle

With `toolchains.xml` + the compiler/Surefire configuration from Section 7:

```bash
mvn -B -Dtest=JdkRuntimeTest test
```

The JUnit test must observe feature **23**. If the POM fails to set `<expected.java.feature>23</expected.java.feature>` or plugin configuration is not applied, the test will fail clearly instead of passing falsely. Console output may be recorded inside Maven Surefire reports—inspect the **reports**, not just stdout.

With the Gradle task configured in Section 8:

```bash
./gradlew --no-daemon clean test
```

The test prints **feature, `java.home`, vendor, and VM name**. Even if the Gradle daemon runs on a different JDK, the test uses the Java launcher from toolchain 23 if the task is configured properly.

### 9.3. Running the Same Test from the IDE

**IntelliJ:** create a Run Configuration for the JUnit test, inspect **JRE**, and add the VM option:

```text
-Dexpected.java.feature=23
```

If **Run tests using Gradle** is selected, check Gradle task and toolchain settings; if using the IDEA runner, check the IDE Run Configuration. **Do not assume** properties passed by the Gradle `test` task automatically appear in a standalone IDE JUnit runner.

**Eclipse:** in JUnit Run Configuration → JRE, select the right JDK and set VM arguments as above.

**VS Code Java Test Runner:** check the Run/Debug configuration or extension-supported settings to pass the property, and inspect Java Runtime Configuration; run the test to **observe actual behavior**. If the test reports `"Pass -Dexpected.java.feature..."`, that indicates the expected property was not supplied to the **test process**, not necessarily that the JDK itself is wrong.

**Rule:** the assertion produces three distinct outcomes:
1. **PASS** — exact target feature inside the process that ran the test.
2. **FAIL (feature mismatch)** — running on the wrong JDK.
3. **FAIL (expected missing)** — test runner lacks the check property; fix the test configuration and re-run.

To make sure the framework did not just print the expected version but actually executed all tests, check total tests executed, skipped counts, and reports. A pipeline running `-DskipTests` or `-x test` **provides no verification of the test JVM**.

## 10. CI/CD Model for JDK 23 and Supported JDKs

A migration build should test both the **class target** and the **actual deployment runtime**.

| Job | Compiler JDK | `--release` | JVM running unit/integration tests | Purpose |
|---|---|---|---|---|
| **Java 23 Lab** | JDK 23 | 23 | JDK 23 | Verify JEP 467, class major 67, IDE/build environment |
| **Cross-compile** | Supported JDK, e.g., 25 | 23 | JDK 25 | Prove Java 23 source/API target and that newer runtime handles standard class 67 |
| **Supported runtime** | Patched JDK 25 | 25 | Patched JDK 25 | Deploy finalized features on the target release |
| **Upgrade check** | Appropriate JDK 26/27 | Chosen target version | Corresponding JDK 26/27 | Check tools, dependencies, test engines, and new warnings |
| **Legacy-runtime compatibility** (if required) | Newer JDK with `--release 21` | 21 | Vendor-supported JDK 21 | Cannot use Java 23-only APIs without replacements |

**Do not place an unmaintained JDK 23 into production networks just to complete a matrix.** If you need a JDK 23 lab, run it in an isolated environment. For deployment, lock down the exact vendor, full build, OS/architecture, patch level, and trust store of the chosen JDK.

### 10.1. Minimum CI Evidence Bundle

```text
1. git commit, dependency lock/BOM, build tool wrapper version
2. OS, architecture, container image digest (if applicable)
3. Terminal java/javac absolute paths + --version
4. Maven/Gradle JVM versions
5. Actual compiler/toolchain JDK and --release
6. Java class-file major/minor output
7. Javadoc tool version and HTML output from /// (if in scope)
8. Processor path, generated sources/classes, and clean-build logs
9. JUnit/test process java.home, java.vendor, java.version
10. Test names, counts, and statuses (not silently skipped)
11. Actual runtime image/container running the final artifact
12. Rollback version and owner of the JDK upgrade
```

**Reproducibility:** use Maven Wrapper (`mvnw`) or Gradle Wrapper (`gradlew`) when provided by the project. Toolchain downloads/auto-provisioning require trusted repositories, checksum/provenance checks, and policy controls—do not treat every binary labeled "23" as identical. Keep logs scoped: **do not print secrets or the entire environment**.

### 10.2. A Single Terminal Command Check Is Not Enough

Running only:

```bash
java --version
```

**does not prove** any of the following:

- That the IDE is using that same JDK.
- That the Maven/Gradle compiler is running the same JDK.
- That forked JUnit tests are running on the same runtime.
- That the class-file target is 67.
- That `javadoc` supports JEP 467.
- That a deployed custom runtime image contains all required modules/providers.

The reason this lesson requires **reading the fingerprint from each individual process** is that processes receive configuration from different sources: shell environment, service definitions, IDE settings, Gradle daemon, Maven toolchains, Run Configurations, container images, and test frameworks.

## 11. Diagnosing Common Mismatches

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `java --version` is 23, `javac --version` is 21 | PATH points to two different JDKs or shims | Check absolute binary paths; fix PATH/JAVA_HOME deliberately |
| `JAVA_HOME` is 23 but `java --version` differs | `JAVA_HOME` does not automatically control PATH | Use the right JDK `bin`, compare `Get-Command`/`command -v` |
| Terminal shows Java 23, IntelliJ runs app with 21 | Run Configuration JRE overrides Project SDK | Inspect Run JRE and `java.home` printed by the app |
| IntelliJ About reports a different Java than Project SDK | IDE runs on its own JetBrains Runtime | Keep the IDE boot JVM separate from the project SDK |
| Gradle runs the wrong JDK despite project languageLevel 23 | Gradle daemon JVM chosen separately, or outdated wrapper | Check Gradle JVM/Wrapper; use a compatible version |
| Gradle 8.9 fails to start on Java 23 | Gradle daemon does not officially support Java 23 yet | Upgrade wrapper per compatibility matrix (8.10+ milestone) |
| `mvn -version` is 25, class target is 67 | Maven Toolchains uses compiler 23 or `--release 23` | Inspect compiler plugin logs + `javap`; may be completely intentional |
| `mvn -version` is 23, JUnit tests run on 21 | Surefire picked a separate test JVM via toolchain/fork | Print `java.home` in tests; fix Surefire toolchain |
| `error: release version 23 not supported` | Compiler JDK is older than 23 | Confirm the actual `javac`; change toolchain |
| `UnsupportedClassVersionError` involving major 67 | Runtime does not support Java 23 class files | Use the right JVM, or lower `--release` + test APIs/dependencies |
| `javap` shows major 65 despite JDK 23 | Compiled with `--release 21` or stale class file | Check compile flags and run a clean build |
| `javadoc` does not render `///` | `javadoc` was invoked from an older JDK | Confirm JDK 23+ `javadoc` and use the right path |
| Lombok/MapStruct generates no code on JDK 23 | Annotation processing needs explicit configuration | Configure processor path / `-processor` and run a clean build |
| IDE JUnit test misses `expected.java.feature` | Property configured on Gradle task, but IDE runner differs | Add VM option to Run Configuration or select Gradle runner |
| JUnit test throws `NoClassDefFoundError` for Jupiter classes | Missing matching JUnit Jupiter dependency/engine | Align BOM, test classpath, and Surefire/Gradle test runner |
| `java.home` inside container differs from dev machine | Docker image ships its own JDK | Inspect runtime inside the container, image digest, and native deps |
| Maven Toolchain cannot find JDK 23 | `toolchains.xml` mismatches version/vendor/path | Run discovery; check `version` token/range and `jdkHome` |
| Preview class 67.65535 fails on JDK 25 | Preview bytecode is tied to JDK 23 | Port source and recompile for the target release |
| Newer `javac` compiles cleanly, production fails | Runtime target differs from compiler JDK; APIs/agents/providers differ | Run final artifact on actual runtime; run E2E tests |

**Do not try to fix everything by** enabling `--enable-preview`, changing `-target` without verifying APIs, or disabling tests that report a JDK mismatch. **Missing compiler version**, **runtime lacking class-file support**, and **annotation processor not running** have distinct root causes and remedies.

## 12. Tiered Practice Exercises

### Exercise 1 — Terminal Inspection (Basic)

On a POSIX shell or PowerShell, retrieve the real paths of `java`, `javac`, and `javadoc`, print their full versions, and print `JAVA_HOME`. Run `JdkFingerprint` with Java 23 in your lab environment. Explain if `JAVA_HOME` differs from `java.home`.

**Pass criteria:** you provide all three executable paths and the fingerprint from the running JVM, not just screenshots of environment variables.

### Exercise 2 — Java 23 Class File and Markdown Javadoc

Compile `JdkFingerprint` with `--release 23` and run `javap -verbose` to find **67.0**. Create `MarkdownDoc23.java`, run `javadoc`, and inspect the generated HTML from `///`.

**Pass criteria:** clearly state that `javac` and `javadoc` can come from different paths/JDKs, and confirm that JEP 467 does not require preview.

### Exercise 3 — IDE and Run JRE

Set the IDE Project SDK to Java 23 in a study environment. Run `JdkFingerprint` from the IDE and from the terminal; change **only the Run Configuration JRE** to another JDK supported by the IDE, then compare `java.home` and feature output.

**Pass criteria:** explain why the editor SDK does not enforce the Run Configuration runtime, and know how to restore configuration after the lab.

### Exercise 4 — Maven and Gradle Toolchains

Run Maven on JDK 25 while compiling/testing on JDK 23 (if a lab JDK 23 and toolchains are configured). For Gradle, use a compatible Wrapper, toolchain 23, and test JVM 23. Record output from `mvn -v`, `gradlew --version`, `javaToolchains`, and the JUnit test.

**Pass criteria:** clearly distinguish build JVM, compile JDK, test JDK, and target release. If JDK 23 is not installed, state that tests were not executed; **never report PASS without running them**.

### Exercise 5 — Test Runner and CI

Run `JdkRuntimeTest` with Maven/Gradle and once with the IDE runner; configure `expected.java.feature` for each environment. Deliberately set a wrong expected value once to observe the assertion failure, then fix it and re-run.

**Pass criteria:** provide test reports proving the test JVM, not just `BUILD SUCCESS`.

### Exercise 6 — Upgrading to a Supported JDK

Using a vendor-supported JDK, compile sources with `--release 23` if APIs fit, run the artifact on the newer target, and compare class-file headers, Javadoc, annotation processors, unit/integration tests, and the runtime environment.

**Pass criteria:** produce a compatibility matrix and explain why the lab's JDK 23 is **not** recommended for long-term production deployment.

## 13. Checklist Before Claiming "The Right JDK Is Used"

- [ ] Recorded full JDK vendor/build and absolute paths of **`java`, `javac`, and `javadoc`** in the terminal.
- [ ] Understood that `JAVA_HOME` is an environment variable and **does not guarantee** PATH or the IDE uses the same JDK.
- [ ] Know `java -XshowSettings:properties -version` to inspect effective runtime properties.
- [ ] Ran `JdkFingerprint` inside the **actual Run/Debug process**, not inferred from Settings.
- [ ] Verified the IDE's Project/Module SDK and compiler language level.
- [ ] Verified the build JVM with `mvn -version` or `./gradlew --version`.
- [ ] Verified the **compiler toolchain** using logs/config and `javap -verbose` on the output.
- [ ] Verified the test JVM via JUnit assertion and distinguished the IDE runner from Gradle/Surefire.
- [ ] Know that Java 23 class files use **major 67**, while preview classes may have minor **65535** and are locked to the exact release.
- [ ] Know that JEP 467 Markdown Javadoc `///` works on JDK 23+ without preview.
- [ ] Know that Java 23 by default **does not auto-run annotation processors** without explicit processing configuration.
- [ ] Know that Maven Toolchains and Gradle Java Toolchains can select a different JDK from the build JVM.
- [ ] Know that Gradle 8.10 is the baseline for Java 23 support, but **choose a maintained version** matching your current target JDK.
- [ ] Ran a **clean build, unit/integration tests, codegen, coverage, and final artifact** on the target JDK.
- [ ] Verified the deployed runtime/container, not just the Java installed on the host.
- [ ] Preferred a vendor-patched JDK; documented the difference between the JDK 23 lab and the supported production JDK.
- [ ] Have logs/evidence, an owner, and a rollback plan when updating build/runtime toolchains.

## 14. Official and Valid References

1. [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — `javac` annotation processing change and Java 23 feature list.
2. [Oracle — JDK 23 `java` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — launcher, `-XshowSettings`, properties, class path, and preview rules.
3. [Oracle — JDK 23 `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `-processorpath`, `-proc:full`, source/class targets.
4. [Oracle — JDK 23 Javadoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — Markdown `///` since Java 23.
5. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — delivered in Java 23 and still available on modern JDKs.
6. [OpenJDK — JEP 466: Class-File API Second Preview](https://openjdk.org/jeps/466), [JEP 484: Class-File API Final](https://openjdk.org/jeps/484) — do not carry old preview APIs to newer releases unchecked.
7. [Oracle — Java 23 VM Specification §4.1](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html) — class-file major 67 and preview minor 65535.
8. [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Gradle 8.10+ for Java 23; Java 25/26/27 require corresponding releases.
9. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — compiler launcher, Test JavaLauncher, and build JVM.
10. [Gradle — 8.10 Release Notes](https://docs.gradle.org/8.10/release-notes.html) — baseline supporting Java 23 for both Gradle daemon and toolchains.
11. [Apache Maven — Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/) — selecting/discovering JDKs independently of the JVM running Maven.
12. [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains) — `toolchains.xml`, version ranges, Compiler/Surefire/Javadoc toolchains.
13. [Maven Surefire — Using Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains) — running JUnit tests on a JVM different from Maven Core.
14. [Maven Compiler — Annotation Processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — explicit processor configuration and default change since JDK 23.
15. [JetBrains — Which JDK Is IntelliJ IDEA Using?](https://support.jetbrains.com/hc/en-us/articles/40252201177618-Which-JDK-is-IntelliJ-IDEA-using-for-your-project) — Project SDK/Run JRE/Gradle JVM/Maven/Test.
16. [JetBrains — Change the Boot Java Runtime of the IDE](https://www.jetbrains.com/help/idea/switching-boot-jdk.html) — IDE Runtime vs. project/application runtime.
17. [Eclipse — Execution Environments](https://wiki.eclipse.org/Execution_Environments) — Installed JREs and Java Execution Environments.
18. [VS Code — Red Hat Java extension](https://marketplace.visualstudio.com/items?itemName=redhat.java) — `java.jdt.ls.java.home` and runtime configuration.
19. [JUnit 6 — User Guide](https://docs.junit.org/current/user-guide/) and [JUnit 6 Release Notes](https://docs.junit.org/6.0.0/release-notes.html) — Jupiter tests with Java 17+ baseline, compatible with Java 23.
20. [Oracle — Java 27 ClassFile API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — class-file versions from Java 23 to 27 for upgrade compatibility checks.
