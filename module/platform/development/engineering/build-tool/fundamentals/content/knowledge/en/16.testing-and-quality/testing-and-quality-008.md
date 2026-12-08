# Formatting Checks, Static Analysis, and Quality Gates

A Java project can compile cleanly yet still contain hard-to-read code, inconsistent naming conventions, latent bugs, or risks difficult to catch with ordinary unit tests. Consequently, build workflows often add formatting checks, static analysis, and **quality gates**. These steps help teams detect issues early, standardize source code norms, and decide when a change is eligible for integration or release.

These tools serve distinct purposes. Formatters automatically standardize source presentation; linters and static analyzers find suspicious code patterns or convention violations; tests verify runtime behavior; coverage measures how much code tests execute; and quality gates aggregate required conditions and can fail the build on violation. When properly configured, the terminal, IDE, and CI enforce the same policy, while reports help developers understand and fix each issue.

## 1. Check Layers in a Quality Pipeline

No single tool proves source code is completely defect-free. A quality workflow typically combines multiple layers, each catching a different class of problems.

| Check Layer | Goal | Example Tools/Techniques |
|---|---|---|
| Formatting | Standardize source code presentation | Spotless, google-java-format, IDE formatters |
| Style/lint | Enforce conventions and disallow undesirable patterns | Checkstyle, PMD |
| Static analysis | Detect latent bugs without running the application | SpotBugs, Error Prone, SonarQube analyzers |
| Compile checks | Verify sources satisfy compiler and configuration rules | `javac`, `-Xlint`, `-Werror` |
| Automated tests | Verify runtime behavior | JUnit, TestNG, integration tests |
| Coverage | Measure how much code tests execute | JaCoCo |
| Dependency/security checks | Detect risky dependencies or configurations | Dependency vulnerability scanners, dependency verification |
| Quality gate | Decide whether the build meets criteria to proceed | Gradle `check`, Maven `verify`, SonarQube Quality Gate, CI rules |

Some layers can run at multiple points. Formatters can run on file save; static analysis can run in the IDE or CI; quality gates are commonly enforced on pull requests and release pipelines.

```mermaid
flowchart TD
    A["Source code change"] --> B["Format check"]
    B --> C["Compile and compiler warnings"]
    C --> D["Static analysis"]
    D --> E["Unit / integration tests"]
    E --> F["Coverage and reports"]
    F --> G{"Quality gate passed?"}
    G -->|No| H["Return errors and reports to the team"]
    G -->|Yes| I["Allow integration / release per policy"]
```

This diagram shows a conceptual flow. Actual builds may run some steps in parallel or according to the task graph; what matters is that the final gate waits for all results required by policy.

## 2. Formatting: Standardizing Code Presentation

Formatting applies consistent rules for whitespace, indentation, braces, line breaks, imports, and code layout. The goal is reducing presentation differences across team members, keeping code reviews focused on logic, and avoiding repetitive debates over personal style.

For example, the two snippets below share identical behavior yet differ in appearance:

```java
public class PriceCalculator{public int total(int price,int quantity){return price*quantity;}}
```

```java
public class PriceCalculator {
    public int total(int price, int quantity) {
        return price * quantity;
    }
}
```

A formatter automatically brings code to a chosen presentation style. It does not prove algorithms are correct, replace testing, or necessarily detect logic bugs.

### 2.1. Formatter vs. Format Check

Two operations must be distinguished:

- **Format/apply:** modifies files to comply with rules.
- **Format check:** checks only whether files comply; if not, fails and requires the developer to reformat.

In development environments, developers can run the formatter to fix files automatically. In CI, check mode is normally used so the build does not modify the source tree itself. This prevents a pull request from passing the gate when code does not match the shared standard.

### 2.2. Choosing One Formatter and Pinning Its Version

A team should pick one standard formatter, such as `google-java-format` or configured Spotless rules. Pin the formatter version because newer versions can change line wrapping or how certain Java constructs are formatted. If different IDEs or machines use different versions, the same file can flip back and forth.

Store formatter configuration in the repository or shared build logic. IDEs can auto-format on save, provided they use the exact same formatter and version as the build.

### 2.3. `.editorconfig`

`.editorconfig` helps share common editor settings such as charset, line endings, indentation, and trailing whitespace.

