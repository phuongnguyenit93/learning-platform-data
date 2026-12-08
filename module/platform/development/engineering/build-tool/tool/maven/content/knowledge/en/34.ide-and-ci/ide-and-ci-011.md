# Verifying Across Multiple JDK Versions Using Explicit Configuration in Maven, IDE, and CI

## 1. Goal: Prove Compatibility, Not Just Swap a "Java 17" Label

A Java project may need to **compile for Java 17**, run on both **JDK 17 and JDK 21**, and be verified consistently across laptops, IDEs, and CI. Simply adding a `<java.version>17</java.version>` line or picking "Java 17" in an IDE dialog is not enough to prove this.

Separate questions that must be answered individually:

1. **Which JDK runs Maven itself?** Check `mvn -version`, not only `java -version`.
2. **Which JDK executes `javac` for sources/tests?** Usually Maven's JDK by default, though Maven Toolchains/Compiler Plugin can select another.
3. **Which bytecode/API target is permitted?** Set `maven.compiler.release`; never infer it from the running JDK.
4. **Which JVM actually runs the JUnit tests?** Surefire/Failsafe may fork another JVM or use a dedicated toolchain.
5. **Which JRE/JDK runs the artifact in practice?** A CI build passing on JDK 21 does not prove the app runs on JDK 17.
6. **Does each JDK actually get an independent verification pass?** Use a CI matrix, toolchain logs, test assertions, and separate job statuses.

Desired outcome: an **explicitly written** and testable compatibility contract:

> Minimum Java source and API baseline is **17**. The exact same project is built and runs JUnit tests separately on **JDK 17 and JDK 21**. Application stdout is stable. If the wrong JDK runs in any matrix cell, the job must fail rather than counting as tested on that version.

This lab uses **Maven 3.9+, Java 17+, Maven Compiler Plugin 3.15.0, Maven Surefire Plugin 3.5.2, and JUnit Jupiter 5.11.4**. Plugin versions in the demo are pinned explicitly to avoid shifting implicit defaults. Before adopting in a real project, check versions approved by your organization.

## 2. Five Java Version Layers Often Confused

| Layer | Configuration / observation | Effect |
| --- | --- | --- |
| Maven runtime JDK | `JAVA_HOME`, `PATH`, `mvn -version`, IDE Maven runner JRE | Java running Maven itself and non-toolchain plugins |
| Compiler JDK | Maven Compiler Plugin, Toolchains Plugin, `javac -version` | The Java compiler actually invoked |
| Source/API/bytecode baseline | `<maven.compiler.release>17</maven.compiler.release>` | Permitted Java syntax, Java SE APIs, and classfile target |
| Test JVM | Surefire/Failsafe fork, `jdkToolchain`, `jvm` | JVM executing unit/integration tests |
| Production runtime | Deploy image/container/JRE/JDK | JVM actually loading classes and running the app |

Setting `maven.compiler.release=17` on JDK 21 generates **major version 61** bytecode targeting Java 17 and blocks Java SE APIs introduced after Java 17. However, it **does not automatically run tests on JDK 17**. If Surefire only runs on JDK 21, bugs specific to JVM 17 can still slip through.

Conversely, trying to use JDK 17 to compile a project with `<maven.compiler.release>21</maven.compiler.release>` **does not work**: the JDK 17 compiler knows nothing about Java 21. A newer compiler can target older releases; an older compiler cannot target future releases.

## 3. Why Use `--release` Instead of Only `-source` and `-target`?

Consider a project claiming Java 17 compatibility while a developer builds on JDK 21.

Weak configuration:

~~~xml
<properties>
    <maven.compiler.source>17</maven.compiler.source>
    <maven.compiler.target>17</maven.compiler.target>
</properties>
~~~

This mainly sets source syntax and classfile target version. It is **incomplete compared to `--release`** for constraining the Java SE API surface to the older version when compiling on a newer JDK.

Recommended configuration for the example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

On JDK 17 or 21, Maven Compiler Plugin passes `javac --release 17`. The compiler simultaneously checks:

- Java language features of release 17.
- Public Java SE APIs available in release 17.
- Bytecode/classfile version matching release 17.

For instance, source code calling a JDK 21 API absent in Java 17 is rejected by the compiler even when building on JDK 21. This early check is hugely valuable for backward-compatible libraries.

**Limitation:** `--release 17` only constrains Java platform APIs supported by `javac`; it **does not guarantee** external dependencies are Java 17-compatible, does not test vendor differences, does not exercise runtime code paths, and does not cover native libraries. Real tests on the minimum JDK remain mandatory.

### 3.1. Source, Target, and Release Differ from the Maven Project Version

~~~text
project.version        = 1.0.0       -> artifact version
maven.compiler.release = 17          -> Java baseline
Maven runtime JDK      = 21          -> JVM running Maven
Surefire test JVM      = 21          -> JVM running tests
production JVM         = 17 or 21    -> verification target
~~~

Never put `<version>17</version>` on the root project thinking it sets the Java target. Maven GAV version means something completely different.

## 4. Checking the Active JDK Before Editing the POM

On POSIX shells:

~~~bash
java -version
javac -version
mvn -version
echo "$JAVA_HOME"
~~~

On PowerShell:

~~~powershell
java -version
javac -version
mvn -version
$env:JAVA_HOME
Get-Command java
Get-Command javac
~~~

**`mvn -version` is especially important.** It reports the Java version and Java home actually used by the Maven launcher. `java -version` only reports the `java` executable resolved by the shell right then. The two can diverge whenever `JAVA_HOME`, `PATH`, the Maven launcher, or IDE runner settings are out of sync.

Distinguish:

~~~text
java -version          -> Java executable on PATH
javac -version         -> Java compiler executable on PATH
mvn -version           -> Java runtime used by the Maven process
Surefire test log/test -> JVM actually executing tests
Toolchains log         -> JDK chosen by Maven plugins
~~~

**`java -version` does not prove the Compiler Plugin or Surefire uses the same JDK** if Maven Toolchains are configured. Nor should you inspect `System.getProperty("java.version")` inside an app launched via `exec:java` and assume it represents Surefire's JVM: Exec Plugin has a different execution model, while Surefire uses its own forked JVM.

### 4.1. JDK vs. JRE

A JRE/runtime provides only execution components; compiling Java sources normally requires a **JDK** with `javac` and development tools. In our CI matrix we explicitly install a JDK, not just a JRE. `mvn -version` may succeed on a JRE while Maven Compiler Plugin fails to find a compiler without a JDK/toolchain.

