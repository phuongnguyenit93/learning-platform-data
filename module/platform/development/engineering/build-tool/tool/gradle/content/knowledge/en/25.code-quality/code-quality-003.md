# Configuring PMD and SpotBugs Using Their Respective Gradle Plugins

## 1. Why use both PMD and SpotBugs?

Integrating a Java project into CI is not just about making sure `compileJava` and `test` succeed. There are defects that still compile and are not yet covered by tests: empty exception-handling blocks, leftover debug statements in source code, null dereferences, unsafe concurrency handling, or error-prone API usage.

**PMD** and **SpotBugs** are two static analyzers that detect such issues at **two different levels of representation**:

- **PMD** analyzes **Java source code** (and several other languages when using PMD directly) against rule categories. In a Gradle Java project, the `pmd` plugin creates tasks that read source files to check rules.
- **SpotBugs** analyzes **Java bytecode (`.class`)** combined with dependency information. In Gradle, the `com.github.spotbugs` plugin creates tasks that run after compilation to check bug patterns that can be missed if inspecting only source syntax.

Both can participate in Gradle's `check` lifecycle task. They **complement, rather than replace**, unit tests, integration tests, formatters, security scanning, and code reviews. Both also produce false positives, so the development team must know how to triage findings instead of automatically deleting or suppressing every warning.

After this lesson, you will be able to:

1. Properly distinguish **plugin ID**, **`toolVersion`**, and the data analyzed by PMD vs. SpotBugs.
2. Write a `build.gradle.kts` for **Java 17 + PMD + SpotBugs** with HTML/XML reports and a CI gate.
3. Create properly formatted PMD custom ruleset and SpotBugs exclude filter XML files.
4. Understand `pmdMain`/`pmdTest`, `spotbugsMain`/`spotbugsTest`, `check`, compilation dependencies, and report paths.
5. Customize PMD rules, priority, and toolchain; and SpotBugs effort, confidence, filters, memory, and external detectors.
6. Intentionally introduce defects in a sandbox to inspect reports and fix root causes.
7. Diagnose plugin resolution errors, missing bytecode/classpath, JDK mismatches, report configuration issues, and CI failures.
8. Apply policies to multi-project builds without hiding new defects.

**Common pitfall:** `pmd` is a **core Gradle plugin** and does not need a standalone version number in `plugins { }`. SpotBugs uses the **external Gradle plugin** `com.github.spotbugs`, which requires an approved version and an appropriate plugin repository.

## 2. Comparing the two tools before configuring

| Aspect | PMD | SpotBugs |
| --- | --- | --- |
| Primary input | Java source files/AST, rule engine | Compiled class files/bytecode + classpath |
| Gradle plugin ID | `pmd` — **core plugin** | `com.github.spotbugs` — **third-party plugin** |
| Plugin version | Tied to the Gradle Wrapper | Pinned via `plugins { id(...) version "..." }`/version catalog |
| Tool version | `pmd.toolVersion` | `spotbugs.toolVersion`, **distinct from plugin version** |
| Automatic tasks (Java source sets) | `pmdMain`, `pmdTest` | `spotbugsMain`, `spotbugsTest` |
| Input locations | `src/main/java`, `src/test/java` per source sets | `build/classes/java/main`, `.../test` or outputs created by plugin/source set |
| Requires compilation? | Can analyze source; some rules use type resolution/classpath | **Yes**: compiled classes must exist |
| Rules | PMD rule categories or custom ruleset XML | Bug patterns/detectors and include/exclude filters |
| Finding filtering | `rulesMinimumPriority`, ruleset selection | `reportLevel` (confidence), `effort`, filter files |
| Plugin extension | `pmd { ... }` | `spotbugs { ... }` |
| Task customization | `tasks.withType<Pmd>()` | `tasks.withType<SpotBugsTask>()` |
| Tool-specific dependencies | `pmd`, `pmdAux` | `spotbugs`, `spotbugsPlugins` |
| Reports | PMD XML/HTML/CSV/SARIF depending on Gradle | SpotBugs XML/HTML per report container |
| Lifecycle | Plugin attaches PMD tasks to `check` | Plugin attaches SpotBugs tasks to `check` when `runOnCheck` is enabled |
| Not guaranteed | Does not deduce all runtime/logic errors | Does not detect all logic errors; does not run tests |

**Do not equate "severity" between the two tools:** PMD has **priorities 1–5**, where **1 is the highest priority**. SpotBugs has **confidence/`reportLevel`** and its own bug rank/category. The two scales do not map one-to-one numerically; do not write a shared rule like "priority >= 3" and apply it to both.

**Do not equate versions:** for instance, the `com.github.spotbugs` plugin `6.5.13` may drive **SpotBugs analyzer** version `4.10.5`. One number is the Gradle integration/plugin release, while the other is the bytecode analysis engine.

## 3. Version selection and environment requirements

This hands-on guide selects versions with official releases/documentation:

- **SpotBugs Gradle plugin**: `com.github.spotbugs:6.5.13` (Gradle Plugin Portal, released 2026-10-12).
- **SpotBugs analyzer**: `4.10.5`, with corresponding SpotBugs documentation and release.
- **PMD analyzer**: `7.16.0`, the version used as an example `toolVersion` in official Gradle documentation; not necessarily the newest PMD release at all times.
- **Java source/toolchain**: JDK 17.
- **Gradle Wrapper**: a Gradle release that supports your JDK 17 environment and the selected SpotBugs plugin version; **check the compatibility matrix/release notes** rather than assuming one version works forever.

The example requires access to:

- **Gradle Plugin Portal** (or an appropriate plugin mirror) to resolve `com.github.spotbugs`.
- **Maven Central** (or a configured dependency mirror) to resolve PMD/SpotBugs analyzer artifacts and JUnit.
- A JDK 17 installation or Gradle toolchain resolver capable of provisioning a matching JDK.

Use the committed **Gradle Wrapper**. If creating a brand-new empty project, use a temporary installed Gradle to run `gradle wrapper` and commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle-wrapper.properties`. Do not fabricate a fake `gradle-wrapper.jar` by renaming another file.

**Note:** Gradle's core `pmd` plugin does not contact the Plugin Portal. The external `com.github.spotbugs` plugin requires Gradle plugin resolution; configuring `repositories { mavenCentral() }` for project dependencies does not substitute for `pluginManagement.repositories`.

## 4. Task model and lifecycle

When applying the plugins:

```kotlin
plugins {
    java
    pmd
    id("com.github.spotbugs") version "6.5.13"
}
```

Gradle creates or attaches tasks per source set:

```text
Gradle check
  |
  +-- test
  |
  +-- pmdMain -----------------> reads main sources
  +-- pmdTest -----------------> reads test sources
  |
  +-- spotbugsMain
  |      |
  |      +-- classes/compileJava -> reads compiled main .class files
  |
  +-- spotbugsTest
         |
         +-- testClasses/compileTestJava -> reads compiled test .class files
