# Aggregating Reports and Artifacts Without Breaking Module Boundaries — Multi-Project Builds with Gradle

## 1. Problem and Objectives

In a **Gradle multi-project build**, modules such as `:core`, `:app`, `:web`, and `:data` are built independently with their own source sets, dependencies, tasks, and outputs. Even so, engineering teams still need a **product-wide view**: did every test run, what is the overall system coverage, which JARs must be shipped, and which reports/artifacts should CI archive?

Risks arise when the root project tries to directly read and mutate everything across modules:

- Root copies all `*/build/libs/*` and accidentally sweeps up stale artifacts, source JARs, Javadoc JARs, or colliding filenames.
- Two modules write to the same `root/build/reports/test/index.html`, causing overwrites or race conditions.
- Root accesses `project(':core').tasks` or `project(':app').layout` during configuration, tightly coupling projects and potentially violating **Isolated Projects**.
- A task uses `dependsOn ':core:jar'` yet reads a guessed file path manually instead of declaring a Gradle-managed data input.
- CI copies multiple HTML sites into one directory and calls it an “aggregated test report”, even though `index.html` and CSS paths overwrite each other.
- A test fails, yet the pipeline only checks that a report file exists and proceeds to deploy.

**Central principle:** **Modules remain the owners of their sources, test results, and artifacts.** A dedicated aggregation project may **consume outputs published by modules via explicit contracts** and produce its own output; root only orchestrates lifecycle tasks when no data is consumed.

### 1.1. Three kinds of aggregation

| Goal | Example | Appropriate Gradle Model |
| --- | --- | --- |
| **Orchestration** | Run `:core:check` and `:app:check` | Root task `dependsOn ':core:check', ':app:check'` |
| **Artifact collection** | Gather binary JARs from `:core` and `:app` into a ZIP | Incoming resolvable configuration + outgoing Java variants / project dependencies |
| **Report data merging** | Unified HTML test report or system-wide JaCoCo coverage | `test-report-aggregation` or `jacoco-report-aggregation` plugin |
| **Report site staging** | Archive per-module Checkstyle HTML sites | Keep namespaces `core/`, `app/` and generate an index link; do not pretend data was merged |

**Task ordering is not a data dependency.** `dependsOn` only enforces before/after ordering. When a task actually **reads outputs** from another task, Gradle needs to know what that **file collection/variant/input** is and which task produces it.

### 1.2. What will you be able to do?

1. Understand project paths, task paths, and source/output ownership in a multi-project build.
2. Create root lifecycle tasks to run quality checks without mutating modules.
3. Use `runtimeElements` and variant attributes to collect exact binary JARs across modules.
4. Use `test-report-aggregation` to produce a merged HTML test report from test-result variants.
5. Distinguish test results from JaCoCo execution data, and never compute total coverage by averaging percentages.
6. Run a **complete Java 17, Gradle Groovy DSL example** with two Java modules and two aggregator modules.
7. Verify stdout, JAR contents, report ownership, duplicate paths, and CI failure behavior.
8. Identify cross-project coupling, missing data dependencies, and cache/parallel/race issues.

## 2. Understanding Multi-Project Build Boundaries

The sample project has the layout:

~~~text
multi-evidence/
├── settings.gradle
├── build.gradle                   (root: lifecycle aggregation)
├── core/
│   ├── build.gradle
│   └── src/
├── app/
│   ├── build.gradle
│   └── src/
├── bundle/
│   └── build.gradle              (artifact aggregation)
├── reports/
│   └── build.gradle              (test report aggregation)
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

In `settings.gradle`:

~~~groovy
rootProject.name = 'multi-evidence'
include 'core', 'app', 'bundle', 'reports'
~~~

The exact project paths are `:core`, `:app`, `:bundle`, and `:reports`. Each project has:
- An independent `build.gradle` file.
- `tasks` and `configurations` scoped to that project.
- Its own `layout.projectDirectory` and `layout.buildDirectory`.
- Its own source/resource/test conventions.
- Ownership over which outputs are **exposed externally** via consumable configurations/variants.

Starting in Gradle 9.0, included subproject directories must exist and be writable when the build runs; do not declare `include 'ghost'` if the `ghost/` directory has not been created.

### 2.1. Module ownership

| Module | What Does It Own? | Typical Outputs |
| --- | --- | --- |
| `:core` | Java library, tests, Java component | `core/build/libs/core-1.0.0.jar`, `core/build/test-results/test` |
| `:app` | Java application, tests, dependency on core | `app/build/libs/app-1.0.0.jar`, `app/build/test-results/test` |
| `:bundle` | Policy for packaging JARs and ZIPs | `bundle/build/distribution/libs`, `bundle/build/archives/module-jars-1.0.0.zip` |
| `:reports` | Policy for aggregating test results | HTML under `reports/build/reports` per plugin/task |
| Root `:` | Orchestrating named lifecycle tasks | Does not re-own original classes, test reports, or JARs |

**Never let two projects write into the same output directory.** Gradle up-to-date checking, build caching, and parallel execution break easily if tasks from different projects modify the same file tree without a clear owner.

## 3. Root Orchestrates—It Does Not Become a “Super Module”

For the simple need of checking all modules:

~~~groovy
plugins {
    id 'base'
}

tasks.register('verifyModules') {
    group = 'verification'
    description = 'Run checks owned by core and app'
    dependsOn ':core:check', ':app:check'
}
~~~