Example:

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.java]
indent_style = space
indent_size = 4

[*.yml]
indent_style = space
indent_size = 2
```

Editors supporting EditorConfig apply these settings when opening or saving files. However, `.editorconfig` does not replace a formatter: it does not reformat full Java structures such as imports, wrapping, or brace placement.

### 2.4. Using Spotless in Gradle

Spotless provides tasks to apply and check formatting. Groovy DSL example:

```groovy
plugins {
    id 'java'
    id 'com.diffplug.spotless' version '6.25.0'
}

spotless {
    java {
        googleJavaFormat()
        removeUnusedImports()
    }
}

tasks.named('check') {
    dependsOn('spotlessCheck')
}
```

Main tasks:

```bash
# Format sources
./gradlew spotlessApply

# Check only, without modifying sources
./gradlew spotlessCheck

# Run verification steps wired into the check lifecycle
./gradlew check
```

This example uses illustrative plugin and formatter versions; choose versions tested by your team. `spotlessApply` modifies files in the working tree. `spotlessCheck` is the appropriate task for CI. Wiring `spotlessCheck` into `check` ensures a single standard project command covers the format gate.

In multi-module builds, decide whether the formatter is configured at the root project or in a convention plugin so every module follows the same rules. Avoid letting one module use Google Java Format while another uses a different formatter without a clear architectural reason.

### 2.5. Using Spotless in Maven

Spotless also provides a Maven plugin. Condensed configuration example:

```xml
<plugin>
    <groupId>com.diffplug.spotless</groupId>
    <artifactId>spotless-maven-plugin</artifactId>
    <version>2.43.0</version>
    <configuration>
        <java>
            <googleJavaFormat/>
            <removeUnusedImports/>
        </java>
    </configuration>
    <executions>
        <execution>
            <id>format-check</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Run:

```bash
# Apply formatting
./mvnw spotless:apply

# Check formatting
./mvnw spotless:check

# Run lifecycle up to verify, including bound executions
./mvnw verify
```

Goal names and exact configuration must match the pinned plugin version in the project. As with Gradle, use `apply` only to fix files during development; CI should run `check`.

## 3. Style Checking and Linting

Style checkers verify conventions a team wants to enforce across source code: class/method naming, imports, line length, modifiers, Javadoc, package structure, or forbidden code patterns. Some rules relate solely to readability; others prevent common errors.

Style checkers usually inspect source code or syntax trees. They do not necessarily understand the application's full runtime semantics.

### 3.1. Checkstyle

Checkstyle checks Java sources against a configured ruleset. Rules can cover:

- Naming conventions for classes, methods, fields, and constants.
- Unused imports or wildcard imports.
- Indentation, line length, and whitespace.
- Modifiers and declaration ordering.
- Javadoc and comments.
- Source structural conventions.

A Checkstyle config file can be stored at `config/checkstyle/checkstyle.xml`. Gradle example:

```groovy
plugins {
    id 'java'
    id 'checkstyle'
}

checkstyle {
    toolVersion = '10.17.0'
    configFile = rootProject.file('config/checkstyle/checkstyle.xml')
    ignoreFailures = false
    maxWarnings = 0
}
```

The Gradle Checkstyle plugin creates tasks analyzing source sets, typically `checkstyleMain` and `checkstyleTest`, along with corresponding report tasks. By convention, the plugin wires check tasks into the `check` lifecycle.

You can run individually:

```bash
./gradlew checkstyleMain
./gradlew checkstyleTest
./gradlew check
```

When `maxWarnings = 0` is set, exceeding the warning limit fails the task. `ignoreFailures = false` preserves failure behavior on violations per task configuration. When adopting Checkstyle on a legacy codebase, establish a baseline plan instead of enabling an overly strict ruleset where thousands of existing violations block every change.

### 3.2. Checkstyle in Maven

The Maven Checkstyle Plugin has a `check` goal to detect violations and can bind to the `verify` phase:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-checkstyle-plugin</artifactId>
    <version>3.6.0</version>
    <configuration>
        <configLocation>config/checkstyle/checkstyle.xml</configLocation>
        <failOnViolation>true</failOnViolation>
        <includeTestSourceDirectory>true</includeTestSourceDirectory>
    </configuration>
    <executions>
        <execution>
            <id>checkstyle-verify</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Run standalone check:

```bash
./mvnw checkstyle:check
```

Or run `./mvnw verify` to execute through the configured lifecycle. Config locations can be shared via a parent POM or a repository file. Ensure CI uses the exact same config file and plugin version as local builds.

### 3.3. PMD

PMD analyzes source code to detect problematic or quality-degrading patterns, such as:

- Unused variables or parameters.
- Unreachable conditional branches or dead code.
- Overly complex code blocks.
- Suspicious API usage or code idioms.
- Common logic pitfalls and convention violations.

PMD ships default rulesets and lets teams define custom rulesets. Do not enable every rule simply because it exists; select rules suited to your language version, frameworks, and project goals.

Gradle example:

```groovy
plugins {
    id 'java'
    id 'pmd'
}

pmd {
    toolVersion = '7.5.0'
    ruleSets = []
    ruleSetFiles = files('config/pmd/ruleset.xml')
    ignoreFailures = false
    consoleOutput = true
}

tasks.withType(Pmd).configureEach {
    reports {
        html.required = true
        xml.required = true
    }
}
```

The Gradle PMD plugin provides tasks such as `pmdMain` and `pmdTest`; the corresponding verification tasks are wired into the `check` lifecycle. HTML reports help developers read violations, while XML suits CI or result-collection systems.

Maven example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-pmd-plugin</artifactId>
    <version>3.26.0</version>
    <configuration>
        <failOnViolation>true</failOnViolation>
        <printFailingErrors>true</printFailingErrors>
    </configuration>
    <executions>
        <execution>
            <id>pmd-check</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

You can run `./mvnw pmd:check` or `./mvnw verify` according to configuration. PMD also generates reports; save CI reports even when the gate fails so developers see which rules were violated.

## 4. Static Analysis: Finding Latent Bugs Without Running the Application

Static analysis inspects source code, bytecode, or metadata to detect issues that neither the compiler nor tests are guaranteed to catch. Tools can spot potential null dereferences, unclosed resources, anomalous conditional logic, `equals`/`hashCode` flaws, improper exception handling, or dangerous APIs.

Results are reported as **findings** or **issues** with severity, file/line location, rule name, and description. Static analyzers are not infallible oracles: they can produce false positives (warnings that are not real bugs) and false negatives (missed real bugs).

### 4.1. SpotBugs

SpotBugs analyzes Java bytecode to find common bug patterns. Because it inspects compiled classes, compilation must complete beforehand. Categories SpotBugs can detect include:

- Potential null pointer dereferences.
- Mistakes in `equals`/`hashCode`.
- Unclosed resources or streams.
- Unsafe thread synchronization.
- Error-prone API usage.
- Certain serialization and security issues.

Gradle uses an external SpotBugs plugin. Illustrative configuration:

```groovy
plugins {
    id 'java'
    id 'com.github.spotbugs' version '6.0.26'
}

spotbugs {
    toolVersion = '4.8.6'
    ignoreFailures = false
    showStackTraces = true
}

tasks.withType(com.github.spotbugs.snom.SpotBugsTask).configureEach {
    reports {
        html.required = true
        xml.required = true
    }
}

tasks.named('check') {
    dependsOn('spotbugsMain')
}
```

Plugin and SpotBugs engine versions should be chosen for Gradle/JDK compatibility. Task names and report APIs can vary across plugin generations; check the documentation for the version in use before applying configuration. In projects with multiple source sets, consider adding tasks for tests or custom source sets if needed.

### 4.2. SpotBugs in Maven

Maven has a SpotBugs Plugin to analyze bytecode. The check goal can be bound to the `verify` lifecycle:

```xml
<plugin>
    <groupId>com.github.spotbugs</groupId>
    <artifactId>spotbugs-maven-plugin</artifactId>
    <version>4.8.6.6</version>
    <executions>
        <execution>
            <id>spotbugs-check</id>
            <phase>verify</phase>
            <goals>
                <goal>check</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <effort>Max</effort>
        <threshold>Medium</threshold>
    </configuration>
</plugin>
```

Version and threshold values in the example are illustrative. Consult plugin documentation to confirm appropriate thresholds and goals. Increasing `effort` can deepen analysis at higher runtime cost; lower thresholds generally surface more findings and may increase false positives.