```

This is a **conceptual diagram**, not the literal output of `./gradlew tasks`. The task dependency graph can vary with plugin versions, source sets, and task configuration. Run `./gradlew check --dry-run` to inspect the actual graph.

### 4.1. Specific tasks

| Task | When Present | Meaning |
| --- | --- | --- |
| `compileJava` | Java plugin | Compiles `main` sources |
| `compileTestJava` | Java plugin | Compiles `test` sources |
| `pmdMain` | PMD + Java source set `main` | PMD checks production Java sources |
| `pmdTest` | PMD + Java source set `test` | PMD checks Java test sources |
| `spotbugsMain` | SpotBugs + Java source set `main` | SpotBugs checks compiled production classes |
| `spotbugsTest` | SpotBugs + Java source set `test` | SpotBugs checks compiled test classes |
| `check` | Java lifecycle | Aggregates tests and code quality tasks from applied plugins |
| `build` | Base/Java lifecycle | Assemble and check; pulls in code quality if `check` is wired properly |

**Important:** `./gradlew test` **does not** replace `./gradlew check`. The test task runs unit tests but generally does not run PMD/SpotBugs. To make code quality a CI gate, invoke `check` or explicitly configure the tasks to run.

If using **`com.github.spotbugs-base`** instead of the standard plugin, the base plugin does not automatically create `spotbugsMain`/`spotbugsTest` like the full plugin; you must register `SpotBugsTask` instances yourself. For normal Java projects, use `com.github.spotbugs`.

## 5. Complete demo: Java 17 + PMD + SpotBugs + JUnit

This demo **can be built and run standalone** once you have the Wrapper, an appropriate JDK, and repositories. It intentionally selects a small PMD ruleset so you can learn how to run checks and introduce intentional defects without noise from unreviewed rules.

### 5.1. Directory tree

```text
java-quality-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── config/
│   ├── pmd/
│   │   └── ruleset.xml
│   └── spotbugs/
│       └── exclude.xml
├── src/
│   ├── main/java/example/quality/Greeting.java
│   └── test/java/example/quality/GreetingTest.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
```

There is no need to pre-create `build/`: Gradle generates compilation outputs and reports when tasks run. `config/pmd` and `config/spotbugs` reside in the project directory, not in `src/main/resources`, because they are **build-tool configurations**, not application resources to be packaged into the JAR.

### 5.2. `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "java-quality-lab"
```

`pluginManagement` must appear early in settings. For a simple demo, `build.gradle.kts` still declares `mavenCentral()` for tool/runtime dependencies. When an organization uses mirrors or `dependencyResolutionManagement` in settings, follow the approved policy rather than duplicating repositories.

### 5.3. Complete `build.gradle.kts`

```kotlin
import com.github.spotbugs.snom.Confidence
import com.github.spotbugs.snom.Effort
import com.github.spotbugs.snom.SpotBugsTask
import org.gradle.api.plugins.quality.Pmd
import org.gradle.api.tasks.testing.Test

plugins {
    java
    pmd
    id("com.github.spotbugs") version "6.5.13"
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Test-only; do not put Jupiter on the production classpath.
    testImplementation("org.junit.jupiter:junit-jupiter:5.14.1")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}

// PMD core Gradle plugin -> analyzes Java source.
pmd {
    toolVersion = "7.16.0"
    isConsoleOutput = true
    isIgnoreFailures = false

    // Run only the demo's custom ruleset to avoid unintentionally
    // pulling in a default ruleset.
    ruleSets = emptyList()
    ruleSetFiles = files("config/pmd/ruleset.xml")

    // PMD priorities: 1 is highest, 5 is lowest.
    // 5 allows reporting all priorities.
    rulesMinimumPriority = 5
}

// SpotBugs external Gradle plugin -> analyzes bytecode.
spotbugs {
    toolVersion = "4.10.5"
    ignoreFailures = false
    effort = Effort.DEFAULT
    reportLevel = Confidence.DEFAULT

    // Filter file exists, initially excluding no findings.
    excludeFilter = file("config/spotbugs/exclude.xml")
    maxHeapSize = "1g"
}

