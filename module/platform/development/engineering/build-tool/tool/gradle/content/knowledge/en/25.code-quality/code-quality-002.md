# Configuring Checkstyle for Java Source Rules in Gradle

## 1. What problem does Checkstyle solve?

A Java project can **compile successfully and pass unit tests** yet still have inconsistent source code: using `import java.util.*`, overly long lines, variable names that violate team conventions, missing curly braces, or auto-generated code that is not clearly managed. If every reviewer checks manually, rules are easily applied inconsistently between local machines and CI.

**Checkstyle** is a static analysis tool for Java source code based on an XML-configurable set of rules. The **Gradle Checkstyle plugin** (`id("checkstyle")`) integrates this tool into the task graph, enabling per-source-set checks, report generation, and using `check`/`build` as a quality gate.

This lesson belongs to the **Code Quality** group of **Build Tool Gradle**. The goal is to configure Checkstyle properly for Java scope in Gradle, understand its relationship with `check` and `build`, create reviewable policies, read reports, handle violations, and gradually evolve a ruleset suited to the organization.

After this lesson, you will be able to:

1. Distinguish Checkstyle, Java compiler warnings, unit tests, PMD, SpotBugs, and code formatters.
2. Apply the `checkstyle` plugin and understand the `checkstyleMain`, `checkstyleTest`, `check`, and `build` tasks.
3. Create `config/checkstyle/checkstyle.xml` using the Checkstyle DTD, with the `Checker`, `TreeWalker`, `AvoidStarImport`, and `LineLength` modules.
4. Run a small Java 17 project: intentionally introduce a style error, observe the quality gate fail, fix the source, and confirm it passes.
5. Choose `toolVersion`, `configDirectory`, `configProperties`, `maxErrors`, `maxWarnings`, `ignoreFailures`, and `showViolations`.
6. Enable HTML/XML/SARIF reports and understand Checkstyle version limitations.
7. Use `suppressions.xml` for approved exceptions, avoiding disabling all rules just to get a green build.
8. Apply Checkstyle across multiple Java modules and handle generated sources.
9. Diagnose XML/DTD errors, wrong paths, missing tool JARs, incompatible JDKs, code violations, or CI configuration issues.
10. Establish a quality gate roadmap: testable, minimal exceptions, with reports, and versioned alongside source code in Git.

The main examples use **Gradle Kotlin DSL**, **Java 17**, Checkstyle **10.24.0**, and a compatible Gradle Wrapper. Checkstyle 10.24.0 is an illustrative version, **not a claim that it is the latest release**. Do not use repo URLs or versions in documentation as an automatic security update source; verify against versions approved by your organization.

## 2. What Checkstyle is and is not

Checkstyle reads Java source code and evaluates it against **checks** enabled in XML. Each check can emit one or more **violations** with file, line, column, rule name, and severity.

Example rules:

- `AvoidStarImport`: disallows wildcard imports such as `import java.util.*;`.
- `LineLength`: limits line length.
- `NeedBraces`: requires braces in control-flow constructs supported by the rule.
- `MethodName`: validates method names against a regular expression.
- `FileTabCharacter`: checks for tab characters in source files.
- `JavadocMethod`: checks certain method documentation requirements.
- `EmptyBlock`: governs empty blocks based on declared criteria.

Rules are not automatically enabled merely by applying the Gradle plugin. **The contents of `checkstyle.xml` determine what is checked.** The plugin integrates execution and reporting into the build; the Checkstyle engine provides the checks.

### 2.1. Distinguishing the tools

| Tool | Primary Job | Should Not Be Expected To |
| --- | --- | --- |
| Java compiler (`javac`) | Checks syntax, types, Java APIs, and emits `.class` files | Enforce all organizational style conventions |
| Checkstyle | Checks Java source style/conventions against XML rules | Guarantee runtime correctness or catch every bug |
| JUnit | Runs test cases and assertions | Prove imports or variable names follow style standards |
| PMD | Analyzes code rules/anti-patterns per ruleset | Replace every Checkstyle rule |
| SpotBugs | Finds bug patterns, usually based on bytecode | Act as a Java formatter or style checker |
| Spotless or other formatter | Automatically formats according to configured rules | Always replace every semantic style rule of Checkstyle |
| JaCoCo | Collects and reports test coverage | Check source code naming conventions |

Checkstyle detects violations it is designed and **configured** to find; it does not guarantee an application has no vulnerabilities or logic errors. A class with compliant style can still throw a `NullPointerException`; a functionally correct class can still trigger `AvoidStarImport`.

### 2.2. Static analysis differs from auto-formatting

In most configurations, Checkstyle **reports violations** rather than **automatically modifying source files**. If running `./gradlew checkstyleMain` fails, you need to fix the code, update the reviewed configuration, or apply an appropriate formatter, then re-run. Do not rely on Checkstyle as a command to auto-format all Java files.

## 3. Gradle Checkstyle plugin and task graph

To apply in Kotlin DSL:

~~~kotlin
plugins {
    java
    checkstyle
}
~~~

Equivalent Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}
~~~

When the Java plugin is present, the Gradle Checkstyle plugin creates verification tasks per source set:

- **`checkstyleMain`**: checks Java sources belonging to the `main` source set; by Gradle plugin convention, depends on `classes`.
- **`checkstyleTest`**: checks Java sources belonging to the `test` source set; by convention, depends on `testClasses`.
- **`checkstyle<SourceSet>`**: adds a task for another source set managed by the plugin.
- **`check`**: lifecycle task aggregating verification, depending on the Checkstyle tasks provided by the plugin.
- **`build`**: lifecycle task depending on `check` and `assemble` when using the Base/Java plugin.

Since the Java plugin also attaches `test` to `check`, a simple Java project has this graph:

~~~text
:build
  |
  +-- :assemble
  |     |
  |     +-- :jar
  |
  +-- :check
        |
        +-- :test
        |
        +-- :checkstyleMain
        |
        +-- :checkstyleTest
~~~

The diagram shows **dependency relationships**, and does not guarantee `test` always runs before `checkstyleMain` or vice versa. Gradle can schedule independent branches differently. Required compile/resources tasks are also in the graph but omitted from the diagram.

**Key point:** `./gradlew checkstyleMain` checks `main` sources; it is not a replacement for `./gradlew test`. `./gradlew check` is the aggregation point for multiple verification tasks. `./gradlew assemble` creates artifacts and does not run Checkstyle by default.

### 3.1. Common commands

~~~bash
./gradlew checkstyleMain --console=plain
./gradlew checkstyleTest --console=plain
./gradlew check --console=plain
./gradlew build --console=plain
./gradlew build --dry-run --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat checkstyleMain --console=plain
.\gradlew.bat checkstyleTest --console=plain
.\gradlew.bat check --console=plain
.\gradlew.bat build --console=plain
.\gradlew.bat build --dry-run --console=plain
~~~

`--dry-run` shows which tasks are selected but **does not run task actions**: it cannot be treated as a passing Checkstyle scan. When a task is `UP-TO-DATE` or restored from the build cache, Gradle may skip launching the Checkstyle engine again because the previous result is still considered valid based on task inputs/outputs.

## 4. Complete Java 17 hands-on project

This sample includes a Java class with a wildcard import to trigger a violation, a compliant fix, and verification commands. It also includes a JUnit test so you can see `check` running multiple types of verification.

### 4.1. Directory structure

