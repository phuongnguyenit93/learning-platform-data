# Java 11 — Moving from a Single File to a Tested Build Project

**Topic:** Java 11 -> Single-file programs. This lesson explains *when* to move beyond running `java Hello.java`, *how* to migrate to a project structure with a build tool, and *how to verify the result* with unit tests and a repeatable build workflow. Only currently applicable practices are used. Java code remains compatible with **JDK 11**; build/test tool versions are compatible examples and should be rechecked when upgrading dependencies.

## 1. What Problem Does a Single Java 11 File Solve?

Since Java 11, source-file mode lets you run a simple program directly:

~~~java
// Hello.java
public class Hello {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0].strip() : "bạn";
        if (name.isBlank()) {
            name = "bạn";
        }
        System.out.println("Xin chào, " + name + "!");
    }
}
~~~

~~~bash
java Hello.java Linh
~~~

Stdout:

~~~text
Xin chào, Linh!
~~~

`java Hello.java` uses the Java launcher to compile in memory and then run the program, avoiding a separate `javac Hello.java` step. Single-file source launch has existed since **Java 11** and fits learning, prototyping, small scripts, and demos without many dependencies. Do not extrapolate source-launcher extensions introduced after JDK 11 to Java 11's multi-file compilation capabilities. Once code splits into multiple independent files/classes, execution and testing should go through a standard build.

**Signs it is time to switch to a project:**

- Logic needs reuse or spans multiple classes/packages; `main` starts parsing input, computing, and doing file/network I/O all at once.
- **Third-party dependencies** and version control are needed; manually managing individual JARs/classpaths becomes unwieldy.
- **Unit tests**, CI test runs, error/coverage reports, quality checks, or code reviews are needed.
- Multiple developers collaborate; a familiar layout, unified build commands, and reproducible failure reproduction are required.
- Packaging, releasing, environment-specific configuration, and resource handling are required.

**Not every single file needs Maven/Gradle:** dependency-free, short-lived experiments without automated tests still fit source-file mode. Pick just enough complexity, but migrate early as the project grows to avoid untestable code.

## 2. What Changes with a Build Project?

| Aspect | Single File | Project with Build and Tests |
| --- | --- | --- |
| Execution | `java Hello.java` | Compile via Maven/Gradle, run main class or target artifact. |
| Organization | Main class lives in one file; logic often crowds into `main`. | Separates sources, tests, resources, packages; decouples entry point from business logic. |
| Dependencies | None or manually managed classpath. | Coordinates/versions, scopes, and transitive dependencies managed by the build tool. |
| Testing | Manual runs with a few inputs/outputs. | JUnit tests covering many cases, automated repeatedly locally and in CI. |
| Build output | Launcher runs source directly. | Bytecode, test reports, and artifacts generated under the build directory. |
| Reproducibility | Depends on each person's commands and active JDK. | JDK version, plugins/dependencies, and wrapper are explicitly pinned. |

**Maven** fits when you want convention-over-configuration structure, declarative POMs, and a familiar build lifecycle. **Gradle** fits when you need flexible build scripts, toolchains, and multi-module configurations; note that the JVM running Gradle itself can differ from the source code's Java version. Choose one primary build tool and avoid maintaining two parallel build definitions without a clear reason.

In the examples below, Maven is used so everything runs directly on **JDK 11**. The Gradle section near the end shows the equivalent setup and version compatibility notes.

## 3. Preserving the Behavioral Contract Before Migrating

Before splitting files, write down at least:

1. **Inputs:** args, stdin, environment variables, files, or HTTP; types and defaults.
2. **Outputs:** stdout/stderr, files, return values; lines with stable meaning.
3. **Side effects:** connections, file writes, data updates, external system calls.
4. **Errors:** invalid inputs, exceptions, exit codes, verifiable messages.
5. **Environment:** JDK version, encoding, timezone, working directory, dependencies.

The example above has an observable contract: `java Hello.java Linh` prints `Xin chào, Linh!`; running with no arguments prints `Xin chào, bạn!`; whitespace-only input also yields the default name. When moving to a project, keep those behaviors intact; change only the layout, build commands, and verification method.