// Per-task reports for PMD tasks (main/test).
tasks.withType<Pmd>().configureEach {
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

// SpotBugs HTML: name output after the task so
// spotbugsMain and spotbugsTest do not overwrite the same file.
tasks.withType<SpotBugsTask>().configureEach {
    reports.create("html") {
        required = true
        outputLocation = layout.buildDirectory.file(
            "reports/spotbugs/${name}.html"
        )
    }
}
```

**Configuration explanation:**

- `java` creates source sets and the `check` lifecycle; `pmd` is a **core plugin**; `com.github.spotbugs` is an **external plugin**.
- Importing `Pmd`, `SpotBugsTask`, `Effort`, and `Confidence` lets Kotlin DSL resolve task and enum types properly.
- `pmd.toolVersion` sets the **PMD analyzer** independently of the Gradle version.
- `spotbugs.toolVersion` sets the **SpotBugs analyzer** independently of the `com.github.spotbugs` plugin version.
- `ruleSets=emptyList()` prevents PMD from unintentionally adding built-in rulesets; `ruleSetFiles` points to the custom XML.
- `rulesMinimumPriority=5` does not mean "only report level 5 errors"; it accepts every PMD priority meeting the threshold.
- `isIgnoreFailures=false`/`ignoreFailures=false` causes code quality tasks to **fail when violations meet the tool/plugin criteria**, instead of emitting reports and reporting green CI.
- `excludeFilter` is a **SpotBugs** XML file; you cannot pass a PMD ruleset there.
- `maxHeapSize` in SpotBugs configures memory for the analyzer process, **not** the Gradle Daemon heap.
- `tasks.withType<...>().configureEach` configures all matching tasks lazily and keeps outputs separate per source set.
- `reports.create("html")` is the SpotBugs plugin API (different from the Gradle PMD reports API). This structure relies on SpotBugs Gradle plugin 6.x and modern Gradle APIs; verify plugin/Gradle compatibility when upgrading versions.

### 5.4. PMD custom ruleset `config/pmd/ruleset.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ruleset name="Java Quality Lab"
    xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0 https://pmd.github.io/schema/ruleset_2_0_0.xsd">

    <description>
        Two intentional rules for learning how to run PMD in Gradle.
    </description>

    <rule ref="category/java/bestpractices.xml/SystemPrintln"/>
    <rule ref="category/java/errorprone.xml/EmptyCatchBlock"/>
</ruleset>
```

**Meaning:**

1. `SystemPrintln` detects calls to `System.out.print/println` or `System.err.print/println` in Java sources, where many teams prefer a logger.
2. `EmptyCatchBlock` detects empty `catch` bodies that risk swallowing exceptions without explanation.
3. `ruleSets=emptyList()` in Gradle ensures **only the rules selected in XML** run, rather than accidentally pulling in an entire large category.
4. All PMD rules do not share one priority; each rule has its own priority in PMD.
5. The namespace `http://pmd.sourceforge.net/ruleset/2.0.0` and schema URL are the official XML format for PMD 7.x.

Place the file at the exact path. If the XML lacks `<rule>` or references a non-existent rule name, PMD may fail during **ruleset loading** rather than returning "0 findings".

**Learning note:** the `SystemPrintln` rule scans both `pmdMain` and `pmdTest` when both tasks share the same ruleset. If a team wants to permit console output in tests, configure per-source-set policies or separate rulesets instead of accidentally skipping `pmdTest`.

### 5.5. SpotBugs filter `config/spotbugs/exclude.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<FindBugsFilter>
</FindBugsFilter>
```

This is a **valid but empty filter**, so it **suppresses no findings**. It lets the demo run with an explicit filter file so narrow, reviewed exceptions can be added later. The root element name `FindBugsFilter` is inherited by SpotBugs from FindBugs and is **not a suggestion to use the obsolete FindBugs plugin**.

Do not put a PMD `<ruleset>` here; SpotBugs uses a different filter XML language.

### 5.6. Java source `Greeting.java`

`src/main/java/example/quality/Greeting.java`:

```java
package example.quality;

import java.util.Objects;

public final class Greeting {
    private Greeting() {
    }

    public static String greet(String input) {
        String safeInput = Objects.requireNonNull(input, "input");
        return "Hello, " + safeInput.trim();
    }
}
```

No `System.out.println` is used in production source, there are no empty `catch` blocks, and `requireNonNull` clarifies the contract of the `input` parameter.

### 5.7. JUnit test source `GreetingTest.java`

`src/test/java/example/quality/GreetingTest.java`:

```java
package example.quality;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void greetsNameWithTrimmedSpaces() {
        assertEquals("Hello, Java 17", Greeting.greet(" Java 17 "));
    }

    @Test
    void rejectsNull() {
        assertThrows(NullPointerException.class, () -> Greeting.greet(null));
    }
}
```

The test does not print to `System.out`, so it does not violate the demo's PMD `SystemPrintln` rule. `assertThrows` verifies the `Objects.requireNonNull` contract.

### 5.8. Running via the Gradle Wrapper

Linux/macOS:

```bash
./gradlew --version
./gradlew tasks --all
./gradlew clean check
./gradlew pmdMain pmdTest spotbugsMain spotbugsTest
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat tasks --all
.\gradlew.bat clean check
.\gradlew.bat pmdMain pmdTest spotbugsMain spotbugsTest
```

**Expected outcome when dependencies/toolchain resolve and sources match the above:** Java compilation succeeds, 2 JUnit tests pass, `pmdMain`/`pmdTest` find neither of the two selected violation patterns, and SpotBugs completes analysis with no findings above threshold; Gradle reports `BUILD SUCCESSFUL`. This is a **design expectation**, not a fixed stdout transcript. Actual tool versions, Java/Gradle compatibility, XML rules, and real checks determine the result.

If the SpotBugs analyzer finds another bug pattern in code or dependency/bytecode, `check` can still fail—that is the quality gate working, not a plugin bug.

### 5.9. Where are the reports?

After running the tasks, look under:

```text
build/
└── reports/
    ├── pmd/
    │   ├── main.html
    │   ├── main.xml
    │   ├── test.html
    │   └── test.xml
    ├── spotbugs/
    │   ├── spotbugsMain.html
    │   └── spotbugsTest.html
    └── tests/
        └── test/index.html