### 4.3. Error Prone

Error Prone is an analyzer integrated into the Java compilation process, catching many programming errors at source/compile time such as incorrect string comparisons, misused APIs, or bug-prone constructs. It can cause the compiler to emit errors for patterns configured at matching severity levels.

Error Prone can be integrated via compatible compiler/plugin setups in Gradle or Maven. Because it hooks into the compiler, synchronize JDK, compiler arguments, and versions across local and CI environments. Do not add Error Prone to a project without confirming compatibility with your JDK and build tool.

### 4.4. SonarQube

SonarQube analyzes source code and aggregates issue types such as bugs, vulnerabilities, code smells, coverage, and duplication depending on language, plugins, and configuration. SonarQube Server can enforce a **Quality Gate** to decide whether an analysis passes.

Common gate conditions include:

- Zero new bugs at the selected severity level.
- Zero unresolved new vulnerabilities.
- Coverage on new code meets a minimum threshold.
- Duplication on new code stays below a threshold.
- Reliability/Security/Maintainability ratings meet requirements.

Do not rely solely on a single summary score. Understand which metric is failing the gate, whether issues are in new or legacy code, and how the organization defines quality profiles and quality gates.

## 5. Tests and Coverage in the Quality Picture

Static analysis checks structure and patterns without running the application. Tests execute code with concrete inputs to verify outcomes. Coverage measures how much code executed during tests; it does not directly measure assertion quality or defect-detection effectiveness.

### 5.1. Unit Tests and Integration Tests

Unit tests verify small units with controlled dependencies. Integration tests verify collaborating components, such as a repository with a database, an API with a message broker, or a module with an external service.

A quality gate may require:

- All unit tests pass.
- Essential integration tests run in CI.
- No skipped tests outside an approved list.
- Test reports saved for detailed inspection on failure.

Never use static analysis as a substitute for testing, nor treat high coverage as proof of zero bugs. The two approaches complement each other.

### 5.2. JaCoCo and Coverage Thresholds

JaCoCo measures coverage on Java bytecode. Common metrics include:

- Instruction coverage: ratio of executed bytecode instructions.
- Branch coverage: ratio of executed conditional branches.
- Line coverage: ratio of lines with executed bytecode.
- Method/class coverage: extent to which methods/classes were touched.

Gradle example:

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

jacoco {
    toolVersion = '0.8.12'
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

jacocoTestReport {
    reports {
        html.required = true
        xml.required = true
    }
}

jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}

