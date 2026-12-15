# Integrating Example Compilation, Test Execution, and Javadoc Generation into CI

## 1. Why Should API Documentation Be Verified in CI?

A small API change can silently break Javadoc examples so they no longer compile, cause parameter names in `@param` to mismatch method signatures, break `{@link}` references, or prevent HTML pages from building. If CI only verifies that the application runs, these errors can land on the main branch and reach readers.

A Java library CI pipeline should verify three things simultaneously:

1. **Sources and examples compile** with the chosen JDK/toolchain.
2. **Tests pass** and confirm the documented API behavior.
3. **Javadoc builds cleanly** with configured DocLint, encoding, and links.

These three checks reinforce one another. Javadoc can extract a snippet without compiling or running the code inside it. Conversely, tests can pass while comments are broken or documentation pages fail to build. Dedicated steps are needed for compile, test, example execution, and Javadoc.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. We will build a runnable example, test it with JUnit, generate documentation with Javadoc, and integrate everything into Maven, Gradle, and GitHub Actions. All tools and flags remain supported on modern JDKs. Examples use JDK 25 to run the build with `--release 18` to illustrate projects that still ship Java 18-compatible bytecode and APIs.

### Learning Objectives

After this lesson, you will be able to:

- Design compile, test, example smoke test, and Javadoc steps inside one pipeline.
- Distinguish the JDK running the build from the Java release the product targets.
- Configure Javadoc/DocLint as a quality gate with reliable exit codes.
- Integrate the workflow using the Maven Wrapper or Gradle Wrapper.
- Archive test reports and Javadoc HTML as artifacts for review.
- Design pull-request CI checks without accidentally skipping tests or doc warnings.
- Diagnose errors caused by toolchains, encoding, snippets, dependencies, and build configs.

## 2. What Should the Pipeline Verify?

A baseline pipeline can execute in this order:

```mermaid
flowchart TD
    A["Checkout source"] --> B["Select JDK and build tool"]
    B --> C["Compile main sources"]
    C --> D{"Compile passed?"}
    D -- "No" --> X["Fail job"]
    D -- "Yes" --> E["Compile tests and examples"]
    E --> F["Run unit/integration tests"]
    F --> G{"Tests passed?"}
    G -- "No" --> X
    G -- "Yes" --> H["Run standalone example / smoke test"]
    H --> I{"Example passed?"}
    I -- "No" --> X
    I -- "Yes" --> J["Generate Javadoc + DocLint"]
    J --> K{"Javadoc exit code = 0?"}
    K -- "No" --> X
    K -- "Yes" --> L["Inspect HTML and upload artifacts"]
    L --> M["Allow merge / release"]
```

| Step | What it proves | Pass signal |
| --- | --- | --- |
| Select JDK | Every environment uses the agreed toolchain. | `java -version`, `javac -version`, `javadoc --version` match expectations. |
| Compile | Sources and Java examples are valid for the target release. | Compiler returns exit code 0. |
| Test | API behavior matches contracts and expectations. | Test runner has no failing or unexpectedly skipped tests. |
| Example smoke test | Examples advertised as runnable actually run. | Exit code 0 and expected output. |
| Javadoc | Comments, references, snippets, and encoding process cleanly. | Javadoc returns exit code 0 with no policy-rejected warnings. |
| Output check | HTML is generated in the right spot and preserved. | API pages exist with expected links and snippets. |

Do not treat the mere creation of an HTML folder as proof of success. Javadoc may write partial files before hitting an error; CI must rely on process exit codes.

## 3. Creating a Compilable, Runnable, and Testable Example

We use a greeting API. The goal is for the exact same behavior to be shown in a snippet, verified by unit tests, and run standalone in CI.

### 3.1. Project Layout

```text
demo/
├── pom.xml or build.gradle.kts
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/greeting/
│   │           ├── GreetingService.java
│   │           └── snippet-files/
│   │               └── GreetingExample.java
│   └── test/
│       └── java/
│           └── com/example/greeting/
│               └── GreetingServiceTest.java
└── .github/
    └── workflows/
        └── java-ci.yml
```

`GreetingService.java`:

```java
package com.example.greeting;

import java.util.Objects;

/**
 * Provides greetings for users.
 *
 * <p>Usage example:</p>
 * {@snippet class=GreetingExample region=basic}
 */
public final class GreetingService {
    private GreetingService() {
    }

    /**
     * Creates a greeting after stripping leading and trailing whitespace from the name.
     *
     * @param name recipient name, must not be null or blank
     * @return Vietnamese greeting
     * @throws NullPointerException if name is null
     * @throws IllegalArgumentException if name contains only whitespace
     */
    public static String greet(String name) {
        String normalized = Objects.requireNonNull(name, "name").strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + normalized;
    }
}
```

External snippet file `src/main/java/com/example/greeting/snippet-files/GreetingExample.java`:

```java
package com.example.greeting;

public final class GreetingExample {
    private GreetingExample() {
    }

    public static void main(String[] args) {
        // @start region=basic
        String greeting = GreetingService.greet("  Java  ");
        System.out.println(greeting);
        // @end region=basic
    }
}
```

Javadoc extracts the snippet via `{@snippet class=GreetingExample region=basic}`. The example file declares a package and is complete Java code, so build tools can compile it alongside main sources. The Standard Doclet only extracts content; compiling and executing the file are handled by the compiler and Java runtime in the pipeline.

Test file `src/test/java/com/example/greeting/GreetingServiceTest.java` using JUnit Jupiter:

```java
package com.example.greeting;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {
    @Test
    void trimsNameBeforeCreatingGreeting() {
        assertEquals("Xin chào, Java", GreetingService.greet("  Java  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> GreetingService.greet("   ")
        );
    }

    @Test
    void rejectsNullName() {
        assertThrows(
                NullPointerException.class,
                () -> GreetingService.greet(null)
        );
    }
}
```

These tests confirm the contract described in Javadoc: names are trimmed, blank names are rejected, and null throws `NullPointerException`.

## 4. Understanding JDK Toolchains vs. `--release`

CI must distinguish two versions:

- **Build JDK:** the version of `javac`, `java`, and `javadoc` running in the job.
- **Target Java release:** the language, bytecode, and API level the source is permitted to use.

For instance, a job running JDK 25 can compile with `--release 18` if the product promises Java 18 compatibility:

```bash
javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/greeting/GreetingService.java \
  src/main/java/com/example/greeting/snippet-files/GreetingExample.java
```

`--release 18` checks sources and APIs against Java 18 and emits compatible bytecode. It **does not** alter which JDK runs the command and does not prove runtime behavior on every JDK. To verify behavior on a specific runtime, run tests on that runtime.

Java 18 was a feature release whose support lifecycle has ended. For new projects, choose vendor-supported LTS JDKs as test runtimes. Keep `--release 18` only if your product's compatibility contract still requires shipping for Java 18; otherwise use the minimum release your project actually supports.

Do not merely set `JAVA_HOME` and assume every tool picks the same JDK. Print versions in CI logs and configure build-tool Java toolchains so the compiler, test runner, and Javadoc all use the selected toolkit.

## 5. Minimal JDK-Only Pipeline

For small projects without Maven or Gradle, break down commands manually to understand each tool.

### 5.1. Compiling API and Example

Run from project root `demo/` on Bash:

```bash
set -eu

mkdir -p build/classes build/docs

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/greeting/GreetingService.java \
  src/main/java/com/example/greeting/snippet-files/GreetingExample.java
```

`javac` receives both the API source and external snippet. If the snippet file is left out of the build's source set, this step will not check the example code.

### 5.2. Running the Example Standalone

```bash
java -cp build/classes com.example.greeting.GreetingExample
```

Expected output:

```text
Xin chào, Java
```

In CI, when output is part of the example's contract, compare output against the expected value rather than relying solely on exit code:

```bash
actual="$(java -cp build/classes com.example.greeting.GreetingExample)"
expected="Xin chào, Java"
test "$actual" = "$expected"
```

On PowerShell:

```powershell
$actual = java -cp build\classes com.example.greeting.GreetingExample
if ($LASTEXITCODE -ne 0) {
    throw "Example process failed"
}
if ($actual -ne "Xin chào, Java") {
    throw "Unexpected example output: $actual"
}
```