## 5. Where Should Explicit Configuration Be Declared?

| Need | Where to configure | Avoid misunderstanding |
| --- | --- | --- |
| Java baseline/API | `pom.xml`, `maven.compiler.release` | Does not choose test JVM |
| Plugin versions | `pom.xml`, `<build><plugins>`/`pluginManagement` | Does not install JDK |
| CI Maven runtime JDK | `actions/setup-java` or CI image/env | Does not force compiler/tests if toolchains override |
| Compiler/test JDK distinct from Maven JVM | Toolchains Plugin and `toolchains.xml`/toolchain-aware plugins | Not all plugins are toolchain-aware |
| IDE JDK | Project SDK, Maven runner JDK, test runner config | IDE editor is not Maven CLI |
| Actual JDK in tests | JUnit assertion/log on `Runtime.version().feature()` | `mvn -version` is only partial evidence |
| Production JDK | Docker base image / runtime config | Build matrix doesn't deploy production automatically |

Reproducible configuration is not clicking a version in **one** dialog. It is the chain: **POM contract + toolchain/environment + test evidence + CI status**.

## 6. Java 17 Lab: A Project Runnable on Two JDKs

We build a small library/app using a **Java record** (available since Java 16 and part of the Java 17 baseline). The application returns the stable string `"Compatible: MAVEN=42"`. The test suite verifies logic and **checks the actual JVM** via `Runtime.version().feature()`.

### 6.1. Project Structure

~~~text
jdk-matrix-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/com/example/jdkmatrix/
    │       └── CompatibilityService.java
    └── test/
        └── java/com/example/jdkmatrix/
            └── CompatibilityServiceTest.java
~~~

No database, network calls, or secrets. During build, Maven needs Internet access or a configured internal mirror to resolve JUnit and plugins.

### 6.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>jdk-matrix-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.15.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Crux:** the exact same `pom.xml` runs in both **Java 17 and Java 21** jobs, with `maven.compiler.release=17` **unchanged** across jobs. That way the test matrix validates compatibility against a fixed baseline rather than building two different targets and merging the results.

Surefire `forkCount=1` spawns a separate JVM for tests. When **neither** Maven Toolchains nor Surefire `jdkToolchain` is configured, the test JVM typically inherits Java from the running Maven job's environment; the assertion below verifies this at runtime rather than assuming it.

`junit-jupiter` is `test` scope, staying out of the application JAR's runtime dependencies. `maven-compiler-plugin` is explicitly pinned; `maven-jar-plugin` produces a plain JAR without a runnable JAR manifest configured.

### 6.3. `CompatibilityService.java`

Create `src/main/java/com/example/jdkmatrix/CompatibilityService.java`:

~~~java
package com.example.jdkmatrix;

import java.util.Locale;

public final class CompatibilityService {

    private CompatibilityService() {
    }

    public record Result(String name, int value) {
    }

    public static Result compute(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }

        String normalized = raw.strip()
                .toUpperCase(Locale.ROOT);

        return new Result(normalized, 21 * 2);
    }

    public static String message(String raw) {
        Result result = compute(raw);
        return "Compatible: "
                + result.name()
                + "="
                + result.value();
    }

    public static void main(String[] args) {
        System.out.println(message(" maven "));
    }
}
~~~

All used APIs (`record`, `String.isBlank`, `String.strip`, `Locale.ROOT`) fit Java 17. Avoiding `var` or JDK 21-only APIs keeps the example clear, while the **real boundary is enforced by `--release 17` and runtime tests**.

Command to run the program after compiling:

~~~bash
java -cp target/classes com.example.jdkmatrix.CompatibilityService
~~~

**Exact stdout of application main** on both JDK 17 and JDK 21:

~~~text
Compatible: MAVEN=42
~~~

This is the application's stdout, excluding Maven logs. Do not run `java -jar target/jdk-matrix-demo-1.0.0.jar` expecting it to run, because the POM does not configure a `Main-Class` manifest.

### 6.4. `CompatibilityServiceTest.java`

Create `src/test/java/com/example/jdkmatrix/CompatibilityServiceTest.java`:

~~~java
package com.example.jdkmatrix;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CompatibilityServiceTest {

    @Test
    void computesUsingJava17Record() {
        CompatibilityService.Result actual =
                CompatibilityService.compute(" maven ");

        assertEquals(
                new CompatibilityService.Result("MAVEN", 42),
                actual);
        assertEquals("Compatible: MAVEN=42",
                CompatibilityService.message(" maven "));
    }

    @Test
    void rejectsBlankInput() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> CompatibilityService.compute("   "));

        assertEquals("name must not be blank",
                error.getMessage());
    }

    @Test
    void testJvmMatchesDeclaredMatrixCell() {
        int actual = Runtime.version().feature();

        assertTrue(actual >= 17,
                "Test JVM must support Java 17+");

        String expected =
                System.getenv("EXPECTED_JDK_FEATURE");

        if (expected != null && !expected.isBlank()) {
            assertEquals(Integer.parseInt(expected), actual,
                    "Surefire JVM differs from CI matrix JDK");
        }

        System.out.println("TEST_JDK_FEATURE=" + actual);
    }
}
~~~

There are **three test methods**. The final test is the centerpiece of this lesson:

- `Runtime.version().feature()` reads the **JVM actually running the JUnit test**, not the Maven POM.
- Locally without `EXPECTED_JDK_FEATURE`, the test still requires JVM >=17 and prints the actual feature version.
- When CI sets `EXPECTED_JDK_FEATURE=17`, if Surefire actually runs on JVM 21, the assertion fails.
- When CI sets `EXPECTED_JDK_FEATURE=21`, if Surefire actually runs on JVM 17, the assertion fails.
- `System.getenv` requires the exact environment variable name; it is not an automatic Maven property.
- A malformed `EXPECTED_JDK_FEATURE` (e.g., `"21.x"`) makes `parseInt` throw an exception, which is also a CI config failure to fix rather than silently ignoring.

**Never hardcode `assertEquals(17, Runtime.version().feature())` across all jobs**, as that would break testing JDK 21. The expected value must track each specific matrix cell.

### 6.5. Running Locally

In the directory containing `pom.xml`:

~~~bash
mvn -version
java -version
javac -version
mvn -B -ntp clean verify
java -cp target/classes com.example.jdkmatrix.CompatibilityService
~~~

When Maven and the JDK are configured properly:

