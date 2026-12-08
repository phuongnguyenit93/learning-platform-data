# Managing Shared Configuration, Baselines, and Justified Exceptions in Gradle Code Quality

## 1. Goals and context

In a small Java project, each module can define a few code quality rules on its own. Once a codebase grows to dozens of subprojects, letting each one use **different tool versions, rulesets, strictness levels, and exception lists** creates several problems:

- Module A uses Checkstyle 10.x while module B uses another version, so the same Java file gets evaluated differently.
- One team accidentally enables `ignoreFailures = true` to get a green build, leaving CI unable to block new defects.
- A new ruleset uncovers thousands of pre-existing violations; enabling failures globally immediately prevents gradual upgrades.
- A suppression is added without rationale or an owner and remains forever.
- PRs improving code in new modules face strict checks, while risky legacy code receives overly broad exemptions.
- A rule gets disabled across the entire repository just because one legacy package isn't ready to be fixed.

Solving this requires combining three governance layers:

1. **Shared configuration**: a single source of truth for tool versions, rules, Gradle tasks, reports, and CI policies.
2. **Baseline**: a snapshot or inventory of **pre-existing violations temporarily accepted** when the policy is introduced, ensuring technical debt does not grow further.
3. **Documented exceptions**: suppressions/exclusions with **narrow scope, rationale, owner, ticket, and review/removal criteria**, rather than disabling checks indefinitely.

This lesson belongs to the **Code Quality** topic of Build Tool Gradle. Examples use **Groovy DSL**, Java 17, core plugins `java`, `checkstyle`, `pmd`, and Gradle Wrapper commands. The main hands-on section is a **runnable Java 17 project** with Checkstyle: one legacy file intentionally violating `AvoidStarImport`, a suppression targeting solely that file/rule, and a JUnit Jupiter test. Convention plugin and PMD examples are clearly marked as **multi-project extension patterns**, not mandatory pieces of the demo project.

After this lesson, you will know how to manage a consistent ruleset across modules, create and shrink a baseline, review exceptions, operate CI to block new defects, and distinguish organizational baselines from each tool's actual technical capabilities.

## 2. Code quality tools in Gradle

| Tool | Purpose | Gradle Integration | Common Misconceptions |
| --- | --- | --- | --- |
| **Checkstyle** | Checks Java coding conventions, imports, formatting/syntax rules | Core plugin `id 'checkstyle'` | Does not replace the Java compiler or tests |
| **PMD** | Detects code smells, error-prone patterns, maintainability issues | Core plugin `id 'pmd'` | Does not automatically catch all runtime bugs |
| **SpotBugs** | Analyzes bytecode for bug patterns | Community plugin `com.github.spotbugs` with pinned version | Not a core Gradle plugin; requires dedicated setup |
| **JaCoCo** | Collects code coverage from test executions | Core plugin `id 'jacoco'` | High coverage does not prove logic is correct |
| **SonarQube/SonarCloud** | Aggregates metrics and quality gates, with a new-code concept | External plugin/service | Server quality gate is not identical to the `check` task |
| **JUnit Jupiter** | Verifies behavior via automated tests | Java `test` task + JUnit dependencies | Passing tests do not prove coding style compliance |

A typical code-quality pipeline looks like:

~~~text
Java source changes
       |
       +-- Java compiler -----------------> compileJava
       |
       +-- Checkstyle --------------------> checkstyleMain
       |
       +-- PMD ---------------------------> pmdMain
       |
       +-- Tests -------------------------> test
       |
       +-- Optional coverage/security ----> tool-specific tasks
                                                |
                                                v
                                        CI quality decision
                                                |
                             +------------------+------------------+
                             |                                     |
                        Gate passes                         Gate fails
                             |                                     |
                        Merge eligible                 Fix / explain exception
~~~

The diagram illustrates **conceptual** steps and does not claim every plugin is applied automatically or all tasks run in parallel. Per Gradle's Java plugin, `check` is the lifecycle task aggregating verification; Checkstyle/PMD core plugins attach their tasks to `check` when applied. For SpotBugs or external services, check how each specific plugin wires into the task graph.

### 2.1. Which tasks do Checkstyle and PMD provide?

When applying `java`, `checkstyle`, and `pmd`:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
}
~~~

the following tasks typically exist:

| Task | Scope | Relationship |
| --- | --- | --- |
| `checkstyleMain` | Java sources in `main` | Registered by Checkstyle plugin and wired to `check` |
| `checkstyleTest` | Java sources in `test` | Same |
| `pmdMain` | Java sources in `main` | Registered by PMD plugin and wired to `check` |
| `pmdTest` | Java sources in `test` | Same |
| `test` | Runs unit tests | Wired to `check` by Java plugin |
| `check` | Verification lifecycle | Invokes checks wired into the graph |
| `build` | `assemble` + `check` | Build normally includes both packaging and verification |

Per the Java plugin, Checkstyle's `checkstyleMain` depends on `classes` and `checkstyleTest` depends on `testClasses`. PMD tasks follow their own model; never assume identical wiring across every version. Inspect `./gradlew check --dry-run` in your actual build.

**There is no unified core Gradle `baseline` task shared across all tools.** Checkstyle uses suppression XML; PMD uses rulesets and its own suppression/exclusion mechanisms; SpotBugs uses exclude filters; other platforms provide snapshots, issue histories, or new-code baselines. Identify the exact tool and version before designing a baseline.

## 3. What does shared configuration include?

A **quality policy** can be broken down as follows:

| Layer | Data to Standardize | Where Stored |
| --- | --- | --- |
| Tools | Checkstyle/PMD/SpotBugs/plugin versions | Convention plugin or Gradle build configuration |
| Rulesets | Enabled rules, severities, thresholds | `config/checkstyle/checkstyle.xml`, `config/pmd/ruleset.xml` |
| Task wiring | Scanned source sets, report formats, failure policy | Convention plugin or shared Gradle logic |
| Exceptions | Exempted file/rule, rationale, owner, issue, review period | `suppressions.xml` or tool-specific config |
| Baseline | Inventory of legacy findings and snapshots, counts per rule/module | Reviewed governance file or issue tracker |
| CI | Execution commands, failure conditions, diff review | CI workflow in Git |
| Review | Who has approval authority for policy and suppression changes | `CODEOWNERS`/pull request policy |

**Principle:** code and quality configuration must be versioned together in Git. When a PR changes a rule, everyone should see the rule diff and its impact across modules in the same review. Never rely on a personal path on a developer's machine as CI's default ruleset source.

### 3.1. Pin both tool versions and rulesets

Checkstyle/PMD can alter default rules or detection behavior across releases. If tool versions drift independently of code and rules, the same commit can pass today and fail tomorrow after CI upgrades the tool.

Groovy DSL example:

~~~groovy
checkstyle {
    toolVersion = '10.24.0'
}

pmd {
    toolVersion = '7.16.0'
}
~~~

This is an **extension snippet** requiring both plugins to be applied. Both versions are **deliberately chosen examples** compatible with Java 17, not claims that they are always the latest releases.

Check three things separately in tool-upgrade PRs:

1. What changed in the tool/plugin version?
2. Did rule IDs, messages, or engine behavior change?
3. Which new findings are caused by the **newer tool** rather than **new code**?

Do not blame code authors for every new finding if the policy itself changed. Equally, do not rubber-stamp new findings without reviewing their risk.

### 3.2. Failure rules must be explicit

In Checkstyle, `ignoreFailures = false` prevents silently ignoring violations. Use `maxErrors`/`maxWarnings` to set reporting-level thresholds. Never set `ignoreFailures = true` build-wide merely to baseline a handful of legacy errors.

PMD also has `ignoreFailures`. With multiple tools, understand that **each plugin has its own failure policy**; configuring Checkstyle strictly does not force PMD or test coverage to obey the same behavior.

Baselines are designed to manage **legacy quality debt**, not to turn off detection and reporting in new code.

## 4. Sharing rule files across multiple modules

A Java monorepo can be structured as:

~~~text
quality-monorepo/
├── settings.gradle
├── build.gradle
├── config/
│   ├── checkstyle/
│   │   ├── checkstyle.xml
│   │   └── suppressions.xml
│   └── pmd/
│       └── ruleset.xml
├── build-logic/
│   ├── build.gradle
│   └── src/main/groovy/
│       └── company.java-quality.gradle
├── app/
│   └── build.gradle
└── library/
    └── build.gradle
~~~

Rule files live as **a single copy at the repository root**. A shared convention plugin declares plugin versions, ruleset locations, and task policies, and each Java module simply applies that convention plugin.

For Checkstyle, `configDirectory` can point to the root:

~~~groovy
checkstyle {
    toolVersion = '10.24.0'
    configDirectory = rootProject.layout.projectDirectory.dir('config/checkstyle')
    ignoreFailures = false
}
~~~

Gradle's Checkstyle plugin uses `checkstyle.xml` inside `configDirectory` by convention while exposing `config_loc` so the XML file can find `suppressions.xml` in the same directory. This guarantees `:app` and `:library` enforce the **exact same ruleset and suppression policy**, independent of each module's working directory.

For PMD, a corresponding configuration snippet:

~~~groovy
pmd {
    toolVersion = '7.16.0'
    consoleOutput = true
    ignoreFailures = false
    ruleSets = []
    ruleSetFiles = files(rootProject.file('config/pmd/ruleset.xml'))
}
~~~

This snippet applies **when the `pmd` plugin is already applied**. `ruleSets = []` clears default built-in rulesets when using only a custom ruleset; `ruleSetFiles` points to the version-controlled ruleset file. Do not paste this into a project lacking `config/pmd/ruleset.xml`.

### 4.1. Example custom PMD ruleset

A minimal PMD ruleset file (PMD 7.x template):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<ruleset name="Team Java rules"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0">
    <description>Common error-prone rules approved by the team.</description>
    <rule ref="category/java/errorprone.xml/EmptyCatchBlock"/>
</ruleset>
~~~

Running PMD with this ruleset checks for empty `catch` blocks in Java sources. Additional PMD rules can be added after testing on the codebase, assessing noise, and deciding scope. Never assume Checkstyle XML and PMD XML share a schema: both are XML, yet they belong to **two distinct rule systems**.

### 4.2. Prefer convention plugins over copy-pasting blocks into every module

Copying `checkstyle { }`/`pmd { }` blocks into 30 `build.gradle` files causes drift: one module misses a rule, another changes a version, another enables `ignoreFailures`. A **convention plugin** packages shared settings under one plugin ID applied by each Java project.

In Gradle, you can use an included build `build-logic` with precompiled script plugins. **Illustrative multi-project architecture** (not the runnable single-project demo in section 8):

Root `settings.gradle`:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'quality-monorepo'
include 'app', 'library'
~~~

`build-logic/build.gradle`:

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
}
~~~

`build-logic/src/main/groovy/company.java-quality.gradle`:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
}

checkstyle {
    toolVersion = '10.24.0'
    configDirectory = rootProject.layout.projectDirectory.dir('config/checkstyle')
    ignoreFailures = false
}

pmd {
    toolVersion = '7.16.0'
    consoleOutput = true
    ruleSets = []
    ruleSetFiles = files(rootProject.file('config/pmd/ruleset.xml'))
    ignoreFailures = false
}

tasks.withType(Checkstyle).configureEach {
    reports {
        xml.required = true
        html.required = true
    }
}
~~~

`app/build.gradle`:

~~~groovy
plugins {
    id 'company.java-quality'
}

dependencies {
    implementation project(':library')
}
~~~