tasks.named('check') {
    dependsOn(tasks.named('jacocoTestCoverageVerification'))
}
```

This example requires at least 80% line coverage across the default rule scope. Actual thresholds should reflect team baselines and goals. The coverage verification task needs execution data; if a project has multiple test tasks or source sets, configure reporting and verification for the appropriate scope. `jacocoTestReport` generates reports; `jacocoTestCoverageVerification` checks thresholds and can fail the build.

The Maven JaCoCo Plugin provides goals such as `prepare-agent`, `report`, and `check`. `prepare-agent` configures the agent for the test JVM; `report` creates reports; `check` evaluates coverage rules. Example rule configuration:

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.12</version>
    <executions>
        <execution>
            <goals>
                <goal>prepare-agent</goal>
            </goals>
        </execution>
        <execution>
            <id>report-and-check</id>
            <phase>verify</phase>
            <goals>
                <goal>report</goal>
                <goal>check</goal>
            </goals>
            <configuration>
                <rules>
                    <rule>
                        <element>BUNDLE</element>
                        <limits>
                            <limit>
                                <counter>LINE</counter>
                                <value>COVEREDRATIO</value>
                                <minimum>0.80</minimum>
                            </limit>
                        </limits>
                    </rule>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

In real projects, `report` and `check` can be split or configured in the plugin block matching the version in use. Run `./mvnw verify` to execute the lifecycle through the `verify` phase.

### 5.3. Why High Coverage Does Not Guarantee Good Tests

A test can execute 100% of code lines without checking any important outcomes. For instance, a test calls a method without asserting anything; the code runs, yet bugs remain undetected.

Use coverage as a signal to discover untested areas, combined with strong assertions, boundary cases, error paths, and integration behavior. Never write meaningless tests just to raise coverage percentages.

### 5.4. Setting Gates for New Code

Legacy codebases may have low coverage or many accumulated issues. Applying an overall threshold immediately can block every minor change due to unrelated historical problems. Many teams enforce quality gates focused on new code or require that new changes do not lower the baseline.

This allows quality to improve steadily pull request by pull request. Existing issues still need a remediation plan, yet they do not all have to be resolved before the team enforces gates on new changes.

## 6. What Is a Quality Gate?

A quality gate is a set of measurable conditions that determine whether a change or build meets quality standards. Gates can be enforced by build tasks, analysis plugins, quality servers, or CI policies.

A well-defined gate clearly answers:

- Which checks must run?
- What violation level fails the build?
- Does it apply to the entire codebase or only new code?
- Where are reports stored?
- Who can review or resolve findings?
- Are exceptions allowed, who approves them, and what is the expiration date?

Example pull request gate:

| Condition | Illustrative Standard | Result on Failure |
|---|---|---|
| Compile | Zero compile errors | Build fails |
| Formatting | No files diverge from formatter | Build fails, reformatting required |
| Checkstyle | No violations exceeding threshold | Build fails |
| Static analysis | Zero new blocker/critical bugs | Build fails or requires resolution |
| Unit tests | All required tests pass | Build fails |
| New code coverage | Line coverage meets team threshold | Build fails or requires approved exception |
| Dependency/security | No vulnerabilities above accepted severity | Blocks merge or release |

These thresholds are examples only. Each team must assess risk, application type, and check overhead to pick suitable standards.

### 6.1. Local Gates in Gradle

Gradle provides the `check` lifecycle task for verification. Plugins such as Java, Checkstyle, PMD, and JaCoCo provide their own tasks and wire them into `check`.

Example:

```groovy
tasks.named('check') {
    dependsOn('spotlessCheck')
    dependsOn('checkstyleMain')
    dependsOn('pmdMain')
    dependsOn('jacocoTestCoverageVerification')
}
```

If a plugin already wires a task into `check`, do not add duplicate dependencies. Inspect the task graph and exact task names for your plugins and versions. The command:

```bash
./gradlew check
```

becomes a single entry point for running verification steps.

### 6.2. Gates in the Maven Lifecycle

Maven's lifecycle includes phases such as `test`, `package`, `verify`, `install`, and `deploy`. Plugin goals can be bound to appropriate phases. For example, formatting checks, Checkstyle, PMD, SpotBugs, and coverage checks can be configured to run during `verify`.

```bash
./mvnw clean verify
```

This command runs phases prior to `verify` in the default lifecycle and executes the goals bound to them. A plugin merely declared without a suitable execution/goal may not run during lifecycle invocations; inspect the effective POM and logs to confirm.

### 6.3. SonarQube Quality Gate

SonarQube can aggregate scanner analyses and evaluate the Quality Gate on the server side. The scanner build can finish uploading analysis before the server finishes processing; the pipeline must wait for the gate result if policy requires that decision to block merges.

A project can use the Gradle SonarQube plugin or Maven Sonar scanner, then have CI wait for the quality gate status. Exact configuration depends on scanner version, SonarQube Server/Cloud, and the CI provider. Do not merely run the scanner and assume the gate was enforced; confirm the pipeline receives the pass/fail status and uses it to gate merges or releases.

## 7. Organizing Rules, Severities, and Thresholds

A tool can report large numbers of findings. If every finding is treated as a critical error, teams get overwhelmed and start ignoring reports. Policy should classify by impact and set sensible thresholds.

### 7.1. Severity

Tools use different severity systems, yet they often map to levels such as:

- **Blocker/Critical:** risks severe failure, security vulnerability, or system outage.
- **Major/High:** significant impact requiring prompt resolution.
- **Minor/Medium:** less severe quality, maintainability, or potential bug issues.
- **Info/Low:** recommendations or improvement notices.

Do not compare severity labels directly across two different tools. Read the rule definitions and impact in the context of your project.

### 7.2. Thresholds and Baselines

A baseline is an accepted quality state or analysis snapshot at a point in time. It helps teams distinguish preexisting issues from newly introduced ones.

Examples:

- Do not increase critical bugs relative to the baseline.
- Introduce zero new blocker issues.
- Coverage on new code is not below the threshold.
- Do not increase duplication beyond the limit.
- Zero new dependencies with vulnerabilities above the allowed level.

Gating on new code lets teams improve incrementally without halting progress over old technical debt. However, a baseline should not legitimize backlog issues forever; track trends and plan debt reduction.

### 7.3. Rule Profiles

A rule profile is the set of rules enabled for a project or group of projects. Profiles should be managed centrally and reviewed on change. Upgrading tool versions can introduce new rules or alter analysis outcomes; assess impact before rolling upgrades out broadly.

## 8. Suppressions and Exceptions

Not every finding is a true defect. Sometimes an analyzer does not understand an application invariant, or code must satisfy a specific API or framework constraint. When suppressing a finding, use narrow-scoped suppression and explain why.

### 8.1. Line- or Element-Level Suppression

Some tools support annotations or comment suppressions. Example with SpotBugs:

```java
@SuppressFBWarnings(
    value = "EI_EXPOSE_REP",
    justification = "The returned object is immutable."
)
public ImmutableValue value() {
    return value;
}
```

Annotations and rule names must match the active tool and version. Suppressions should include a justification so reviewers understand why the finding need not be fixed.

### 8.2. Do Not Disable a Rule Project-Wide Just to Silence One Warning

If an exception applies to a single location, avoid disabling the rule across an entire module or repository. Broad exceptions reduce detection of real bugs elsewhere.

### 8.3. Time-Bounded Suppression Management

For temporary issues, record an issue ID, owner, or review deadline. Suppressions should not persist indefinitely without reason. Once the underlying code is fixed, remove the suppression so the analyzer continues guarding that code.

## 9. Integrating Checks into Terminal, IDE, and CI

A quality policy is only useful when every environment enforces it consistently.

### 9.1. Terminal

Developers can run individual tasks during development:

```bash
# Format sources
./gradlew spotlessApply

