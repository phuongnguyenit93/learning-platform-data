# Running Tests on the Exact Target JDK

When an application or library claims "runs on Java X," you must **run the test suite on the actual Java X JVM**. Compiling successfully, passing `--release X`, or seeing `java -version` on a developer workstation does not prove it. The goal of this lesson is to select the right JDK for test execution, verify proof of execution, and reproduce results on both developer machines and CI.

**Java 15 context:** Java 15 was released in September 2020 as a **non-LTS** version that was superseded and ended its regular update cycle in March 2021. In 2026, test on Java 15 only when maintaining an **existing system compatibility commitment**; do not select Java 15 for new production deployments. For new projects, prefer a vendor-supported LTS release such as Java 21 or 25. The `--release`, toolchain, multi-JDK testing, and CI practices below still apply to actively supported Java versions.

## 1. What does "the exact target JDK" mean?

A Java pipeline can involve multiple distinct JVMs:

| Component | Role | What must be confirmed |
| --- | --- | --- |
| JDK launching Maven or Gradle | Runs the build tool itself | `mvn -version` or `./gradlew --version`; Gradle daemon also has its own JVM |
| Compiler JDK | Runs `javac` via compiler/toolchain | Compiler version, options, and API source |
| Release level (`--release X`) | Restricts syntax, standard APIs, and bytecode emitted by the compiler | Whether X is set accurately |
| **JVM running tests** | Executes tests and application classes under test | **The JVM version actually launched by the test runner** |
| Deployment JVM | Runs the application in containers, servers, or user environments | JDK/JRE, patch level, OS, and configuration matching production |

**Rule:** `--release 15` does not switch the test process to Java 15; `JAVA_HOME` is not guaranteed to override toolchain configuration; the JVM running the Gradle daemon is not necessarily the JVM used by the `test` task. Each mechanism must be configured and observed separately.

For example, you can run Gradle on JDK 25, compile code with `--release 15`, and then run tests on **JDK 15**. This approach is valid when the project still actively supports 15, and only when the compiler, test framework, and dependencies are all compatible with JVM 15.

## 2. Why is successful compilation alone not enough?

- **Bytecode too new:** a Java 15 JVM supports class files up to **major version 59**. If application code or a dependency was compiled for a newer Java, running on 15 can throw `UnsupportedClassVersionError`.
- **Runtime APIs and linkage:** `--release 15` catches direct calls to post-Java 15 standard APIs in compiled code; it does not check all third-party libraries, reflection configurations, dynamic loading calls, or every execution path. At runtime you can still hit `NoSuchMethodError`, `NoClassDefFoundError`, or initialization failures.
- **JVM behavioral differences:** changes in module access, security/TLS libraries, time zones, charsets, native libraries, or garbage collectors may surface only at runtime.
- **Wrong test runner JDK:** IDE, Maven Surefire, Gradle test workers, and CI can pick different JVMs even when the build reports "BUILD SUCCESS."

Therefore **two guardrails** are needed: (1) restrict APIs/bytecode at compile time; (2) run unit and integration tests under the JVM matching the compatibility commitment. Application-feature tests remain more important than a standalone version check.

## 3. Confirming the environment and verifying the running JVM

Before running, record the versions and where tools locate Java:

~~~bash
java --version
javac --version
mvn --version
./gradlew --version
~~~

`mvn --version` shows the JVM launching Maven; `./gradlew --version` shows Gradle's environment, which is **not enough** to confirm the test JVM if separate toolchains/forks are configured. On Windows, run `gradlew.bat --version`. When using Maven Wrapper, substitute `./mvnw` (or `mvnw.cmd` on Windows) if present.

You can verify the JVM version yourself with the standalone Java program below. Save as **TargetJdkProbe.java**:

~~~java
public final class TargetJdkProbe {
    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected one Java version");
        }

        int expected = Integer.parseInt(args[0]);
        int actual = Runtime.version().feature();

        if (actual != expected) {
            throw new IllegalStateException(
                "Expected Java " + expected + ", but current JVM is Java " + actual
            );
        }

        System.out.println("OK: test JVM = Java " + actual);
    }
}
~~~

Using a JDK whose `javac` supports target 15, compile:

~~~bash
javac --release 15 TargetJdkProbe.java
~~~

**Then invoke `java` from the actual installed JDK 15** to run `java TargetJdkProbe 15`. Only when the JVM is genuinely Java 15 will stdout be:

~~~text
OK: test JVM = Java 15
~~~

If Java 21 runs the same class file, the program **must fail** reporting that it expected Java 15 but received Java 21. That is an intentional check, not a flaw in `--release`. The example needs no JUnit or external libraries and uses an API available since Java 9.