~~~text
gradle-checkstyle-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── config/
│   └── checkstyle/
│       └── checkstyle.xml
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           ├── Greeter.java
│   │           └── Main.java
│   └── test/
│       └── java/
│           └── demo/
│               └── GreeterTest.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Requirements: Java 17 available for Gradle toolchains, a valid Gradle Wrapper, and access to Maven Central (or an approved mirror) to download Checkstyle + JUnit. If you start from an empty folder, generate the Wrapper using your project's approved method before calling `./gradlew`.

### 4.2. settings.gradle.kts

~~~kotlin
rootProject.name = "gradle-checkstyle-demo"
~~~

### 4.3. Complete build.gradle.kts

~~~kotlin
import org.gradle.api.plugins.quality.Checkstyle

plugins {
    java
    checkstyle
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
    testImplementation(
        platform("org.junit:junit-bom:5.10.2")
    )
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

checkstyle {
    // Pin the Checkstyle version chosen for the lab.
    toolVersion = "10.24.0"

    // By default Gradle looks for config/checkstyle/checkstyle.xml
    // in the root project; set explicitly to make the source-of-truth clear.
    configDirectory.set(
        rootProject.layout.projectDirectory.dir("config/checkstyle")
    )

    // Allow zero style errors in the lab.
    maxErrors = 0

    // Warnings should also be reviewed in a separate policy section.
    // With the XML below, checks default to severity ERROR.
    showViolations = true
}

tasks.test {
    useJUnitPlatform()
}

tasks.withType<Checkstyle>().configureEach {
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
~~~

Explanation:

1. `java` creates Java source sets, compiler tasks, and `test`.
2. `checkstyle` creates Checkstyle tasks and wires them into the `check` lifecycle.
3. Gradle uses `toolVersion` to fetch the Checkstyle engine and its dependencies; **this is not the Gradle Wrapper version**.
4. `configDirectory` points to the folder containing XML policies. It also defines the `${config_loc}` variable so Checkstyle XML can reference suppression/auxiliary files.
5. `maxErrors=0` preserves fail-on-violation at ERROR severity. Do not disable the plugin's failure mechanism.
6. `showViolations=true` prints violations to the console; reports remain the place for full details.
7. `tasks.test { useJUnitPlatform() }` is for JUnit, separate from Checkstyle.
8. XML/HTML reports are for local review and CI uploads. They are **not** committed to Git like policy XML files.

The Checkstyle plugin does not require declaring `implementation("com.puppycrawl.tools:checkstyle:...")` in application dependencies. It manages its own **`checkstyle`** configuration containing the Checkstyle engine; `toolVersion` controls that engine. This is a build tool dependency, not a library packaged into the app.

### 4.4. config/checkstyle/checkstyle.xml

Create the XML file at the **exact path** `config/checkstyle/checkstyle.xml`:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <!-- Checker-level rule: checks line length. -->
    <module name="LineLength">
        <property name="max" value="120"/>
    </module>

    <!-- Java AST rules belong under TreeWalker. -->
    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
    </module>
</module>
~~~

This configuration is intentionally small for learning:

- `Checker` is the root module, coordinating file checks.
- `charset=UTF-8` tells Checkstyle how to decode Java sources. **This is separate from `JavaCompile.options.encoding`**, though they should match within a project.
- `LineLength` at the `Checker` level checks the character count of a line; the limit in this example is 120.
- `TreeWalker` traverses the Java AST, providing context for many checks, including `AvoidStarImport`.
- `AvoidStarImport` flags wildcard imports like `import java.util.*;`.

**Module hierarchy and placement matter.** Not every Checkstyle check can be placed under `TreeWalker`; some, like `LineLength`, belong directly under `Checker`. Placing a module under the wrong parent can cause Checkstyle to fail with a configuration error even though the Gradle script is completely valid.

The DTD in this document is Checkstyle's official public DTD. The Gradle Checkstyle plugin **disables external DTD loading by default for security reasons**. Standard DTDs recognized by Checkstyle are typically handled by a built-in mechanism; do not arbitrarily enable external DTD loading to work around an undiagnosed error.

### 4.5. src/main/java/demo/Greeter.java

~~~java
package demo;

import java.util.List;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(List<String> names) {
        return "Xin chào, " + String.join(" và ", names) + "!";
    }
}
~~~

In this state, the file uses no wildcard imports and no lines exceed 120 characters. This is valid Java source compliant with both rules.

### 4.6. src/main/java/demo/Main.java

~~~java
package demo;

import java.util.List;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
            Greeter.greet(List.of("Lan", "Minh"))
        );
    }
}
~~~

When compiled successfully, `demo.Main` prints:

~~~text
Xin chào, Lan và Minh!
~~~

### 4.7. src/test/java/demo/GreeterTest.java

~~~java
package demo;

import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreeterTest {
    @Test
    void greetsTwoPeople() {
        assertEquals(
            "Xin chào, Lan và Minh!",
            Greeter.greet(List.of("Lan", "Minh"))
        );
    }
}
~~~

The JUnit 5 test has a real assertion, and imports are declared explicitly. Because this is Java source in the `test` source set, `checkstyleTest` will scan it against the XML above.

### 4.8. Running checks on a clean build

Linux/macOS:

~~~bash
./gradlew clean check --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean check --console=plain
~~~

With a suitable repository/JDK, the expected result is **JUnit tests pass and zero Checkstyle violations** under the minimal XML. The `checkstyleMain`, `checkstyleTest`, and `test` tasks will be part of `check`'s graph.

**There is no single fixed Gradle stdout** because task info, Gradle warnings, and cache state vary across environments. Inspect reports and exit codes rather than copying an imagined log string.

To run the Java main class without the `application` plugin:

~~~bash
./gradlew classes --console=plain
java -cp build/classes/java/main demo.Main
~~~

PowerShell:

~~~powershell
.\gradlew.bat classes --console=plain
java -cp build\classes\java\main demo.Main
~~~

**Exact stdout from the Java application:**

~~~text
Xin chào, Lan và Minh!
~~~

To cross-check with plain Java 17, from the root directory:

~~~bash
mkdir -p out
javac -encoding UTF-8 -d out \
    src/main/java/demo/Greeter.java \
    src/main/java/demo/Main.java
java -cp out demo.Main
~~~

This only compiles the two production classes; running JUnit with plain `javac`/`java` also requires JUnit JARs and the launcher.

## 5. Intentionally introducing a Checkstyle violation

Keep the XML and all other files unchanged. In `src/main/java/demo/Main.java`, **replace exactly one line**:

~~~java
import java.util.List;
~~~

with:

~~~java
import java.util.*;
~~~

The Java compiler accepts wildcard imports, and `Main` still functions correctly. However, **Checkstyle rule `AvoidStarImport`** is enabled, so `checkstyleMain` will report a violation.

Run:

~~~bash
./gradlew checkstyleMain --console=plain
~~~

Expected outcome:

1. Java compilation `compileJava` may still succeed.
2. Checkstyle scans `Main.java`.
3. Rule `AvoidStarImport` detects the wildcard import.
4. The violation is written to XML/HTML reports and may appear on the console.
5. With `maxErrors=0` and `ignoreFailures` at its default `false`, **the `checkstyleMain` task fails**.
6. Running `./gradlew check` or `./gradlew build` also fails while the failing task is in the graph, since Checkstyle acts as a quality gate.

A diagnostic line may mention `AvoidStarImport`, the source path, and line number; **exact formatting depends on Checkstyle version, OS paths, and report backend**, so do not treat specific error text as guaranteed stdout.