`library/build.gradle`:

~~~groovy
plugins {
    id 'company.java-quality'
}
~~~

**Limitations of this example:** this is a convention plugin skeleton. To run as a real monorepo, you must create valid `app`/`library` modules, real PMD/Checkstyle files, required settings, Java sources, and test configuration. This section illustrates **where policy lives** and **how it is applied**, not standalone runnable snippets lacking accompanying directories/files.

Note when extracting a convention plugin into an included build: `rootProject` inside a script plugin applied to a project in the **main build** refers to that main build's root. If the convention plugin is shared across multiple separate builds, each build must supply rulesets at the expected path/convention; never hard-code an author's machine path.

### 4.3. When to avoid `subprojects { }` at the root

A quick shorthand:

~~~groovy
subprojects {
    apply plugin: 'checkstyle'
}
~~~

is not always wrong, yet **cross-project configuration** makes build logic harder to modularize and aligns poorly with isolated projects, configuration cache, and large builds. For Java modules sharing a uniform policy, convention plugins offer clearer ownership, easier testing, and opt-in application per module.

If one module contains generated Java sources or third-party code, it need not enforce the exact same rules as internal handwritten sources; document such exceptions inside the policy/convention plugin instead of silently disabling all quality checks.

## 5. What is a baseline and why is there no universal baseline flag?

A **baseline** is the **set of issues already present before enabling or tightening a policy**, recorded in a controlled way so the team can:

- Block **new violations** starting today.
- Keep building while legacy code holds triaged violations.
- Maintain visibility of legacy quality debt instead of hiding it.
- Shrink exception count and scope sprint by sprint.
- Transition gradually to strict repository-wide enforcement.

However, different tools provide different capabilities:

| Tool | Does Gradle provide a unified baseline file out of the box? | Possible Implementations |
| --- | --- | --- |
| Checkstyle | **No** universal Gradle-provided baseline | Snapshotted XML reports and scoped suppression XML |
| PMD | **No** shared Gradle `--baseline` flag | Snapshotted reports, rule exclusions, or PMD-specific suppressions; optional delta-comparison job |
| SpotBugs | Different mechanism from Checkstyle | Exclude filters and plugin-specific reports |
| SonarQube/SonarCloud | Service provides a new-code period/gate concept | Configured on the server per project/branch |
| JaCoCo | Coverage metrics differ from violation lists | Justified thresholds or incremental targets; verification task must be wired |

Do not present `--baseline` or `baselineFile` as a universal API shared across `checkstyle` and `pmd` core Gradle plugins. Always check the documentation for the exact tool before relying on a baseline feature.

### 5.1. Workflow for creating an initial baseline

Suppose a Java repository already has 700 Checkstyle findings. A safe workflow:

1. **Pin Checkstyle version and ruleset** so measurements are reproducible.
2. Run analysis on a fixed commit and archive XML/HTML reports alongside the commit SHA, tool version, ruleset hash/version, and module scope.
3. Classify findings: critical bugs to fix immediately, auto-fixable issues, and legacy issues temporarily accepted.
4. Create a baseline inventory of temporarily accepted findings with linked issues, owners, and target remediation dates.
5. Add only the suppressions/exclusions strictly needed to **keep the strict gate active for new errors**.
6. Run the strict check after creating the baseline; verify new code is not masked by overly broad exceptions.
7. Review the baseline on schedule and remove exceptions immediately once issues are fixed.

An **illustrative** baseline table:

| Module/File | Rule | Initial Findings | Owner | Issue | Review Date |
| --- | --- | ---: | --- | --- | --- |
| `:legacy:src/main/java/demo/legacy/LegacyAdapter.java` | `AvoidStarImport` | 1 | Team Legacy | `QUAL-142` | 2027-03-31 |
| `:backend:.../OldParser.java` | `EmptyBlock` | 2 | Team Backend | `QUAL-193` | 2027-02-28 |

These names, issues, and dates are **illustrative policy examples**, not real internal data or tickets. In real repositories, baselines must be derived from verified reports generated on an exact commit.

### 5.2. Baselines differ from suppressions

- **Baseline**: records information about **pre-existing issues**, stored in reports, CSVs, or an issue tracker. Its purpose is visibility and debt management.
- **Suppression**: a technical rule that **prevents emitting or failing on matching violations**. It can hide findings from reports.
- **Exclusion**: skips certain source files, packages, tasks, or rules.
- **Quality gate**: decides whether a build/PR passes based on organizational rules and criteria.

Saying "I created a baseline file" does not automatically make Checkstyle tolerate violations. Conversely, suppressing an entire package may blind the tool to new errors inside that package. Therefore, keep baseline tracking **independent** of suppression mechanics and measure raw debt periodically.

### 5.3. When is accepting a baseline appropriate?

Usually when adopting a new tool on a **large legacy codebase**, where fixing all findings immediately carries high cost or risk. A baseline must always have a drawdown plan.

Never baseline a newly introduced critical defect simply because "the build is red"—especially issues risking data leaks, unsafe deserialization, security vulnerabilities, or dangerous API behavior. High-risk cases require stricter security review and exception approval.

### 5.4. How should baselines be compared?

Several approaches:

- **Diff by stable identities**: tool, rule ID, file path, approximate location, or analyzer-emitted fingerprint. Note that line numbers shift when code is added.
- **Per-rule/per-module budgets**: new findings cannot exceed the baseline; store baselines per rule/module so new severe bugs cannot be "offset" by fixing minor issues elsewhere.
- **Scope to new/changed code**: PR gates strictly check modified files/hunks, while scheduled jobs scan the entire repo to prevent debt creeping into untouched files.
- **File/rule suppression**: works for certain legacy findings, though it often masks new violations of the same rule in that file; combine with code review and a removal plan.