```

**PMD paths** follow the common convention when HTML/XML are enabled; they may vary by Gradle version or if the build overrides `reports.*.outputLocation`. **SpotBugs HTML paths** are the exact paths explicitly set in `build.gradle.kts` via `name`. SpotBugs XML reports only appear if configured/enabled accordingly; do not assume identical configuration to PMD XML.

Do not assume a report is fresh merely because a task was `UP-TO-DATE`; the report may be from an earlier run. Use `clean check`/`--rerun-tasks` when you need proof that a real analysis pass executed.

## 6. PMD experiment: detecting bad code from source

In a **copy of the demo project**, add a method to `Greeting.java`:

```java
public static void debugLog(String input) {
    System.out.println(input);
}
```

This is **code intentionally violating rules to observe PMD**; do not paste it into the baseline if you expect `check` to pass by default. The PMD rule `category/java/bestpractices.xml/SystemPrintln` typically flags the `System.out.println` location. Run:

```bash
./gradlew pmdMain --rerun-tasks
```

With `isIgnoreFailures=false`, `pmdMain` is expected to fail when a violation exists. The PMD XML/HTML report lists the class/file and rule; relying solely on stdout can miss details. Gradle's message may look like:

```text
Execution failed for task ':pmdMain'.
PMD found violations ...
```

This is an **illustrative error format**, not the complete output of a specific Gradle version. After updating the method to use an appropriate logger or removing the debug line, re-run `pmdMain`. **Do not set `ignoreFailures=true` just to get a green build.**

### 6.1. `EmptyCatchBlock` experiment

An intentional Java snippet:

```java
public static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ignored) {
        // Do nothing: easily hides invalid input.
    }
    return 0;
}
```

PMD's `EmptyCatchBlock` rule has specific policies regarding comments and exception variable names; a **truly** empty `catch` like `catch (NumberFormatException ex) { }` is easier to use when demonstrating a reliable trigger. Do not use `ignored` or comments to "bypass" the rule without explaining business behavior. A better approach is to handle the exception explicitly or propagate it with proper semantics.

When intentionally failing a test just to observe the quality gate, do so in a separate sandbox/branch and keep a baseline copy for restoration; never commit violating example code to production.

## 7. SpotBugs experiment: bytecode analysis and nullness

SpotBugs runs on **compiled classes**. You must compile sources first or let Gradle task dependencies handle compilation. A Java example suspected of null dereference:

```java
public static int unsafeLength() {
    String value = null;
    return value.length();
}
```

This is **unsafe code for testing in a sandbox**, not part of the baseline. The Java compiler may still compile it, but the method's bytecode unconditionally dereferences a null reference; SpotBugs typically warns in the `NP_*` group (exact bug code depends on analyzer/ruleset).

Run:

```bash
./gradlew spotbugsMain --rerun-tasks
```

The SpotBugs task runs compile/`classes` prior to analysis according to the plugin's graph. The HTML report can show **bug pattern, confidence, location, and stack/description**. Do not infer from a single finding that the app will definitely crash on every runtime path: static analyzers use heuristics and have false positives/false negatives. However, an **obvious null dereference** is a real bug that must be fixed, not suppressed.

Corresponding logic fix:

```java
public static int safeLength(String value) {
    return java.util.Objects.requireNonNull(value, "value").length();
}
```

This enforces that the caller supplies a valid value. Where null input is allowed, use `value == null ? 0 : value.length()`; which choice is correct depends on the method's actual contract.

### 7.1. Why can PMD and SpotBugs report differently?

- PMD sees Java source structure and patterns and can report issues even before `.class` files exist.
- SpotBugs reads bytecode and analyzes data flow, nullness, resource handling, concurrency, and class relationships.
- A `System.out.println` call in a test may be flagged by PMD while SpotBugs does not necessarily view it as a bug.
- A null dereference can be detected by SpotBugs from bytecode, whereas the demo's PMD ruleset containing only `SystemPrintln` and `EmptyCatchBlock` is unrelated.
- If code is generated/cross-compiled, sources and compiled bytecode do not map 1:1, making it even more important to check source sets and report locations.

Do not remove either tool simply because findings occasionally overlap. Keep high-value rules and avoid unnecessary duplicate reporting through policy rather than disabling everything.

## 8. Deeper PMD configuration

### 8.1. Built-in categories and custom rulesets

To run two categories instead of the custom XML, replace the PMD section of the demo with:

```kotlin
pmd {
    toolVersion = "7.16.0"
    ruleSets = listOf(
        "category/java/errorprone.xml",
        "category/java/bestpractices.xml"
    )
    ruleSetFiles = files()
    rulesMinimumPriority = 5
}
```

This is an **alternative option**; do not combine it with the demo's custom ruleset if you want unambiguous results. Referencing **entire categories** means that after upgrading PMD, newly added rules in those categories may activate automatically; evaluate their impact before enforcing them as a CI gate.

Conversely, a custom XML listing individual rules keeps policy stable across version upgrades, though the team must proactively add valuable new rules.

### 8.2. How does PMD priority work?

PMD uses priorities **1 highest → 5 lowest**. `rulesMinimumPriority=5` in Gradle means priorities 1–5 can all be reported. A value of **3** typically filters to rules with priority 1–3, omitting priorities 4–5; this reduces alert volume during initial adoption but also drops some detections.

Do not confuse priority with the **number of allowed findings**. Gradle PMD also has `maxFailures` (counting violations before failing, default 0) and `ignoreFailures` (never failing on violations). When aiming for high quality, prioritize fixing root causes or establishing a planned baseline rather than continually raising `maxFailures`.

A task-level example:

```kotlin
tasks.withType<Pmd>().configureEach {
    maxFailures.set(0)
}
```

This is an **add-on snippet**, not a replacement for the entire `pmd` block. If an older Gradle Wrapper does not yet support `maxFailures`, check the API before copying.

### 8.3. PMD reports and formats

In modern Gradle:

```kotlin
tasks.withType<Pmd>().configureEach {
    reports {
        xml.required.set(true)
        html.required.set(true)
        // Other formats (CSV/SARIF/CodeClimate) depend on Gradle version.
    }
}
```

When CI needs machine-readable output, XML offers broad compatibility. **SARIF/CSV** are only available if your Gradle version API/report container supports them; do not copy `sarif.required` into an old Wrapper and assume PMD is broken. Reports do not all need to be enabled; choose what your CI analysis pipeline actually consumes.

You can set a specific output path:

```kotlin
tasks.named<Pmd>("pmdMain") {
    reports {
        html.outputLocation.set(
            layout.buildDirectory.file("reports/pmd/custom-main.html")
        )
    }
}
```

This is a **PMD-task-specific override**, unrelated to `SpotBugsTask.reports.create("html")`. Give different tasks/source sets distinct output paths so they do not overwrite one another in multi-project builds.

### 8.4. Separate PMD Java toolchain

Per Gradle, PMD can run on the project's Java toolchain by default; if none is configured, it uses the JVM running Gradle. When special requirements exist, run PMD on an independent JDK 17:

```kotlin
tasks.withType<Pmd>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
```

This is an **optional snippet**, unnecessary in the demo since the project already sets `java.toolchain=17`. If using an incompatible PMD/JDK pair, analyzer startup failures may occur before scanning sources. `javaLauncher` selects the JVM for the PMD worker and does not alter the project's Java compiler target.

### 8.5. Tuning threads

```kotlin
pmd {
    threads = 2
}
```

PMD `threads` controls threads inside the PMD analyzer, **distinct from Gradle `--parallel` and `org.gradle.workers.max`**. With 8 subprojects running `pmdMain` concurrently, `threads=4` can create higher CPU load than expected. Size according to CI CPU/quota rather than blindly setting threads to every core on the machine.

### 8.6. Dependencies for type resolution

The `pmdAux` configuration provides extra libraries when PMD needs to resolve types. It is not where application runtime dependencies are declared:

```kotlin
dependencies {
    // Example scenario when an analysis-types library actually exists.
    add("pmdAux", "com.example:analysis-types:1.0")
}
```

The coordinates here are **illustrative only** and will not resolve if your repository lacks that artifact. In real projects, ensure the PMD task first receives the proper source set classpath; only add to `pmdAux` when you can explain which class PMD is missing.

## 9. Deeper SpotBugs configuration

### 9.1. Plugin version, `toolVersion`, and rule/report settings

In SpotBugs Gradle plugin 6.x, `effort` and `reportLevel` use **enums**, not legacy strings:

```kotlin
import com.github.spotbugs.snom.Confidence
import com.github.spotbugs.snom.Effort

spotbugs {
    toolVersion = "4.10.5"
    effort = Effort.MAX
    reportLevel = Confidence.DEFAULT
    ignoreFailures = false
    maxHeapSize = "1g"
}
```

This is an **alternative configuration version**; do not paste two conflicting `spotbugs` blocks without knowing override order.

- `Effort.MAX`: instructs the analyzer to attempt deeper analysis; may consume more resources.
- `Confidence.DEFAULT`: retains the default confidence threshold; does not map to PMD priority 5.
- `reportLevel` controls the confidence level of reported warnings; it is not a "severity that carries CVEs".
- `ignoreFailures=false` fails CI when SpotBugs detects violations per policy; it does not mean SpotBugs fails on filtered-out warnings.
- `maxHeapSize` applies to the SpotBugs analysis process, not `JavaCompile`/`test` heap.
- `toolVersion` is the SpotBugs analyzer version; do not set `toolVersion="6.5.13"`, as that is the plugin version, not the SpotBugs engine.

When migrating from older plugins (such as v4/v5) to v6, check the migration guide because `effort`/`reportLevel` switched to enum APIs. Old DSL like `effort="max"` or `reportLevel="high"` may fail.

### 9.2. Include/exclude filters in SpotBugs

A SpotBugs filter file uses:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<FindBugsFilter>
    <Match>
        <Class name="example.quality.GeneratedAdapter"/>
        <Bug pattern="UUF_UNUSED_FIELD"/>
    </Match>
</FindBugsFilter>
```

This is an **example of one specific exception**, not the demo's baseline file. It only filters bug pattern `UUF_UNUSED_FIELD` in class `example.quality.GeneratedAdapter`. Do not write `<Class name="~.*"/>` to suppress all bugs across the repo, and do not use an overly broad `<Bug category="CORRECTNESS"/>` just to make CI green.

Configuration:

```kotlin
spotbugs {
    excludeFilter = file("config/spotbugs/exclude.xml")
}
```

`<Match>` elements can contain `<Class>`, `<Method>`, `<Field>`, `<Bug>`, and `<Confidence>`. Elements inside a `<Match>` generally combine with logical AND. Regexes in `<Class name="~...">` follow SpotBugs rules; verify with an actual report after adding a filter.

**Suppression discipline:**