Next, revert to:

~~~java
import java.util.List;
~~~

and run:

~~~bash
./gradlew checkstyleMain --console=plain
./gradlew check --console=plain
~~~

Once the source is saved properly, the check returns to passing.

### 5.1. Style violations differ from compilation errors

`import java.util.*;` can be **valid Java code** yet violate organizational style. Thus:

~~~text
compileJava       -> may PASS
checkstyleMain    -> FAILS due to AvoidStarImport
check             -> FAILS because it depends on checkstyleMain
build             -> FAILS because it depends on check
~~~

Because `checkstyleMain` depends on `classes`, the build may compile before checking style. If Java source **fails to compile**, the Checkstyle task might not execute because its compile prerequisite failed; that does not mean the XML rule missed a style error, only that the task never ran.

### 5.2. Testing a LineLength violation

In `Main.java`, you can write a source line exceeding 120 characters, such as a very long Java comment. `LineLength` reports a warning/error depending on the rule's severity and configuration.

To test in a controlled way, add a Java comment written on a **single real line** longer than the 120-character limit in the XML. After testing, wrap the line shorter to return to passing.

Do not stretch a string literal solely to reach 120 characters if it harms readability; the goal is to understand how the rule measures line length.

## 6. Checkstyle tasks and the `check`/`build` lifecycle

With the Java plugin, common tasks include:

| Command | Primary Result | Does it run unit tests? |
| --- | --- | --- |
| `./gradlew checkstyleMain` | Scans production Java sources | Not by default |
| `./gradlew checkstyleTest` | Scans test Java sources | Not by default (may compile tests) |
| `./gradlew check` | Runs Checkstyle and attached verification tasks, including `test` | Yes per Java plugin convention |
| `./gradlew build` | `assemble` and `check`, including quality gates | Yes per Java plugin convention |
| `./gradlew assemble` | Builds JARs/artifacts | Not by default |
| `./gradlew test` | JUnit Test task | Yes, but does not scan Checkstyle by default |
| `./gradlew check --continue` | Attempts other verifications independent of a failed task | Possibly; build still fails while violations remain |

`checkstyleMain` **does not require tests to pass** in order to analyze production code; however, the plugin adds a dependency on `classes`, so Gradle may have to compile the corresponding classes before scanning.

### 6.1. Why is `checkstyleTest` important?

Java test code is also maintained code in the repository. If you only run `checkstyleMain`, a wildcard import in `GreeterTest` **is not checked by `checkstyleMain`**. `checkstyleTest` is what scans test sources.

If the organization intentionally has different rules for tests (for example, allowing longer method names), define the scope or suppression explicitly. Do not accidentally drop all test sources from Checkstyle without realizing the quality gate has narrowed.

### 6.2. Additional source sets

The Gradle Checkstyle plugin creates tasks for Java source sets managed by the plugin. If you declare an `integrationTest` source set, `checkstyleIntegrationTest` may appear depending on source set configuration and Gradle version.

If a team wants to scan only specific source sets, the Gradle extension provides `sourceSets`. **Modifying Checkstyle's `sourceSets` can change the scope of `check`**, so document the policy and test the task graph.

## 7. Checkstyle configuration files and default paths

By default, the Gradle Checkstyle plugin looks for:

~~~text
<root-project>/config/checkstyle/checkstyle.xml
~~~

and related files can reside in the same directory:

~~~text
config/checkstyle/
├── checkstyle.xml
└── suppressions.xml
~~~

`configDirectory` holds the policy files and defaults relative to the **root project**. `config`/`configFile` specifies the main XML file. In newer Gradle versions, `config` as a `TextResource` can replace `configFile`, so prefer the DSL recommended in version-specific documentation.

### 7.1. Using a custom path

In `build.gradle.kts`:

~~~kotlin
checkstyle {
    toolVersion = "10.24.0"

    configDirectory.set(
        rootProject.layout.projectDirectory.dir("quality/checkstyle")
    )
}
~~~

With this snippet, the main file defaults to:

~~~text
quality/checkstyle/checkstyle.xml
~~~

This is an **alternative pattern** for `configDirectory` from the hands-on lab in section 4; do not use both paths simultaneously.

You can also load the XML config from another resource using `config` in a shared convention plugin; make sure Gradle tracks inputs and the Checkstyle runtime can see the file.

### 7.2. `configDirectory` and `${config_loc}`

Gradle provides the Checkstyle XML variable **`${config_loc}`** pointing to the configured directory. It is useful when the XML file needs to load `suppressions.xml` using a path that works consistently across Linux, Windows, and CI.

Never hard-code absolute paths like `C:\Users\...` or `/home/name/...` inside Checkstyle XML, as that will fail on other machines.

### 7.3. Why not just copy settings from the IDE?

An IDE may run its own Checkstyle plugin with a different version, classpath, and config file than Gradle. If the IDE gives different results than CI, compare:

- Gradle `toolVersion` vs. the IDE's Checkstyle engine version.
- The exact `checkstyle.xml` (not a built-in Google/Sun default).
- `configDirectory` and suppressions.
- The JDK running Checkstyle.
- Included/excluded source files and severity.
- Line endings/encoding.

**The Gradle build script + committed Checkstyle XML** should be the source-of-truth so CI can reproduce results.

## 8. Understanding common modules in Checkstyle XML

The XML is a **tree of modules**, not a flat list of flags. For example:

~~~text
Checker
├── LineLength
├── FileTabCharacter
├── SuppressionFilter
└── TreeWalker
    ├── AvoidStarImport
    ├── NeedBraces
    ├── MethodName
    └── EmptyBlock
~~~

When expanding a policy, add rules deliberately and check official documentation for each module's **supported parent**.

### 8.1. Example expanding to multiple rules

`config/checkstyle/checkstyle.xml` can be expanded as follows, replacing the entire minimal XML from section 4:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <module name="LineLength">
        <property name="max" value="120"/>
    </module>

    <module name="FileTabCharacter">
        <property name="eachLine" value="true"/>
    </module>

    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
        <module name="NeedBraces"/>
        <module name="MethodName"/>
    </module>
</module>
~~~

This is a basic rule set; it is **not equivalent** to full Google Java Style or Sun Checks. Rules like `NeedBraces` can cause legacy code to fail on `if (x) return;`. Add rules incrementally, review their impact, and provide guidelines so developers fix issues properly.

### 8.2. Rule severity

Checkstyle allows each rule to specify a severity, for example:

~~~xml
<module name="LineLength">
    <property name="max" value="120"/>
    <property name="severity" value="warning"/>
</module>
~~~

This is a **replacement XML snippet for the LineLength module**; do not insert two duplicate LineLength modules without a reason.

With `warning` severity, whether the build fails depends not only on `maxErrors` but also on **`maxWarnings`**. Gradle's default limit for warnings may not block the build; state the policy explicitly:

~~~kotlin
checkstyle {
    maxErrors = 0
    maxWarnings = 0
}
~~~

Here, if a real warning occurs, the Checkstyle task can also fail. If policy intends warnings to be tracked without blocking PRs yet, set an appropriate threshold and archive reports; do not claim `maxErrors=0` automatically blocks warning-severity findings.

### 8.3. More rules does not automatically mean better

A ruleset with hundreds of checks that the team does not understand can create noise, rampant exceptions, and eroded trust in CI. Prefer a small, high-value rule set—such as imports, naming, brace style, tabs, and line endings—and expand as the team has capacity to fix and review.