- `compile` and `testCompile` target Java release 17.
- Surefire discovers `CompatibilityServiceTest`.
- All three JUnit 5 tests pass.
- Test runtime prints `TEST_JDK_FEATURE=17` if the test JVM is JDK 17, or `TEST_JDK_FEATURE=21` if it is JDK 21.
- `target/jdk-matrix-demo-1.0.0.jar` is produced.
- `main` prints `Compatible: MAVEN=42` as shown.

`-B` is batch mode and `-ntp` suppresses transfer progress. Neither flag selects the Java version. **Maven still relies on the environment's `JAVA_HOME`/toolchain before execution.**

### 6.6. Checking the Classfile Target After Compilation

The JDK includes `javap -verbose` to inspect bytecode metadata:

~~~bash
javap -verbose target/classes/com/example/jdkmatrix/CompatibilityService.class
~~~

In the verbose output, look for:

~~~text
major version: 61
~~~

**Major version 61 is a Java 17 classfile.** This is the expected output of `--release 17` for the demo class. JDK 21 corresponds to major version 65, yet building on JDK 21 does not turn the project's classes into major 65.

On POSIX, filter with:

~~~bash
javap -verbose target/classes/com/example/jdkmatrix/CompatibilityService.class | grep "major version"
~~~

On PowerShell:

~~~powershell
javap -verbose target/classes/com/example/jdkmatrix/CompatibilityService.class | Select-String "major version"
~~~

**Classfile major 61 alone does not prove runtime JDK 17 tests pass.** It only verifies bytecode target; run tests on JVM 17 separately.

## 7. CI Matrix: Two JDKs, Two Independent Verifications

GitHub Actions can spawn a job per JDK version. In current environments, `actions/setup-java@v6` supports explicit `distribution: temurin` and `java-version`. Example `.github/workflows/jdk-matrix.yml`:

~~~yaml
name: Maven JDK matrix

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    name: Verify Temurin JDK ${{ matrix.java }}
    runs-on: ubuntu-latest

    strategy:
      fail-fast: false
      matrix:
        java: ['17', '21']

    steps:
      - name: Checkout source
        uses: actions/checkout@v7

      - name: Select requested JDK
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
          cache: maven

      - name: Show actual toolchain
        run: |
          echo "JAVA_HOME=$JAVA_HOME"
          java -version
          javac -version
          mvn -version

      - name: Verify Maven project on this JVM
        env:
          EXPECTED_JDK_FEATURE: ${{ matrix.java }}
        run: mvn -B -ntp clean verify
~~~

**This is a complete workflow for the demo** in a standard GitHub Actions repository, assuming the POM and sources are at the root, the runner supports the action versions and has Maven preinstalled, and artifact repositories are reachable.

### 7.1. Why Is Explicit Configuration Better Than One Generic Job?

- `matrix.java` explicitly enumerates `'17'` and `'21'`.
- `setup-java` installs/selects the exact **Temurin JDK** per job.
- `JAVA_HOME`/`PATH` are configured for the Maven launcher.
- `java -version`, `javac -version`, and `mvn -version` provide independent evidence.
- Tests receive `EXPECTED_JDK_FEATURE` for that matrix cell and assert the actual JVM.
- Each cell runs `mvn clean verify` independently without reusing another cell's `target` outputs.
- `fail-fast: false` collects results from both JDKs even if one fails.
- Branch protection can require every mandatory matrix job to pass.

A matrix job merely named "Java 21" without provisioning Java or asserting the JVM **is weak evidence**.

### 7.2. Action Versions and SHA Pinning

`setup-java@v6` and `checkout@v7` are major tags used per current documentation. Organizations with strict supply-chain controls should **pin immutable commit SHAs** of approved actions and update them via automated dependency review rather than trusting moving tags.

Self-hosted runners must support the Node runtime required by the action version; `setup-java@v6` uses a newer action runtime. If an older runner is incompatible, upgrade the runner or adjust your pinning strategy per policy rather than **blindly downgrading to unsupported older actions**.

### 7.3. Why Avoid `java-version: latest`?

`latest` fails to define an explicit verification target: it shifts over time. A `"latest"` job can be useful for **early future-compatibility detection**, yet it never replaces mandatory checks for **minimum supported JDK 17** and published JDK 21.

When adding JDK 25:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    java: ['17', '21', '25']
~~~

This snippet replaces the existing `strategy` block, **not the full workflow**. Confirm dependencies and test tooling support JDK 25 and CI capacity allows it. You can run JDK 25 in an advisory lane before promoting it to a required merge gate.

### 7.4. Cache Is Not Proof of Sufficient Testing

`cache: maven` speeds up Maven dependency downloads; it never caches unit test results or verifies runtime compatibility. Every job must still execute `verify`. Skipping tests simply because of a cache hit defeats verification.

If using a committed Maven Wrapper, replace:

~~~yaml
run: mvn -B -ntp clean verify
~~~

with (on Linux runners):

~~~yaml
run: ./mvnw -B -ntp clean verify
~~~

**Use `./mvnw` only if the repository actually includes Maven Wrapper files with proper execute permissions.** This lab does not pre-include a wrapper, so the standard command is `mvn`.

## 8. Local JDK Matrix Without CI: Separate Environments

If both JDK 17 and JDK 21 are installed locally, run them sequentially in **two separate terminal environments**. Set `JAVA_HOME`, prepend its `bin` directory to `PATH`, verify `mvn -version`, and run `clean verify`.

Illustrative POSIX shell (replace paths with your real JDK directories):

~~~bash
export JAVA_HOME="/opt/jdks/temurin-17"
export PATH="$JAVA_HOME/bin:$PATH"
export EXPECTED_JDK_FEATURE=17

java -version
javac -version
mvn -version
mvn -B -ntp clean verify
~~~

To test JDK 21, open a **new terminal** or cleanly reset both `JAVA_HOME` and `PATH`:

~~~bash
export JAVA_HOME="/opt/jdks/temurin-21"
export PATH="$JAVA_HOME/bin:$PATH"
export EXPECTED_JDK_FEATURE=21

java -version
javac -version
mvn -version
mvn -B -ntp clean verify
~~~

`/opt/jdks/...` paths are **examples only**, not default paths on every system. Do not copy them verbatim unless JDKs reside there.

### 8.1. On Windows PowerShell

With JDK 17 installed at an actual path:

~~~powershell
$env:JAVA_HOME = "C:\jdks\temurin-17"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
$env:EXPECTED_JDK_FEATURE = "17"