A key technique is **separating pure logic from I/O**. `main` only reads arguments and prints results; another class accepts inputs and returns a value. This keeps unit tests fast and deterministic, without mocking the console or filesystem to test every rule.

## 4. Standard Java Project Layout

Create a Maven project named `greeting-app`:

~~~text
greeting-app/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/wrapper/...
├── src/
│   ├── main/
│   │   ├── java/com/example/
│   │   │   ├── App.java
│   │   │   └── Greeting.java
│   │   └── resources/
│   └── test/
│       ├── java/com/example/GreetingTest.java
│       └── resources/
└── .gitignore
~~~

The wrapper files `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/...` appear only after generating the wrapper; `resources` directories may be empty and are optional until used.

- `src/main/java` holds production source code.
- `src/test/java` holds test code, typically mirroring the corresponding packages.
- `src/main/resources` and `src/test/resources` hold config files or test fixtures if needed.
- `pom.xml` declares project coordinates, dependencies, plugins, and compile/test versions.
- `target/` is generated by Maven during builds; **do not commit** outputs, compiled classes, or test reports.
- With package `com.example`, directory paths and `package com.example;` must match by convention, and execution uses the fully qualified class name `com.example.App`.

The package name in this example is illustrative; in real products, choose a namespace suited to your organization.

## 5. Working Maven + JUnit Template on Java 11

The example below uses **Maven Compiler Plugin 3.16.0**, **Maven Surefire 3.6.1**, and **JUnit Jupiter 5.14.4**. These versions were selected for a Java 11 environment at the time of writing; when upgrading, check release notes/requirements instead of blindly bumping to the latest major versions. **JUnit 6 requires Java 17+**, so it cannot be used directly for tests running on Java 11. Maven Compiler Plugin 4.x targets newer Maven/JDK ecosystems; the 3.x line fits this example.

### 5.1. `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>greeting-app</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.14.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.14.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `groupId` + `artifactId` + `version` identify the Maven artifact.
- `maven.compiler.release=11` passes `--release 11` when using an appropriate `javac`: it restricts both syntax **and Java SE APIs** to the target, which is better than setting only `source`/`target`. Using JDK 11 to compile and run also prevents environment drift. If building with a newer JDK, `--release 11` **does not guarantee all dependencies have Java 11-compatible bytecode**; you must verify them.
- `project.build.sourceEncoding=UTF-8` ensures non-ASCII/Vietnamese source text is read consistently.
- The `junit-jupiter` dependency is scoped to `test`: it does not enter the application's main runtime classpath. It brings in the API and test engine via its required dependencies.
- `maven-surefire-plugin` runs unit tests during the `test` phase. Named `GreetingTest.java`, the test class is discovered by convention without manual registration.

**Version note:** the example pins specific dependency and plugin versions for reproducibility. Later updates should verify minimum Java requirements, BOM/transitive dependencies, security advisories, and CI before changing versions. Do not use unbounded version ranges in projects requiring repeatable builds.

### 5.2. `src/main/java/com/example/Greeting.java`

~~~java
package com.example;

public final class Greeting {
    private Greeting() {
        // Utility class: no instantiation needed.
    }

    public static String greet(String rawName) {
        String name = rawName == null ? "" : rawName.strip();
        if (name.isBlank()) {
            name = "bạn";
        }
        return "Xin chào, " + name + "!";
    }
}
~~~

`strip()` and `isBlank()` exist in Java 11; no `record`, text blocks, switch expressions, or higher-JDK-only APIs are used. `greet` has no I/O and reads neither environment variables nor wall-clock time, making it straightforward to test with fixed inputs.

### 5.3. `src/main/java/com/example/App.java`

~~~java
package com.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String rawName = args.length > 0 ? args[0] : null;
        System.out.println(Greeting.greet(rawName));
    }
}
~~~

`main` is the entry point and stays very thin. As the application grows, introduce services, repositories, HTTP clients, and configuration with sensible dependency injection; you do not need a framework just to run one calculation.

### 5.4. `src/test/java/com/example/GreetingTest.java`