1. Inspect the specific finding, file/line, bug pattern, and false-positive justification.
2. Prefer fixing the code if it is a real defect.
3. If it is a false positive, add the **narrowest** filter with a comment/ticket/owner and review date per policy.
4. Ensure the filter does not accidentally mask other classes or bugs.
5. Re-check finding counts across the repo after adding the filter.
6. Never clear out `exclude.xml` or ignore warnings just to run faster.

### 9.3. Baselines and annotations

The SpotBugs plugin provides `baselineFile` to manage pre-existing warnings before enforcing a gate; exact behavior depends on plugin version. When many legacy findings exist, choose a workflow that **blocks only new bugs** and gradually shrinks the baseline instead of leaving `ignoreFailures=true` forever.

`@SuppressFBWarnings` can be used when suppressing a specific bug on a method/class is genuinely necessary; the annotation resides in `com.github.spotbugs:spotbugs-annotations` and must be on the compile classpath with an appropriate scope, typically `compileOnly`:

```kotlin
dependencies {
    compileOnly("com.github.spotbugs:spotbugs-annotations:4.10.5")
}
```

This is an **optional extension snippet**, not used in the demo Java sources. Do not add the annotation dependency expecting the analyzer to suppress everything automatically. Overusing class-level annotations can hide new bugs; prefer providing a `justification` on every suppression.

### 9.4. External detectors: Find Security Bugs

SpotBugs can load external analyzer plugins, such as **Find Security Bugs**, via a dedicated configuration:

```kotlin
dependencies {
    spotbugsPlugins(
        "com.h3xstream.findsecbugs:findsecbugs-plugin:1.14.0"
    )
}
```

The example version appears in SpotBugs documentation, but review compatibility, provenance, license, and security before production use. This is **not a second Gradle `id(...)` plugin**; it is a detector plugin loaded by the SpotBugs runtime. Nor does it **replace comprehensive security reviews or taint analysis**.

You can configure `visitors`, `omitVisitors`, and `chooseVisitors` to select detectors. This is **SpotBugs's** rule selection layer, separate from `pmd.ruleSets`. Only use these after understanding the bug patterns to tune; do not "disable all visitors" to make the task finish quickly.

### 9.5. SpotBugs reports

With plugin 6.x:

```kotlin
tasks.named<SpotBugsTask>("spotbugsMain") {
    reports.create("html") {
        required = true
        outputLocation = layout.buildDirectory.file(
            "reports/spotbugs/main-analysis.html"
        )
    }
}
```

This is a **main-specific report pattern**; do not stack it onto the demo's `tasks.withType<SpotBugsTask>()` if both register the same report name on the same task. SpotBugs's reports container differs from PMD's; support for XML/HTML/EMACS/TEXT reports can depend on plugin version and report factories.

Even with HTML enabled, CI may want XML for automated parsing. Check `spotbugsMain.reports` on your exact plugin version and enable XML output with a distinct location per docs. Do not assume Gradle `pmdMain` and `spotbugsMain` produce the same default format or file paths.

## 10. Analyzing `main` and `test` separately

There is a strategic difference:

- **Production code** usually demands strict enforcement: failing on nullness, resource leaks, visibility, and concurrency; new warnings should not be ignored.
- **Test code** may use static fixtures, `System.out`, test doubles, or reflection, making certain PMD/SpotBugs rules less valuable or prone to false positives.

Do not habitually disable `pmdTest`/`spotbugsTest` altogether because of that. You can configure **per-task policies**, such as having PMD test checks run only `errorprone`:

```kotlin
tasks.named<Pmd>("pmdTest") {
    ruleSets = listOf("category/java/errorprone.xml")
    ruleSetFiles = files()
}
```

This is a **separate replacement pattern**; do not add it to the demo if you want `pmdTest` to use the shared custom XML. After splitting policies, verify that `pmdMain` and `pmdTest` actually read different rules.

For SpotBugs, you can attach a filter solely to `spotbugsTest` (inside `tasks.named<SpotBugsTask>(...)`) to exclude a justified bug pattern or tune `reportLevel` per task. **Do not** use a shared filter file with a broad wildcard that hides warnings across the entire project just because one test fixture triggers a false positive.

When a custom `integrationTest` source set exists, the plugins may generate corresponding tasks like `pmdIntegrationTest`/`spotbugsIntegrationTest` when the source set is supported and plugins are applied properly. Exact task names depend on the actual setup; verify with `./gradlew tasks --all` rather than guessing blindly.

## 11. Multi-project builds: enforcing uniform policy without abusing `subprojects`

In a monorepo with `:api`, `:service`, and `:worker`, an older approach was:

```kotlin
subprojects {
    apply(plugin = "pmd")
    apply(plugin = "com.github.spotbugs")
}
```

This risks cross-project configuration, eager configuration, and difficulty controlling which modules actually need Java quality tools. In modern Gradle, prefer a **convention plugin** (for example `company.java-quality`) in `build-logic`/`buildSrc`:

```text
root/
├── settings.gradle.kts
├── gradle/libs.versions.toml
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/main/kotlin/
│       └── company.java-quality.gradle.kts
├── api/build.gradle.kts
└── service/build.gradle.kts
```

A convention plugin can:

- Apply `java-library`/`pmd`/`com.github.spotbugs` based on module type.
- Set `pmd.toolVersion` and the PMD custom ruleset.
- Set SpotBugs `toolVersion`, effort/confidence, excludes, and report outputs.
- Wire quality tasks to `check` per policy.
- Separate test and main policies sensibly.
- Use task configuration avoidance with `configureEach` and avoid machine-specific hardcoded paths.

**Note:** a precompiled convention plugin is a **separate build**. External plugins must be placed on the **`build-logic` plugin classpath** and applied by ID, rather than blindly copying `alias(libs.plugins.spotbugs)` into the precompiled plugin source. Do not assume the main version catalog is automatically inherited by `buildSrc`/included builds; import it if needed.

### 11.1. Version catalog for external plugins

In root `gradle/libs.versions.toml`:

```toml
[versions]
spotbugsGradlePlugin = "6.5.13"

[plugins]
spotbugs = { id = "com.github.spotbugs", version.ref = "spotbugsGradlePlugin" }
```

Project `build.gradle.kts`:

```kotlin
plugins {
    java
    pmd
    alias(libs.plugins.spotbugs)
}
```

This is an **alternative configuration** to `id("com.github.spotbugs") version "6.5.13"`. Do not keep both declarations inside the same `plugins { }`. The catalog only pins the **Gradle plugin version**; `spotbugs.toolVersion` must still be configured separately to pin the analyzer.

### 11.2. Policy by module type

There is no need to apply SpotBugs to Java modules **lacking appropriate `.class` outputs**, resources-only modules, or unsupported plugin setups; similarly, PMD analyzes Java sources and does not automatically check Kotlin code. In mixed Kotlin/Java projects, verify that tools actually analyze the intended outputs; the PMD Java plugin is not equivalent to Detekt/Ktlint. SpotBugs analyzes Java bytecode, though it is not a specialist in all Kotlin coroutine semantics.