java -version
javac -version
mvn -version
mvn -B -ntp clean verify
~~~

To run JDK 21, open a **new terminal**, substitute `C:\jdks\temurin-21` and `EXPECTED_JDK_FEATURE="21"`, and confirm `mvn -version` right before building.

Do not alter system-wide Java settings for all applications just to test a Maven build. Use isolated terminals, IDE runner configs, a CI matrix, or Maven Toolchains as needed.

### 8.2. `JAVA_HOME` and `PATH` Can Disagree

If `JAVA_HOME` points to JDK 17 while `PATH` resolves a JDK 21 `java.exe` first, `java -version` and the Maven launcher can reflect different JDKs. On Linux/macOS, shells can also cache command paths; on Windows, `PATH` ordering and system launchers can cause surprises.

Minimum evidence includes all four: `java -version`, `javac -version`, `mvn -version`, and test output `TEST_JDK_FEATURE=...`.

## 9. Maven Toolchains: Compile JDK Can Differ from Maven Runtime JDK

Maven Toolchains allows Maven to run on one JVM while toolchain-aware plugins use **explicitly selected JDKs**.

Example:

~~~text
Maven process: JDK 21
  |
  +-- maven-toolchains-plugin selects JDK 17
  |
  +-- maven-compiler-plugin (aware): javac JDK 17
  |
  +-- maven-surefire-plugin (aware): test JVM JDK 17
  |
  +-- non-toolchain-aware plugins: may continue running on Maven JVM 21
~~~

Key takeaway: a toolchain **does not change the JVM running Maven itself**; it supplies a selected JDK to supporting tools/plugins. `mvn -version` still reports Java 21 even while Compiler/Surefire use JDK 17.

Maven Toolchains Plugin 3.3.0 offers two approaches:
- `toolchains:toolchain` selects from `toolchains.xml` matching declared requirements.
- `toolchains:select-jdk-toolchain` auto-discovers installed JDKs and applies constraints (available since 3.2.0).

Not every plugin honors toolchains. For plugins running Java inside Maven's JVM or spawning custom processes, consult that plugin's documentation.

## 10. Machine-Explicit `toolchains.xml`

Example `${user.home}/.m2/toolchains.xml` (Linux; **replace `jdkHome` with real paths**):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>

    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

`<provides>` is **matching metadata**, while `<configuration><jdkHome>` is the physical path. If `jdkHome` is wrong or `bin/javac` is missing, the entry does not create a valid JDK.

**Never commit a `toolchains.xml` with a single developer's personal absolute paths** as a mandatory file for all machines. Repositories should declare version/vendor requirements while each environment provisions paths via local/CI toolchain setup.

### 10.1. Use Version Ranges to Avoid Confusing `17` with `17.0.x`

In `toolchains.xml`, version metadata might say `17`, `17.0.20`, or a full version string. A requirement written as `<version>17</version>` may demand **an exact string match**.

To match any Java 17.0.x release, use a range:

~~~xml
<version>[17,18)</version>
~~~

For Java 21:

~~~xml
<version>[21,22)</version>
~~~

These are **selection requirement snippets**, not a full `toolchains.xml`. Per Maven docs, `actions/setup-java` may write toolchain version metadata using the input string `17` or `21`, whereas discovery tools often record full patch versions. Version ranges match both conventions.

**Vendor matching** is another constraint and typically uses exact string matching (not ranges); e.g., `temurin` versus another tool's `java.vendor` string may not match. If a vendor constraint fails to match, inspect actual metadata and policy before relaxing the rule.

## 11. Selecting JDK 17 with Maven Toolchains Plugin 3.3.0

If Maven runs on JDK 21 yet you want the compiler and Surefire to use JDK 17, add this **fragment** under `<build><plugins>` in the POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <id>select-java17</id>
            <phase>validate</phase>
            <goals>
                <goal>select-jdk-toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <version>[17,18)</version>
        <useJdk>Never</useJdk>
    </configuration>
</plugin>
~~~

**This is an optional POM fragment, not part of the section 6 demo POM.** `select-jdk-toolchain` picks a JDK matching the constraint from discovered JDKs; `useJdk=Never` requires selecting a toolchain rather than reusing the current Maven JVM even if it matches. If no JDK 17 is found, the build fails instead of silently running on JDK 21.

With this toolchain active, tests **run on JDK 17 even when Maven runs on JDK 21**. Therefore, do not leave it enabled if your matrix cell in section 7 intends to test JDK 21 runtime behavior—to test JDK 21 truly, remove/adjust the toolchain or configure Surefire specifically.

### 11.1. Toolchain Policy and CI Matrix Serve Different Goals

- **Toolchain pinning compile JDK 17:** ensures reproducible compiler/tooling, without proving the app runs on JDK 21.
- **CI matrix testing JDK 17 and 21:** proves runtime compatibility, requiring each test JVM to match its matrix cell.
- **`--release 17`:** enforces bytecode and Java API baseline.

All three can work together when **compile JDK and test JDK** are explicitly accounted for. Accidentally "pinning JDK 17 for the whole build" inside a matrix job labeled JDK 21 misleads readers into thinking JDK 21 was tested when every job actually tested JDK 17.

## 12. Compile with JDK 17 While Testing with JVM 21 in One Job

Sometimes you want **Maven running on JDK 21**, compiler using JDK 17, and tests running on JDK 21. Plugins support per-plugin JDK toolchains:

~~~xml
<!-- Fragment inside maven-compiler-plugin -->
<configuration>
    <release>17</release>
    <jdkToolchain>
        <version>[17,18)</version>
    </jdkToolchain>
</configuration>
~~~

~~~xml
<!-- Fragment inside maven-surefire-plugin -->
<configuration>
    <forkCount>1</forkCount>
    <jdkToolchain>
        <version>[21,22)</version>
    </jdkToolchain>
</configuration>
~~~

**These are two separate plugin configuration fragments**, not a full POM. Both JDK 17 and JDK 21 must exist on the machine and resolve via Maven toolchains. A plugin's `jdkToolchain` can override the shared toolchain chosen by Toolchains Plugin.

This setup helps when:
- Verifying compiler reproducibility on JDK 17.
- Testing runtime behavior on JVM 21.
- Proving **Java 17 bytecode executes properly on JVM 21**.

Even then, **you still need a job testing on JVM 17** if Java 17 is the minimum supported runtime. Testing on JVM 21 alone is insufficient.

### 12.1. Surefire `jvm` vs. `jdkToolchain`