~~~java
package com.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {

    @Test
    void trimsName() {
        assertEquals("Xin chào, Linh!",
                Greeting.greet("  Linh  "));
    }

    @Test
    void usesDefaultWhenBlank() {
        assertEquals("Xin chào, bạn!",
                Greeting.greet(" \t "));
    }

    @Test
    void usesDefaultWhenNull() {
        assertEquals("Xin chào, bạn!",
                Greeting.greet(null));
    }
}
~~~

Tests use JUnit Jupiter `@Test` and `assertEquals`. Test names describe behavior rather than line-by-line implementation details. Test both the **main path** and **boundary cases**; do not test only the "happy path" with complete inputs. Avoid writing a separate `main` method to manually call tests and print "PASS", as that bypasses test discovery, reporting, and CI integration.

### 5.5. Build and Run Commands

Prepare **JDK 11** and a **compatible Maven 3.6.3+ release**, with access to Maven Central for the initial dependency download:

~~~bash
java -version
javac -version
mvn -version
mvn test
mvn package
java -cp target/classes com.example.App Linh
~~~

On the last command, **exact stdout**:

~~~text
Xin chào, Linh!
~~~

`mvn test` compiles main and test sources and runs the 3 unit tests; the Surefire report will show **3 tests, 0 failures, 0 errors, 0 skipped** if unchanged and properly configured. Full Maven console logs vary by version and build configuration. `mvn package` includes earlier phases, so by default it runs tests before packaging.

**Distinguishing class vs. JAR execution:** `mvn package` by default may produce `target/greeting-app-1.0.0-SNAPSHOT.jar`, yet `java -jar ...` only works if the manifest declares `Main-Class` properly (and runtime dependencies are satisfied). In this simple example, `java -cp target/classes com.example.App Linh` is sufficient. When you need a directly runnable or distributable artifact, configure the JAR manifest/plugin and dependency packaging strategy explicitly; never assume every JAR is self-executing.

**Maven Wrapper:** once bootstrapped from an installed Maven, run `mvn wrapper:wrapper` to generate wrapper files with the right plugin and **commit the wrapper files**. Teammates and CI then run `./mvnw test` on Unix/macOS or `mvnw.cmd test` on Windows rather than depending on arbitrary machine-wide Maven installs. The wrapper does not remove the need for a compatible JDK; wrapper versions should also be managed and patched for security.

## 6. Useful Testing: Behavior, Edge Cases, Integration

**Unit tests** should target small, deterministic conditions that run quickly and independently of network, system clock, or execution order. For a single-file program with all logic inside `main`, the crucial first step is **refactoring computation into methods/classes with parameters and return values**. Then write tests for the promised cases; change structure only while keeping behavior intact.

**Valuable tests** typically include:

- Valid cases: ordinary inputs, Unicode/Vietnamese text, large inputs within limits.
- Boundary cases: null, empty, whitespace, zero, negative values, empty arrays, length bounds.
- Errors: invalid arguments, parse failures, expected exception types, meaningful messages.
- Effect verification: calling dependencies the right number of times, closing resources, avoiding duplicate writes on retries.
- Integration verification with DB/HTTP/files: controlled fixtures/resources, isolated configuration, cleanup, and bounded timeouts.

JUnit Jupiter also provides `@BeforeEach`, `@AfterEach`, `@ParameterizedTest`, `assertThrows`, and `@TempDir` where appropriate; there is no need to cram every feature into one sample test. Prefer testing **outputs/contracts** instead of coupling tests to internal implementation details. A test that merely mirrors the production algorithm without checking behavior creates a false sense of security.

When external dependencies are introduced, use mocks/fakes behind controlled interfaces for unit tests; separate integration tests can use embedded services or test containers when the environment allows. Do not hit live Internet APIs arbitrarily in unit tests, as they are flaky, slow, hard to reproduce, and can cause side effects.

**TDD when appropriate:** write a meaningful failing test, implement just enough to pass, then refactor. When migrating an older single file, "characterization tests" written before refactoring help lock in existing behavior, including quirks.