Do not assume `GoogleChecks` is a class where you can write any filename and Checkstyle downloads the entire style automatically. If adopting Google Java Style or Sun Checks, obtain the **official config XML matching your version** and manage its contents in Git for stable CI.

## 9. Checkstyle reports: Console, XML, HTML, and SARIF

Gradle Checkstyle tasks produce reports for developers and CI.

Typical paths in `gradle-checkstyle-demo`:

~~~text
build/reports/checkstyle/
├── main.xml
├── main.html
├── test.xml
└── test.html
~~~

Actual paths can change if `checkstyle.reportsDirectory` or per-task report destinations are customized. **HTML is for humans to open in a browser; XML is easy to parse automatically in CI.** If a task has no sources, its report might not appear; check the task outcome before guessing.

### 9.1. Enabling reports for all Checkstyle tasks

Kotlin DSL:

~~~kotlin
import org.gradle.api.plugins.quality.Checkstyle

tasks.withType<Checkstyle>().configureEach {
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
~~~

Even if an IDE plugin only reads XML, keep HTML enabled so developers can visually inspect violations when needed.

### 9.2. Customizing the output folder

The extension provides `reportsDirectory` in supported Gradle versions:

~~~kotlin
checkstyle {
    reportsDirectory.set(
        layout.buildDirectory.dir("quality-reports/checkstyle")
    )
}
~~~

This is an **alternative configuration** to the default reports directory; check your Gradle Wrapper since the `reportsDirectory` API can be incubating in some versions.

Do not write HTML/XML reports into source directories committed alongside code; keep them under `build/` and store CI artifacts per your retention policy.

### 9.3. SARIF reports

Checkstyle supports SARIF reports starting from Checkstyle **10.3.3** per Gradle docs. SARIF is useful when integrating static analysis with platforms supporting the **Static Analysis Results Interchange Format**.

Kotlin DSL:

~~~kotlin
tasks.withType<Checkstyle>().configureEach {
    reports {
        sarif.required.set(true)
    }
}
~~~

Use this example only when **both the Checkstyle engine version and Gradle plugin API** support it. With `toolVersion="10.24.0"` in the lab, the minimum requirement from Gradle docs is met. Do not assume every CI/Git service automatically imports SARIF files; a separate upload/publish step may require permissions and configuration.

### 9.4. Custom HTML stylesheet

The Gradle Checkstyle plugin also supports XSLT to customize HTML reports. This is an advanced need; only use it when the organization requires a custom report format and the stylesheet has been validated. A broken stylesheet can fail the reporting step even if the engine scanned sources successfully.

Keeping Gradle's default HTML/XSLT is usually simpler and easier to maintain.

### 9.5. Running Checkstyle with no visible stdout

A task can pass while printing minimal logs; that does not mean Checkstyle did nothing. Inspect:

~~~bash
./gradlew checkstyleMain --console=plain
~~~

and check the report/Gradle task outcome. When you need to verify a fresh run:

~~~bash
./gradlew checkstyleMain --rerun-tasks --console=plain
~~~

`--rerun-tasks` forces the selected tasks to run again instead of reusing UP-TO-DATE/cache state; **it does not modify Checkstyle XML or fix violations**.

## 10. Severity, `maxErrors`, `maxWarnings`, and `ignoreFailures`

At least two layers decide whether a violation fails the Gradle build:

1. **Checkstyle XML** decides which rules are enabled and each violation's severity.
2. **The Gradle Checkstyle plugin** decides acceptance thresholds and failure behavior via `maxErrors`, `maxWarnings`, and `ignoreFailures`.

| Setting | Effect |
| --- | --- |
| `maxErrors = 0` | Tolerates zero ERROR-severity violations before failing |
| `maxWarnings = 0` | Tolerates zero WARNING-severity violations before failing |
| `showViolations = true` | Displays violation details on the console |
| `isIgnoreFailures = false` | Keeps Checkstyle violations as build failures per policy |
| `isIgnoreFailures = true` | Allows the build to continue despite Checkstyle errors; usually unsuitable for mandatory quality gates |

In Gradle 9.x Checkstyle docs, `maxErrors` defaults to 0 while `maxWarnings` is unlimited by default. Thus **a WARNING-severity rule does not necessarily fail CI** unless you set `maxWarnings=0`.

### 10.1. Strict policy

Replacement Checkstyle extension snippet:

~~~kotlin
checkstyle {
    toolVersion = "10.24.0"
    maxErrors = 0
    maxWarnings = 0
    showViolations = true
    isIgnoreFailures = false
}
~~~

When using `isIgnoreFailures`, verify the property accessors for your Gradle Kotlin DSL/version; if there is no special reason, you can **leave it at its default `false`** to avoid API confusion. In Groovy DSL, the property is normally written `ignoreFailures = false`.

### 10.2. When is temporarily setting `ignoreFailures` appropriate?

It can be used when auditing legacy code to **collect reports** without blocking the entire build yet. However, this must be explicitly labeled as "audit mode" with a deadline, owner, and violation-reduction roadmap. Never leave `ignoreFailures=true` in release CI and claim the code meets style standards.

`ignoreFailures=true` does not mean Checkstyle passed: reports still contain violations. CI must inspect actual status/reports rather than just looking at `BUILD SUCCESSFUL`.

### 10.3. `maxWarnings` differs from compiler `-Werror`

Javac `-Werror` handles **compiler warnings** (deprecated APIs, unchecked conversions, etc.). Checkstyle `maxWarnings` handles **Checkstyle violations of severity WARNING**. Both tools may report on the same source file, but they have separate rule and reporting systems.

Do not put `-Werror` inside Gradle Checkstyle XML, and do not set `maxWarnings=0` expecting `javac` to halt on a generic compiler warning.

## 11. Suppressions: controlled exceptions

Some code may require exceptions: generated code, a method name dictated by an external interface, or a legacy file undergoing migration. Checkstyle supports **`SuppressionFilter`** and a `suppressions.xml` file to ignore violations within a defined scope.

**What to avoid:** turning suppressions into a way to disable rules across the entire source tree when only one specific spot is affected.

### 11.1. Adding `SuppressionFilter` to `checkstyle.xml`

This XML snippet must be placed **directly under `Checker`**:

~~~xml
<module name="SuppressionFilter">
    <property
        name="file"
        value="${config_loc}/suppressions.xml"/>
    <property name="optional" value="false"/>
</module>
~~~

`config_loc` is supplied by the Gradle plugin based on `configDirectory`. `optional=false` indicates the configuration must not silently tolerate a missing suppression file. Never hard-code paths tied to a personal machine.

### 11.2. Illustrative `suppressions.xml` file

**config/checkstyle/suppressions.xml**

~~~xml
<?xml version="1.0"?>
<!DOCTYPE suppressions PUBLIC
    "-//Checkstyle//DTD SuppressionFilter Configuration 1.2//EN"
    "https://checkstyle.org/dtds/suppressions_1_2.dtd">

<suppressions>
    <suppress
        checks="LineLength"
        files=".*[\\/]generated[\\/].*"/>
</suppressions>
~~~

This illustrative example suppresses `LineLength` only for paths containing a `generated` directory; it **does not suppress `AvoidStarImport` or all rules**. Regular expressions are evaluated by Checkstyle/Java; path separators and normalization can differ across OSes and Checkstyle versions, so **test on both Linux and Windows** before finalizing a suppression.

If generated sources are not in the Java source sets scanned by Checkstyle, the suppression above may have no effect because they are not in the scan to begin with.

### 11.3. Establish ownership for exceptions

Every exception should record:

- Business rationale or generator limitation.
- Specific file/rule to suppress.
- Responsible owner.
- Conditions or date for re-review.
- Tests/CI ensuring the rest of the codebase remains checked.

In larger teams, changes to `suppressions.xml` deserve the same rigorous code review as changes to XML rules, because they **alter quality requirements**, not just documentation.

### 11.4. Do not modify rules when the code just needs fixing

With `AvoidStarImport`, replacing `import java.util.*;` with explicit imports is usually very fast. Do not add a suppression simply because a developer wants to avoid a tiny edit. Reserve suppressions for unavoidable, well-justified exceptions.

## 12. `configProperties`: reusing parameterized XML

When multiple modules share the same Checkstyle XML but need a few controlled parameter variations, Gradle provides `configProperties` to pass variables into the Checkstyle config.

XML example:

~~~xml
<module name="LineLength">
    <property name="max" value="${lineLengthLimit}"/>
</module>
~~~

In Kotlin DSL:

~~~kotlin
checkstyle {
    configProperties = mapOf(
        "lineLengthLimit" to "120"
    )
}
~~~

These are **two replacement snippets for hard-coding `max="120"` in the lab**. If you use `${lineLengthLimit}` in XML and forget to declare the property in Gradle, Checkstyle can fail while loading the XML.

### 12.1. Do not accidentally overwrite `config_loc`

`config_loc` is a built-in variable declared by the plugin to support file paths in Checkstyle. If you define a property with the same name or replace `configProperties` in a way that drops built-in variables in your Gradle version, suppression paths may break.

Prefer letting Gradle manage `config_loc`; only define variables the organization actually needs. Once multiple source sets/modules are involved, verify the XML across both main and test Checkstyle tasks.

### 12.2. Do not use `configProperties` to embed secrets

Checkstyle config does not need tokens or passwords to check Java style. Any value in `configProperties` may appear in task inputs, logs, or error reports; never place internal credentials here.

## 13. Choosing a Checkstyle version compatible with your JDK

Checkstyle is a Java application and has its own **JDK requirement to run**. Project sources might target Java 8 or Java 17, while a newer Checkstyle engine version may require a newer JDK.

Per Gradle docs at the time of reference:

- Checkstyle **10.24.0** is a valid version for the lab, requiring JDK 11+.
- Checkstyle **13.0.0 and above** require JDK 21+.
- Other versions have their own compatibility matrices; consult Checkstyle documentation.

**Do not confuse the JDK running Checkstyle with the Java release target of the analyzed code.** A project with `options.release.set(17)` can run Checkstyle on JDK 21 when required by the Checkstyle version, without forcing production bytecode to become Java 21.

### 13.1. Configuring `javaLauncher` for Checkstyle tasks

Additional snippet when the organization needs the Checkstyle engine to run on a specific JDK:

~~~kotlin
import org.gradle.api.plugins.quality.Checkstyle

tasks.withType<Checkstyle>().configureEach {
    javaLauncher.set(
        javaToolchains.launcherFor {
            languageVersion.set(JavaLanguageVersion.of(17))
        }
    )
}
~~~

For Checkstyle 10.24.0, JDK 17 is suitable. If upgrading the engine to a version requiring JDK 21, choose a 21 launcher per compatibility docs and ensure CI has/provisions that JDK.

The Gradle Checkstyle plugin may select a Java version from the Gradle JVM or project toolchain by default; `javaLauncher` is useful when independent control is needed.

### 13.2. `toolVersion` is not the Gradle version

~~~kotlin
checkstyle {
    toolVersion = "10.24.0"
}
~~~

specifies the **Checkstyle engine** version, not the `gradle-wrapper.properties` distribution version, Java `sourceCompatibility`, JUnit version, or an app Maven dependency.

When upgrading `toolVersion`, some rule names, module properties, AST support, or message texts may change. Run `checkstyleMain` and `checkstyleTest`, review violation diffs, and verify JDK compatibility before merging.

### 13.3. Missing Checkstyle dependency

If a task fails to resolve `com.puppycrawl.tools:checkstyle`, the cause may be a blocked repository, missing Maven mirror, or a version without artifacts. Inspect Gradle plugin `repositories`, the `checkstyle` configuration, and network access—do not put it into the application's `implementation(...)`.

In locked-down repository environments, mirror the Checkstyle engine and its dependencies into an approved repository. Do not disable verification or fall back to insecure HTTP to bypass download failures.

## 14. Multi-project Java: sharing Checkstyle policy

A monorepo with multiple modules:

~~~text
root/
├── settings.gradle.kts
├── config/checkstyle/checkstyle.xml
├── core/build.gradle.kts
├── api/build.gradle.kts
└── app/build.gradle.kts
~~~

You can apply `java` and `checkstyle` to each Java subproject that needs checking and point them all to the **same config directory at the root**.

Example in each subproject's `build.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
    checkstyle
}