Surefire's `jvm` parameter points directly to a Java executable path, which is machine-specific and hard to port. `jdkToolchain` matches metadata without hardcoding absolute paths, fitting multi-JDK environments well.

If both `jvm` and `jdkToolchain` are configured, check precedence for your Surefire version; per current docs, `jvm` can take precedence. Avoid configuring competing mechanisms needlessly.

## 13. JDK Discovery and Inspecting Toolchains

Maven Toolchains Plugin provides:

~~~bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
~~~

This lists JDKs detected by the plugin's discovery mechanism. If an installed JDK is missing, check its JDK home, OS installation paths, environment variables, and plugin configuration.

You can also generate a starting `toolchains.xml` from discovered JDKs:

~~~bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:generate-jdk-toolchains-xml
~~~

**Never copy the output blindly** into `~/.m2/toolchains.xml`: review the discovered JDK paths, versions, and vendor tokens first. In CI, `actions/setup-java@v6` can automatically populate Maven toolchain entries for installed JDKs so many projects need no hand-written file.

Even with discovery, the build environment must **actually have the JDKs installed** beforehand. Toolchains does not download JDKs like a package manager; `javaHome`/metadata simply points to installed toolchains.

## 14. IDE: A Green Editor Does Not Prove CLI/CI Are Green

An IDE can simultaneously use different JDKs for:
- The IDE's own runtime.
- Project SDK/JRE for the code model.
- Java language level for editor inspections.
- Maven importer JDK for loading the project model.
- Maven runner JDK for running Maven goals.
- JUnit run configuration JDK for tests launched directly from the IDE.
- Compiler JDK/toolchain specified by the Maven POM.

If the editor displays Java 17 while the Maven runner uses Java 21, CI can still fail on Java 17. If the IDE test launcher uses Java 17 while Maven Surefire uses toolchain 21, the two test runs are not equivalent.

### 14.1. IntelliJ IDEA

In IntelliJ:
1. Check **Project SDK** and language level.
2. Check Maven **runner JRE/JDK** and Maven import/build settings.
3. Check whether builds/tests are delegated to Maven or handled by IntelliJ's native compiler/test runner.
4. Check which SDK the **JUnit run configuration** uses.
5. Run Maven `clean verify` from the Maven tool window or terminal with the right Maven runner.
6. Compare `mvn -version` logs and `TEST_JDK_FEATURE` in Surefire reports.

Menu names vary across IntelliJ versions; focus on verifying **the runtime for each action** rather than memorizing a rigid menu path.

**Never edit `maven.compiler.release` in the POM just to clear red squiggles in the editor** when the IDE's JDK SDK is wrong. Fix the JDK installation/configuration in the IDE/machine and preserve the project's Java 17 contract.

### 14.2. Eclipse / m2e

In Eclipse, check:
- Installed JREs/JDKs and the default JRE.
- Project Java Build Path and compiler compliance level.
- Maven run configuration JRE.
- m2e project configuration synced from `pom.xml`.
- JUnit launch configuration when using the IDE runner.

m2e and the Maven CLI can run on different Java environments. When outputs diverge, run `mvn -version` in a matching terminal environment and check plugin logs to identify which JVM actually ran.

### 14.3. Visual Studio Code Java

The VS Code Java extension configures installed JDK runtimes, e.g., `settings.json` fragment:

~~~json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-17",
      "path": "/opt/jdks/temurin-17",
      "default": true
    },
    {
      "name": "JavaSE-21",
      "path": "/opt/jdks/temurin-21"
    }
  ]
}
~~~

This is an **editor configuration fragment** whose paths must exist locally. It does not guarantee the integrated terminal launches Maven with the same `JAVA_HOME`; verify the terminal environment and Maven launcher separately. When using Maven Toolchains/CI, keep the POM as the authority on target release rather than letting editor settings override policy.

## 15. Why Is Enforcer Still Useful?

Setting `<maven.compiler.release>17</maven.compiler.release>` in the POM does not stop Maven itself from starting on a very old JDK before the Compiler Plugin fails. Projects can add **Maven Enforcer Plugin** to fail fast if the Maven/JDK baseline is unmet.

Fragment under `<build><plugins>`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>enforce-build-environment</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                    <requireMavenVersion>
                        <version>[3.9,)</version>
                    </requireMavenVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

**This is an optional addition, not present in the lab POM.** `requireJavaVersion` here checks the **Maven process JDK**. It does not prove Surefire uses JDK 17/21, especially if a toolchain selects another JVM. The `Runtime.version().feature()` test assertion remains necessary for the matrix.

`requireMavenVersion` blocks outdated Maven versions. When using the Maven Wrapper, pin the Maven distribution and verify versions in CI. Enforcer **fails fast** without downloading JDKs or fixing `PATH` for developers.

## 16. Never Change `maven.compiler.release` Per Matrix Cell When Testing Compatibility

A misleading workflow:

~~~yaml
# ANTI-PATTERN when verifying compatibility of a single baseline artifact:
matrix:
  java: ['17', '21']
~~~

and inside each job running:

~~~bash
mvn -Dmaven.compiler.release=$JAVA_VERSION clean verify
~~~

Job 17 produces Java 17 bytecode, while Job 21 produces Java 21 bytecode. You tested **two different compiler targets**—which fails to answer "does our Java 17 baseline artifact run on Java 21?" in a controlled way.

The right approach for the demo:

~~~text
Maven POM baseline: release 17
JDK 17 job: compile release 17; test on JDK 17
JDK 21 job: compile release 17; test on JDK 21
~~~

To check whether compiler outputs are byte-identical, add reproducible-build comparisons, since different JDK compiler patch/vendor versions can alter artifact bytes even for the same classfile target. **Matrix verification alone does not prove byte-level reproducibility.**

If a project intentionally publishes a **multi-release JAR** or separate per-JDK artifacts, that is a different architecture requiring explicit packaging, classifiers, test matrices, and versioning—not ad hoc `release` overrides.

## 17. Impact of Dependencies: A Java 17 Baseline Alone Is Not Enough

A POM with Java release 17 can still pull in a dependency whose class files were compiled for Java 21. The failure may surface only when the class loader loads that dependency:

~~~text
java.lang.UnsupportedClassVersionError:
  ... has been compiled by a more recent version
  of the Java Runtime
~~~