A naive comparison `totalViolations <= baselineCount` is flawed: you could fix 5 formatting issues while introducing 5 new bug patterns and leave the total unchanged. Always compare **deltas by severity, rule, and identity**, not just a single aggregate count.

## 6. Justified exceptions: mandatory rules

Every exception must answer:

1. **Where does it apply?** Module, file, package, rule ID, and line/ID if supported by the tool.
2. **Why?** For instance, legacy protocol constraints, generated code, API compatibility, or a verified false positive.
3. **Who owns it?** Explicit person/team ownership.
4. **What is the evidence?** Issue/PR link, false-positive analysis, sample report.
5. **When will it be reviewed?** Review deadline or removal condition.
6. **What is the risk?** Which new bugs could be masked by the suppression.
7. **What closes the exception?** Completed refactor, upstream analyzer fix, or moving generated code out of scope.

A reason like "CI was red, skipping" is unacceptable. An exception without an owner or review date routinely turns into permanent technical debt.

### 6.1. Order of action before suppressing

Prefer this sequence:

1. **Fix the code** if the defect is real, cheap to fix, and low risk.
2. **Adjust rule configuration** if the general policy truly does not fit the codebase.
3. **Verify false positives** using concrete examples and tool versions/changelogs.
4. **Minimize exception scope**: a single rule/file/line rather than the whole project.
5. **Record in a controlled baseline** when legacy debt cannot be fixed immediately.
6. **Schedule exception removal**, re-checking after tool upgrades or code refactors.

Never use `ignoreFailures = true` or `exclude '**/*.java'` as a substitute for a properly scoped suppression.

### 6.2. High-risk exception anti-patterns

| Practice | Risk | Better Alternative |
| --- | --- | --- |
| Disable `checkstyleMain` module-wide | New code goes unchecked | File/rule-scoped suppression |
| `ignoreFailures = true` across modules | Fail-open gate | Strict gate with reviewed exceptions |
| Suppress `.*` rules | Masks all violations | Suppress only the specific false positive/legacy rule |
| Suppress an entire large package | New bugs in the package are hidden | Narrow scope to specific file or location |
| Rely on brittle line numbers | Inserting lines shifts suppression off-target | Stable identifier/path or review on line edits |
| No expiration | Debt persists indefinitely | Review date and owner |
| Track only total violation count | A severe new bug can be masked by fixing a minor one | Delta by rule/severity/fingerprint |
| Keep config outside Git | Developer and CI policies diverge | Version control and code review |

## 7. Checkstyle suppression XML: a technical baseline with limits

Gradle's Checkstyle plugin reads Checkstyle config at `config/checkstyle/checkstyle.xml` and can reference `suppressions.xml` via the **`config_loc`** variable.

A `SuppressionFilter` filters out Checkstyle audit events matching the `<suppress>` attributes such as `files`, `checks`, `lines`, `columns`, or `id`. You do not have to specify every attribute; fewer constraints yield a broader suppression.

**Important:** Checkstyle suppression XML has no standard attributes for business metadata like "owner", "issue", or "expiry". To record rationale, use **XML comments** alongside an issue tracker/baseline inventory; never invent custom attributes on `<suppress>` expecting Checkstyle to understand them.

### 7.1. Illustrative Checkstyle configuration

`config/checkstyle/checkstyle.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <module name="SuppressionFilter">
        <property name="file" value="${config_loc}/suppressions.xml"/>
        <property name="optional" value="false"/>
    </module>

    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
        <module name="UnusedImports"/>
    </module>
</module>
~~~

When loaded by the Gradle Checkstyle plugin, `${config_loc}` is resolved as a **Checkstyle configuration variable using dollar-braces**. `optional=false` is intentional: if the suppression file goes missing, the check must fail loudly rather than silently ignoring the filter rule.

`AvoidStarImport` detects Java wildcard imports such as `import java.util.*;`. `UnusedImports` detects unused imports per Checkstyle's rules. This is a small ruleset for experimentation; real projects usually need more rules after team discussion and testing.

### 7.2. Actual suppression file

`config/checkstyle/suppressions.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE suppressions PUBLIC
    "-//Checkstyle//DTD SuppressionFilter Configuration 1.2//EN"
    "https://checkstyle.org/dtds/suppressions_1_2.dtd">
<suppressions>
    <!-- Legacy baseline: AvoidStarImport in LegacyAdapter.java only.
         Reason: adapter maintained for an older integration;
         Owner: Team Legacy; Issue: QUAL-142 (illustrative);
         Review by: 2027-03-31.
         Remove when wildcard import is replaced. -->
    <suppress files=".*LegacyAdapter[.]java"
              checks="AvoidStarImport"/>
</suppressions>
~~~

This rule suppresses only `AvoidStarImport` findings on files whose basename matches `LegacyAdapter.java`. It **does not suppress** `UnusedImports` in that file, nor does it permit wildcard imports in any other file.

**Important limitation:** because the regex matches on basename, another module containing a file named `LegacyAdapter.java` would also match when scanned with the same policy. In a monorepo, prefer regexes matching exact package/module paths, or scope exclusions per task/module with review so unrelated files are never accidentally exempted. XML comments record rationale, yet Checkstyle **does not automatically expire** suppressions on the review date; CI or owners must check and remove them.

### 7.3. Avoid locale-dependent message suppressions

Checkstyle `SuppressionFilter` can filter by `message`, yet messages often vary by runtime locale or tool version. Whenever possible, rely on **rule ID/check name** and stable file scope. When suppressing by `lines`, remember that inserting code above shifts line numbers; re-verify after refactoring.

### 7.4. Why suppressions are not a perfect baseline

When `AvoidStarImport` is suppressed across an entire legacy file, **a new wildcard import added inside that same file will also be hidden**. An ideal baseline accepts only **recorded pre-existing findings**, not new ones. Therefore:

- Never widen scope further than necessary.
- Review file diffs and use dedicated bots/CI checks when exact finding matching is required.
- Maintain a separate inventory and run periodic raw scans while burning down debt.
- Fix pre-existing violations whenever feasible rather than keeping exceptions.
- Never automatically append every new finding to suppressions after a red build.

## 8. Complete demo: Java 17 + Checkstyle + documented exception

This is a small **runnable** project once paired with a real Gradle Wrapper, compatible JDK 17, and Maven Central access (for uncached Checkstyle/JUnit dependencies). The demo includes **one intentional legacy violation** suppressed by rule/file, plus clean main and test classes.

### 8.1. Directory tree

~~~text
quality-baseline-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── config/
│   └── checkstyle/
│       ├── checkstyle.xml
│       └── suppressions.xml
└── src/
    ├── main/
    │   └── java/
    │       └── demo/
    │           ├── QualityApp.java
    │           └── legacy/
    │               └── LegacyAdapter.java
    └── test/
        └── java/
            └── demo/
                └── QualityAppTest.java
~~~

Wrapper files cannot be replaced with placeholders; they must be valid Gradle Wrapper scripts/JAR/properties. The example uses Java toolchain 17 and Checkstyle 10.24.0; listed versions are **chosen target versions**, not claims of latest releases.

### 8.2. `settings.gradle`

~~~groovy
rootProject.name = 'quality-baseline-demo'
~~~

### 8.3. Complete `build.gradle`

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}

group = 'demo'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

checkstyle {
    toolVersion = '10.24.0'
    configDirectory = layout.projectDirectory.dir('config/checkstyle')
    ignoreFailures = false
    maxErrors = 0
}

tasks.withType(Checkstyle).configureEach {
    reports {
        xml.required = true
        html.required = true
    }
}
~~~

Each block has a clear role:

- `java` creates source sets and the Java compile/test lifecycle.
- `checkstyle` registers `checkstyleMain`/`checkstyleTest` and attaches them to `check`.
- `testImplementation`/`testRuntimeOnly` apply only to JUnit test runtime without bundling JUnit into production JARs.
- `java.toolchain` requests JDK 17 for appropriate Java tasks; Checkstyle also has its plugin's JVM/toolchain selection mechanism.
- `checkstyle.toolVersion` pins the Checkstyle engine.
- `configDirectory` points to rules/suppressions stored in Git.
- `ignoreFailures = false` and `maxErrors = 0` ensure quality violations are not ignored.
- XML and HTML reports assist CI and reviewers.

**Do not use `ignoreFailures=true` as a baseline.** The demo passes solely because **the one accepted legacy violation has a narrowly scoped suppression**, not because the quality gate was disabled.

### 8.4. `config/checkstyle/checkstyle.xml`

Use the exact content from section 7.1, with the Checkstyle Gradle plugin's standard `config_loc` variable. Despite XML properties and DTDs, no custom Groovy task is needed to load the file; the Checkstyle plugin locates `checkstyle.xml` inside `configDirectory`.

### 8.5. `config/checkstyle/suppressions.xml`

Use the content from section 7.2. The rule for `LegacyAdapter.java` is documented with issue/owner/review date. Removing `<suppress .../>` without fixing the legacy code causes `checkstyleMain` to detect `AvoidStarImport` and fail—confirming the tool is actively enforcing rather than globally disabled.

### 8.6. `src/main/java/demo/legacy/LegacyAdapter.java`

~~~java
package demo.legacy;

import java.util.*;

public final class LegacyAdapter {
    private LegacyAdapter() {
    }

    public static int count() {
        return List.of("alpha", "beta").size();
    }
}
~~~

This is valid Java 17 code: `List.of` creates a two-element list and `count()` returns `2`. Yet `import java.util.*;` violates `AvoidStarImport`.

**Why accept temporarily?** In the demo, this simulates an organization-managed legacy file. After completing the exercise, replace it with `import java.util.List;` and **delete the suppression**, since fixing it is trivial and low risk. Do not cite this example to keep wildcard imports in production permanently.

### 8.7. `src/main/java/demo/QualityApp.java`

~~~java
package demo;

import demo.legacy.LegacyAdapter;

public final class QualityApp {
    private QualityApp() {
    }

    public static void main(String[] args) {
        System.out.println("quality-ok:" + LegacyAdapter.count());
    }
}
~~~

This class imports explicitly and violates neither demo rule. `main`'s stdout is a deterministic single line: `quality-ok:2`. Running the main class requires no external Maven runtime library, using only the Java standard library and `LegacyAdapter`.

### 8.8. `src/test/java/demo/QualityAppTest.java`

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.legacy.LegacyAdapter;
import org.junit.jupiter.api.Test;

class QualityAppTest {
    @Test
    void countsTwoItems() {
        assertEquals(2, LegacyAdapter.count());
    }
}
~~~

`QualityAppTest` is a complete JUnit Jupiter test; `compileTestJava` requires the JUnit API and compiled `LegacyAdapter`. `test` runs `@Test`. Checkstyle's `checkstyleTest` also scans test Java sources when the plugin is enabled.

### 8.9. Commands to run

Linux/macOS:

~~~bash
./gradlew --version
./gradlew checkstyleMain
./gradlew checkstyleTest
./gradlew test
./gradlew check
./gradlew build
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat checkstyleMain
.\gradlew.bat test
.\gradlew.bat check
~~~

With all 5 config/source/test files present and Checkstyle/JUnit downloaded successfully, checks pass because the suppression covers **only** the violation in `LegacyAdapter.java`. This is a learning example: exact outcomes depend on creating the files accurately without introducing unrelated violations.

**`check` pulls quality tasks into the graph** per plugins; `build` pulls `assemble` and `check`. `checkstyleMain` runs Checkstyle on main sources without running JUnit. `test` runs JUnit without replacing Checkstyle.

### 8.10. Running Java main and checking stdout