**Separating unit and integration tests in Maven:** Surefire normally runs unit tests in the `test` phase. If integration tests need external setup/teardown, look at the Maven Failsafe Plugin in the `integration-test` and `verify` phases; it is **not automatically configured** by the POM above. Do not assume `mvn verify` automatically finds all integration tests without configuring the plugin and naming/categorizing them.

## 7. Build Lifecycle, Reproducibility, and Dependency Management

Key commands to understand:

| Command | Effect |
| --- | --- |
| `mvn compile` | Compiles application main sources. |
| `mvn test` | Compiles and runs unit tests via Surefire. |
| `mvn package` | Runs prior phases, then packages the artifact. |
| `mvn verify` | Runs through the verification phase, including any plugins/checks bound there. |
| `mvn clean verify` | Deletes old outputs and builds/tests/verifies from scratch to catch builds that only pass due to stale files. |
| `mvn -Dtest=GreetingTest test` | Runs a specific test class during development. |

Maven caches dependencies locally (usually under `~/.m2/repository`); the first build may require network access. Pinning versions in the POM alone **is not enough** for byte-for-byte identical builds: you also need consistent JDK/toolchains, OS where it affects output, plugins, repositories, environment variables, timestamps, resource ordering, and artifact sources.

For CI or team development:

1. Commit sources, tests, POM, wrapper, and required configuration; never commit `target/`, caches, or secrets.
2. Pin the build/test JDK (e.g., JDK 11 for this project); check `java -version` and Maven version in CI.
3. Run `./mvnw --batch-mode --no-transfer-progress clean verify` or the equivalent `mvnw.cmd ...` on Windows.
4. Archive test results/artifacts on passing builds; fail the pipeline if tests fail. Inspect `target/surefire-reports/` on errors.
5. Use dependency scanning, periodic updates, and controlled artifact repositories; never store credentials in the POM or repository.

Minimal `.gitignore`:

~~~gitignore
target/
.gradle/
build/
.idea/
*.iml
*.log
~~~

`.gradle/` and `build/` apply only when using Gradle; Maven projects do not create them. **Do not ignore** generated and reviewed wrapper scripts/files. For secrets, use CI secrets, environment variables, or a secret manager; never commit passwords, tokens, or sensitive production config files.

If the project uses resources, remember relative file paths depend on the working directory; use `ClassLoader.getResourceAsStream` or `getResource` for **packaged** resources instead of hardcoding `src/main/resources`. Tests must not silently assume the IDE and CI share the same working directory.

## 8. Modern Gradle Option: Separating the Build-Runner JVM and Compile JVM

Gradle provides the Java plugin and **Java toolchains**, and also supports `src/main/java` / `src/test/java`. However, **Gradle 9+ requires Java 17 or newer to run Gradle itself**, even though it can still compile and test a project targeting Java 11 via toolchains. If a machine only has JDK 11, the Maven setup above is immediately runnable; if you want modern Gradle, install JDK 17+ for the Gradle daemon and configure a Java 11 toolchain for sources/tests. Do not pick an outdated Gradle version merely to bypass runtime requirements and treat it as a long-term upgrade strategy.

Sample `build.gradle.kts` for **Gradle 9+, build runtime JDK 17+, toolchain JDK 11**:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(11)
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.14.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass = "com.example.App"
}
~~~

This setup uses the exact same `App.java`, `Greeting.java`, and `GreetingTest.java`. Once the wrapper, build JDK, and toolchain are ready:

~~~bash
./gradlew test
./gradlew run --args="Linh"
~~~

On Windows, use `gradlew.bat`. `./gradlew run --args="Linh"` prints `Xin chào, Linh!` inside the Gradle output; full output also includes build log lines and is not fixed. With Gradle, **commit the wrapper** along with `gradle/wrapper/gradle-wrapper.properties`, and consider dependency locking/verification for reproducibility and supply-chain security. You do not need both Maven and Gradle in the same sample project.

## 9. Safe Migration Roadmap from a Single File