Therefore:
1. Inspect `mvn dependency:tree`.
2. Check Java compatibility notes of third-party dependencies.
3. **Run JVM 17** in the CI matrix, not just JDK 21 with `--release 17`.
4. Exercise integration paths that load optional or transitive classes.
5. For client SDKs, smoke-test real public APIs.
6. Monitor vendor/OS/architecture if libraries include native components.

A library loaded only on an uncommon production code path might not be touched by unit tests. In that case, a matrix alone lacks coverage; add integration/smoke tests based on risk.

### 17.1. Testing Older and Newer Behavior

`--release` prevents using newer JDK APIs beyond the baseline, yet it **does not simulate older JDK runtime behavior**. TLS defaults, timezone data, locales, garbage collectors, security providers, module encapsulation, reflection, and networking stacks vary across versions. Tests running across JDK 17/21 should exercise risk areas, not just trivial math.

## 18. Plugin Compatibility Must Also Be Checked

Not every Maven plugin supports every JDK/Maven version:
- Surefire/JUnit providers must support the target JDK and test engine.
- JaCoCo bytecode instrumentation must support newer classfile versions.
- Compiler Plugin must support `maven.compiler.release`.
- Bytecode enhancement, proxy, and serialization libraries may need upgrades.
- Maven plugins executing inside Maven's JVM may require a newer minimum Java version.

**If the JDK 21 job fails because a Maven plugin is too old**, that is still a vital CI signal, though it does not prove application code is incompatible. Separate toolchain/plugin failures before rewriting application code.

Conversely, **bumping a plugin for JDK 21 can break the Maven/JDK 17 build** if the newer plugin requires a higher runtime baseline. Pin versions and re-run the entire matrix whenever changing build tooling.

## 19. `mvn test`, `mvn verify`, and Unit vs. Integration Tests

In the lab POM, Surefire runs JUnit unit tests during `test`. `mvn verify` encompasses earlier phases so it includes unit tests; real projects may also configure Failsafe integration tests at `integration-test`/`verify`.

Document clearly what the matrix actually tests:

| Job | Unit tests | Integration tests | What to add |
| --- | --- | --- | --- |
| JDK 17 | Yes, per demo POM | No, not configured | API/DB/framework smoke tests |
| JDK 21 | Yes, per demo POM | No, not configured | API/DB/framework smoke tests |
| JDK 25 (optional) | Yes, once matrix expanded | Not by default | Review tool support for JDK 25 |

`mvn verify` **does not invent integration tests**. If a project needs to test databases, HTTP servers, or native libs across JDKs, add Failsafe/IT configuration and supporting infrastructure.

In release CI, never pass `-DskipTests` or `-Dmaven.test.skip=true` and claim "verified on JDK 17 and 21."

## 20. Matrix by Java Distribution and OS

When a library supports multiple vendors or OSes, expand the matrix based on risk, e.g.:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    os: [ubuntu-latest, windows-latest]
    java: ['17', '21']
runs-on: ${{ matrix.os }}
~~~

**This is a fragment inside a GitHub Actions job**, and cannot run outside `jobs.<job>`. Properly placed, this creates four combinations: 2 OSes × 2 JDKs.

You can also add `distribution: ['temurin','zulu']` when warranted; check JDK/version/architecture availability and CI cost limits. Don't force tiny projects to run every conceivable JDK × OS × vendor × architecture combination indefinitely. Start with the minimum supported JDK and production target runtime, expanding based on known failure modes.

## 21. Inspecting JUnit Reports Per Matrix Cell

Surefire writes reports to:

~~~text
target/surefire-reports/
    com.example.jdkmatrix.CompatibilityServiceTest.txt
    TEST-com.example.jdkmatrix.CompatibilityServiceTest.xml
~~~

The demo expects 3 test methods. Good signs:
- Job 17: `mvn -version` reports JVM 17 and JUnit prints `TEST_JDK_FEATURE=17`.
- Job 21: `mvn -version` reports JVM 21 and JUnit prints `TEST_JDK_FEATURE=21`.
- Each job finishes with `BUILD SUCCESS`.
- Zero unauthorized skipped, failed, or errored tests.
- `maven.compiler.release=17` in both jobs.

Never grab a single JUnit XML from Job 17 and upload it under the same name as Job 21 without a JDK label. When archiving CI artifacts/reports, name them by matrix cell to avoid overwrites or misattribution.

### 21.1. Test Output Inside JUnit XML

Surefire can capture `System.out` from tests into `.txt` or XML reports depending on configuration. `TEST_JDK_FEATURE` is supplementary logging; the strongest evidence is the **assertion** in `testJvmMatchesDeclaredMatrixCell()` paired with job status and CI configuration.

A job named `JDK21` proves nothing if `EXPECTED_JDK_FEATURE` wasn't passed properly; the test is designed to fail whenever the passed expectation disagrees with the actual JVM.

## 22. Common IDE Mismatches

| Symptom | Possible cause | Verification / fix |
| --- | --- | --- |
| IDE editor set to Java 17, Maven compile rejects API | `release=17`, code calls API 21 | Keep contract or bump baseline via review |
| IDE run passes, terminal Maven fails | IDE JDK or Maven runner JDK differs from terminal | `mvn -version`, run config, `JAVA_HOME` |
| Maven compile passes, test JVM fails `UnsupportedClassVersionError` | Test JVM older than classfile target | Check Surefire JVM/toolchain, `javap` |
| Project SDK set to 21 while production needs 17 | IDE SDK does not prove runtime compatibility | Run CI tests on JDK 17 |
| VS Code Java extension shows 21, terminal shows 17 | Editor runtimes differ from terminal `PATH` | Check VS Code config and shell env |
| Eclipse compliance 17 while Maven plugin targets 21 | IDE/m2e and POM configs diverge | Inspect effective POM and Maven goals |
| `JAVA_HOME` is right yet `java -version` is wrong | `PATH` prioritizes another JDK | Fix `PATH` and verify binaries |
| `mvn -version` shows 21 while Surefire test shows 17 | Toolchains or Surefire `jdkToolchain` | Check plugin configs and test logs |
| `mvn -version` shows 17 while `javac` uses 21 | Compiler toolchain/fork configuration | Check Compiler Plugin logs |
| IDE debug passes while Surefire fails | IDE JUnit runner differs from Surefire provider/flags | Compare JUnit version, JVM args, profiles |
| Maven toolchains cannot find JDK | Wrong `jdkHome`/version metadata/vendor | Run `display-discovered-jdk-toolchains`, check paths |
| Passes locally, fails on GitHub Actions | CI pins different tool versions/OS or lacks env | Inspect per-job Java/JDK/Maven logs |