## 12. Reports are a governance output, not the sole goal

A CI system may require **HTML for developers**, **XML/SARIF for CI**, and a **quality gate** to fail merges when violations exceed thresholds.

At a minimum:

1. Enable readable reports; give each task a distinct path.
2. Invoke `./gradlew check` in the CI job, not just `test`.
3. Keep `ignoreFailures=false` on tasks meant to act as gates.
4. Publish reports to CI even on failure; otherwise readers only see `BUILD FAILED` with no clue what to fix.
5. Maintain checksum/dependency verification for PMD/SpotBugs tools and plugins, since they are code downloaded and executed during the build.
6. When updating tools/rulesets, review changes in finding counts to distinguish "new tool found pre-existing bug" from "new code introduced a bug".
7. Do not look only at total finding counts; prioritize correctness/security bug categories and confidence levels.

**Difference between reporting and failing condition:** reports can still be generated even when a task fails due to violations; CI must configure report uploads **even when `check` exits non-zero**. Depending on the CI platform, use `always()`/`when: always` or equivalent.

If reports are empty, check whether the source set contains files, whether the task actually executed, whether filters suppressed every finding, and whether Gradle located the analyzer/runtime classes. An empty report **does not automatically prove** the entire codebase is "bug-free".

## 13. Recommended CI sequence

```text
Checkout source
   |
Verify Gradle Wrapper / JDK 17
   |
Resolve plugin + analyzer artifacts from approved repositories
   |
compileJava / compileTestJava
   |
+-------------------+--------------------+
|                   |                    |
JUnit Test         PMD                  SpotBugs
|                   |                    |
Test reports        Source findings      Bytecode findings
|                   |                    |
+-------------------+--------------------+
   |
Gradle check quality gate
   |
Archive XML/HTML reports whether PASS or FAIL
   |
Publish/deploy only if gate meets policy
```

Commands for Linux/macOS:

```bash
./gradlew --version
./gradlew clean check
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean check
```

With the demo, `check` pulls in tests, PMD, and SpotBugs via the plugins' lifecycle wiring. Actual task names, outcomes, and report outputs can vary across plugin/configuration versions; verify using:

```bash
./gradlew check --dry-run
./gradlew tasks --all
```

**Do not use `--dry-run` to confirm quality rules ran**: it only simulates the task graph. Use `clean check` or `--rerun-tasks pmdMain spotbugsMain` to perform actual verification.

### 13.1. CI restricted to downloading artifacts from a mirror

SpotBugs plugin resolution uses `pluginManagement.repositories`; PMD and SpotBugs analyzer artifacts typically come from project dependency repositories or tool-specific configurations. If an organization only allows internal repositories, the mirror must contain:

- SpotBugs Gradle plugin marker + implementation dependencies.
- Exact versions of SpotBugs/PMD analyzer artifacts.
- Runtime libraries and transitive dependencies of the analyzers.
- JUnit dependencies if running demo tests.

Do not assume a single `mavenCentral()` in `build.gradle.kts` is enough to resolve the plugin marker; plugin repositories and project repositories are configured separately.

### 13.2. CI runners with limited CPU and RAM

`pmd.threads=4` combined with parallel Gradle tasks and SpotBugs `maxHeapSize="1g"` across many modules can exceed runner quotas. Depending on CI capacity:

- Reduce PMD threads when many modules are analyzed concurrently.
- Lower Gradle `--max-workers` if needed to avoid memory contention.
- Split quality scans across modules or jobs in a controlled way.
- Do not raise all heaps indefinitely on analyzer `OutOfMemoryError`; inspect source sets/classpath and tool versions.
- Cache Gradle artifacts per policy without allowing caching to undermine verification/immutability.
- If `check` runs slowly, inspect task inputs, incremental/caching behavior, and execution logs before disabling tools.

**Performance should not be "improved" by moving quality gates to weekly runs if repository policy requires gating every PR.** Optimize scope properly, triage false positives, and cache responsibly.

## 14. Distinguishing plugin errors, tool runtime errors, and real findings

| Symptom | Classification | Check First |
| --- | --- | --- |
| `Plugin com.github.spotbugs was not found` | Plugin resolution | `pluginManagement.repositories`, plugin ID/version, marker, credentials |
| `Plugin [id: 'pmd', version: '...']` fails | External version wrongly added to core plugin | `plugins { pmd }`, remove version |
| `Could not resolve net.sourceforge.pmd...` | PMD analyzer dependency resolution | Project repositories, proxy, version, dependency metadata |
| `Could not resolve com.github.spotbugs:spotbugs...` | SpotBugs analyzer resolution | `spotbugs.toolVersion`, repositories, network |
| `No matching toolchains found` | JDK/toolchain availability | `javaToolchains`, JDK 17 installation/resolver |
| `UnsupportedClassVersionError` in SpotBugs | Analyzer JVM or compiled class compatibility | Gradle/JDK/plugin version, SpotBugs tool support |
| `pmdMain` reports violations | Source rule findings | PMD HTML/XML report, rule names, locations |
| `spotbugsMain` reports violations | Bytecode bug findings | SpotBugs HTML/XML report, pattern/confidence |
| `spotbugsMain NO-SOURCE` | No classes for source set | Source set, compilation outputs, task wiring |
| `pmdTest NO-SOURCE` | Empty test Java sources | `src/test/java`, task source set |
| `EmptyCatchBlock rule missing` | Wrong PMD rule name/version | PMD 7.x ruleset reference XML |
| `Cannot find ruleset file` | Wrong PMD ruleset path | `config/pmd/ruleset.xml` exists in project root |
| `Could not parse FindBugsFilter` | Invalid SpotBugs filter XML | `FindBugsFilter` root, `Match` selectors, XML syntax |
| `No such property reportLevel` | Plugin version DSL/API mismatch | SpotBugs plugin 6.x enum/Gradle version |
| `Could not get unknown property reports` | Confused task/extension API | `Pmd.reports` and `SpotBugsTask.reports` differ |
| `check` succeeds without SpotBugs tasks | Full plugin not applied / `runOnCheck` disabled | `./gradlew tasks --all`, `com.github.spotbugs` vs base plugin |
| `test` succeeds without running PMD | Wrong lifecycle command | Run `check` or `pmdMain` |
| SpotBugs finds bugs only in `spotbugsTest` | Test bytecode patterns/fixtures | Inspect test report and filter per source set |
| CI memory error in analyzer | Heap/parallelism | `maxHeapSize`, `threads`, `--max-workers` |
| HTML report missing | Report not required / different path | `reports.outputLocation`, whether task actually ran |
| Sudden spike in errors after PMD upgrade | New rule categories/changed thresholds | Compare tool versions, ruleset XML, and Git diff |
| Findings vanish after adding filter | Overly broad filter | Review `exclude.xml` and before/after findings |
| `Build passed` despite violations | `ignoreFailures=true`/`runOnCheck=false` | Inspect gating policy and task links |
| Errors appear only with `--parallel` | Resource race/corrupt cache/build logic | Check task outputs/Gradle worker logs; reduce concurrency |