checkstyle {
    toolVersion = "10.24.0"
    configDirectory.set(
        rootProject.layout.projectDirectory.dir("config/checkstyle")
    )
}
~~~

**This snippet assumes** the root actually has `config/checkstyle/checkstyle.xml` and the project needs the corresponding Java plugin. If a subproject is only a BOM platform (`java-platform`) or a native project, do not apply Java/Checkstyle merely because it lives in the same repository.

### 14.1. Convention plugins are better than copy-pasting

With 10–50 subprojects, copying plugin/config blocks into every module easily causes version drift. Create a **convention plugin** in `build-logic` or `buildSrc` (matching your architecture) responsible for:

1. Applying Checkstyle to appropriate Java subprojects.
2. Pinning `toolVersion`.
3. Setting `configDirectory` to the shared path.
4. Configuring reports and quality-gate thresholds.
5. Managing rule additions and suppression reviews.
6. Providing uniform CI task selection.

Avoid writing a giant `subprojects { ... }` block at the root when the build architecture favors isolated/convention plugins; it can interfere with configuration cache/isolation in modern Gradle.

### 14.2. Project-qualified commands

~~~bash
./gradlew :core:checkstyleMain --console=plain
./gradlew :app:checkstyleTest --console=plain
./gradlew :app:check --console=plain
./gradlew build --console=plain
~~~

`./gradlew :app:check` only targets `:app`'s quality gate and prerequisites pulled into the graph; **it does not automatically mean `:core:checkstyleMain` is also scanned**. If CI requires every Java module to comply with style rules, select the proper module tasks or managed task aggregation/conventions.

### 14.3. Handling generated Java sources

`.java` files produced by annotation processors or code generators may have different styling than handwritten code. Checkstyle tasks use source sets by default, so whether generated sources are scanned depends on whether the generator registers them into a scanned source set or file tree.

Handle in this order:

1. Determine whether generated sources **are actually in Checkstyle's source inputs**.
2. If not, no suppression is needed.
3. If they are, prefer configuring generator output under `build/generated/...` and accurately excluding them from Checkstyle sources.
4. If suppression is unavoidable, restrict it to the specific path and rule, with a documented rationale.
5. Never exclude the entire production Java directory because of a few generated files.

## 15. CI: making Checkstyle a quality gate

A Java quality CI job can run:

~~~bash
set -e
./gradlew --version
./gradlew check --console=plain
~~~

With the Java plugin, `check` includes `test`, `checkstyleMain`, and `checkstyleTest` (along with verification tasks attached by other plugins). When Checkstyle violations exceed thresholds and `ignoreFailures` is not enabled, Gradle returns a non-zero exit code, failing CI.