**Do not fix every mismatch by raising `maven.compiler.release` to 21.** That alters your public compatibility contract and requires an explicit decision and separate tests.

## 23. Technical Errors by JDK Version

### 23.1. `invalid target release: 21`

Common cause: compiling with JDK 17 while the POM sets `release=21`. Fix: use compiler JDK 21 if the project **genuinely** requires Java 21, or lower the target to 17 if the contract demands Java 17 (and remove any Java 21 API usage).

No magic Maven property can force JDK 17's `javac` to compile Java 21 bytecode.

### 23.2. `release version 17 not supported`

The compiler JDK is too old, the toolchain is misconfigured, or the compiler backend does not support release 17. Check `mvn -version`, toolchain logs, `javac -version`, and Compiler Plugin configuration.

### 23.3. `UnsupportedClassVersionError`

The runtime JVM tried to load bytecode with a higher classfile version than it supports—for example, Java 17 (major 61) loading a Java 21 class (major 65). Identify whether the **offending class** is your own code or a transitive dependency; run `javap -verbose` on that class/JAR.

### 23.4. `No compiler is provided in this environment`

Maven is running on a JRE or a toolchain without `javac`. Configure a full JDK in `JAVA_HOME`/CI image rather than just a Java runtime.

### 23.5. `No toolchain matched`

The POM requests a version/vendor absent from installed/discovered JDKs, or `toolchains.xml` metadata doesn't match. Check range `[17,18)`, `jdkHome`, vendor string, and permissions. Never silently drop constraints just to turn a pipeline green.

### 23.6. JDK 21 Job Passes While Java 17 Production Fails

Likely causes: tests ran only on 21, an external dependency was compiled for 21, packaging emitted wrong bytecode, or a Java 17-specific runtime path went untested. Enforce a mandatory Java 17 job with integration/smoke tests on the actual artifact.

### 23.7. Wrong `JAVA_HOME` on Windows

If `JAVA_HOME` includes `\bin` instead of the JDK root, the Maven launcher can pick the wrong Java. `JAVA_HOME` must point to the **JDK root directory** (containing `bin/java` and `bin/javac`), with `JAVA_HOME\bin` prioritized in `PATH`.

### 23.8. CI Reports Record the Wrong Java Version

Check the `setup-java` step version/distribution, `PATH`, Maven runner, and Surefire toolchain. Never trust a matrix job name alone; enforce a runtime assertion that fails automatically.

## 24. Deliberately Upgrading the Java Baseline from 17 to 21

Changing the baseline is a **product decision**, not a minor compiler plugin tweak.

A responsible process:

1. Determine which JDKs consumers and production environments actually run.
2. Verify libraries, dependencies, and frameworks officially support Java 21.
3. Assess impacts on SDK/public APIs and runtime requirements.
4. Update POM `maven.compiler.release` from 17 to 21.
5. Update toolchain/compiler JDKs, IDE setups, and CI images.
6. Update mandatory matrix checks: drop JDK 17 **only after** the minimum supported runtime is officially raised.
7. Run unit, integration, security, and smoke tests on 21 and any newer supported versions.
8. Update release notes, container base images, deployment charts, and compatibility statements.
9. Verify compiler, annotation processors, bytecode agents, Surefire, and JaCoCo compatibility.
10. Publish the release with clear breaking-compatibility notices when needed.

Never quietly drop minimum JDK support just because developers upgraded their IDE to JDK 21.

### 24.1. If You Only Want to Test Newer JDKs

Keep `release=17` and add JDK 21 or 25 to the matrix. This verifies JVM runtime compatibility **without** raising the artifact's Java language/API baseline—usually the safest first step.

## 25. Multi-Module Projects: Matrix at the Reactor Level

For a multi-module project:

~~~text
root/pom.xml  (packaging=pom)
├── api/
├── core/
├── adapter/
└── application/
~~~

The CI matrix should run **root `mvn clean verify`** so the Maven Reactor builds modules in dependency order and executes each module's tests.

Keep in mind:
- Parent POMs can centralize `maven.compiler.release` and plugin versions for children.
- A child overriding compiler release or toolchain can make one module emit higher-version bytecode than the baseline.
- A passing root build does not prove every module actually had tests; inspect per-module Surefire reports.
- Reactor aggregation does not imply all modules share the exact same Java runtime requirement; document exceptions in policy.
- If Java 17 is the minimum supported version for all public libraries, verify each client-facing module individually.
- Plugins configured only inside `pluginManagement` do not run unless bound via `<plugins>` or lifecycle bindings.

If one module in a monorepo requires Java 21, do not force the whole Reactor through a misleading matrix claiming every artifact supports 17; document per-module contracts and target matrix/subprojects accordingly.

## 26. Do Not Confuse Runtime Compatibility with Reproducible Bytes

There are three distinct properties:

1. **Source portability:** code compiles for release 17.
2. **Runtime compatibility:** compiled code and dependencies run cleanly on JVM 17/21.
3. **Reproducible builds:** identical inputs and toolchains yield identical binary bytes and metadata.

A CI matrix proves each job **built and passed tests on its configured version**; it does not prove the JDK 17 JAR and JDK 21 JAR are byte-for-byte identical.

JDK compiler internals, file ordering, timestamps, generated sources, annotation processors, and plugin versions can alter bytes. If reproducible builds are required, additionally pin:
- Maven/JDK vendor and patch version, or a validated toolchain.
- Plugin/dependency versions and repository state.
- Archive timestamps (`project.build.outputTimestamp`) where applicable.
- Environment variables, locale, and timezone.
- Generated code and toolchain versions.
- Checksum comparisons on identical artifact inputs.

**Reproducibility and compatibility complement each other**; neither replaces the other.

## 27. Verification Checklist for a Pull Request