When running:

~~~bash
./gradlew verifyModules
~~~

Gradle runs `:core:check` and `:app:check` along with their dependencies such as `test`/static analysis if configured. Root **does not read** XML reports or JARs, so task-path dependencies suffice.

Gradle Isolated Projects permits referencing a **task path** from another module when it is strictly an **orchestration dependency**. However, it forbids accessing mutable state of another project, such as:

~~~groovy
// Prohibited in root aggregator:
project(':core').tasks.named('jar')
project(':app').configurations.runtimeClasspath
project(':core').layout.buildDirectory
~~~

Those are direct cross-project accesses that violate Isolated Projects or create coupling hurting Configuration Cache, Configuration on Demand, and parallel configuration.

### 3.1. `dependsOn` does not declare file inputs

The following is an **anti-pattern**:

~~~groovy
tasks.register('mergeAll') {
    dependsOn ':core:jar', ':app:jar'

    doLast {
        // Wrong: guessing output paths of other projects.
        copy {
            from 'core/build/libs'
            from 'app/build/libs'
            into 'build/all'
        }
    }
}
~~~

It may work temporarily, yet lacks declared file inputs, output ownership/variants, risks copying stale files, and can overwrite colliding JAR names. `dependsOn` only ensures task ordering; it does not replace data dependencies.

### 3.2. Do not mutate all subprojects from root

An older pattern:

~~~groovy
subprojects {
    apply plugin: 'java'
    tasks.named('test') {
        // Root directly mutates child project configuration.
    }
}
~~~

Gradle still permits certain cross-project configurations in traditional mode, yet a much more sustainable design is **each module configuring itself** or using **convention plugins** applied per module. Root does not need to know the private tasks or plugins of every module.

## 4. Two Kinds of Dependencies to Distinguish

### 4.1. Java project dependency

In `app/build.gradle`:

~~~groovy
dependencies {
    implementation project(':core')
}
~~~

This creates a compile/runtime dependency from app to core. Gradle chooses core's variants and adds the proper classes/JAR and transitive dependencies to app's classpath. When `:app:compileJava` runs, Gradle builds core's required outputs first.

### 4.2. Artifact dependency for packaging

`:bundle` does not compile app; it needs **files** produced by modules. Use project dependencies in a dedicated configuration with attributes:
- `Usage.JAVA_RUNTIME`.
- `Category.LIBRARY`.
- `LibraryElements.JAR`.

Gradle resolves the compatible **`runtimeElements`/Java component outgoing variants** and knows which producer task builds each binary JAR. Never hardcode `../core/build/libs/core-1.0.0.jar` as an input.

You can inspect these variants with:

~~~bash
./gradlew :core:outgoingVariants
./gradlew :app:outgoingVariants
~~~

Output typically includes `org.gradle.usage`, `org.gradle.category`, `org.gradle.libraryelements`, JVM target version, and artifacts. This provides an explicit model for **data flow across module boundaries**.

### 4.3. Test reports also have outgoing variants

The Java plugin / JVM Test Suite Plugin publishes **binary test-result artifacts** for each suite. `test-report-aggregation` selects result variants carrying:
- `org.gradle.category = verification`.
- `org.gradle.testsuite.name = test`.
- `org.gradle.verificationtype = test-results`.

Thanks to this, `:reports` never has to read `../core/build/reports/tests/test/index.html`. The plugin builds one HTML summary from **test results**, rather than manually copying or mashing up HTML files.

## 5. Complete Lab: Java 17, JUnit 5, Four Gradle Projects

The lab includes:
- `:core` builds Java library `Greeter` and one JUnit test.
- `:app` builds Java program `Main` using `Greeter` and one JUnit test.
- `:bundle` produces a distribution folder and ZIP containing **both binary JARs**.
- `:reports` generates an aggregated HTML test report from **both tests**.
- Root defines tasks `verifyModules`, `collectEvidence`, and `releaseEvidence`.

**Environment:** Gradle Wrapper compatible with JDK 17 and JVM Test Suite / Test Report Aggregation APIs; Java 17 installed or discoverable by toolchains. JUnit Jupiter 5.11.4 and launcher 1.11.4 must be cached or reachable from Maven Central. There is no publish/deploy server in the lab.

### 5.1. Concrete layout

~~~text
multi-evidence/
├── settings.gradle
├── build.gradle
├── core/
│   ├── build.gradle
│   ├── src/main/java/dev/demo/core/Greeter.java
│   └── src/test/java/dev/demo/core/GreeterTest.java
├── app/
│   ├── build.gradle
│   ├── src/main/java/dev/demo/app/Main.java
│   └── src/test/java/dev/demo/app/MainTest.java
├── bundle/
│   └── build.gradle
├── reports/
│   └── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

If no Wrapper exists yet, use a compatible installed Gradle to run `gradle wrapper` and commit the complete Wrapper set to the repository. Create all four project directories before running.

### 5.2. `settings.gradle`

~~~groovy
rootProject.name = 'multi-evidence'
include 'core', 'app', 'bundle', 'reports'
~~~

### 5.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}

tasks.register('verifyModules') {
    group = 'verification'
    description = 'Run checks of core and app'
    dependsOn ':core:check', ':app:check'
}