### 14.1. A practical debugging sequence

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew tasks --all
./gradlew check --dry-run
./gradlew clean compileJava compileTestJava
./gradlew pmdMain --info --stacktrace
./gradlew spotbugsMain --info --stacktrace
./gradlew check
```

**Read the root cause, not just the final two `BUILD FAILED` lines.** If the PMD task fails due to an invalid XML ruleset, fix the XML; do not alter SpotBugs dependencies. If the SpotBugs task fails due to missing compiled classes, fix compilation/source sets; do not disable PMD.

## 15. Why `ignoreFailures` is dangerous when used carelessly

Both tools offer an option to **ignore violations** so reports are generated without failing the build. This is useful short-term when onboarding an analyzer onto a legacy codebase, but causes a governance breakdown if left as the default.

```kotlin
// Configuration NOT TO BE USED as a production quality gate:
pmd {
    isIgnoreFailures = true
}
spotbugs {
    ignoreFailures = true
}
```

These lines make CI report `BUILD SUCCESSFUL` even when code defects exist. When transitioning gradually:

1. Run an initial reporting scan and tally findings by category, module, and owner.
2. Triage, prioritizing genuine correctness/security bugs first.
3. Fix root causes in code wherever feasible.
4. For identified legacy warnings, use narrow, justified baselines/suppressions.
5. Switch `ignoreFailures=false` for modules/violation scopes that comply with policy.
6. Remove exceptions as code is fixed.
7. Track **new findings**, not just total findings.
8. Require the quality gate for PRs; guard against unintended task skipping.

Do not assign **all** PMD/SpotBugs findings the same SLA; priorities and remediation costs differ. Equally, do not dismiss a warning as "style only" when it points to a null dereference or resource leak.

## 16. Handling false positives properly

### 16.1. Classifying a finding before fixing

Each finding should be evaluated for:

- Rule/bug pattern ID.
- Specific file/class/method/line.
- Source path and source set (main/test/generated).
- Tool/plugin version that produced the report.
- Conditions required for the bug to actually occur.
- Whether annotations, third-party behavior, or reflective access caused the analyzer to lack context.
- Risk of modifying code versus ignoring it.
- Evidence from tests, a reproducer, or documentation.

**Do not assume a finding is a false positive just because tests pass**: tests do not cover all paths. Conversely, static analyzers can lack runtime context, so avoid warping API semantics solely to silence a report when the finding is genuinely invalid.

### 16.2. Order of remediation

1. If it is a real bug: fix the code and add a regression test.
2. If a PMD rule produces noise unsuited to the business domain: tune the ruleset via review instead of disabling all of PMD.
3. If SpotBugs reports a false positive: add a class + bug-pattern exclusion or method-level annotation with justification.
4. If code is generated: isolate it in the right source set or use a focused exclusion; never exclude all of `src/main/java`.
5. If the tool misinterprets newer bytecode: upgrade to an appropriate analyzer/plugin and check compatibility.
6. If a module temporarily fails policy: establish a migration plan and progressive gate rather than disabling indefinitely.

### 16.3. Example of a narrow SpotBugs exclusion

```xml
<?xml version="1.0" encoding="UTF-8"?>
<FindBugsFilter>
    <!-- Suppress a single pattern in one reviewed class. -->
    <Match>
        <Class name="example.quality.LegacyGeneratedMapper"/>
        <Bug pattern="UUF_UNUSED_FIELD"/>
    </Match>