1. POM explicitly declares the Java baseline, e.g., `<maven.compiler.release>17</maven.compiler.release>`.
2. Compiler/Surefire/JUnit/packaging plugin versions are pinned.
3. `mvn -version` reports the Maven process JVM.
4. `java -version` and `javac -version` are logged in the same CI job.
5. Maven JVM and compiler JDK are not assumed identical when using Toolchains.
6. Surefire's JVM is verified via an assertion running inside the forked test process.
7. The JDK 17 job actually uses JDK 17 and runs all expected test methods.
8. The JDK 21 job actually uses JDK 21 and runs all expected test methods.
9. `EXPECTED_JDK_FEATURE` is passed per matrix cell, never hardcoded to 17 everywhere.
10. CI uses `fail-fast: false` when full matrix visibility is needed.
11. `maven.compiler.release` stays unchanged across jobs when testing single-baseline compatibility.
12. Tests are never skipped in required matrix checks.
13. Bytecode major version is checked when classfile mismatches occur.
14. `dependency:tree` and external library Java compatibility are verified.
15. IDE Project SDK, Maven runner, and test runner are cross-checked against the CLI.
16. Never commit a `toolchains.xml` with personal absolute paths as a shared rule.
17. Toolchain version ranges match metadata formats, e.g., `[17,18)`.
18. Plugin JDK requirements do not break the minimum supported build.
19. Run root Reactor `verify` for multi-module projects.
20. Inspect per-module test reports rather than just looking at root `BUILD SUCCESS`.
21. Include integration/smoke tests for critical code paths on the minimum JVM.
22. Pin CI actions per supply-chain policy, preferring immutable SHAs.
23. Never use `latest` in place of officially supported JDK versions.
24. When adding JDK 25, verify dependencies/plugins/frameworks before making it a required gate.
25. Keep runtime compatibility claims distinct from production deployment and reproducibility claims.
26. Save test reports per Java-version job without overwriting.
27. Never edit the POM to "turn the IDE green" when the contract is right and the IDE's JDK is wrong.
28. Provide developer docs for configuring `JAVA_HOME`, `PATH`, and Maven runner.
29. When raising the minimum JDK, update API support policies and release notes.
30. Only declare "verified on JDK 17 and 21" when both jobs ran real tests and passed.

## 28. Self-Check Questions

**Q1.** Does `maven.compiler.release=17` in the POM guarantee Surefire runs on JDK 17?

**Answer:** No. It configures the compiler target; Surefire's JVM depends on the environment, toolchain, or `jdkToolchain`.

**Q2.** What does `mvn -version` tell you?

**Answer:** The Maven version and the JVM currently running the Maven process. It does not necessarily identify the compiler or test JVM when using toolchains.

**Q3.** Why require a JDK 17 job if the artifact targets Java 17?

**Answer:** To execute tests on the minimum supported runtime, catching incompatible external dependencies and real JVM 17 runtime behavior.

**Q4.** Compiling on JDK 21 with `--release 17` emits which class major version?

**Answer:** Major 61 for Java 17, assuming the compiler/toolchain is configured properly.

**Q5.** Can JDK 17 compile Java 21 code using `--release 21`?

**Answer:** No. The JDK 17 compiler does not support target release 21.

**Q6.** Why is `--release` better than `-source`/`-target` when building on a newer JDK for an older Java baseline?

**Answer:** It constrains Java SE public APIs to the target release as well, not just syntax and bytecode version.

**Q7.** Is `EXPECTED_JDK_FEATURE` in the demo generated automatically by Maven?

**Answer:** No. CI or the developer environment provides it; the test reads `System.getenv`.

**Q8.** A matrix job named Java 21 logs `TEST_JDK_FEATURE=17`—should it pass?

**Answer:** No, if the expected env var is passed: the assertion fails because the actual test JVM mismatches the matrix cell.

**Q9.** Does `toolchains.xml` install JDKs automatically?

**Answer:** No. It maps installed JDKs and paths; the JDK must already exist.

**Q10.** Does `select-jdk-toolchain` choosing JDK 17 in a Maven-on-JDK-21 job test JDK 21 runtime behavior?

**Answer:** No; if Surefire uses the shared toolchain, it runs on JVM 17. Verify with the test JVM assertion.

**Q11.** Why is `[17,18)` usually better than `17` in toolchain selection?

**Answer:** It matches both `17` and full patch metadata like `17.0.x` instead of demanding an exact string match.

**Q12.** Does an IDE language level of 17 prove `mvn verify` uses JDK 17?

**Answer:** No. The IDE's Maven runner and test launcher have their own settings.

**Q13.** If building and testing on JDK 21 pass, can you claim Java 17 runtime compatibility?

**Answer:** Not yet. You must run tests on JVM 17 and verify dependencies/runtime paths.

**Q14.** If two jobs produce JARs with different checksums, does that mean the code is incompatible?

**Answer:** Not necessarily. Binary reproducibility differs from runtime compatibility; check compiler timestamps and build inputs.

**Q15.** Does `mvn verify` create integration tests automatically?

**Answer:** No. You must configure Failsafe and an IT suite if the project needs them.

**Q16.** Can `UnsupportedClassVersionError` come from a dependency rather than your own code?

**Answer:** Yes. Identify the failing class and its bytecode major target.

**Q17.** When adding JDK 25 to the matrix, should you drop JDK 17 because 25 is newer?

**Answer:** Not while Java 17 remains the minimum supported runtime.

**Q18.** Does `forkCount=1` mean two matrix jobs share one JVM?

**Answer:** No. Each job is independent; Surefire inside each job forks a JVM from its own environment/toolchain.

**Q19.** Which JVM does Enforcer `requireJavaVersion` check?

**Answer:** The JVM running Maven—it does not substitute for verifying Surefire's JVM in a toolchains setup.

**Q20.** What is the best setup to prove JDK 17/21 compatibility?

**Answer:** Baseline `release=17`, explicit JDK 17/21 matrix, logged Maven/Java/`javac` versions, Surefire test assertion matching the expected JVM, and successful `verify` in every cell.

## 29. Official References

- [Apache Maven — Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven Toolchains Plugin — Introduction](https://maven.apache.org/plugins/maven-toolchains-plugin/)
- [Apache Maven Toolchains Plugin — select-jdk-toolchain](https://maven.apache.org/plugins/maven-toolchains-plugin/select-jdk-toolchain-mojo.html)
- [Apache Maven Toolchains Plugin — JDK Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html)
- [Apache Maven Toolchains Plugin — JDK Toolchain XML](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk.html)
- [Apache Maven Compiler Plugin — Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Compiler Plugin — Compiling with a Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html)
- [Apache Maven Surefire Plugin — Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains.html)
- [Apache Maven Surefire Plugin — test Goal Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Enforcer — Java Version Range](https://maven.apache.org/enforcer/enforcer-rules/versionRanges.html)
- [GitHub Actions — actions/setup-java](https://github.com/actions/setup-java)
- [GitHub Actions — Multiple Java Versions and Matrix](https://github.com/actions/setup-java#testing-with-a-java-matrix)
- [GitHub Actions — actions/checkout](https://github.com/actions/checkout)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