tasks.register('collectEvidence') {
    group = 'distribution'
    description = 'Produce archive and aggregate HTML report'
    dependsOn ':bundle:packJars', ':reports:testAggregateTestReport'
}

tasks.register('releaseEvidence') {
    group = 'verification'
    description = 'Verify modules and produce evidence artifacts'
    dependsOn tasks.named('verifyModules'), tasks.named('collectEvidence')
}
~~~

Root tasks are **orchestrators**, containing no `doLast` reading other modules' sources or outputs. `collectEvidence` does not merge HTML/JARs into root; it orchestrates two specialized aggregation tasks that own their own outputs.

### 5.4. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

group = 'dev.demo'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`java-library` owns the Java component and `runtimeElements`. JUnit is strictly a **test dependency**, excluded from the binary runtime JAR. Java Toolchain 17 paired with `options.release=17` enforces the Java 17 target, and `options.encoding` ensures UTF-8 source handling.

### 5.5. `core/src/main/java/dev/demo/core/Greeter.java`

~~~java
package dev.demo.core;

/** Shared greeting API. */
public final class Greeter {

    private Greeter() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

### 5.6. `core/src/test/java/dev/demo/core/GreeterTest.java`

~~~java
package dev.demo.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreeterTest {

    @Test
    void greetsTheRecipient() {
        assertEquals("Hello, Gradle!", Greeter.greet("Gradle"));
    }
}
~~~

### 5.7. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

group = 'dev.demo'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation project(':core')
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

application {
    mainClass = 'dev.demo.app.Main'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`application` applies the Java plugin and adds `run`; `implementation project(':core')` is a valid **runtime/compile dependency** expressing that app consumes core. Never use absolute paths or direct core source files.

### 5.8. `app/src/main/java/dev/demo/app/Main.java`

~~~java
package dev.demo.app;

import dev.demo.core.Greeter;

public final class Main {

    private Main() {
    }

    public static String message() {
        return Greeter.greet("modules");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Run:

~~~bash
./gradlew :app:run --quiet
~~~

**Exact stdout of the Java application** (ignoring Gradle messages):

~~~text
Hello, modules!
~~~

### 5.9. `app/src/test/java/dev/demo/app/MainTest.java`

~~~java
package dev.demo.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class MainTest {

    @Test
    void applicationUsesCore() {
        assertEquals("Hello, modules!", Main.message());
    }
}
~~~

When test sources and dependencies resolve properly, the two modules have **two JUnit tests** in total:
- `:core:GreeterTest.greetsTheRecipient`.
- `:app:MainTest.applicationUsesCore`.

Each `test` task still owns its respective module's binary results and HTML reports. Do not put both task outputs into a shared root directory.

## 6. `:bundle`: Collecting JARs via a Resolvable Configuration Instead of Cross-Project Task Access

### 6.1. Complete `bundle/build.gradle`

~~~groovy
import org.gradle.api.attributes.Category
import org.gradle.api.attributes.LibraryElements
import org.gradle.api.attributes.Usage
import org.gradle.api.file.DuplicatesStrategy

plugins {
    id 'base'
}

configurations {
    moduleJars {
        canBeResolved = true
        canBeConsumed = false

        // Take only the two direct modules; avoid pulling transitive dependencies.
        transitive = false

        attributes {
            attribute(
                Usage.USAGE_ATTRIBUTE,
                objects.named(Usage, Usage.JAVA_RUNTIME)
            )
            attribute(
                Category.CATEGORY_ATTRIBUTE,
                objects.named(Category, Category.LIBRARY)
            )
            attribute(
                LibraryElements.LIBRARY_ELEMENTS_ATTRIBUTE,
                objects.named(LibraryElements, LibraryElements.JAR)
            )
        }
    }
}

dependencies {
    moduleJars project(':core')
    moduleJars project(':app')
}

tasks.register('collectJars', Sync) {
    group = 'distribution'
    description = 'Copy declared Java runtime JAR artifacts'

    from(configurations.moduleJars)
    into(layout.buildDirectory.dir('distribution/libs'))
    duplicatesStrategy = DuplicatesStrategy.FAIL
}

tasks.register('packJars', Zip) {
    group = 'distribution'
    description = 'Archive collected module JARs'

    from(tasks.named('collectJars')) {
        into 'libs'
    }

    destinationDirectory = layout.buildDirectory.dir('archives')
    archiveFileName = 'module-jars-1.0.0.zip'
    duplicatesStrategy = DuplicatesStrategy.FAIL

    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

### 6.2. Analyzing the configuration

- `moduleJars.canBeResolved=true` allows consumer `:bundle` to resolve artifacts.
- `canBeConsumed=false` ensures other projects **cannot** consume it as an outgoing variant of bundle.
- `transitive=false` is intentional: the lab wants **strictly the two direct JARs** of core and app without transitive dependencies. Because app already depends on core, enabling transitivity would resolve core via both app and the direct dependency. On the other hand, if app has external runtime dependencies, a distribution using `transitive=false` will **not be complete enough to run**. Since the lab uses only the Java standard library and core at runtime, two JARs suffice.
- Attributes request `java-runtime`, `library`, and `jar` to select binary JAR variants, avoiding mismatched sources, Javadoc, or compiled classes variants.
- `moduleJars project(':core')` and `project(':app')` are **project dependencies**, never directly referencing task providers of another project.
- `Sync` consumes file collection `configurations.moduleJars`; Gradle maintains dependency provenance for the selected artifacts.
- `Sync.into(layout.buildDirectory.dir(...))` writes under **bundle's own build directory**, never overwriting producer outputs.
- `DuplicatesStrategy.FAIL` catches filename collisions immediately instead of silently dropping artifacts.
- `packJars` reads `collectJars`'s output via a **within-project task provider**; no raw path to `:core:jar` is needed.
- ZIP options make archive ordering and timestamps deterministic; compiled JAR contents still rely on deterministic compiler/source/generator inputs.

### 6.3. Expected results

~~~bash
./gradlew :bundle:collectJars
./gradlew :bundle:packJars
~~~

Files:

~~~text
bundle/build/
├── distribution/
│   └── libs/
│       ├── core-1.0.0.jar
│       └── app-1.0.0.jar
└── archives/
    └── module-jars-1.0.0.zip
~~~

The ZIP contains these key entries:

~~~text
libs/core-1.0.0.jar
libs/app-1.0.0.jar
~~~

Inspect with the JDK `jar` tool:

~~~bash
jar tf bundle/build/archives/module-jars-1.0.0.zip
~~~

`jar tf` may also display directory entries; do not rely on a specific line order. What matters is having exactly two binary JARs, with no `-sources.jar`, `-javadoc.jar`, or JUnit JARs in the lab bundle.

### 6.4. Running the application from the collected JARs

Linux/macOS, from root:

~~~bash
java -cp "bundle/build/distribution/libs/app-1.0.0.jar:bundle/build/distribution/libs/core-1.0.0.jar" dev.demo.app.Main
~~~

PowerShell on Windows (`;` separates classpath entries):

~~~powershell
java -cp 'bundle/build/distribution/libs/app-1.0.0.jar;bundle/build/distribution/libs/core-1.0.0.jar' dev.demo.app.Main
~~~

**Exact stdout:**

~~~text
Hello, modules!
~~~

This is a **multi-JAR bundle**, not a fat JAR. `java -jar app-1.0.0.jar` will not run as-is because a plain Java JAR lacks an executable `Main-Class` manifest entry and dependency classpath. For end-user application distributions, consider the Application plugin distribution, startup scripts, or dedicated container/image tooling.

### 6.5. Why not use `from('../core/build/libs')`?

Copying the raw directory directly:
- Can sweep up sources/Javadoc JARs with other classifiers.
- Can sweep up stale files after a project version bump.
- Loses producer task/variant dependency tracking.
- Can collide on filenames when modules share an `archiveBaseName`.
- Breaks the aggregator whenever a plugin changes output paths.

Using a resolvable configuration to consume **outgoing artifacts** per Gradle's model decouples “what is needed” from “where a module happened to write the file”.

## 7. `:reports`: Building a True Aggregated HTML Test Report

### 7.1. Do not copy two HTML report sites into the same folder

Both modules produce:

~~~text
core/build/reports/tests/test/index.html
app/build/reports/tests/test/index.html
~~~

Copying identically named files into `reports/build/all/index.html` causes overwrites/duplicate conflicts and breaks relative CSS/JS assets. It does **not** merge test counts or test case summaries.

Because Java test results have a standard schema and outgoing variants, use Gradle's `test-report-aggregation` plugin.

### 7.2. `reports/build.gradle` — complete

~~~groovy
plugins {
    id 'test-report-aggregation'
}

dependencies {
    testReportAggregation project(':core')
    testReportAggregation project(':app')
}

// Standalone aggregator does not apply jvm-test-suite.
// Register the report for the suite named "test".
reporting {
    reports {
        testAggregateTestReport(AggregateTestReport) {
            testSuiteName = 'test'
        }
    }
}
~~~

The Gradle plugin creates `testReportAggregation`, selects **test-results verification variants** from `:core` and `:app`, and creates the backing task `testAggregateTestReport`.

**Why not call `project(':core').tasks.named('test')`?** Because Gradle discovers producers through outgoing variants and project dependencies, avoiding cross-project mutable state reads. `:reports` simply states it wants “test results of core and app” without turning core/app's internal tasks into public APIs.

### 7.3. Running report aggregation

~~~bash
./gradlew :reports:testAggregateTestReport
~~~

When both JUnit test tasks PASS, you get an aggregated HTML report showing **two tests** with zero failures:
- Test in `dev.demo.core.GreeterTest`.
- Test in `dev.demo.app.MainTest`.

The HTML output typically sits under `reports/build/reports/...` named `testAggregateTestReport`. The exact final folder name can vary across Gradle versions and report configurations; inspect logs or output properties rather than hardcoding paths for downstream consumers.

**Do not assume** Gradle stdout, timings, HTML labels, or task order are fixed; expect only accurate test counts and contents matching the two real tests.

### 7.4. `--continue` when a test fails

If one `test` task fails, Gradle normally halts remaining tasks per failure handling. To gather more reports:

~~~bash
./gradlew :reports:testAggregateTestReport --continue
~~~

`--continue` lets Gradle execute unblocked tasks, though tasks blocked by failed dependencies still will not run. **The overall build still FAILS** when tests fail. It neither fixes failing tests nor turns a failed suite into a passing one.

In CI, upload **raw module reports** even when the aggregate HTML cannot be generated, for diagnostics. Never blindly set `ignoreFailures=true` just to get a report.

## 8. Root Invoking Tasks in Their Proper Roles

With the root build declared in section 5:

~~~bash
./gradlew verifyModules
./gradlew collectEvidence
./gradlew releaseEvidence
~~~

- `verifyModules`: check orchestration, consuming no report/JAR data.
- `collectEvidence`: invokes both aggregators, each owning its declared inputs and output directories.
- `releaseEvidence`: combines both lifecycle workflows, suitable for a quality gate.

Test parts individually while debugging:

~~~bash
./gradlew :core:test
./gradlew :app:test
./gradlew :bundle:packJars
./gradlew :reports:testAggregateTestReport
./gradlew :app:run --quiet
~~~

For the Java program, application stdout is:

~~~text
Hello, modules!
~~~

Other Gradle tasks produce logs varying by environment, cache, and JDK, with no fixed text output.

### 8.1. Checking ownership via the output tree

After building:

~~~text
core/build/libs/core-1.0.0.jar
core/build/test-results/test/...
core/build/reports/tests/test/...

app/build/libs/app-1.0.0.jar
app/build/test-results/test/...
app/build/reports/tests/test/...

bundle/build/distribution/libs/core-1.0.0.jar
bundle/build/distribution/libs/app-1.0.0.jar
bundle/build/archives/module-jars-1.0.0.zip

reports/build/reports/.../index.html
~~~

**No aggregator task is permitted to delete or overwrite `core/build` or `app/build`.** Having a copy of binary JARs inside `bundle` **creates new outputs** without transferring ownership of the producer JARs.

## 9. Coverage Aggregation with JaCoCo: Extension

**A test report is not a code coverage report.**

- A test report shows which tests PASSED/FAILED/SKIPPED, durations, and classes/suites.
- JaCoCo coverage relies on binary execution data plus class/source definitions, measuring covered vs. total instructions/branches/lines depending on the report.
- You cannot compute system-wide coverage by averaging module coverage percentages. Each module's denominator differs.

Gradle's `jacoco-report-aggregation` plugin aggregates coverage across Gradle Java/JVM projects once modules expose JaCoCo execution data variants.

### 9.1. Extending with `:coverage`

This is an **extension snippet**, **not a required part of the four-module lab**. To try it, add `include 'coverage'` to `settings.gradle` and create the `coverage/` project directory.

In each Java producer, apply JaCoCo alongside the Java plugin:

~~~groovy
plugins {
    id 'jacoco'
}
~~~

Keep the lab's JUnit tests as-is. In `coverage/build.gradle`:

~~~groovy
plugins {
    id 'jacoco-report-aggregation'
}

dependencies {
    jacocoAggregation project(':core')
    jacocoAggregation project(':app')
}

reporting {
    reports {
        testCodeCoverageReport(JacocoCoverageReport) {
            testSuiteName = 'test'
        }
    }
}
~~~

Run:

~~~bash
./gradlew :coverage:testCodeCoverageReport
~~~

For a standalone aggregation project, the report type is registered explicitly. Data is pulled from producers' `jacoco-results` verification variants. Applying `jacoco-report-aggregation` in the consumer without producers generating execution data leaves no real coverage to merge.

### 9.2. Test aggregation vs. coverage aggregation

| Gradle Plugin | Primary Input | Typical Output |
| --- | --- | --- |
| `test-report-aggregation` | Binary test results variants | HTML test summary |
| `jacoco-report-aggregation` | JaCoCo execution data + class/source context | Aggregate JaCoCo HTML/XML |
| `jacoco` (per-module) | Execution data on `Test` tasks | Per-module JaCoCo reports |
| `checkstyle`/`pmd` | Static analysis | Per-module quality reports |

Per Gradle core plugin documentation, these report aggregators are not direct out-of-the-box solutions for `com.android.application`. Android builds/tests/coverage have their own toolchains and variants; do not copy this Java Groovy DSL directly to Android without consulting plugin docs.

## 10. When Should You Only Stage Report Folders?

Not all reports share a common schema suitable for merging:
- Checkstyle HTML across multiple modules.
- PMD reports using differing rule sets.
- Vulnerability scanners with distinct severity models.
- Per-service API docs/sites.
- Generated architecture reports.

In such cases, **staging side by side under namespaces** is usually more accurate than merging contents:

~~~text
evidence/
├── core/
│   └── checkstyle/index.html
├── app/
│   └── checkstyle/index.html
└── index.html
~~~

`evidence/index.html` can contain links to each module's report. It is a **portal/index**, and must not be called a “merged test count/coverage result” when no real data aggregation occurred.

To preserve internal links within HTML sites, copy **the entire site tree** into its own subdirectory rather than only `index.html`. For reports with valid JSON/CSV schemas, you can write a custom merge task, declaring inputs, schema validation, duplicate handling, and outputs accurately.

### 10.1. Preserving provenance

Every report artifact should retain:
- Module/project path.
- Report kind / test suite name.
- Version / build ID / commit provenance if release policy requires it.
- Tool version and rules version when needed.
- Result status and actual test/failure counts.
- CI timestamp/job metadata **kept outside the artifact content** if reproducible reports are desired.
- No secrets leaked from logs or test data.

If a single `index.html` overwrites everything and loses which module owns the report, the pipeline fails its goal.

## 11. Custom Artifact Variants When a Module Has No Java JAR

In the lab, the Java plugin already creates `runtimeElements`; `:bundle` did not need to define new outgoing variants. However, if a module produces `api-schema.json`, `analysis.json`, or `generated-contract.zip`, Gradle cannot automatically know how that artifact should be shared.

In that case:
1. Producer task declares `@Input`/`@InputFiles` and `@OutputFile`/`@OutputDirectory`.
2. Module creates a **consumable configuration** for that artifact kind with distinct attributes.
3. Add the task output to the configuration's `artifacts` with producer provenance.
4. Consumer declares a **resolvable configuration** with compatible attributes and a project dependency.
5. Consumer task accepts resolved artifact files as inputs and writes its own output.

### 11.1. Producer snippet

This is a **conditional snippet**, not a full runnable lab (`generateApiSchema` must be defined beforehand):

~~~groovy
import org.gradle.api.attributes.Attribute

def schemaOutput = layout.buildDirectory.file('generated/schema/api.json')

configurations {
    apiSchemaElements {
        canBeConsumed = true
        canBeResolved = false
        attributes {
            attribute(
                Attribute.of('dev.demo.artifact.kind', String),
                'api-schema'
            )
        }
    }
}

artifacts {
    add('apiSchemaElements', schemaOutput) {
        builtBy tasks.named('generateApiSchema')
        type = 'json'
    }
}
~~~

This publishes a schema output with a clearer **artifact identity** than “some `.json` file inside build”. The generate task must genuinely produce `schemaOutput` and declare its output property. `builtBy` records the producer task.

### 11.2. Consumer must select the exact variant

The consumer configures matching attribute `dev.demo.artifact.kind=api-schema` and declares the corresponding project dependency. If a module publishes multiple outgoing artifacts without distinguishing attributes, Gradle can fail with **ambiguous variant selection** or pick the wrong artifact.

Use Gradle diagnostics:

~~~bash
./gradlew :core:outgoingVariants
./gradlew :bundle:resolvableConfigurations
~~~

Do not rely solely on filenames or classifiers; a solid contract distinguishes **semantic artifact kind**, producer task, and data format/version.

## 12. Duplicate File Names and Module Boundaries

If two modules both produce `library.jar`, copying them into a flat folder makes both artifacts compete for the same destination path.

In the lab, `:bundle` sets:

~~~groovy
duplicatesStrategy = DuplicatesStrategy.FAIL
~~~

to **fail-fast**. Never “fix” collisions blindly with `EXCLUDE` or `INCLUDE`:
- `EXCLUDE` drops the second artifact depending on copy order, potentially losing a critical module.
- `INCLUDE` in a ZIP creates duplicate entry names, leading to inconsistent reads by consumers.
- `WARN` logs a warning without resolving ownership.
- `FAIL` forces engineers to establish unique names or namespaces.

**Proper fixes:**
- Give each module a unique `archiveBaseName` / artifact filename.
- Use an output hierarchy like `libs/core/...`, `libs/app/...` when identical names exist, using `CopySpec`s with separated producer inputs.
- If you actually need a “fat JAR”, use a dedicated shading/merging plugin and handle `META-INF/services`, licenses, and duplicate resources properly; never treat a ZIP containing multiple JARs as a fat JAR.

## 13. Configuration Cache and Isolated Projects

### 13.1. Isolated Projects

Gradle Isolated Projects restricts reading or mutating another project's mutable state during project-scoped configuration:
- Do not call `project(':core').tasks` to grab a `TaskProvider` for root.
- Do not call `project(':app').layout.buildDirectory`.
- Do not use `subprojects { ... }` to mutate all modules by default.

Task-path-only `dependsOn ':core:check'` is **permitted** for lifecycle orchestration. Whenever actually reading cross-project outputs, use project dependencies / outgoing variants.

### 13.2. Configuration cache vs. build cache

| Mechanism | What Does It Reuse? | What Must Not Be Assumed? |
| --- | --- | --- |
| Configuration cache | Task graph / configuration state | Does not guarantee artifact outputs were created |
| Build cache | Cacheable task outputs keyed on inputs/implementation | Does not replace proper producer/consumer logic |
| Up-to-date check | Output may skip recomputation when inputs match | Not a substitute for CI quality assurance |
| Artifact variants | Contract for outgoing/incoming artifacts | Does not automatically enforce every release/security policy |

Custom aggregator actions relying on current timestamps, OS usernames, absolute paths, or reading undeclared task/project state are hard to reproduce and can fail Configuration Cache checks.

### 13.3. Parallel execution

~~~bash
./gradlew releaseEvidence --parallel
~~~

With clear output boundaries, modules can execute in parallel where the Gradle task graph allows. Yet if `:core:test` and `:app:test` both write into `root/build/reports/test`, race conditions occur no matter how advanced the automation tool is.

**Never use a shared output directory for producers.** `:reports`'s newly aggregated output is distinct data—it does not replace original per-module report ownership.

## 14. CI, Failed Tests, and Release Gating

### 14.1. `--continue` does not turn failed tests into a PASS

~~~bash
./gradlew releaseEvidence --continue
~~~

When a `test` task fails, Gradle tries to run unblocked tasks to collect diagnostics. **The overall build must still FAIL**; the aggregated report may be incomplete if the task depends on a failed producer.

In CI, you can upload:
- Aggregate HTML under `reports/build/reports/**` when present.
- Raw test results `core/build/test-results/test/**` and `app/build/test-results/test/**`.
- Per-module HTML reports.
- ZIP `bundle/build/archives/module-jars-1.0.0.zip`, which must be **released** only after the quality gate PASSES.

### 14.2. An existing artifact does not mean quality checks passed

A ZIP can be created before a test fails inside the same Gradle graph. Never treat a file's mere existence as “release approved”. CI must verify exit codes and a trusted release context.

A sound workflow pattern:
1. Check out commit/tag.
2. Set up JDK, Gradle Wrapper, and caches.
3. Run `releaseEvidence` or `verifyModules`/`collectEvidence` per policy.
4. Archive reports for debugging (even on failure).
5. Publish binary artifacts to production repositories only if tests/checks PASS and the job is authorized for release.
6. Never grant release credentials to untrusted Pull Request builds.

### 14.3. Separate CI artifacts by purpose

- **Distribution binary:** `bundle/build/archives/module-jars-1.0.0.zip`.
- **Aggregate test report:** output of `:reports:testAggregateTestReport`.
- **Per-module raw results:** `core/build/test-results/test`, `app/build/test-results/test`.
- **Per-module code quality reports:** `module/build/reports/checkstyle`/PMD/... when present.

Maintain clear module labels and appropriate retention/security policies. Test logs can contain environment details or test data, so do not distribute them publicly alongside release binaries unless policy permits.

## 15. Common Errors

| Symptom | Cause | Solution |
| --- | --- | --- |
| `moduleJars` fails to resolve | Wrong attributes or missing Java outgoing variants | Inspect `outgoingVariants`/`resolvableConfigurations` |
| `No matching variant` | `Usage`/`Category`/`LibraryElements`/JVM mismatch | Match the proper binary runtime variant |
| `Ambiguous variants` | Missing distinguishing attributes | Add semantic attributes |
| Duplicate JARs in distribution | Copied both transitive and direct, or identical filenames | Direct-only config, unique names, fail-fast |
| Bundle fails to run in CI | Missing external runtime dependencies | Use distribution/Application plugin or resolve full runtime classpath |
| Task runs after `jar` yet output is stale | `dependsOn` declared no file inputs | Use outgoing artifacts / consuming configuration |
| Root accessing `project(':core').tasks` fails | Cross-project mutable access | Use task paths for orchestration, variants for data |
| Merged HTML report is broken | Copied multiple `index.html` files into one folder | Use Test Report Aggregation or separate folder namespaces |
| Report aggregation is empty | Missing test suites/results or missing project dependency | Check producer tests and `testReportAggregation` |
| `testAggregateTestReport` does not exist | Report misregistered or plugin missing | Use standalone `reporting.reports` DSL |
| Test failed and no aggregate HTML exists | Producer failure blocked report task | Use `--continue` and upload raw reports |
| JaCoCo aggregated report is empty | Producers lack `jacoco` or execution data | Check `jacoco` plugins and test execution |
| Aggregated “coverage” is wrong | Averaged percentages instead of merging execution data | Use JaCoCo aggregation tooling |
| Configuration cache fails | Task action captures `Project` or cross-project mutable state | Use managed task inputs/providers/isolated plugins |
| ZIP contains old files | Raw directory glob instead of selected outgoing artifacts | Use variant-aware project dependencies |
| CI falsely passes when tests fail | `ignoreFailures`/exit code ignored | Fail job and release gate properly |
| Release ZIP is non-reproducible | Generator/JDK/source/timestamps vary | Pin toolchain, archive options, and verify hashes |
| Module report deleted by aggregator | Shared output or misordered `clean` | Keep per-module output ownership and Gradle data edges |

### 15.1. Diagnostic commands

~~~bash
./gradlew projects
./gradlew :core:tasks --all
./gradlew :app:tasks --all
./gradlew :core:outgoingVariants
./gradlew :app:outgoingVariants
./gradlew :bundle:resolvableConfigurations
./gradlew :bundle:dependencies --configuration moduleJars
./gradlew :core:test --info
./gradlew :app:test --info
./gradlew :reports:testAggregateTestReport --info
./gradlew :bundle:packJars --info
./gradlew releaseEvidence --continue
~~~

`--dry-run` only shows the task graph without running tests or aggregation. Never use `./gradlew releaseEvidence --dry-run` as proof that reports are valid.

## 16. Exercises and Answers

### Exercise 1 — Task orchestration
**Question:** Root only needs to run `:core:check` and `:app:check` without consuming outputs. How?

**Answer:** `dependsOn ':core:check', ':app:check'` on a lifecycle task. This is path-based task ordering.

### Exercise 2 — Artifact data dependency
**Question:** You want to grab `core`'s binary JAR from `bundle`. Should you use `project(':core').tasks.named('jar')`?

**Answer:** Do not reach across module boundaries. Add project dependencies to a resolvable configuration with appropriate attributes.

### Exercise 3 — Merging HTML
**Question:** Does copying `core/index.html` and `app/index.html` into the same folder produce a proper aggregated report?

**Answer:** No. Files overwrite/duplicate and links break; use `test-report-aggregation` or keep separate folders.

### Exercise 4 — `transitive=false`
**Question:** Why does the lab bundle contain only two JARs?

**Answer:** Configuration `moduleJars` requests two direct project dependencies with `transitive=false`. If app required third-party runtime libraries, this would not produce a complete distribution.

### Exercise 5 — Coverage
**Question:** Core has 100% coverage and app has 20%. Can total coverage be declared 60%?

**Answer:** No; you need execution data, class/source context, and exact combined denominators—not a naive average.

### Exercise 6 — Failure
**Question:** Does `--continue` let CI PASS when `:core:test` FAILS?

**Answer:** No. It only proceeds with unblocked tasks; the overall build still FAILS.

### Exercise 7 — ZIP
**Question:** Is `module-jars-1.0.0.zip` an executable fat JAR?

**Answer:** No; it is a ZIP containing two JARs. Runtime needs an appropriate classpath or the distribution plugin.

### Exercise 8 — Outputs
**Question:** Why shouldn't `:core:test` and `:app:test` both write to `root/build/reports/test`?

**Answer:** Two tasks owning the same output path cause data races, overwrites, and broken incremental/task caching.

### Exercise 9 — Consumer variant
**Question:** Should `:bundle` request `java-api` or `java-runtime` for a binary distribution?

**Answer:** `java-runtime` combined with `library` and `jar` is appropriate for fetching runtime JAR artifacts per the lab's goal.

### Exercise 10 — Report owner
**Question:** Which project owns the aggregated HTML output?

**Answer:** `:reports`. Raw test reports remain owned by `:core` and `:app`.

### Exercise 11 — Module version changes
**Question:** `:core`'s version or `archiveBaseName` changes; what happens if an aggregator hardcodes the filename?

**Answer:** It breaks with stale or missing files. A variant-aware consumer automatically receives the artifact published under Gradle's updated model.

### Exercise 12 — Self-check hands-on practice
1. Create the four-module project with all files from sections 5–7.
2. Run `./gradlew :core:test :app:test`, confirming both tests PASS.
3. Run `verifyModules`, verifying modules still produce their own test reports.
4. Run `:reports:testAggregateTestReport`, verifying the HTML lists both test cases.
5. Run `:bundle:collectJars`/`packJars`, checking that exactly two binary JARs are present.
6. Run `jar tf` on the ZIP and verify entries.
7. Run `:app:run --quiet` and `java -cp` using the bundled JARs; compare stdout.
8. Intentionally fail the core unit test and run `releaseEvidence --continue`; verify the overall build still FAILS.
9. Change a module's `archiveBaseName` and verify the collector picks up the new variant output.
10. Test Gradle `--parallel` and verify output directories remain independent.
11. Explain how to add JaCoCo report aggregation when coverage data is available.
12. Explain why root must not read mutable state of subprojects.

**Success criteria:** explain and demonstrate root orchestration, variant-aware artifact flow, test result aggregation, and CI failure handling without breaking module boundaries.

## 17. Practical Adoption Checklist

- [ ] `settings.gradle` declares modules cleanly and directories exist.
- [ ] Each module owns its sources, tests, JARs, and reports.
- [ ] Root orchestrates only named lifecycle tasks without accessing other modules' mutable task state.
- [ ] Artifact aggregation uses project dependencies/outgoing variants, never raw `../module/build` paths.
- [ ] Incoming configurations explicitly set resolvable/consumable roles and variant attributes.
- [ ] Avoid copying stale artifacts or unintended classifiers.
- [ ] `DuplicatesStrategy.FAIL` or explicit namespace policy is enforced.
- [ ] Transitive runtime dependencies are handled appropriately for the delivery goal.
- [ ] Test reports aggregate from test-results variants rather than copying HTML sites.
- [ ] JaCoCo coverage is computed from execution data and class context, never averaged percentages.
- [ ] Root report indexes preserve module identity when only staging sites.
- [ ] `:bundle` and `:reports` use dedicated output directories without rewriting module outputs.
- [ ] Generated data has explicit input/output ownership and is deterministic.
- [ ] Failing tests fail the CI/release gate even when `--continue` collects reports.
- [ ] Release permissions are never granted to untrusted PRs.
- [ ] Raw module reports are preserved when aggregated reports cannot be built.
- [ ] Gradle Wrapper, JDK, tool, and plugin versions are controlled.
- [ ] Output ZIP/report paths and artifact provenance have QA checks.
- [ ] Configuration Cache and Isolated Projects behavior is tested against the real environment.
- [ ] Multi-project convention plugins replace cross-project configuration injection when sharing logic.

## 18. Official Gradle Documentation

- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project layout, module boundaries, and project dependencies.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): project/task paths and root orchestration.
- [Gradle — How to Share Artifacts Between Projects](https://docs.gradle.org/current/userguide/how_to_share_outputs_between_projects.html): outgoing artifacts, consumable/resolvable configurations, attributes.
- [Gradle — Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html): cross-project mutable state restrictions, task-path orchestration.
- [Gradle — Test Report Aggregation Plugin](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html): `testReportAggregation`, `AggregateTestReport`, and test-result variants.
- [Gradle — JaCoCo Report Aggregation Plugin](https://docs.gradle.org/current/userguide/jacoco_report_aggregation_plugin.html): `jacocoAggregation` and coverage report variants.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): `test` suite outputs and verification attributes.
- [Gradle — Variant Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html): `Usage`, `Category`, `LibraryElements`.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): resolvable/consumable/dependency-scope configurations.
- [Gradle — Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Sync`, `Copy`, `Zip`, duplicates handling.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register` and `tasks.named`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): build logic requirements and cached graphs.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): inputs/outputs, task caching, and reproducibility.