### 5.3. Generating Javadoc with DocLint

```bash
javadoc --release 18 \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  --source-path src/main/java \
  -d build/docs \
  com.example.greeting
```

This command:

- Reads sources and comments as UTF-8.
- Writes HTML as UTF-8.
- Enables all DocLint groups.
- Promotes warnings to errors via `-Werror`.
- Generates API pages into `build/docs`.

Do not pass both `-charset` and `-docencoding` in the same Javadoc command. They are two output encoding options; pick one. Passing `-docencoding UTF-8` writes UTF-8 HTML; if you want explicit charset metadata via `-charset` instead of `-docencoding`, pick `-charset UTF-8`.

### 5.4. Automated Tests Need a Test Runner

The JDK does not automatically discover and execute JUnit tests. For projects using JUnit, let Maven Surefire or Gradle's Test task manage test classpath, discovery, and reporting. If calling `javac`/`java` manually, supply the matching JUnit API and test engine on the classpath; avoid running a plain `java` command and assuming tests ran.

## 6. Integrating with Maven

Maven's lifecycle includes `compile`, `test-compile`, `test`, `package`, `integration-test`, and `verify`. The Compiler Plugin compiles main sources in `compile` and test sources in `test-compile`; Surefire runs unit tests in `test`. The Javadoc Plugin generates API docs using the Standard Doclet.

### 6.1. Configuring Release and Encoding

In `pom.xml`, declare properties:

```xml
<properties>
    <maven.compiler.release>18</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
    <junit.version>VERSION_MANAGED_BY_PROJECT</junit.version>
</properties>
```

`maven.compiler.release` keeps main and test compilers on the same Java level. `project.build.sourceEncoding` aligns source/resource encoding across plugins. Replace `VERSION_MANAGED_BY_PROJECT` with the JUnit Jupiter version managed centrally by your project or via dependency management.

### 6.2. Configuring Plugins

Example `build` section:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>18</release>
                <encoding>UTF-8</encoding>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.12.0</version>
            <configuration>
                <release>18</release>
                <encoding>UTF-8</encoding>
                <docencoding>UTF-8</docencoding>
                <doclint>all</doclint>
                <failOnError>true</failOnError>
                <failOnWarnings>true</failOnWarnings>
                <outputDirectory>${project.build.directory}/apidocs</outputDirectory>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Under `dependencies`, add JUnit Jupiter with `test` scope:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