### 15.1. Why not just run `assemble`?

~~~bash
./gradlew assemble
~~~

This creates the JAR, but by Java plugin convention **does not run Checkstyle**. If a job's purpose is to verify code quality, invoke `check` or `build`, not just `assemble`.

### 15.2. Uploading reports in CI

Report files such as:

~~~text
build/reports/checkstyle/main.html
build/reports/checkstyle/main.xml
build/reports/checkstyle/test.html
build/reports/checkstyle/test.xml
~~~

can be preserved as CI artifacts so reviewers can inspect violations after a job fails. On GitHub Actions, GitLab, or Jenkins, configure artifact upload accordingly; the Gradle Checkstyle plugin **does not automatically upload** reports to PR management systems.

**Do not publish HTML/XML containing internal source paths or module names publicly if organizational policy forbids it.** Artifact retention periods should also follow team guidelines.

### 15.3. Audit mode and enforced mode

For legacy codebases, you can split rollout into two phases:

1. **Audit:** run Checkstyle and archive reports to measure violations; optionally use `ignoreFailures` temporarily in a separate job with a milestone.
2. **Enforced:** once code and exceptions are cleaned up, keep `maxErrors=0`, control warnings, keep `ignoreFailures` off, and block PRs on new violations.

Large projects can roll out policies per module or start with a subset of rules before expanding. Avoid overly high violation thresholds that render rules meaningless.

### 15.4. Do not modify XML inside a CI job

A read-only verification job **should not** relax rules/suppressions or change thresholds to make a build succeed. Policy changes belong in reviewed PRs alongside any necessary source code changes.

### 15.5. `--continue` to collect multiple reports

~~~bash
./gradlew check --continue --console=plain
~~~

Gradle attempts to run other tasks that do not depend on the failed task. This is helpful for gathering `checkstyleMain`, `checkstyleTest`, and `test` reports in one pass, but **the build still fails** while violations or failing tests exist.

### 15.6. `-x checkstyleMain` bypasses the quality gate

~~~bash
./gradlew build -x checkstyleMain
~~~

This command excludes `checkstyleMain` from the task graph. It can be handy when debugging packaging, but **it is not a build that passed Checkstyle**. Do not keep it in release CI or claim "style passed" solely from `BUILD SUCCESSFUL`.

## 16. Checkstyle reports, caching, and task execution

Gradle can mark a Checkstyle task as:

- `UP-TO-DATE`: inputs/outputs remain valid.
- `FROM-CACHE`: results restored from the build cache when the task is cacheable and input keys match.
- `NO-SOURCE`: the source file tree contains no files to scan.
- `SKIPPED`: task skipped by a condition, disabled state, or special mode.
- `FAILED`: engine, configuration, or violation threshold caused the task to fail.

**Seeing no violations on the console** when a task is `UP-TO-DATE` does not mean code went unchecked; it may be reusing the output of a previous passing run. However, CI must ensure task source inputs, XML config, and classpath are tracked completely without unintended exclusions.

### 16.1. Why does editing XML cause the task to re-run?

Checkstyle XML is a **configuration input** to the Checkstyle task. When rules change, task outputs (violations/reports) can change; Gradle must re-evaluate. Do not modify XML inside `doFirst` or a task action if doing so prevents Gradle's input snapshotting from detecting the change.

### 16.2. Diagnosing with `--info`

~~~bash
./gradlew checkstyleMain --info --console=plain
~~~

Helps reveal why a task ran or was skipped, process/classpath details, or configuration issues. Logs may contain local paths or internal names; do not publish logs openly if they contain sensitive details.

### 16.3. Intentional re-runs

~~~bash
./gradlew checkstyleMain --rerun-tasks --console=plain
~~~

Forces task actions to re-execute instead of treating them as up-to-date; usually unnecessary for daily development builds, only used when investigating cache or configuration issues.

## 17. Common errors when setting up Checkstyle

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `checkstyleMain` does not exist | Plugin not applied or project lacks a Java source set | Apply `java` and `checkstyle` to the proper module |
| `checkstyle.xml` not found | Wrong file path or wrong `configDirectory` | Place correctly at root `config/checkstyle` |
| Checkstyle XML parse error | Invalid XML structure, DTD, or escaping | Check module tree and XML validator |
| Cannot initialize module `TreeWalker` | Rule placed under wrong parent or version lacks property | Check Checkstyle rules docs |
| Unknown property for module | Property changed or wrong module version | Pin version and update XML accordingly |
| External DTD load disabled | Config references non-standard DTD or remote resource | Use standard DTD/trusted resources; do not blindly enable external DTDs |
| `AvoidStarImport` flags import | Source contains `java.util.*` | Switch to explicit imports |
| `LineLength` keeps failing | Limit too low or very long lines | Wrap/update code; review rule/severity |
| Checkstyle runs on generated code | Generated files sit inside Checkstyle source set | Exclude accurately or add justified suppression |
| `suppressions.xml` not found | Wrong `${config_loc}` or different `configDirectory` | Verify file path and property |
| Suppression has no effect | Rule name or path regex does not match | Inspect XML report to verify `source`, file, and check name |
| Different results between IDE and CI | IDE engine/version/XML/JDK differs | Use Gradle build config as source-of-truth |
| Task fails while Java compiles | Style violation is not a compile error | Inspect Checkstyle report and fix code |
| `check` skips test Java sources | Missing plugin, wrong test source set, task excluded | Verify `checkstyleTest` in the graph |
| `build` succeeds despite warnings | `maxWarnings` gate not set or warnings out of scope | Consider `maxWarnings=0`; check XML severities |
| `build` succeeds despite errors | `ignoreFailures=true`, task disabled/excluded, project unscanned | Review DSL and task graph |
| Memory OOM during check | Insufficient Checkstyle worker heap | Configure `maxHeapSize` per resources |
| Unsupported class file / Java version | Checkstyle `toolVersion` incompatible with JDK or newer Java syntax | Choose compatible engine/JDK |
| Files scanned twice | Overlapping source sets or source collections | Inspect `sourceSets` and Checkstyle task inputs |
| Checkstyle report missing | Task `NO-SOURCE`, reports disabled, or custom path | Check outcomes and `reportsDirectory` |
| Task `UP-TO-DATE`, new errors unseen | Source/config edited at wrong path or cached | Verify paths and run `--rerun-tasks` |
| Checkstyle JAR resolution fails | Blocked repository, missing network/mirror | Fix repositories and version; do not put in app `implementation` |
| SARIF output missing | Engine too old or report not enabled | Check 10.3.3+ and `sarif.required` |
| Not running in multi-module | Applied Checkstyle only at root; modules lack plugin | Apply convention plugin to Java modules |
| Quality gate bypassed | CI runs `assemble` or `-x checkstyleMain` | Run `check`/`build` per policy |
| XML has unusual DTD | Risk of remote external DTD loading | Do not enable external DTD loading unless secured and reviewed |

## 18. Real-world troubleshooting scenarios

### 18.1. Violations caused by IDE auto-imports

An IDE may automatically collapse imports into `import java.util.*;` once import count crosses a threshold. With `AvoidStarImport` enabled in XML, the file compiles cleanly yet Checkstyle fails.

Resolution:

1. Use the Checkstyle XML in Git as source-of-truth.
2. Configure the IDE's import policy not to collapse into wildcard imports.
3. Replace wildcard imports with explicit imports.
4. Run `./gradlew checkstyleMain`.
5. If the team changes policy, update both XML and IDE templates **in the same PR**.

Do not disable the rule and let the IDE continue generating inconsistent code.

### 18.2. Team lowers `maxLineLength` from 120 to 100

The new configuration may produce many violations in existing code.

A sensible rollout:

1. Count violations per module.
2. Estimate fix effort and impact on generated code.
3. Define conventions for wrapping method calls, constructors, and string literals.
4. Migrate module by module or sprint by sprint.
5. For unfixable exceptions, add targeted suppressions with rationale.
6. Once code complies, set appropriate `maxErrors`/`maxWarnings`.
7. Run CI `check` across the entire enforced scope.

A "stricter rule" is only meaningful when the team can maintain it without repeatedly ignoring failures.

### 18.3. Auto-generated code has non-compliant names

Generated code generally should not be edited by hand because the generator will overwrite it. Before adding a suppression:

- Verify the file is actually generated and identify the tool generating it.
- Check whether the generator can be configured to follow the rules.
- Check whether generated outputs reside outside `src/main/java` and Checkstyle's source tree.
- If exclusion is unavoidable, restrict it strictly to the generated directory or specific checks, with rationale.
- Re-run tests/Checkstyle to verify production Java code is still scanned.

### 18.4. Build fails on CI but passes locally

Possible causes:

- Different Checkstyle engine version because `toolVersion` was not pinned.
- XML config or suppressions were not committed.
- Local Gradle task used cache while CI executed fresh.
- Checkstyle ran on a different JDK.
- CI scans different modules than local, or CI runs `check` instead of just `test`.
- Sources have different line endings or encoding.
- IDE only enables a subset of rules while Gradle runs the full suite.

Diagnose with `./gradlew --version`, `./gradlew checkstyleMain --info`, report files, and comparing committed configuration files. Do not use `ignoreFailures=true` as a first "fix".

## 19. Does Checkstyle need to build sources first?

Per the Gradle Checkstyle plugin, `checkstyleMain` depends on `classes` and `checkstyleTest` depends on `testClasses`. Therefore, Checkstyle analysis can require **compiling sources first**, even though many style rules only parse Java sources.

This is the **plugin's default task wiring**, not an indication that Checkstyle analyzes `.class` files instead of `.java` files. It still analyzes Java source code, while compiled outputs/classpath may be prerequisites in the Gradle task graph.

If compilation fails, Checkstyle might not run yet. Do not hack `dependsOn` or `classpath` to scan uncompilable code without understanding plugin internals; some checks require type context and the source set model.

### 19.1. If you only want fast style feedback

One approach is integrating Checkstyle in the IDE using the exact same XML as Gradle. As developers save files, the IDE warns early; `./gradlew check` then serves as the CI source-of-truth. Avoid IDE-only rules that Gradle CI does not enforce.

### 19.2. Can `JavaCompile` be bypassed?

The Gradle plugin wires Checkstyle to `classes`/`testClasses` by default to provide classpath support. Breaking that dependency manually can produce wrong reports or failing Checkstyle tasks. If you genuinely need source-only static scanning independent of compilation, consider an appropriate Checkstyle CLI/IDE integration with clear goals rather than altering the task graph with untested workarounds.

## 20. Proper workflow for upgrading Checkstyle versions

The Checkstyle engine changes APIs and checks across releases. When upgrading `toolVersion`, do not just bump a number; instead:

1. Read Checkstyle release notes.
2. Check the **JDK runtime requirement** of the new version.
3. Check Checkstyle XML for renamed/changed or deprecated modules and properties.
4. Run `checkstyleMain`, `checkstyleTest`, or `check`.
5. Review new violation counts and differences in severity/messages.
6. Fix code or adjust rules with justification.
7. Verify suppressions still match.
8. Review XML/HTML/SARIF reports if integrated with external systems.
9. Pin the new version in build policy or convention plugin.
10. Commit with review; do not manually force transitive Checkstyle dependencies.

**Do not infer the engine version from the Gradle Wrapper version.** The Gradle plugin only integrates Checkstyle; rules and AST behavior depend on Checkstyle's `toolVersion`.

### 20.1. Why pin `toolVersion`?

If Gradle's default Checkstyle version changes across Gradle releases and the team upgrades the Wrapper simultaneously, violation counts can shift even though `checkstyle.xml` stayed the same. Pinning `toolVersion` separates **intentional engine upgrades** from Gradle build engine updates.

### 20.2. Controlling XML rule versions

Rule and check names are not guaranteed stable forever. A Checkstyle XML from too new a version may use a property an older engine does not understand. Choose a **tested `toolVersion` + XML pair** rather than pulling the "latest" ruleset off the internet in CI.

## 21. Security when running Checkstyle

Checkstyle executes in a separate JVM/worker managed by Gradle. Beyond Java sources, the engine reads XML configs, suppressions, and classpath artifacts.

Practices to maintain:

- Use approved HTTPS repositories/mirrors.
- Control Checkstyle engine versions and dependencies.
- Do not enable `enableExternalDtdLoad` without a specific, reviewed requirement.
- Do not point Checkstyle config to untrusted remote URLs or files.
- Never put secrets into `configProperties`, custom rule properties, or diagnostic logs.
- If using third-party custom Checkstyle modules, vet their source and runtime permissions like build plugins.
- Do not share reports containing internal package/class/source paths publicly when policy forbids it.

### 21.1. DTDs and XML external entities

XML files can reference DTDs. The Checkstyle config in this lesson uses the standard Checkstyle DTD. Enabling **external DTD loading** expands the data sources the engine may read; Gradle disables it by default for security. If an XML/DTD error occurs, diagnose it specifically and prefer standard DTDs recognized by Checkstyle rather than enabling loading from arbitrary URLs.

### 21.2. Distinguishing a quality gate from a security gate

Checkstyle can flag wildcard imports or inconsistent naming; it **does not detect** dependency vulnerabilities, tampered JARs, SQL injection, or secrets committed to Git. Projects still need dependency verification, vulnerability scanning, tests, and code review.

## 22. Groovy DSL equivalent

If using `build.gradle`, minimal configuration:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

checkstyle {
    toolVersion = '10.24.0'
    configDirectory = rootProject.layout.projectDirectory.dir('config/checkstyle')
    maxErrors = 0
    showViolations = true
}

tasks.withType(Checkstyle).configureEach {
    reports {
        xml.required = true
        html.required = true
    }
}
~~~

This is the **Checkstyle-equivalent snippet**; if porting the full Java/JUnit lab to Groovy, also add dependencies and `tasks.test { useJUnitPlatform() }`.

Do not mix Kotlin DSL `plugins { checkstyle }` syntax with Groovy DSL in the same file without adjusting syntax.

### 22.1. Gradle Kotlin DSL and Groovy DSL share the same mechanics

Both DSLs apply the same `checkstyle` plugin, engine, and XML rules. Differences are primarily syntax for types/properties, not verification quality. `checkstyle.xml` can be shared across DSLs because it is a Checkstyle configuration, not a Gradle Kotlin script.

## 23. Self-check exercises

**Q1:** After applying the `checkstyle` plugin without creating `checkstyle.xml`, does `./gradlew check` automatically apply Google Java Style?

**Answer:** No. Gradle looks for a Checkstyle config file at the default path; it does not substitute full Google Java Style automatically. You must supply a valid configuration file.

**Q2:** What does `checkstyleMain` inspect?