1. **Capture a baseline:** record the current command, inputs, stdout/stderr, exit code, and observable side effects.
2. **Create standard structure:** `pom.xml`, `src/main/java`, and `src/test/java` matching packages.
3. **Extract logic:** move processing out of `main` into classes/methods returning values; keep I/O at the entry point or adapters.
4. **Move into packages:** add `package`, fix imports, and verify class/file names and FQCNs match.
5. **Add unit tests:** at least one main case and key edge cases; run `mvn test`.
6. **Migrate dependencies:** declare them in `pom.xml` with proper scopes/versions and remove manually copied JARs if no longer needed.
7. **Verify the contract:** compare outputs/side effects before and after; run `mvn clean verify` from a clean workspace.
8. **Standardize team workflow:** wrapper, `.gitignore`, README run instructions, CI pipeline, JDK version, and troubleshooting notes.
9. **Package/release when needed:** configure runnable JAR, container, or distribution; re-measure cold start, config, and resource paths.

**One change at a time:** do not split files, switch frameworks, change output formats, and alter business rules simultaneously and then run only one case. Migrate structure first while preserving behavior, then iterate with test protection.

## 10. Common Errors and How to Investigate

| Symptom | Common Causes and How to Check |
| --- | --- |
| `Could not find or load main class` | `package`, output directory, and FQCN `com.example.App` mismatch; inspect `target/classes` and classpath. |
| `UnsupportedClassVersionError` | Class or dependency compiled for a newer Java than the runtime; check JDK, `--release 11`, and dependencies. |
| `No tests were executed` or test count = 0 | File outside `src/test/java`, name doesn't match Surefire patterns, wrong `@Test` import, missing test engine/plugin, or test filters. Never treat 0 tests as passing. |
| `java -jar ...` fails to run main | JAR manifest lacks `Main-Class`; add proper packaging config rather than assuming `package` creates an executable JAR. |
| Tests pass in IDE but fail in CI | Differences in JDK, timezone, locale, working directory, path separator, test order, or environment dependencies. |
| Maven fails to download dependencies | Check connectivity/proxy, configured repositories, secure credentials, and whether artifact/version exists. |
| Gradle reports unsupported JVM | Gradle 9 requires JVM 17+ to run the build; Java 11 can still serve as the compile/test **toolchain**. |
| All tests rely on live Internet/database | Tests are unisolated, flaky, or mutate external state; move pure logic into unit tests and use isolated integration fixtures with cleanup. |

## 11. Completion Criteria and Practice Exercises

A successful migration answers: (1) does Java 11 code compile against target 11; (2) is user-visible behavior preserved; (3) can anyone run tests with a single command; (4) when a test fails, do reports explain why; (5) are artifacts/builds backed by a repeatable workflow and clear CI?

**Practice exercises:**

1. Run `java Hello.java Linh` and `java Hello.java "   "`, saving stdout.
2. Create the three Java files/`pom.xml` at the exact paths above; run `mvn test` and verify **3 unit tests pass**.
3. Temporarily edit `Greeting.greet` to remove `strip()`; predict which test fails, run tests, inspect the report, and restore the correct code.
4. Run `mvn clean verify`, then `java -cp target/classes com.example.App Linh`; compare output with `Hello.java`.
5. Add a test input with Unicode characters and a new validation condition; verify the test before and after adding the logic.
6. Explain why "just changing `--release 11`" is not enough when a dependency is already compiled for Java 17, and why Gradle 9 can run on JDK 17 while targeting Java 11.

**Official docs to consult when upgrading tools:** Java source launch: https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/ ; Maven `--release`: https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html ; Maven + JUnit Platform: https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html ; JUnit 5 docs: https://docs.junit.org/5.14.4/ ; Gradle Java compatibility: https://docs.gradle.org/current/userguide/compatibility.html .

**Lesson takeaway:** transition from the single-file launcher to a build project when you need code organization, dependencies, automated testing, or team workflows. Keep `main` simple, test behavior via JUnit, use a build tool with explicit Java 11 settings, and reproduce results on CI. Newer tools may require newer JVMs, so clearly separate the **JDK running the build**, the **JDK used to compile/test**, and the **product's target Java release**.