</FindBugsFilter>
```

This is a **post-review example**, not present in the demo baseline. If the class name differs, the filter will not match. If the bug pattern ID is wrong, the filter will have no effect either; check the actual SpotBugs XML report before adding it.

## 17. Migrating from older Gradle and older SpotBugs plugins

Long-lived Java projects may use the `findbugs` plugin (now obsolete) or SpotBugs Gradle plugin v4/v5.

In modern Gradle:

- Use the **`pmd` core plugin** for PMD; do not use `id("net.sourceforge.pmd")` if it is not a valid plugin.
- Use the **`com.github.spotbugs` external plugin** for SpotBugs; do not confuse it with `com.github.spotbugs-base`.
- Verify Gradle Wrapper/JDK compatibility and new plugin versions before upgrading.
- Update `effort`/`reportLevel` from legacy strings to SpotBugs plugin 6.x enums.
- Re-check reports DSL, output locations, `ignoreFailures`, filter paths, and analyzer `toolVersion`.
- Run `./gradlew tasks --all` to compare old and new task names/linkages.
- Benchmark findings: PMD/SpotBugs rule databases evolve, so "more warnings" after a tool upgrade does not automatically mean worse new code.
- Do not use `--refresh-dependencies` as a blind fix; when mismatches or verification failures occur, verify artifact origins first.

**Do not claim plugin 6.5.13 runs on every Gradle 7/8/9 or Java version.** SpotBugs Gradle plugin docs specify minimum requirements that change across releases; read the exact release notes of the pinned version. The PMD analyzer also has its own Java runtime requirements relative to the Gradle Daemon; the toolchain API handles JDK selection where supported.

## 18. PMD + SpotBugs do not replace other tools

A high-quality Java project also needs:

| Tool | Primary Goal | How It Differs from PMD/SpotBugs |
| --- | --- | --- |
| JUnit Jupiter / TestNG | Verifies real runtime behavior via test cases | Static analyzers do not execute all business paths |
| JaCoCo | Collects code coverage from tests | 80% coverage does not guarantee zero bugs |
| Checkstyle | Enforces style, naming, and formatting-related policies | PMD and SpotBugs target different rules and bug patterns |
| Spotless | Auto-formats sources | Does not replace bytecode analysis |
| Dependency verification | Checks checksums/PGP signatures of resolved artifacts | Does not find logic bugs in code |
| SCA/SBOM | Finds vulnerabilities/licensing issues across dependency graphs | Does not replace tests or bytecode checks |
| SonarQube or similar | Aggregates findings, metrics, and quality gates | Needs accurate data sources/config; does not prove tools ran |
| Code review | Evaluates business logic, architecture, and security context | Static analysis does not understand every domain contract |

An effective quality gate combines multiple signals, without **letting plugin count grow beyond what the team can maintain**. Pick rules with clear remediation actions, publish reports intentionally, and review every tool version upgrade.

## 19. Acceptance checklist

- [ ] Project pins Gradle Wrapper and JDK according to the compatibility matrix.
- [ ] `pmd` is applied as a Gradle core plugin **without an external version**.
- [ ] `com.github.spotbugs` is applied with an approved external plugin version.
- [ ] `pmd.toolVersion` and `spotbugs.toolVersion` are explicitly set and not confused with Gradle/plugin versions.
- [ ] `main` and `test` source sets have corresponding `pmdMain`, `pmdTest`, `spotbugsMain`, and `spotbugsTest` tasks.
- [ ] SpotBugs analyzes compiled bytecode; compilation tasks exist and are wired in the task graph.
- [ ] PMD custom XML has valid namespace, rule references, and path.
- [ ] `ruleSets=emptyList()` is set when using only a custom PMD ruleset.
- [ ] PMD priority threshold is understood: 1 highest, 5 lowest.
- [ ] SpotBugs effort/confidence use enum APIs matching the plugin version.
- [ ] SpotBugs exclude filter has valid XML and minimal scope.
- [ ] HTML/XML reports have separate outputs per task/source set, and CI archives them even when `check` fails.
- [ ] `ignoreFailures=false` on tasks serving as quality gates.
- [ ] `./gradlew check --dry-run` and `tasks --all` confirm task linkage.
- [ ] `./gradlew clean check` actually runs on a clean environment, not just `test`/`compile`.
- [ ] False-positive triage and baseline processes exist for legacy findings.
- [ ] Multi-project policy uses a convention plugin instead of copy-paste/hardcoded paths.
- [ ] Analyzer/plugin upgrades include release-note, rule-database, and finding-delta reviews.
- [ ] CI does not ignore SpotBugs/PMD on missing reports or unexpected `NO-SOURCE` tasks.
- [ ] Correctness, nullness, and resource-leak findings have clear remediation paths rather than mere suppression.

## 20. Knowledge self-check

1. **Why does `pmd` not need `version "..."` in `plugins`?** Because it is a core Gradle plugin; the analyzer version is set in `pmd.toolVersion`.
2. **Why does `com.github.spotbugs` need a version?** It is an external Gradle plugin resolved via plugin repositories.
3. **Does SpotBugs plugin 6.5.13 mean the analyzer is also 6.5.13?** No. The plugin and analyzer have separate lifecycles and versioning.
4. **What does PMD analyze?** Java sources/AST and rulesets, with type resolution as configured.
5. **What does SpotBugs analyze?** Compiled bytecode/classes and classpath, using bug detectors.
6. **Why does `spotbugsMain` depend on compilation?** Because it takes `.class` files as input rather than analyzing `.java` files alone.
7. **Do `pmdMain` and `pmdTest` automatically use different rules?** Typically they share the extension policy unless overridden; per-task configuration is needed to differentiate them.
8. **If a custom PMD ruleset is configured yet default warnings still appear, what should you check?** Check whether `ruleSets` and `ruleSetFiles` are inadvertently adding built-in categories.
9. **Does PMD `rulesMinimumPriority=5` mean "only the most severe level"?** No; 1 is the highest priority, so 5 includes lower priorities too.
10. **Is SpotBugs `Confidence.DEFAULT` equivalent to PMD priority 5?** No; the two tools use different scales and mechanisms.
11. **Can Find Security Bugs be added via `plugins { id(...) }`?** In the SpotBugs plugin, external detectors are typically added through the `spotbugsPlugins` configuration.
12. **Why should `check` be invoked in CI?** Because it binds both tests and quality tasks in the lifecycle, whereas `test` alone is insufficient.
13. **Does enabling the HTML report fail the build on warnings?** Not directly; enforcement depends on severity/filters/`ignoreFailures`/task outcome.
14. **What is risky about a SpotBugs filter with `<Class name="...">` and no `<Bug>`?** It can filter out every bug in that class, broader than a single finding.
15. **Why can PMD fail even when the SpotBugs report has zero findings?** Because PMD's source rules and SpotBugs's bytecode detectors are separate analysis engines.
16. **Why does successful compilation not prove SpotBugs ran?** Because SpotBugs tasks may be omitted, unapplied, skipped, or fail at analyzer runtime.
17. **When generated code exists, should all of PMD be disabled?** No. Identify the source set/pattern and configure a narrow exclusion for generated files.
18. **Can increasing SpotBugs `maxHeapSize` fix a PMD ruleset XML error?** No. Those are two unrelated causes.
19. **If CI passes while an old report exists, what does that prove?** It is insufficient proof that the analyzer ran during the current pass; inspect task outcomes and timestamps.
20. **Should `ignoreFailures=true` be left enabled indefinitely when legacy code has many warnings?** No. Establish a time-bound baseline and a plan to reduce warnings.

## 21. Key takeaways

- **PMD = Gradle core plugin `pmd`, analyzes source**, creating `pmdMain`/`pmdTest`.
- **SpotBugs = external plugin `com.github.spotbugs`, analyzes compiled bytecode**, creating `spotbugsMain`/`spotbugsTest`.
- **Plugin version and analyzer `toolVersion` are distinct**; pin both and verify compatibility.
- **PMD ruleset XML and SpotBugs `FindBugsFilter` XML are two different formats**.
- **PMD priority 1 is highest; SpotBugs confidence/effort use a separate scale**.
- **`check`** is the right lifecycle gate when using both, whereas `test` only runs tests.
- **Reporting and enforcement are separate concerns**; do not leave `ignoreFailures=true` as the default.
- **SpotBugs can catch nullness/resource/concurrency patterns from bytecode that a source PMD ruleset misses**, while PMD catches different source/style/logic patterns.
- **CI must archive reports and verify task execution**, paired with narrow triage/suppression workflows.
- **Convention plugins** help govern uniform policies in monorepos.

## 22. Official documentation

- [Gradle — The PMD Plugin](https://docs.gradle.org/current/userguide/pmd_plugin.html): core plugin, `pmdMain`/`pmdTest` tasks, PMD version, `ruleSets`, toolchains, threads.
- [Gradle — PMD Task API](https://docs.gradle.org/current/dsl/org.gradle.api.plugins.quality.Pmd.html): `ruleSetFiles`, `maxFailures`, reports, classpath.
- [Gradle — PMD Extension API](https://docs.gradle.org/current/dsl/org.gradle.api.plugins.quality.PmdExtension.html): `toolVersion`, `ignoreFailures`, `rulesMinimumPriority`.
- [PMD — Making Rulesets](https://pmd.github.io/pmd/pmd_userdocs_making_rulesets.html): XML namespace, individual rules, bulk categories, excludes.
- [PMD — Java Best Practices Rules](https://pmd.github.io/pmd/pmd_rules_java_bestpractices.html): `SystemPrintln`, rule priorities.
- [Gradle Plugin Portal — SpotBugs 6.5.13](https://plugins.gradle.org/plugin/com.github.spotbugs/6.5.13): ID and version of the external plugin.
- [SpotBugs Gradle Plugin — README](https://github.com/spotbugs/spotbugs-gradle-plugin): extension, task reports, SpotBugs `toolVersion`, v6 migration.
- [SpotBugs — Gradle Integration](https://spotbugs.readthedocs.io/en/stable/gradle.html): `spotbugsMain`/`spotbugsTest`, `check`, compiled class inputs.
- [SpotBugs — Filter Files](https://spotbugs.readthedocs.io/en/stable/filter.html): `FindBugsFilter`, `Match`, `Bug`, `Class`, scope.
- [SpotBugs — Introduction](https://spotbugs.readthedocs.io/en/stable/introduction.html): bytecode analyzer, requirements, bug patterns.
- [Gradle — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) and [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): Java 17 compiler/test setup.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `configureEach`, `tasks.named`.