# Check formatting and style
./gradlew spotlessCheck checkstyleMain pmdMain

# Run full verification
./gradlew check
```

With Maven:

```bash
# Apply formatter
./mvnw spotless:apply

# Run quality gate via lifecycle
./mvnw clean verify
```

Document the standard command in README/CONTRIBUTING so new contributors know what to run before opening a pull request.

### 9.2. IDE

IDEs can highlight Checkstyle, PMD, or Sonar issues directly in the editor when matching plugins are installed. Formatters can run on save. This provides early feedback, yet IDE results should not be treated as the sole evidence because IDE plugins may use different rule profiles or versions than CI.

To stay synchronized:

- Import repository configurations where IDE plugins support it.
- Use the same formatter and formatter version.
- Align Checkstyle/PMD or analyzer rule profiles.
- Use the Gradle/Maven Wrapper when running standard tasks.
- Confirm CI enforces mandatory pull request gates.

### 9.3. CI Pipeline

CI should check out clean sources, select the JDK/toolchain, run the Wrapper, and save reports. GitHub Actions example for Gradle:

```yaml
name: Quality checks

on:
  pull_request:
  push:
    branches: [ main ]

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Verify
        run: ./gradlew clean check

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: quality-reports
          path: |
            **/build/reports/**
            **/build/test-results/**
          if-no-files-found: ignore
```

The JDK version is illustrative; replace it with the version required by your project's Wrapper, plugins, and toolchain. `if: always()` ensures reports upload even when verification fails, provided the runner remains active and report files were generated.

With Maven, the verify step might look like:

```yaml
- name: Verify
  run: ./mvnw --batch-mode --no-transfer-progress clean verify
```

CI must preserve test reports, static analysis reports, and coverage reports so developers can diagnose failures. Displaying only a "build failed" line makes fixing issues harder.

### 9.4. Gates Must Block at the Right Point

A pull request quality gate must report status back to source control so branch protection can require that check to pass before merging. If a scanner uploads a report without the pipeline waiting for the gate result, a pull request could be merged while the server-side quality gate is failing.

For release pipelines, gates can require additional integration tests, security scans, or coverage checks. Separate fast gates for pull requests from deeper gates before release to balance feedback speed with assurance.

## 10. Execution Order and Integration into the Build Lifecycle

Quality steps need appropriate prerequisites:

- Format checks can run directly on source code without compilation.
- Checkstyle and PMD typically analyze sources, so they can run independently of compilation if plugins do not require bytecode output.
- SpotBugs requires compiled classes.
- Unit tests require compiled test classes and the runtime classpath.
- JaCoCo requires execution data from tests.
- Sonar analysis may require compiled output, test reports, and coverage reports depending on configuration.

The Gradle task graph and Maven lifecycle express this ordering. Do not wire every task to every other task. Use the `check`/`verify` lifecycle as the aggregation point and declare prerequisites strictly according to what each tool needs.

Example diagram:

```mermaid
flowchart TD
    A["Source code"] --> B["Spotless / Checkstyle / PMD"]
    A --> C["Compile"]
    C --> D["SpotBugs"]
    C --> E["Unit tests"]
    E --> F["JaCoCo report / verification"]
    B --> G["Verification gate"]
    D --> G
    F --> G
```

In real builds, independent tasks can run in parallel. Whenever a reporting task needs test results, declare output/prerequisite relationships so Gradle or Maven does not run reporting before data is ready.

## 11. Multi-Module Builds and Shared Quality Rules

In multi-module projects, there are two common ways to organize checks:

1. Each module applies plugins and rulesets individually while pulling configuration from a shared source.
2. Use a convention plugin or parent POM to apply rules across all modules.

Do not let each module choose its own formatter or rule versions. That allows a change to pass in one module yet fail in another purely due to differing policies.

### 11.1. Gradle Convention Plugins

Shared build logic can apply Java, Checkstyle, PMD, Spotless plugins, and task configurations. Modules simply apply the convention plugin instead of duplicating configuration blocks. This approach is especially helpful in monorepos.

### 11.2. Maven Parent POM

A parent POM can declare plugins in `pluginManagement` to centralize versions and configurations. For goals to actually run inside modules, declare the plugin in `<build><plugins>` or configure appropriate executions per the parent structure. `pluginManagement` manages defaults; by itself it does not always activate plugin goals.

### 11.3. Module Exceptions

A code-generation module, legacy module, or module with specialized APIs may need tailored rules. Scope exceptions to that module, document the reason, and avoid weakening repository-wide gates.

## 12. Reports and How to Read Findings

Reports turn analysis output into actionable work. A useful finding typically contains:

- Rule name and issue description.
- Severity or priority.
- File and line location.
- Relevant code snippet or data-flow path.
- Why the tool flagged it as an issue.
- Remediation guidance or rule documentation reference.

When reviewing a report, determine whether an item is a real bug, a style violation, a warning needing investigation, or a false positive. Never alter code purely to silence a report without understanding the rule. Conversely, never dismiss a finding simply because the application has not crashed yet; analyzers can catch paths not yet covered by tests.

### 12.1. Gradle Reports

Reports from Gradle plugins are typically saved under `build/reports/`, for example:

```text
build/reports/
├── checkstyle/
├── pmd/
├── spotbugs/
├── jacoco/
└── tests/
```

Exact paths depend on the plugins and tasks. XML test results typically reside under `build/test-results/`. When CI fails, save report directories as artifacts so they remain inspectable after the job ends.

### 12.2. Maven Reports

Maven plugins usually write reports under `target/`, such as `target/site/` or XML/HTML files inside `target/`. Exact paths depend on the plugin and goal. If a pipeline only collects `build/reports/**`, Maven reports will be missed; configure artifact uploads to cover `target/**` as needed.

### 12.3. Separating Tool Errors from Source Code Findings

A build can fail because an analyzer failed to start, lacked a compatible JDK, failed to download a plugin, or could not write report outputs. That is an infrastructure/tool configuration failure, distinct from an analyzer running cleanly and reporting violations. Read logs to identify which stage failed.

## 13. Managing False Positives and Quality Debt

Static analysis can report findings that do not apply to a given piece of code. Handle them responsibly:

1. Read the rule and understand the path or condition that triggered the finding.
2. Inspect the code and actual invariants.
3. If it is a real bug, fix the root cause and add appropriate tests.
4. If it is a false positive, apply a narrow suppression with a justification.
5. If a rule does not fit the project, adjust the profile after reviewing the impact.
6. Track suppression counts and aged issues to avoid accumulating quality debt.

Do not disable an entire analyzer when one rule generates noisy warnings. You can temporarily lower severity or adopt a baseline during a transition period, while setting clear targets and deadlines to tighten controls back up.

## 14. Optimizing Speed While Keeping Gates Reliable

Running many analyzers can slow down builds, especially in monorepos. Ways to optimize:

- Run formatting/style checks on changed files in pre-commit hooks or the IDE for fast feedback.
- Use incremental builds and caching when tasks declare inputs/outputs properly.
- Separate fast pull-request tests from deeper integration suites on dedicated pipelines.
- Run independent analyzers in parallel where the build tool supports it.
- Analyze only affected modules when accurate dependency detection is in place.
- Pin tool and plugin versions so caches and results remain stable.
- Save reports and logs to avoid rerunning solely to discover root causes.

Never drop a mandatory gate solely to shorten build times without evaluating risk. If an analyzer is too slow, measure per-task timings and explore scoping, caching, or scheduling adjustments while preserving required merge and release conditions.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| Formatters prove code is correct | Formatters standardize layout only; they do not check logic |
| Checkstyle, PMD, and SpotBugs do the same thing | They use different techniques and rulesets; SpotBugs primarily analyzes bytecode |
| Static analysis replaces unit tests | Static analysis and tests catch different classes of problems |
| 100% coverage means zero bugs | Coverage measures executed code, not assertion quality |
| Declaring a plugin means it runs automatically | Appropriate tasks/goals and lifecycle bindings are still required |
| Having a report means the gate blocked the merge | CI/branch protection must receive and require the pass/fail status |
| Disabling warnings solves the problem | It can mask real defects and diminish the analyzer's value |
| Running gates locally is sufficient | CI must rerun on a clean environment to guarantee consistency |
| One coverage threshold fits every module | Reasonable levels depend on code type, baseline, and risk |

## 16. Example of a Practical Quality Policy

Suppose a team develops a Java service with Gradle. The team agrees on:

- Spotless uses Google Java Format and is checked in `check`.
- Checkstyle applies a shared ruleset to main and test sources.
- PMD runs with a team-curated ruleset.
- SpotBugs analyzes bytecode after compilation.
- Unit tests must pass.
- JaCoCo enforces a minimum line coverage threshold across the agreed scope.
- CI saves HTML/XML reports even when gates fail.
- Pull requests cannot merge until required quality checks pass.

A development workflow might look like:

```mermaid
flowchart TD
    A["Developer edits code"] --> B["IDE formatting / quick lint"]
    B --> C["Run ./gradlew check"]
    C --> D{"Local gate passed?"}
    D -->|No| E["Fix code and rerun"]
    E --> C
    D -->|Yes| F["Open Pull Request"]
    F --> G["CI runs clean check"]
    G --> H{"Required checks passed?"}
    H -->|No| I["Read reports, fix findings"]
    I --> F
    H -->|Yes| J["Review and merge per policy"]
```

CI is the final source of truth for gate status because it runs on a clean checkout and managed environment. Local checks give fast feedback, yet do not replace required checks.

## 17. Project Quality Operations Checklist

When establishing or updating quality gates, verify:

- Which formatter is standard and which version is pinned?
- Does `.editorconfig` standardize charset, line endings, and indentation?
- Which rulesets do Checkstyle/PMD/SpotBugs use, and who owns the configs?
- Are plugins wired properly into `check` or `verify`?
- Are test and coverage reports generated and retained?
- Do gate thresholds apply to all code or only new code?
- Which severities are allowed and which block the build?
- Do suppressions include justifications and narrow scope?
- Do the IDE, terminal, and CI use the same Wrapper, JDK, and configs?
- Does branch protection require the right CI status checks?
- When a gate fails, can developers access the reports?
- Is there a process to upgrade analyzer versions and review rule changes?

Formatting, static analysis, testing, and quality gates each address a different dimension of software quality. Formatters create consistent presentation; Checkstyle and PMD enforce conventions and code patterns; SpotBugs or SonarQube uncover deeper latent defects; tests verify runtime behavior; and coverage reveals unexecuted code paths. Quality gates combine these outcomes into controllable conditions in the build and CI. When rules, thresholds, tool versions, and reports are managed explicitly, teams catch issues early, review effectively, and maintain steady quality across every change.