**Answer:** Java sources of the `main` source set; by default the Checkstyle plugin connects this task to `classes` in the graph.

**Q3:** Does `checkstyleTest` execute JUnit assertions?

**Answer:** No. It checks the style of Java sources in the test source set; the `test` task runs JUnit tests.

**Q4:** Does `./gradlew check` include Checkstyle when a project applies both the Java and Checkstyle plugins?

**Answer:** Yes by convention; the plugin attaches Checkstyle tasks to the `check` lifecycle. Still, inspect the task graph/exclusions and actual task outcomes to verify real sources were scanned.

**Q5:** Is `./gradlew assemble` enough to claim Java code complies with Checkstyle?

**Answer:** No. `assemble` focuses on producing artifacts and does not run style analysis by default.

**Q6:** Checkstyle XML includes `AvoidStarImport`, and a file has `import java.util.*;`. Java compiles successfully yet Checkstyle fails. Is that a contradiction?

**Answer:** No. Wildcard imports are valid in Java syntax but prohibited by the style rule.

**Q7:** Does `maxErrors=0` fail on every WARNING-severity violation?

**Answer:** Not necessarily. Warnings have their own `maxWarnings` threshold; to block all warnings, consider `maxWarnings=0`.

**Q8:** Should `ignoreFailures=true` be enabled so CI reports green while code has violations?

**Answer:** No, if Checkstyle is a mandatory quality gate. It may be used temporarily in an audit mode with a roadmap, provided reports are reviewed and it is not misrepresented as passing style checks.

**Q9:** Why is `LineLength` placed under `Checker` while `AvoidStarImport` sits inside `TreeWalker`?

**Answer:** Checkstyle modules have parent constraints; `LineLength` is a file-oriented check, while `AvoidStarImport` is an AST-based check using `TreeWalker`.

**Q10:** Why add `${config_loc}/suppressions.xml`?

**Answer:** So Checkstyle locates the suppression file relative to Gradle's configured `configDirectory`, avoiding hard-coded personal machine paths.

**Q11:** Does `toolVersion="10.24.0"` dictate the Gradle Wrapper version or JDK source target?

**Answer:** No. It selects the Checkstyle engine; the runtime JDK must be compatible with Checkstyle, while the target Java source version is configured separately.

**Q12:** Where are Checkstyle reports usually located?

**Answer:** `build/reports/checkstyle/main.xml`, `main.html`, `test.xml`, and `test.html` under default settings; paths can be customized.

**Q13:** When are SARIF reports supported?

**Answer:** Checkstyle 10.3.3 and above per Gradle docs, provided `sarif.required` is enabled and supported by the Gradle plugin API.

**Q14:** In a multi-project build, does calling `:app:checkstyleMain` automatically scan `:core`?

**Answer:** No. `:app`'s task path targets the app's `main` source set and does not automatically scan `core` source sets. CI must select tasks for the relevant modules.

**Q15:** Is a `suppressions.xml` that excludes all of `src/main/java` a good way to "quickly clean up" legacy violations?

**Answer:** No. It removes the most important part of the quality gate; instead fix code/migrate on a schedule or use narrow, justified exceptions.

**Q16:** Why might the IDE report nothing while Gradle CI reports `AvoidStarImport`?

**Answer:** The IDE may use a different ruleset, engine, JDK, or scan scope, or lack Checkstyle enabled. Synchronize the IDE with the committed Gradle Checkstyle config.

**Q17:** Running `./gradlew checkstyleMain --rerun-tasks` fixes rule violations, right?

**Answer:** No. It re-runs the task without modifying Java sources or XML.

**Q18:** A generated Java file differs in style from developer-written code; how should it be handled?

**Answer:** Check whether the file is in Checkstyle's source inputs and prefer placing generator output in an appropriate location; if exclusion/suppression is required, scope it narrowly with an owner and review.

## 24. Implementation checklist for Java projects

1. Use the Gradle Wrapper and a project-supported JDK.
2. Apply `java`/`java-library` and `checkstyle` in the appropriate Java modules.
3. Pin the Checkstyle engine `toolVersion` per policy.
4. Create `config/checkstyle/checkstyle.xml`, committed and reviewed.
5. Maintain proper `Checker`/`TreeWalker` module hierarchy; select high-value rules.
6. Keep source and Checkstyle charsets consistent, e.g., UTF-8.
7. Run `checkstyleMain`, `checkstyleTest`, and `check`.
8. Enable XML/HTML reports, and SARIF if needed.
9. Configure `maxErrors` and `maxWarnings` thresholds; do not leave `ignoreFailures` enabled indefinitely.
10. Manage narrow, justified suppressions; minimize exceptions for generated code.
11. Use `configDirectory` + `${config_loc}` instead of personal machine paths.
12. For multi-project builds, use convention plugins/shared XML to standardize policy.
13. Keep `toolVersion`/XML/JDK consistent across local, IDE, and CI.
14. When upgrading Checkstyle, review compatibility and violation diffs.
15. Never disable external DTD protections or bypass quality gates merely to pass CI.
16. On build failure, read reports before tweaking flags/rules.
17. Do not confuse Checkstyle with `javac` warnings, JUnit tests, PMD, SpotBugs, or formatters.
18. Combine quality gates with tests, dependency security, and code reviews.

**Quick summary:**

~~~text
plugins { java; checkstyle }
            |
            v
config/checkstyle/checkstyle.xml
            |
            +-- Checker
            |    +-- LineLength
            |    +-- TreeWalker
            |         +-- AvoidStarImport
            |
            v
checkstyleMain + checkstyleTest
            |
            v
check  ->  build

Style violation: fix source or change policy via review.
Do not equate: compile PASS != Checkstyle PASS.
~~~

## 25. Official documentation

1. Gradle — The Checkstyle Plugin: https://docs.gradle.org/current/userguide/checkstyle_plugin.html
2. Gradle — CheckstyleExtension DSL: https://docs.gradle.org/current/dsl/org.gradle.api.plugins.quality.CheckstyleExtension.html
3. Gradle — Checkstyle Task DSL: https://docs.gradle.org/current/dsl/org.gradle.api.plugins.quality.Checkstyle.html
4. Gradle — Java Plugin: https://docs.gradle.org/current/userguide/java_plugin.html
5. Gradle — Base Plugin lifecycle tasks: https://docs.gradle.org/current/userguide/base_plugin.html
6. Gradle — Java Toolchains: https://docs.gradle.org/current/userguide/toolchains.html
7. Checkstyle — Getting Started: https://checkstyle.sourceforge.io/getting-started.html
8. Checkstyle — Configuration reference: https://checkstyle.sourceforge.io/config.html
9. Checkstyle — AvoidStarImport: https://checkstyle.sourceforge.io/checks/imports/avoidstarimport.html
10. Checkstyle — LineLength: https://checkstyle.sourceforge.io/checks/sizes/linelength.html
11. Checkstyle — SuppressionFilter: https://checkstyle.sourceforge.io/filters/suppressionfilter.html
12. Checkstyle — JDK compatibility: https://checkstyle.sourceforge.io/#Requirements

`current` links point to Gradle documentation published at the time of access, not necessarily the Wrapper version of every project. When applying in practice, verify your **Gradle Wrapper**, **Checkstyle `toolVersion`**, **JDK running Checkstyle**, the checks/properties in XML, and organizational conventions/CI. The minimal XML in this lesson is a reproducible starting point, not a complete enterprise ruleset.