After classes are compiled:

~~~bash
./gradlew classes
java -cp build/classes/java/main demo.QualityApp
~~~

Exact stdout:

~~~text
quality-ok:2
~~~

You can also test standalone Java 17, as the two main classes need no third-party libraries:

~~~bash
javac -encoding UTF-8 -d out \
    src/main/java/demo/legacy/LegacyAdapter.java \
    src/main/java/demo/QualityApp.java
java -cp out demo.QualityApp
~~~

On Unix shells, trailing `\` continues the command line; in Windows PowerShell, place `javac` and both file arguments on one line before calling `java -cp out demo.QualityApp`.

Output remains `quality-ok:2`. `javac` **does not run Checkstyle**. This is a key lesson: code with a wildcard import compiles fine, yet the quality gate flags it as a violation.

### 8.11. Where are the reports?

With the Gradle Checkstyle plugin and report configuration above:

~~~text
build/
├── reports/
│   └── checkstyle/
│       ├── main.xml
│       ├── main.html
│       ├── test.xml
│       └── test.html
└── classes/
    └── java/
        ├── main/
        └── test/
~~~

Report names/folders depend on Gradle version/report settings, though `build/reports/checkstyle` is standard convention. Post-suppression reports typically **omit filtered violations**. To measure true legacy debt, maintain a baseline inventory or run a **controlled raw scan** without suppressions and save that report separately.

### 8.12. Proving the gate catches new errors

Create a **new file outside the suppression scope**:

`src/main/java/demo/NewCode.java`:

~~~java
package demo;

import java.util.*;

public final class NewCode {
    private NewCode() {
    }

    public static List<String> names() {
        return List.of("new");
    }
}
~~~

Running:

~~~bash
./gradlew checkstyleMain
~~~

reports `AvoidStarImport` on `NewCode.java` because the suppression only matches `LegacyAdapter.java`. The build fails and the report identifies the file and rule—proving the gate enforces rules on new code.

Proper fix:

~~~java
package demo;

import java.util.List;

public final class NewCode {
    private NewCode() {
    }

    public static List<String> names() {
        return List.of("new");
    }
}
~~~

Re-run `./gradlew checkstyleMain` to verify the new violation is resolved. **Never add `NewCode.java` to suppressions** just to turn the build green.

### 8.13. Shrinking and removing the legacy baseline

Once the team agrees to clean up the legacy file, replace:

~~~java
import java.util.*;
~~~

with:

~~~java
import java.util.List;
~~~

Then **delete `<suppress files=".*LegacyAdapter[.]java" .../>`** from `suppressions.xml`, keep the XML valid, and run:

~~~bash
./gradlew clean check
~~~

With only clean code remaining, Checkstyle and tests pass. This is a **real measure of progress**: an exception was eliminated, rather than reducing reported errors by widening suppressions.

## 9. Sharing Checkstyle/PMD policies via `build-logic` in Git

In large projects, a convention plugin avoids duplication and keeps modules reviewed together. Files to commit:

- `build-logic/src/main/groovy/company.java-quality.gradle`: tool versions, plugin application, shared reports, gate behavior.
- `config/checkstyle/checkstyle.xml` and `config/checkstyle/suppressions.xml`.
- `config/pmd/ruleset.xml`, if using PMD.
- Quality baseline inventory (if policy stores it in Git).
- CI workflows and `CODEOWNERS`/review policies.
- Gradle Wrapper so devs and CI use a consistent Gradle distribution.

Things **not to commit**: `.gradle/`, `build/`, downloaded analyzer JARs, machine-specific local reports, credentials, and private tokens.

### 9.1. Avoid policy drift between main and test sources

If the organization wants Checkstyle to scan tests as well, run both `checkstyleMain` and `checkstyleTest` in CI, or invoke `check` with all tasks properly attached. Do not disable `checkstyleTest` by default assuming "test code matters less". Where generated sources or framework fixtures require special conventions, document explicit scoped/rule exceptions.

### 9.2. Do not force every module to be identical regardless of purpose

Shared policy does not prohibit justified customization. For example:

- A Java library with a public API has stricter rules than internal tooling.
- Generated Java sources need separate scope or should not be hand-edited; exclude controlled generated directories.
- A legacy application has its own baseline while new modules are strictly enforced.
- Test fixtures use tailored rules when justified.

The solution is **convention variants** or reviewed policy overrides—never letting individual modules copy and quietly edit private ruleset files.

## 10. CI and pull requests: enforcing updated policies

A simple CI job using the Wrapper:

~~~bash
./gradlew --version
./gradlew check
./gradlew build
~~~

In a Java project with Checkstyle and PMD, `check` runs quality tasks, tests, and other wired verifications. `build` already depends on `check`, so when a single full command is desired, `./gradlew build` typically suffices. Listing both above highlights the two goals; Gradle skips redundant work on matching up-to-date outputs.

**Do not reduce CI to running only `compileJava`:** the compiler accepts code that violates Checkstyle/PMD. Nor should `./gradlew test` substitute for `check`, since tests verify behavior without running all static analyzers.

### 10.1. What should a policy-change PR include?

Reviewers should see:

1. Old and new tool versions, plus reason for upgrading.
2. Ruleset diff: which rules were enabled/disabled and how severities changed.
3. Before/after report excerpts showing finding counts by module/rule.
4. Added or removed baseline entries and why.
5. Any new exceptions with **owner, issue, review date, and narrow scope**.
6. Which tests/quality tasks ran on CI and under which Gradle version.
7. Developer impact: whether autoformatters, IDE configs, compiler upgrades, or migrations are needed.
8. Rollback plan if a new ruleset triggers widespread false positives.

If a PR modifies product logic yet sneaks in unrelated suppressions, require a separate justification or split out a dedicated policy PR for transparent review.

### 10.2. Reviewing impact on new versus existing code

A practical operating model:

| Code / Finding Type | Default Rule | Possible Exceptions |
| --- | --- | --- |
| New Java file | Strict quality gate | Confirmed false positive with evidence |
| Modified Java file | No new violations; prefer cleaning adjacent lines | Clearly documented out-of-scope legacy debt |
| Untouched legacy file | Tolerated per reviewed baseline | Scheduled debt reduction and periodic audit |
| Generated code | Different formatting rules allowed | Requires documented scope, owner, and tooling |
| Security-critical finding | Immediate fix/assessment priority | Only through dedicated security exception process |

Never assume every tool automatically distinguishes "new lines" from "existing issues". CI or an analysis platform needs dedicated diff/new-code logic; Checkstyle suppression XML only evaluates Checkstyle's matching criteria.

### 10.3. Avoiding fail-open CI

Some anti-patterns:

~~~groovy
// Illustrative configurations NOT to use as general policy:
checkstyle {
    ignoreFailures = true
}
pmd {
    ignoreFailures = true
}
~~~

Or:

~~~bash
# Unsuitable for validating a quality gate:
./gradlew build -x checkstyleMain -x checkstyleTest
~~~

These turn pipelines green while leaving findings unresolved. When a tool generates false positives, fix the rule or add a reviewed exception instead of disabling tasks wholesale.

## 11. Tracking the baseline as an actionable engineering metric

An inventory might record:

~~~text
Policy version: 2026.11
Analyzer: Checkstyle 10.24.0
Ruleset: config/checkstyle/checkstyle.xml
Scope: Java main and test sources
Baseline commit: <commit SHA taken from actual repository>
Owner: Code Quality Team
Review cadence: monthly
~~~

These values **illustrate the record structure**, not real data from a specific repository. In real workflows, replace the commit SHA with a real Git SHA and never leave placeholders in approved files.

A debt-tracking table:

| Milestone | Remaining Baseline | New Errors Blocked | Exceptions Removed |
| --- | ---: | ---: | ---: |
| Initial baseline | 120 | 0 | 0 |
| Review 1 | 100 | 3 | 4 |
| Review 2 | 74 | 2 | 6 |

These are **illustrative figures**, not actual project metrics. Measure progress by defect severity, scope, and remediation rather than chasing raw counts alone. Removing a suppression by globally disabling the rule **is not** a quality improvement.

### 11.1. When the baseline count spikes unexpectedly

Ask:

- Did tool versions or rulesets just change?
- Did scan scope expand to test or generated sources?
- Was a new module added to the monorepo?
- Did report collection duplicate findings?
- Did an unblocked new violation slip in?
- Did an exception expire or stop matching?
- Did CI actually run `check`, or accidentally skip `checkstyleMain`/`pmdMain`?

Never conclude "debt rose because developers wrote worse code" when the cause might be analyzer sensitivity or scan-scope changes.

### 11.2. "Fail on new issues" requires issue identity

Comparing only raw counts lets someone delete two minor issues and add two severe ones while keeping the total unchanged. An equal total does not prove compliance. A new-issue gate needs identities built from at least **tool + rule + file + stable fingerprint/location**, handling line shifts, renamed files, and analyzer upgrades.

For tools lacking stable fingerprints, combine cautious diff-based report comparisons with manual review on file renames and strict rules on new files. Never market a naive `count(findings) <= baseline` script as a complete solution.

## 12. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `checkstyleMain` does not exist | `checkstyle` not applied in Java module | Check plugin scope and `tasks --all` |
| `check` skips Checkstyle | Plugin unapplied or tasks disabled/excluded | Run `check --dry-run` |
| Rule XML fails to load | Wrong `configDirectory`/`checkstyle.xml` | Verify paths from root and presence in Git |
| `suppressions.xml` not found | Wrong `config_loc` or file path | Use built-in variable and `optional=false` |
| Suppression has no effect | `files`/`checks` regex does not match event | Inspect report rule ID and actual file path |
| Suppression hides too many errors | Overly broad regex or `checks=".*"` | Narrow file/rule; check new-code gate |
| New violation in legacy file missed | File-level suppression masks same rule | Compare detailed reports or clean legacy debt |
| Tool upgrade changes tons of violations | New rules/semantics/Java support | Pin version, review impact report, approve PR |
| PMD cannot find ruleset | Wrong `ruleSetFiles` path | Point to root config file and verify existence |
| PMD runs yet misses expected rule | Wrong `ruleSets`/`ruleSetFiles` or priority | Check applied rules and PMD version |
| Checkstyle fails on DTD/config parse | Invalid XML, wrong DTD/module name, load policy | Check XML and Checkstyle docs; don't blindly enable external DTDs |
| Gradle fails to download tool | Missing offline cache or repo/credentials | Populate cache or use authorized repository |
| Java 17 compiles yet Checkstyle fails startup | Analyzer requires different JDK than task JVM | Pick compatible `toolVersion`/`javaLauncher` |
| `ignoreFailures=true` lets broken PR pass | Fail-open policy | Switch to strict with real exceptions |
| Passes locally, fails on CI | Differing Wrapper/tool versions/ruleset/JDK | Pin versions and commit config |
| Generated sources cause false positives | Plugin scans generated directories | Isolate source set or add reviewed exclusion |
| Empty Checkstyle report after suppressions | Audit events filtered from report | Keep baseline inventory and periodic raw scans |
| Green `build` yet coverage unchecked | `jacocoTestCoverageVerification` not wired to `check` | Design coverage gate and explicit dependency |
| New security flaw gets baselined | Process lacks risk tiers | Require security review; never auto-suppress |

### 12.1. Suggested diagnostic flow

~~~text
Tool/plugin applied to the right module?
            |
            v
Gradle tasks --all / check --dry-run list quality tasks?
            |
            v
ToolVersion/ruleset/configDirectory accurate?
            |
            v
What file/rule/violation does the report show?
            |
            v
Is the violation new, legacy debt, or a false positive?
            |
            v
Valid baseline/exception scope and owner?
            |
            v
Fix code / rule / minimal suppression
            |
            v
Re-run check and review Git diff + CI
~~~

Do not delete all of `~/.gradle` when Checkstyle reports an import violation. The dependency cache is not the root cause of a legitimate rule violation.

## 13. Exercises with suggested answers

### Exercise A — Baseline vs. suppression

**Question:** Does having a baseline automatically make Checkstyle pass? **No.** A baseline is an inventory of pre-existing findings; making a strict Gradle gate pass despite legacy violations requires supporting mechanics such as narrowly scoped suppressions or a new-issue comparison gate. Because suppressions can hide findings from reports, the baseline inventory must still be managed separately.

### Exercise B — New contributor writes a wildcard import

Add `src/main/java/demo/NewCode.java` with `import java.util.*;`. With the suppression targeting only `LegacyAdapter.java`, `checkstyleMain` must report `AvoidStarImport`. Fix to `import java.util.List;`; do not extend the suppression to the new file.

### Exercise C — Why not use `ignoreFailures=true`?

Because it lets builds continue despite analyzer violations, making it hard for CI to separate old baseline debt from new errors. Choose a strict gate paired with exceptions carrying rationale, owner, and review date.

### Exercise D — Is Checkstyle 10.24.0 suitable for Java 17?

It is a workable version for the Java 17 demo. Newer Checkstyle releases may require higher JDKs; when upgrading, check that exact version's requirements and select a matching Java launcher/toolchain. Never assume the compiler target JDK always matches the analyzer JVM.

### Exercise E — Which exception is review-worthy?

A suppression with just `files=".*" checks=".*"` is **unacceptable**—it hides everything. A proper exception targets solely `LegacyAdapter.java` and `AvoidStarImport`, carries a comment with issue/owner/review date, and includes a removal plan.

### Exercise F — Duplicate filename across two modules

With regex `.*LegacyAdapter[.]java`, a file with the same basename in another module can also get suppressed. Fix by tightening the regex to include package/path segments, scoping suppressions per module, or switching to stable ID/line mechanisms where reliable.

### Exercise G — Do Checkstyle and PMD share a baseline flag?

No. They are separate engines with distinct rulesets, reports, and exception models. Gradle core plugins provide no shared `--baseline` flag across both. Standardize policy through shared inventories/report comparisons and tool-specific configuration.

### Exercise H — Why are convention plugins useful?

They centralize Checkstyle/PMD versions, ruleset locations, failure policies, and reports in one place applied uniformly across modules. Updating a rule lets one PR review repo-wide impact, whereas repeating snippets across modules invites drift.

### Exercise I — Cleaning up legacy debt

Update `LegacyAdapter.java` from a wildcard import to `java.util.List`. Then remove the suppression entry and run `./gradlew check`. Baseline debt shrinks without weakening the gate.

### Exercise J — Is "total violations did not increase" sufficient as a gate?

No. Fixing one minor issue while adding one severe issue leaves the total unchanged. Compare deltas by rule, severity, file, and fingerprint, and review new code rather than relying on total counts alone.

## 14. Checklist for production projects

1. Clearly distinguish **shared quality policy**, **baseline**, and **exceptions**?
2. Are Checkstyle/PMD/SpotBugs versions pinned and tested with JDK/toolchains?
3. Are rulesets and configs committed in Git and shared across modules?
4. Do you use a convention plugin instead of manually copying policy into every `build.gradle`?
5. Do `check` and `build` actually pull required quality tasks into the graph?
6. Is `ignoreFailures=false` enforced alongside scoped exceptions rather than global fail-open settings?
7. Does the baseline record commit, tool version, scan scope, rule IDs, and a verifiable inventory?
8. Do exceptions include specific file/rule scope, rationale, owner, issue, and review/expiry?
9. Is there a plan to remove suppressions as legacy debt is resolved?
10. Is there a mechanism to catch new findings rather than masking them under an overly broad baseline?
11. Are new and modified files held to a sufficiently strict quality gate?
12. Do generated/external files have justified exclusions without abusing package-wide excludes?
13. Does CI run the exact same committed Gradle Wrapper, JDK, and analyzer configuration?
14. Do policy-change PRs include before/after reports, rule diffs, and module impact?
15. Are quality analyses distinguished from JUnit tests, JaCoCo coverage, and dependency verification?
16. On tool upgrades, were breaking changes and baseline drift reviewed before merging?

## 15. Official documentation

- [Gradle — Checkstyle Plugin](https://docs.gradle.org/current/userguide/checkstyle_plugin.html): `checkstyleMain`, `checkstyleTest`, `check` wiring, `configDirectory`, `config_loc`, tool versions, reports.
- [Gradle — PMD Plugin](https://docs.gradle.org/current/userguide/pmd_plugin.html): `pmdMain`, `pmdTest`, `ruleSets`/`ruleSetFiles`, failure/report settings.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): convention plugins, precompiled script plugins, and build logic reuse.
- [Gradle — Organizing Gradle Projects](https://docs.gradle.org/current/userguide/multi_project_builds.html): root/subproject settings and plugin application.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java compiler/analyzer launcher requirements.
- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): verification lifecycle `check` and `build`.
- [Checkstyle — SuppressionFilter](https://checkstyle.sourceforge.io/filters/suppressionfilter.html): `suppressions.xml` configuration, `files`/`checks`, and suppression limits.
- [Checkstyle — Configuration](https://checkstyle.sourceforge.io/config.html): XML module configuration, checks, and properties.
- [PMD — Rule References](https://docs.pmd-code.org/latest/pmd_rules_java.html): rule groups and ruleset syntax.
- [Gradle — JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): distinguishing coverage data from coverage verification tasks.