```

Plugin versions shown here are examples checked against Apache docs at writing time. Projects should pin versions in a parent POM or `pluginManagement`, update intentionally, and avoid implicit versions from the Maven Super POM.

`failIfNoTests` is set to `true` so jobs do not turn green when test discovery finds zero tests. If a module intentionally has no tests, configure an exception specifically on that module rather than disabling checks repository-wide.

### 6.3. CI Command for Maven

With the Maven Wrapper committed to the repository:

```bash
./mvnw -B -ntp verify javadoc:javadoc
```

This command:

1. Runs the lifecycle up to `verify`, including `compile`, `test-compile`, unit tests, and any integration tests configured with Failsafe.
2. Explicitly invokes the `javadoc:javadoc` goal afterward to build Javadoc output.
3. Fails the job if Javadoc produces errors or warnings per `failOnError` and `failOnWarnings`.

**Important point:** `mvn verify` does not automatically guarantee the `javadoc:javadoc` report goal runs. To make Javadoc a quality gate, bind the goal to a suitable phase or invoke it explicitly in the pipeline as shown above.

To run the standalone example after Maven compiles:

```bash
java -cp target/classes com.example.greeting.GreetingExample
```

Verify both output and exit code. For multi-module Maven builds, invoke the Wrapper from the reactor root so dependent modules build in order.

### 6.4. Maven Reports to Archive

| Content | Common location |
| --- | --- |
| Unit test reports from Surefire | `target/surefire-reports/` |
| Integration test reports from Failsafe | `target/failsafe-reports/` when configured |
| Javadoc HTML | `target/apidocs/` per `outputDirectory` in the example |
| Packaged JARs | `target/*.jar` |

Save these reports as CI artifacts so reviewers can inspect test failures or generated HTML. Never use the mere presence of report files as a substitute for a clean exit code.

## 7. Integrating with Gradle

The Gradle Java Plugin provides `compileJava`, `compileTestJava`, `test`, and `javadoc` tasks. `compileJava` compiles main sources; `compileTestJava` compiles test sources; `test` runs JUnit or TestNG; `javadoc` generates API documentation.

### 7.1. Declaring Toolchain and Release

In `build.gradle.kts`:

```kotlin
import org.gradle.external.javadoc.StandardJavadocDocletOptions

plugins {
    `java`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(18)
    options.encoding = "UTF-8"
}
```

The toolchain chooses the JDK used by the compiler, test runner, and Javadoc. `options.release` restricts target API/bytecode in the compiler; it does not replace the toolchain.

### 7.2. Configuring Tests and Javadoc

```kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
}

tasks.test {
    useJUnitPlatform()
}

tasks.withType<Javadoc>().configureEach {
    (options as StandardJavadocDocletOptions).apply {
        encoding = "UTF-8"
        docEncoding = "UTF-8"
        addBooleanOption("Xdoclint:all", true)
        addBooleanOption("Werror", true)
    }
}
```

`libs.junit.jupiter` is an alias in the project's version catalog; declare the JUnit version in `gradle/libs.versions.toml` or your dependency management system. `addBooleanOption` passes argumentless Javadoc options such as `-Xdoclint:all` and `-Werror`.

### 7.3. CI Command for Gradle

```bash
./gradlew check javadoc --no-daemon
```

`check` runs verification tasks wired into the lifecycle, including `test`. `javadoc` is invoked explicitly to build documentation. Do not assume `check` or `build` always runs `javadoc`; to enforce documentation as a quality gate, call `javadoc` explicitly or bind it to the lifecycle per project conventions.

To run the standalone example after compiling:

```bash
java -cp build/classes/java/main com.example.greeting.GreetingExample
```

With the Java Plugin's default source sets, classes compile into `build/classes/java/main`. If your project customizes source sets or packages, adjust the classpath to the actual output directory.

### 7.4. Gradle Reports to Archive

| Content | Default location |
| --- | --- |
| Unit test HTML report | `build/reports/tests/test/` |
| Unit test XML results | `build/test-results/test/` |
| Javadoc HTML | `build/docs/javadoc/` |
| Main class output | `build/classes/java/main/` |

Gradle tasks may run incrementally or pull outputs from the build cache. In CI, commit the Gradle Wrapper and toolchain settings in the repository so every job uses the exact same Gradle and JDK versions.

## 8. Example GitHub Actions Workflow

The following workflow runs on pull requests and pushes to `main`. It uses JDK 25, the Maven Wrapper, Maven dependency caching, and runs all quality gates:

```yaml
name: Java verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up JDK
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '25'
          cache: maven

      - name: Show toolchain
        run: |
          java -version
          javac -version
          javadoc --version
          ./mvnw --version

      - name: Compile, test and generate Javadoc
        run: ./mvnw -B -ntp verify javadoc:javadoc

      - name: Run documented example
        run: |
          output="$(java -cp target/classes com.example.greeting.GreetingExample)"
          test "$output" = "Xin chào, Java"
```

In this workflow:

- `setup-java` installs the pinned JDK and caches Maven dependencies.
- The Maven Wrapper locks the declared Maven version.
- `verify` runs compilation and tests; the Javadoc goal is called explicitly right after.
- The documented example runs as a dedicated smoke test.
- Every command must exit 0; never set `continue-on-error` on quality gate steps.

For Gradle, switch `cache: maven` to `cache: gradle` and the build command to `./gradlew check javadoc --no-daemon`. You can add a CI artifact upload step to retain `target/surefire-reports/`, `target/apidocs/` or `build/reports/tests/test/`, `build/docs/javadoc/`. Configure report uploads to run even when jobs fail so reviewers have diagnostic data.

`actions/setup-java` supports dependency and Wrapper caching for Maven and Gradle. Caching only speeds up downloads; it does not replace rerunning compilation, tests, and Javadoc on the current commit's sources.

## 9. JDK Matrix and Testing Strategy

A project may need verification across multiple runtimes:

| Goal | Configuration |
| --- | --- |
| Keep API/bytecode on Java 18 | Pass `--release 18` to both compiler and Javadoc. |
| Build with a current LTS JDK | Declare JDK 25 toolchain or a vendor-supported LTS version chosen by the project. |
| Verify runtime compatibility | Run tests on every runtime the product commits to support. |
| Catch regressions before JDK upgrades | Add a matrix job on a newer JDK while keeping jobs on supported runtimes. |

`--release` enforces compile-time boundaries, not all runtime behaviors on that release. If your product supports multiple runtimes, execute tests on every runtime in your support matrix.

For Java 18, distinguish learning that release's APIs from runtime support policy. Java 18 is no longer a supported LTS runtime; modern pipelines should test on currently supported LTS runtimes. Keep target release 18 only when the product still ships bytecode compatible with Java 18.

### Testing Layers

- **Unit tests:** verify each method's contract, edge cases, and exceptions.
- **Example smoke tests:** execute sample programs extracted into Javadoc to catch broken examples or changed output.
- **Integration tests:** test APIs with real dependencies, files, network, or services; in Maven use Failsafe, and in Gradle configure a dedicated task/source set.
- **Javadoc validation:** run DocLint under an explicit warning policy.
- **HTML/link validation:** when docs are published, validate generated HTML pages, anchors, and external links after Javadoc completes.

Not every project needs every layer on every pull request. Yet public APIs need at least compilation, unit tests, and Javadoc validation; examples advertised as runnable need smoke tests.

## 10. Keeping CI Fast and Reproducible

### 10.1. Use Wrappers and Pin Versions

- Commit the Maven Wrapper or Gradle Wrapper along with distribution config.
- Pin the JDK distribution and version in workflows.
- Pin plugin, test framework, and dependency versions.
- Use dependency locks or dependency management where appropriate.
- Log `java -version`, `javac -version`, `javadoc --version`, and build-tool versions.

Wrappers ensure developers and CI run the exact same build tool version. Toolchains ensure build tools pick the right compiler, launcher, and Javadoc executable.

### 10.2. Cache Dependencies, Never Skip Verification

Maven/Gradle dependency caching cuts download times. Tie cache keys to dependency declarations and Wrapper files so cache refreshes when those files change.

Never treat a stale `target/` or `build/` folder as evidence that the current commit built cleanly. Outputs may belong to other sources or be stale. Let the build tool evaluate incremental tasks/cache from declared inputs, and run quality gates on the current checkout.

### 10.3. Splitting Jobs Reasonably

Large repositories can split into:

1. `compile-and-test`: compile, unit tests, and integration tests.
2. `javadoc`: build Javadoc with DocLint, depending on compilation if needed.
3. `publish-preview`: build previews/artifacts only after quality gates pass.

When splitting jobs, ensure every job runs against the same commit, same JDK/toolchain, and same dependency lock. The Javadoc job must never pull sources or class outputs from a build on another commit.

### 10.4. Never Accidentally Skip Tests

Flags like `-DskipTests`, `-Dmaven.test.skip=true`, or Gradle exclusions skipping `test` speed up runs at the cost of skipping behavioral verification. Never use them in required pull-request checks. If you create a preview-only Javadoc job, name it clearly and never treat it as a full quality gate.

In Maven, Surefire's `failIfNoTests` defaults to `false`; if a module must contain tests, set it to `true` as shown above so broken test discovery fails the build.

## 11. Diagnosing Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Compiles locally, fails API check in CI | Different JDK or release target. | Pin toolchain, set `--release`, and log JDK versions. |
| Unit tests do not run yet build stays green | No tests discovered, tests skipped, or provider misconfigured. | Enable fail-if-no-tests, check JUnit dependencies, remove skip flags from quality gates. |
| Snippet example is broken yet Javadoc succeeds | Javadoc extracts snippets without compiling/running code. | Move external snippets into compiled sources or add dedicated tests/smoke tests. |
| Javadoc does not run in pipeline | Maven report goal uninvoked or Gradle `javadoc` task missing from CI command. | Call `javadoc:javadoc` or `javadoc` explicitly. |
| Javadoc logs warnings yet job passes | Fail-on-warnings policy disabled. | Enable `-Werror`, Maven `failOnWarnings`, or equivalent build settings. |
| Javadoc reports missing snippet | Wrong `snippet-files` package, `--snippet-path`, or source root. | Check package structure and snippet paths; review the external snippet lesson. |
| Vietnamese text renders wrongly in HTML | Mismatched source and output encoding. | Save UTF-8; set Javadoc input and output encoding to UTF-8. |
| Local build passes, CI reports missing tests/dependencies | Different caches, Wrapper, or lockfiles. | Use Wrappers, commit lock/config files, avoid locally installed libraries. |
| Javadoc HTML exists despite job failing | Javadoc wrote partial files before hitting an error. | Trust exit codes; never publish artifacts when a job fails. |
| CI runs slowly on tiny edits | Repeated dependency downloads or redundant jobs. | Cache dependencies by lock/POM/Gradle files; split jobs while keeping the same commit. |

## 12. Checklist Before Enforcing Mandatory Quality Gates

- [ ] JDK and build-tool versions are pinned.
- [ ] Compiler sets `--release` matching support policy.
- [ ] Sources and Javadoc consistently use UTF-8.
- [ ] Test framework and test engine are properly configured.
- [ ] Build fails when required tests are missing or zero tests run.
- [ ] Runnable examples cited in docs have compile/smoke tests.
- [ ] Javadoc is invoked explicitly in the pipeline.
- [ ] DocLint is enabled with an explicit warning policy.
- [ ] CI inspects exit codes rather than just checking output files.
- [ ] Test reports and Javadoc HTML are archived as artifacts for review.
- [ ] No skip or `continue-on-error` flags weaken quality gates.
- [ ] Matrix jobs execute against the exact same commit and dependency config.

### Practice Exercises

1. Intentionally rename a parameter in `GreetingService` while leaving `@param` unchanged. Observe how Javadoc/DocLint fails.
2. Delete the test class while keeping `failIfNoTests=true`. Verify the pipeline no longer stays green.
3. Replace snippet content with a call to a non-existent API. Why is running Javadoc alone insufficient to catch the compile error?
4. Remove `javadoc:javadoc` from the Maven workflow. Confirm `verify` still runs tests without generating Javadoc reports per the example config.
5. Remove the `javadoc` task from the Gradle command. Contrast `check` with `javadoc`.
6. Build with JDK 25 using `--release 18`, then try calling an API added in a newer release. Explain why the compiler rejects it.
7. Introduce a DocLint warning and enable `failOnWarnings`. Confirm the job fails even though partial HTML may have been written.
8. Upload test reports and Javadoc HTML as artifacts. Open them from a failed CI run to pinpoint the failing step.

## 13. Official References

- [The javac Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, encoding, and compiler behavior.
- [The javadoc Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `--release`, `-Xdoclint`, `-Werror`, encoding, and Javadoc exit codes.
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): compiling main/test sources and release configuration.
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): running unit tests, reporting, and zero-test behavior.
- [Apache Maven Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/javadoc-mojo.html): `javadoc:javadoc` goal, release, doclint, `failOnError`, `failOnWarnings`, and encoding.
- [Gradle Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): selecting JDKs for compile, test, and Javadoc; distinguishing toolchains from `--release`.
- [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `compileJava`, `compileTestJava`, `test`, `javadoc`, `check`, and `build` tasks.
- [Gradle StandardJavadocDocletOptions](https://docs.gradle.org/current/javadoc/org/gradle/external/javadoc/StandardJavadocDocletOptions.html): configuring encoding and Standard Doclet options.
- [GitHub actions/setup-java](https://github.com/actions/setup-java): selecting JDKs and caching Maven/Gradle dependencies in GitHub Actions.

**Key Takeaway:** A reliable documentation pipeline must compile sources and examples, run tests, smoke-test runnable examples, and build Javadoc with DocLint. Maven requires calling the Javadoc goal explicitly; Gradle requires calling the `javadoc` task explicitly. Pin toolchains, inspect exit codes, and retain reports/HTML so every API change has verification evidence before merge.