In a test framework, place a similar check **inside the test process itself** (not solely in the shell before tests). Example with **JUnit Jupiter 5.x** in a project with appropriate dependencies, saved at `src/test/java/TargetJdkTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class TargetJdkTest {
    @Test
    void mustRunOnJava15() {
        assertEquals(
            15,
            Runtime.version().feature(),
            () -> "Test JVM: " + System.getProperty("java.runtime.version")
                + " at " + System.getProperty("java.home")
        );
    }
}
~~~

This is **a JUnit test class inside a project**, not a standalone program executed directly with `java`. Enable a hardcoded "15" check only on jobs targeting Java 15; in multi-version matrices, pass the expected version per job. **Update note:** JUnit **6** requires Java **17+**; if tests must genuinely run on Java 15, use a compatible framework branch such as **JUnit 5.x**, and review dependency maintenance policies. Never treat running JUnit 6 on Java 21 against `--release 15` code as proof of JVM 15 execution.

## 4. Maven: separating compilation target from Surefire's JVM

In Maven 3, `maven.compiler.release` instructs the compiler to emit code for Java 15. The snippet below sits **inside `<project>` in `pom.xml`**; the project must also declare the corresponding test dependencies:

~~~xml
<properties>
    <maven.compiler.release>15</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.0</version>
            <configuration>
                <jdkToolchain>
                    <version>15</version>
                </jdkToolchain>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

- `maven.compiler.release=15` constrains **compilation**; it **does not** choose the JVM running tests.
- `maven-surefire-plugin` executes unit tests in the `test` phase. Configuring `jdkToolchain` instructs Surefire to select a matching JVM from **Maven Toolchains**. If no matching toolchain is found, treat it as a configuration failure rather than silently allowing tests to run on a different JVM.
- An actual JDK 15 must be declared in `~/.m2/toolchains.xml` or via a toolchain discovery/provisioning mechanism supported by your plugin versions. On Linux, for instance, if JDK 15 is **actually installed at `/opt/jdks/jdk-15`**, configure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>15</version>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/jdk-15</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

Adjust the path to the actual JDK location and ensure the tool reads the right file. Depending on Maven/plugin versions, supported auto-discovery mechanisms may exist; always verify which JDK Surefire selects.

Run tests once JDKs and dependencies are in place:

~~~bash
mvn --version
mvn --batch-mode test
mvn --batch-mode verify
~~~

`test` runs unit tests discovered by Surefire; `verify` runs through Maven's verification phase, though **integration tests execute only when the project configures the corresponding plugin/binding**, typically Failsafe. Inspect test counts and reports in `target/surefire-reports/`. A test "passing" on the wrong JVM fails the compatibility requirement.

When separating JDKs is unnecessary, the simplest approach is launching Maven directly with the target JDK and asserting the JVM inside the test. When compiling and testing on two different JDKs, use toolchains instead of relying on environment variable ordering per machine.

## 5. Gradle: choosing JDKs for compiler and Test tasks

Gradle provides **Java toolchains**: `javaCompiler` for compiling, `javaLauncher` for `Test`/`JavaExec`. In modern Gradle, the JVM running the **Gradle daemon** can differ from the JVM used by tasks. For example, Gradle 9 requires JVM **17+ to run the daemon**, yet can still use a toolchain to run tests on Java 15.

The **`build.gradle.kts`** snippet below clearly illustrates *compiling with JDK 25 targeting Java 15, while running tests on JDK 15*. The project applies the Java plugin and declares a Java 15-compatible test framework (such as JUnit Jupiter 5.x):

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(15)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(15)
    })
}
~~~

**Both JDK 25 and JDK 15** must be installed for this example to run, or a toolchain provisioning repository must be configured; Gradle does not auto-download JDKs without a configured toolchain resolver. Do not confuse `options.release.set(15)` with `javaLauncher`: the former constrains compiler output, while the latter determines the JVM running tests. If the whole application targets Java 21, change the corresponding settings to 21 rather than hardcoding 15.

Useful commands:

~~~bash
./gradlew javaToolchains
./gradlew clean test
./gradlew check
~~~

`javaToolchains` lists JDKs detected by Gradle; `test` executes tests, and `check` runs all configured verification tasks. Inspect reports at `build/reports/tests/test/index.html` and confirm the test JVM is accurate. If a required JDK is missing, fix toolchain provisioning or install the proper version; never weaken checks just to get a green build.

## 6. CI: testing on the versions actually supported

Build a **version matrix** from the product's support contract:

- **Application deployed on a single JDK:** test at minimum on the exact deployment JDK (including significant patch updates); also run on a newer version to catch issues ahead of upgrades.
- **Library supporting multiple JDKs:** run tests on the **minimum committed version** and advertised supported versions, rather than testing only the newest JDK.
- **Project still committed to Java 15:** maintain a job running tests **on a real JVM 15**, using a verified-provenance legacy distribution in an appropriate test environment. Because Java 15 is end-of-life, prioritize deprecating that commitment; a Java 21 job cannot substitute for a Java 15 job.
- **New product in 2026:** for instance, test Java 21 and 25 if those two versions are within the actual support scope. Java 17 or other versions should be added only per product requirements, not inferred from module naming.

Example `.github/workflows/java-tests.yml` for a Maven project configured to **let the test JVM follow each job's JDK**, with dependencies compatible across the matrix:

~~~yaml
name: Java compatibility tests

on:
  push:
  pull_request:

jobs:
  tests:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        java: ['21', '25']

    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
          cache: maven
      - name: Inspect build JVM
        run: |
          java --version
          javac --version
          mvn --version
      - name: Run Maven verification
        run: mvn --batch-mode --no-transfer-progress verify
~~~

**Critical pitfall:** If `pom.xml` pins `maven-surefire-plugin/jdkToolchain` to 15, or Gradle's `Test` task pins `javaLauncher` to 15, then changing `setup-java` to 21/25 **will not make tests run on 21/25**. For a true matrix, let the test launcher follow each job (or configure toolchains per job) and verify from inside the tests. Likewise, `setup-java` installing Java 21 does not change the JVM inside an external service/container called by integration tests.

Archive reports of executed test counts, failures, JDK versions, distributions, operating systems, and architectures whenever they affect behavior. For containerized apps, test the packaged image/execution directly, especially when the base image uses a different JRE than the test JVM.

## 7. Failure modes and how to handle them

| Symptom | Causes to inspect | Remediation |
| --- | --- | --- |
| `UnsupportedClassVersionError` on target JDK | An app or dependency class has newer bytecode than the JVM | Inspect dependencies, `--release`, and toolchain; pick a dependency version runnable on target; re-test on target |
| `NoSuchMethodError` or `NoClassDefFoundError` | JAR version mismatch, API/runtime drift, or classpath/module-path config | Inspect dependency tree, runtime version, and failing code path; reproduce on target JVM |
| `mvn -version`/`java --version` look right, yet tests run on wrong JDK | Surefire fork/toolchain or IDE JDK override | Log `Runtime.version().feature()` and `java.home` **inside the test**; inspect `jdkToolchain` |
| Gradle daemon on JDK 25, tests unexpectedly use another JDK | `javaLauncher` on `Test` task selects a separate toolchain | Inspect `javaToolchains` and task config; verify via a test probe |
| Gradle reports no matching toolchain found | JDK not installed or toolchain resolver/repository unconfigured | Install the matching JDK or configure provisioning explicitly; do not assume auto-download |
| Unit tests pass, integration tests fail in real environment | Only logic tested; missing DB/HTTP/native libs/runtime image parity | Add integration/smoke tests on the deployment runtime; confirm plugins actually run tests |
| CI "green" with 0 tests | Tests skipped, task did not run, filter or test discovery broken | Inspect logs/test counts and XML/HTML reports; remove skip flags, fix test discovery |
| Works on newer JDK, fails on older committed JDK | Only new version tested, or test library/dependency requires newer Java | Add a real minimum-JDK job; check bytecode and minimum Java level of the test framework too |

Specifically avoid using `-DskipTests`, `-Dmaven.test.skip=true`, or `-x test` in jobs treated as test evidence. When changing JDKs, re-verify critical paths such as TLS, reflection, serialization, database drivers, native classes, and OS-dependent tests.

## 8. Completion checklist

1. **Define commitments clearly:** minimum JDK, production JDK, additional supported versions, and key environments. Separate historical Java 15 compatibility needs from currently maintained JDK choices.
2. **Lock compilation level:** use `--release` or equivalent configuration; do not rely on `sourceCompatibility`/`targetCompatibility` alone to guard against newer APIs.
3. **Configure the runner:** Maven Surefire `jdkToolchain` or Gradle `Test.javaLauncher` picks the JVM to verify; in matrices, vary per job.
4. **Produce execution proof:** assert `Runtime.version().feature()` and `java.home` **inside the test process**; never infer solely from shell/Gradle daemon/Maven processes.
5. **Run full coverage:** unit and appropriate integration/smoke tests; confirm executed test count > 0, no skips, and preserve reports.
6. **Match deployment environment:** runtime/container, dependencies, vendor, patch level, and OS wherever they affect compatibility.
7. **Update everything consistently when changing targets:** update compiler, test framework, plugins, toolchains, and CI together; never let tests on a newer JDK "mask" an older JDK commitment.

**Concluding scenario:** If bytecode is built with JDK 25 using `--release 15`, yet tests run only on JDK 25, that proves only that the code compiled within Java 15 constraints and ran well on JVM 25. To assert "runs on Java 15," you must execute an appropriate test suite **on a real Java 15 JVM**. For modern projects, apply this exact same principle to whichever LTS JDK is chosen.

## Official documentation references

- [Oracle `javac --release` and API/bytecode restrictions](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [Oracle Java SE Support Roadmap: non-LTS Java 15, current LTS releases](https://www.oracle.com/technetwork/java/javase/tech/eol-135779.html)
- [Maven Compiler Plugin: target release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Maven Surefire: running tests with JDK toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains)
- [Gradle Java Toolchains and `Test.javaLauncher`](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle Compatibility Matrix (JVM versions running Gradle vs. toolchains)](https://docs.gradle.org/current/userguide/compatibility.html)
- [GitHub Actions setup-java: matrix, distribution, and Java versions](https://github.com/actions/setup-java)
- [JUnit 6: Java 17+ requirement; compare with JUnit 5](https://github.com/junit-team/junit-framework/wiki/Upgrading-to-JUnit-6.0)
