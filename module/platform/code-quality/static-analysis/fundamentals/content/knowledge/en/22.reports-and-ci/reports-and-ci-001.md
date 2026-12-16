# Placing Analysis in the IDE, Build Process, and CI Pipeline

A Java static analysis tool is only useful when **warnings reach the right person, at the right time, with the right context**. If a bug is detected immediately in the IDE but does not appear in CI, the team may merge code that violates policy. If CI runs a strict ruleset that takes too long, developers may find ways to disable the check step. If the pipeline reports `SUCCESS` while analyzing zero files, the dashboard is green without quality evidence.

In the **Reports and CI** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, the lesson **“Placing Analysis in the IDE, Build Process, and CI Pipeline”** explains how to turn knowledge about source/bytecode static analysis, control flow (CFG), data flow, abstract interpretation, bug rules, and security risks into a repeatable detect–verify–remediate workflow. The focus is the Java ecosystem, though the design principles also apply to other languages.

**Key takeaway:** the three environments—**IDE, build, and CI**—are not three names for the same operation. They have different users, timing, scope, and assurance levels. Proper coordination means **using the same core policy**, tiering depth by cost, **explicitly recording the data source and the code covered**, and not equating “no warnings seen” with “the program is safe”.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the value of **interactive checks in the IDE**, **reproducible checks in the build**, and **quality gates in CI**.
2. Know when a rule only needs source/AST, when it needs compiler/type resolution, when it needs compiled bytecode, and when it needs interprocedural analysis.
3. Sketch Gradle/Maven configurations that place tools such as Checkstyle, PMD, SpotBugs, and Error Prone at the **right integration points** in the workflow.
4. Describe the ordering of build, test, source analysis, bytecode analysis, security scan, result aggregation, and report output.
5. Read a **finding** with its rule ID, location, severity, confidence, data-flow path, version, and scope; understand the purpose of report formats such as XML, HTML, JSON, and SARIF.
6. Choose **pass/fail** conditions based on risk level, confidence, new code, and evidence-backed exceptions.
7. Explain why baselines, suppressions, timeouts, missing classpaths, or skipped steps can produce misleading CI results.
8. Propose a phased rollout plan for a Java project that has legacy source, tests, generated code, and multiple modules.

## 2. Three Deployment Locations Answer Three Different Questions

| Location | Primary user | Question answered | Desired speed | Typical scope |
| --- | --- | --- | --- | --- |
| **IDE** | Person actively writing code | “What is wrong with the line I just edited?” | Seconds or faster, depending on tool | Open file/module, incremental analysis |
| **Local build** | Developer before commit/PR | “Do the code and configured checks run consistently on the current revision?” | Longer than IDE acceptable | Source set/module, compile/test, multiple rules |
| **CI** | Reviewers/maintainers and merge/release system | “Does this commit/PR satisfy the approved quality conditions?” | Balances cost with confidence and merge cadence | Artifacts, dependencies, modules, new code, archived reports |

Not every static analysis tool has an IDE plugin. Not every rule that runs in the IDE can run accurately if the full classpath has not been loaded yet. Conversely, a simple AST rule does not need to wait for a full build to flag an extra `;` or a non-conforming method name.

### Example: warnings arriving at three points in time

```java
final class InvoiceMath {
    static int average(int total, int count) {
        return total / count;
    }
}
```

- **IDE:** may warn about division-by-zero risk if the engine has an appropriate check, or only display syntax/type information. Not every IDE detects this case by default.
- **Build:** the compiler confirms the code is valid, tests may run `average(10, 0)`, and a static analyzer may look for division-by-zero patterns depending on the analysis level. **Successful compilation does not mean safe.**
- **CI:** policy may require review or fail when a high-confidence runtime defect appears in new code, while storing the report and the rule version used.

These are not three independent proofs. The same issue may appear in multiple reports; the aggregation system must **avoid counting one defect as multiple distinct defects when they refer to the same location and property**, without blindly merging two distinct defects on the same line.

## 3. Distinguishing Each Tool's Input Sources

A Java pipeline may include several different mechanisms:

| Check layer | Primary input data | Suitable detections | Points to remember |
| --- | --- | --- | --- |
| **Formatter** | Source text | Whitespace, indentation, line breaks | Usually **reformats presentation**; does not replace semantic analysis |
| **Checkstyle** | Source and syntactic/token structure | Naming, imports, braces, Javadoc, layout, some structural metrics | Rules depend on configuration; not an engine for proving nullness/SQL injection |
| **PMD / source rule engine** | Source AST; some rules have semantic information depending on engine/version | Code patterns, maintainability issues, custom rules | Must check exact rule/version and whether classpath is required |
| **Java compiler / compiler plugin** | Source, symbol table, type checking | Compilation errors, compiler warnings, bug patterns when the corresponding plugin is enabled | Runs in or hooks into the compilation cycle; depends on JDK/config |
| **SpotBugs and bytecode analyzers** | `.class` files, classpath, related metadata | Bug patterns supported on Java bytecode | Requires **compiling first**; results depend on artifacts and libraries |
| **SAST/data-flow/taint engine** | Source or bytecode, CFG/call graph, libraries, and framework models | Nullness, resources, injection, risky data flows | Precision depends on entrypoints, summaries, aliasing, path sensitivity |
| **Dependency scanner** | Dependency/artifact/metadata list | Dependencies with known vulnerable versions or risk conditions | Does not replace source logic analysis |
| **Test runner/coverage** | Program and executable test suite | Behavior exercised on specific inputs | Dynamic results; do not by themselves prove a property for all inputs |

The list above describes **capability categories**, not a claim that a specific tool always performs everything in its column. You must verify the actual engine's ruleset, version, API, and data access.

### Principle for choosing the execution point by required data

- Needs only **tokens/AST**: can check early on source, even before compilation.
- Needs **accurate types and symbols**: must have a front-end/IDE project model or compiler that knows the source level, dependencies, and generated declarations.
- Needs **bytecode**: run after the compile step, ensuring the right `.class` files and related classes are scanned.
- Needs **call graph/source–sink**: often resource-intensive; can run deep scans in CI or on a separate schedule, provided critical risks remain governed.
- Needs **runtime behavior**: add tests/replays to verify; do not treat static analysis as a complete replacement.

## 4. Overall Flow: From Keystroke to Merge Decision

```mermaid
flowchart TD
    A["Developer edits Java in IDE"] --> B["IDE diagnostics / quick local checks"]
    B --> C["Local build: compile + unit tests"]
    C --> D["Static checks: source / compiler / bytecode"]
    D --> E["Commit and pull request"]
    E --> F["CI checkout + pinned JDK/dependencies"]
    F --> G["Build/test/analysis on exact artifact"]
    G --> H["Collect results + normalize reports"]
    H --> I{"Scan scope sufficient and policy gate passed?"}
    I -->|No| J["Fail or require review; store evidence"]
    I -->|Yes| K["Pass quality gate; proceed to review/release"]
    J --> L["Triage: fix code, improve model, evidence-backed waiver"]
    L --> A
```

The diagram shows **dependency order**, not a requirement that every tool run sequentially. Some source lint tasks and unit tests can run in parallel; bytecode analyzers must wait for compiled artifacts; the aggregator must wait for the required reports to finish.

Every **pass/fail** decision should rest on two layers of conditions:

1. **Scan validity:** did the tool actually succeed on the right source/artifact, across the required modules and rules, without accidental skips or timeouts?
2. **Finding policy:** within valid results, which findings exceed quality/risk thresholds that require action?

If step one is not met, the proper conclusion may be **INCOMPLETE/UNKNOWN**, not “0 issues”.

## 5. Designing the IDE Feedback Loop

The IDE is where warnings directly influence the developer's next decision. The user needs a **short but useful** message: location, rule name, explanation, minimal evidence, and remediation path.

Example:

```java
String expected = new String("READY");
String actual = new String("READY");

if (expected == actual) {
    System.out.println("Matching content");
}
```

A type-aware rule can warn that `String` is using `==` to compare **reference identity** rather than content. If the intent is content comparison, `expected.equals(actual)` or `Objects.equals(expected, actual)` can be used depending on the nullness contract.

**Do not auto-fix every `==` on references.** Identity comparison can be intentional; the null semantics of `a.equals(b)` and `a == b` are not identical.

### Criteria that reduce IDE noise

1. **Prioritize warnings with strong local evidence.** For instance, `if (ready);` clearly has an empty body.
2. **Do not turn the whole screen red over one unresolved dependency.** If the project model is incomplete, report the limitation.
3. **Group compiler errors, real runtime issues, style, and metrics separately.** Do not use the same “Critical bug” wording for a variable name.
4. **Do not force users to wait for whole-program analysis on every keystroke.** Split fast/slow checks, debounce, or analyze on IDE-supported events.
5. **Place diagnostics where fixes happen.** A long source–sink trace can show the sink and link back to the source instead of hiding data-flow steps.
6. **Quick fixes must preserve contracts.** Do not blindly alter behavior, especially with null, exceptions, public APIs, and security.
7. **Match rule IDs with build/CI when possible.** Config differences must be documented; do not assume every IDE plugin version runs the exact same engine.

### “No IDE warnings” is weak evidence

The IDE may only analyze the open file, may not have finished loading modules, may not use CI's classpath, or may skip expensive rules. Having no warnings in the IDE **is not sufficient to conclude** that specialized CI analyzers will report nothing.

## 6. Local Build: A Reproducible Source of Truth

The build provides a **broader and more consistent** checkpoint than the IDE. However, you must know what actually executes when invoking a task.

Goals of a good build configuration:

- **Pin versions** of plugins, analyzer engines, Java toolchain, and rulesets.
- Use the **same configuration** locally and in CI, or document explicit exceptions.
- Separate **source tasks** and **bytecode tasks** so ordering is correct.
- Select the right source sets: `main`, `test`, integration tests, generated sources.
- Produce a **clear exit code**, not relying on someone reading an HTML file.
- Store reports in a collectible location with stable paths.
- Never treat a skipped task as a passing check if scanning is mandatory.

Typical build sequence:

```text
1. Resolve JDK and dependencies
2. Compile main + appropriate generated Java
3. Compile tests
4. Run unit tests
5. Run source checks
6. Run bytecode checks on the exact compiled classes
7. Aggregate reports and evaluate exit status
```

Steps can be ordered by dependencies by the build tool or run in parallel when valid. For example, `checkstyleMain` usually does not need to wait for class files, whereas bytecode analysis requires compilation outputs.

## 7. Gradle Example: Attaching Checkstyle and PMD to a Java Build

An **illustrative Groovy DSL** configuration for a Java module that already has its own rules:

```groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
}

repositories {
    mavenCentral()
}

checkstyle {
    // Must have the checkstyleVersion property pinned in the build.
    toolVersion = providers.gradleProperty('checkstyleVersion').get()
    configFile = file('config/checkstyle/checkstyle.xml')
}

pmd {
    // Must have the pmdVersion property pinned in the build.
    toolVersion = providers.gradleProperty('pmdVersion').get()
    ruleSetFiles = files('config/pmd/ruleset.xml')
    ruleSets = []
}
```

This snippet assumes the project already has **well-formed XML files** and two Gradle properties holding **real, compatible versions**. It does not generate rule files or pick versions for the project. Properties/DSL may vary across Gradle/PMD versions; check the corresponding documentation when implementing.

Typical commands on Unix systems:

```bash
./gradlew --no-daemon checkstyleMain
./gradlew --no-daemon pmdMain
./gradlew --no-daemon test
./gradlew --no-daemon check
```

On Windows, `gradlew.bat` is typically used instead of `./gradlew`. In Gradle Java projects with the official Checkstyle/PMD plugins, the `check` task is normally wired to the relevant verification tasks; **verify the actual task graph and logs**. Do not claim an additional plugin or every source set was scanned simply because the `check` command succeeded.

### Why use the Gradle Wrapper?

`gradlew`/`gradlew.bat` ensures the **project-selected Gradle version** is used, reducing drift between developer machines and runners. However, the wrapper alone does not pin the **JDK**, analyzer plugins, rule files, or network dependencies. For reproducibility, those must also be managed.

### Configuring each source set

A project may contain:

```text
src/main/java       -> production code
src/test/java       -> unit test code
src/integrationTest -> integration source set, if defined by the build
build/generated     -> generated code, depending on tool and layout
```

Which source sets a plugin scans depends on the build script. Verify using task outputs and reports rather than guessing from folder names. If test code is exempted from a naming rule, that is a **policy exception**; it does not mean every other tool should ignore tests.

## 8. Checkstyle: Checking Conventions, Not Proving Runtime Bugs

`Checkstyle` is suited for rules such as:
- Class and method names.
- Imports and wildcard import conventions.
- Braces, whitespace, and maximum line length.
- Javadoc conventions.
- Certain structural/metric checks as enabled.

A small XML example showing **configuration structure**:

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <module name="LineLength">
        <property name="max" value="120"/>
    </module>
    <module name="TreeWalker">
        <module name="TypeName"/>
        <module name="MethodName"/>
        <module name="NeedBraces"/>
        <module name="AvoidStarImport"/>
    </module>
</module>
```

This is an illustrative example; verify compatibility with your Checkstyle version and actual source policy. `LineLength` is a file-level check, typically placed under `Checker`; syntactic checks like `MethodName` and `NeedBraces` use the AST under `TreeWalker`. Placing a check under the wrong parent module can cause initialization errors.

**What `Checkstyle PASS` means:** the enabled conventions passed within the run's scope and gate. It does **not** prove the program is free of NPEs, authorization bugs, SQL injection, or concurrency defects.

## 9. PMD: Source Rules for Patterns and Maintainability

PMD has rules based on source representations and several warning categories depending on version and language. When using PMD in a build, answer:

1. **Which rulesets are enabled?** Do not assume every default rule fits the application.
2. **Which Java source level is supported?** Code using newer syntax than the engine supports can cause parse failures or skipped files.
3. **Do the rules need type resolution?** Some rules require better semantic information than a pure AST provides.
4. **Do custom rules work with the current version?** AST APIs and rule frameworks can change across upgrades.
5. **What does PMD severity mean under policy?** Code smells or high complexity differ from verified runtime bugs.

Example:

```java
final class OrderReport {
    void run(int amount) {
        if (amount > 0) {
            if (amount < 10) {
                if (amount % 2 == 0) {
                    System.out.println(amount);
                }
            }
        }
    }
}
```

A **nesting** or **complexity** rule may flag this as hard-to-maintain code against team thresholds, even though the simple logic may still be correct for every `amount`. Do not label it a “confirmed bug” just because a complexity rule reports `High` in the report.

## 10. SpotBugs and Bytecode Checks: Require the Exact Artifact

SpotBugs analyzes compiled Java bytecode to find bug patterns supported by the engine. Therefore, dependency order matters:

```text
Source + annotation processing
            │
            ▼
     Compiler emits .class
            │
            ▼
  Bytecode analyzer + classpath
            │
            ▼
        Finding/report
```

If CI does not compile modified modules, the tool may scan **stale class files** or miss classes. If dependencies/classpath are missing, API inference may also degrade or the task may fail.

### Integrating in Gradle

Community plugins exist to run SpotBugs in Gradle, though this plugin is **not a core Java plugin**. A snippet using `plugins { id 'com.github.spotbugs' version '...' }` is only meaningful if you pick a specific version compatible with your project's Gradle/JDK and ensure the plugin is applied to the right modules. Afterward, verify:

- Which tasks for `main`/`test` are created.
- Whether they depend on the corresponding compile tasks.
- Whether they are already wired into `check` or require adding dependencies per policy.
- Reports, severity thresholds, exclusions, and exit behavior.
- Classpath, generated bytecode, and which modules are actually scanned.

**Do not drop a plugin ID into the build and assume all SpotBugs reporting is automatically included in `check`.** Inspect the task graph and test with an intentional finding.

### Correlating with source reports

Bytecode can carry line-number/debug metadata to locate findings in source, but not every artifact retains complete original locations. For generated code or compiler transformations, verify mappings before presenting paths/method names as definitive evidence.

## 11. Compiler Plugins like Error Prone: Integrating at Compile Time

Some rules are implemented as plugins into `javac` or the compilation pipeline. They can leverage:
- Syntax trees actively being processed by the compiler.
- Static types, symbols, and overload resolution.
- Patterns easily detected at compile time.
- Build-fail policies when defects at selected levels are detected.

This differs from running a bytecode scanner **after compilation**. If a project wants to use Error Prone, it must configure the corresponding plugin/annotation processor or integration accurately for the build tool/JDK. Do not assume default `javac` runs Error Prone rules automatically.

### Mind annotation processing and generated code

In Java builds, annotation processors can generate additional sources/classes. A source checker that runs too early may miss generated code; a compiler plugin may observe different compilation units depending on the compiler/integration. You must determine the **ordering** and the **exact set of sources/classes** each tool receives.

Do not enable the same rule under two plugins and count two duplicate warnings as two independent problems without investigation.

## 12. Maven: Distinguishing Report Goals from Build-Blocking Goals

Maven organizes builds around **lifecycle phases** and **plugin goals**. A plugin can:
- Run when the user invokes a goal directly.
- Be configured to run automatically in a phase.
- Only generate a report when a reporting goal is invoked.
- Report violations without failing the build if the gate is not enabled.

Conceptual XML example configuring the `check` goal in the `verify` phase:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-checkstyle-plugin</artifactId>
      <version>PIN_COMPATIBLE_VERSION</version>
      <executions>
        <execution>
          <id>verify-style</id>
          <phase>verify</phase>
          <goals>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

`PIN_COMPATIBLE_VERSION` is a **placeholder**; it must be replaced with a valid numeric version and supplemented with rule file configuration if needed. This snippet is not a production-ready Maven file to drop in verbatim.

Common commands:

```bash
mvn -B verify
mvn -B checkstyle:check
```

Invoking `mvn verify` runs Checkstyle in that phase **only if the goal is bound or the relevant plugin lifecycle is actually configured**. Do not assume every plugin declared in `pom.xml` runs automatically at `verify`.

### Reporting goals and quality gates differ

Having files in `target/site/...` containing warnings **does not mean** CI is failing. Conversely, a plugin task failing because it could not download a dependency differs from a task succeeding and detecting a code violation. Inspect goals, plugin executions, exit codes, and logs.

## 13. Building a Minimal but Meaningful CI Pipeline

A Java pipeline typically needs to:

1. **Check out the exact commit/PR** being evaluated.
2. Set up the **project-approved JDK and build tool**.
3. Restore dependencies/caches using controlled mechanisms.
4. Compile/test using the actual tasks.
5. Run the selected source/bytecode/security analyzers.
6. Collect reports along with metadata.
7. Determine scan completeness before applying the gate.
8. Display findings on the PR and archive artifacts for triage.

A **reference GitHub Actions** example, assuming the repository has the Gradle Wrapper, compatible Java 21, and a `check` task configured with the needed plugins:

```yaml
name: Java quality

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Setup JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Build, test and configured checks
        run: ./gradlew --no-daemon clean check
```

**Understand the example's limitations:**
- Action versions shown in the snippet are sample usage, not a claim that they are the latest; high-security environments should **pin actions to approved SHAs**, per policy.
- The runner and JDK must match the **actual build**; not every project uses Java 21.
- `./gradlew clean check` does not automatically run an external SAST tool unless the pipeline integrates the corresponding task.
- If the repository lacks `gradlew`, source rule XML, plugins, or proper classpaths, the job does not achieve its goal.
- The `check` task may run or skip tasks depending on configuration; **verify the actual task list and reports**.
- If an analyzer runs separately, add a **dedicated** step after the required dependencies/compilation rather than claiming `check` covers it.

### Why minimize permissions?

A CI job processes **potentially untrusted pull request code**, downloads dependencies, and executes build scripts/plugins. Granting repository write permissions or unnecessary secret access increases blast radius if the job is abused. Especially for pull requests from external sources, separate high-privilege steps from read-only steps and never run PR code in contexts holding sensitive credentials.

This is a **pipeline hardening** concern, distinct from source analysis rules, yet it determines how trustworthy the results are.

## 14. What Evidence Must a “PASS” CI Report Contain?

Consider an imaginary report:

```text
Java Static Analysis: SUCCESS
Findings shown: 0
```

Those two lines are **not enough**. The analyzer might have scanned zero files, used an empty ruleset, failed open after a timeout, or had all warnings suppressed.

A better report should show:

```text
Commit: <actual commit hash>
Build artifact: <actual artifact identifier>
JDK: <selected version>
Analyzer: <tool and version>
Ruleset: <configuration version or hash>
Modules selected: api, service, worker
Modules actually scanned: api, service, worker
Source sets: main + test (where configured)
Compiled classes scanned: <actual count>
Task status: completed, not skipped
Skipped/failed modules: none
Timeout/budget: not exceeded
Findings before suppression: <count if available>
Findings excluded by approved waiver: <count>
Findings in new code: <count>
Policy gate: PASS / FAIL / REVIEW_REQUIRED
```

Items in `<...>` are **placeholders**, not actual results. For tools that cannot count every metric completely, explicitly record “no data” instead of filling in 0.

### Two verification layers

**A. Scan validity gate**
- Did the task actually run?
- Are the artifact and commit exact?
- Are the modules, source sets, and classpath correct?
- Are the analyzer/rule versions correct?
- Were there configuration errors, parse errors, timeouts, or partial scans?

**B. Finding policy gate**
- Which findings belong to new code scope?
- How are risk/confidence evaluated?
- Are there approved, unexpired waivers?
- Should this fail, warn, require review, or be accepted under policy?

**Never let `0 findings` bypass step A.**

## 15. Storing Results: Console, HTML, XML, JSON, and SARIF

Analysis results can serve multiple audiences:

| Format | When to use? | What to verify |
| --- | --- | --- |
| **Console text** | Developer running commands needing fast feedback | Are rule ID and location clear enough? |
| **HTML** | Reviewers wanting a browser-readable report | Does it link from findings to source and show scope? |
| **XML (tool-specific)** | Build integration, parsers, CI report collectors | Schema/namespace/version, escaped paths, suppressions |
| **JSON (tool-specific)** | Dashboards, APIs, or automated analysis | Which fields are optional; are line/column numbers reliable? |
| **SARIF** | Exchanging static-analysis findings between tools and standard-supporting review systems | Schema version, rule IDs, locations, fingerprints, flows |

**SARIF** (*Static Analysis Results Interchange Format*) is a standardized JSON format for exchanging static analysis results. It can describe the tool, rules, results, locations, and in some cases path/data-flow details. **Not every tool outputs SARIF directly**, and not every SARIF consumer renders all details identically.

### What can a finding contain?

```json
{
  "ruleId": "JAVA_EXAMPLE_NULL_001",
  "level": "warning",
  "message": "Receiver may be null before dereference",
  "file": "src/main/java/example/AccountService.java",
  "line": 42,
  "context": "caller -> guard -> dereference",
  "analysisScope": "selected commit and configured entrypoints"
}
```

This is **illustrative JSON**, **not a complete valid SARIF object**. Exact field names depend on the tool. A real SARIF object requires a standard structure, typically with `version`, `runs`, `tool`, and `results`; do not rename a `.json` file to `.sarif` and assume systems will parse it.

### Why not report only line and message?

A taint warning from an HTTP request to a SQL sink may require the **source–propagation–sink chain**. If the aggregator keeps only the sink line, the person fixing it may not know where the input originated. Preserve:
- Rule identity and property kind.
- Data source and sink, when provided by the analyzer.
- Trace call chain/steps.
- Source locations corresponding to the commit.
- Suppressed/triaged status.
- Severity/confidence supplied by the engine and how the organization maps them.

If the report has no trace, do not **infer** a call path from method names.

## 16. Normalizing Paths and Avoiding “Ghost Defects”

In CI, results may contain runner-absolute paths:

```text
/home/runner/work/project/service/src/main/java/Service.java
```

On a developer machine, it might be a different Windows path. Review systems should prefer **repository-relative paths** tied to the commit to link files accurately. Manage:
- Paths from generated sources versus original sources.
- Line numbers shifting due to formatting or patches.
- Character encoding, Unicode characters, and tabs.
- Bytecode classes lacking full source mappings.
- Multiple modules containing identically named files.
- The same rule/issue reported by multiple engines.

### Fingerprints and duplicate findings

A good fingerprint should remain stable when unrelated lines shift in a file, yet stay specific enough not to merge two distinct bugs. It can use rule ID, symbol, location/context, and tool-specific attributes.

**Do not rely solely on line numbers as permanent identifiers.** Shifting a line of code causes identical findings to be counted as new. Conversely, matching solely by `ruleId + file` can wrongly merge multiple defects within the same file.

Baselines and triage history must be **matched with verification**, not assuming fingerprints never change on tool upgrades.

## 17. Designing Quality Gates by Impact and Confidence

Not every finding should receive the same decision.

| Finding kind | Characteristics | Typically reasonable action |
| --- | --- | --- |
| **Compilation error** | Does not produce a valid artifact | Fail build |
| **Strong bug pattern in new code** | Clear evidence under semantics/contract | Fail or require fix before merge per policy |
| **High-impact security finding** | May impact security even without replay | Require review; may fail per risk policy |
| **Potential issue lacking full evidence** | CFG/model still allows defect possibility | Investigate, require triage; do not auto-label FP |
| **Style violation** | Breaks agreed conventions | Formatter, lint gate, or warning depending on goal |
| **Code smell/metric threshold** | Maintainability signal, not inherently a bug | Warn, review, schedule refactor |
| **Proven false positive** | Rule/model misunderstood in specific scope | Fix model/rule or narrow waiver |
| **Accepted true positive** | Real violation with risk acceptance decision | Assign owner/approver, scope, and review date/trigger |

For security, a tool's “High” label may represent **assumed impact**, not guaranteed exploitability. For code smells, “High” may be a **policy violation score**, not equivalent to a vulnerability. Reporting systems should surface **impact, confidence, and disposition** as distinct attributes when data permits.

### Conditional gate example

```text
IF analysis did not complete on required scope:
    result = INCOMPLETE
    prohibit treating result as a clean scan

ELSE IF confirmed high-impact new defect exists:
    result = FAIL (subject to formally approved exception policy)

ELSE IF new high-impact finding needs investigation:
    result = REVIEW_REQUIRED or FAIL under local risk policy

ELSE IF only approved low-risk style exceptions remain:
    result = PASS_WITH_RECORDED_EXCEPTIONS

ELSE:
    result = PASS
```

This is **policy pseudocode**, not a mandatory rule for every organization. Each threshold and approval authority must be clearly defined before enforcement.

## 18. New Code and Baselines: Reducing Legacy Debt Without Hiding Bugs

A multi-year project may have thousands of historical findings. Failing on everything immediately can keep CI perpetually red and incentivize mass suppression.

A practical strategy:

1. **Capture a baseline** with commit, analyzer version, rule config, and exact scope.
2. Categorize legacy debt by impact and owning team.
3. Apply stricter gates on **new or modified code**.
4. Do not assume all legacy findings are risk-accepted.
5. Schedule backlog reduction and dedicated checkpoints for high-risk security issues.
6. Ensure “existing” warnings do not mask a new issue merely due to similar fingerprints.

### A baseline is not a false positive

An existing NPE in legacy code can still be a **true positive**. Moving it into a baseline only **manages rollout order**; it does not turn it into a fixed bug. A proven false positive requires a different path: tuning the model or applying a narrow, evidence-backed suppression.

### Defining “new code” specifically

It can be based on:
- Lines added/modified in the PR.
- Touched files.
- Findings appearing for the first time after the baseline.
- A release period or reference branch.

These definitions differ. For instance, an old defect inside a method where another line was edited may count as “new” under file-scope policy but not under line-scope policy. **Document the definition and rationale**, avoiding metrics that only look consistent on a dashboard.

## 19. Triaging a Finding from IDE to CI

Nullness example:

```java
import java.util.Objects;

final class UserNames {
    static int count(String text) {
        Objects.requireNonNull(text, "text");
        return text.length();
    }
}
```

Suppose the IDE does not warn, but the CI bytecode scanner reports “possible NPE” at `text.length()`.

An inspection workflow:

1. **Verify identical code and build.** Are IDE and CI really on the same revision? Is there generated code or stale bytecode?
2. **Read the exact rule claim.** Is it warning about an NPE at `length()`, or warning that the method has a path throwing NPE?
3. **Inspect Java semantics.** `Objects.requireNonNull(text)` throws if `text` is null; on the normal path to `length()`, `text` is non-null.
4. **Inspect state at the sink.** There is no local reassignment of `text` or receiver mutation between the guard and the call.
5. **If warning at `length()`,** this may be a false positive caused by missing a guard postcondition model; do not add a redundant guard just to silence the warning.
6. **Fix the model if possible.** Add a “safe after guard” case and an “unsafe before guard” case.
7. **If a waiver is needed,** scope it solely to that finding, recording reason, evidence, owner, and trigger when the guard/model changes.
8. **Re-run CI** and verify that genuine NPE cases are still caught by the rule elsewhere.

What was proven is **not** that “`count(null)` never throws NPE”: on null input, it throws at the guard. Finding phrasing must be accurate about **location and property**.

## 20. Triaging a Security Trace: Source–Sink Path

Consider this JDBC snippet:

```java
void search(HttpServletRequest request, Connection connection)
        throws SQLException {

    String keyword = request.getParameter("q");
    String sql = "SELECT id FROM docs WHERE title = '" + keyword + "'";

    try (Statement st = connection.createStatement();
         ResultSet rows = st.executeQuery(sql)) {
        // Read results...
    }
}
```

The code assumes necessary imports/dependencies exist. If the handler genuinely receives requests and `keyword` is user-controlled, direct string concatenation into SQL creates an injection risk.

A good SAST report shows reviewers:

```text
Entrypoint: HTTP handler
Source: request.getParameter("q")
Propagation: keyword -> string concatenation -> sql
Sink: Statement.executeQuery(sql)
Concern: untrusted input influences SQL syntax
Required validation: route/config, input constraints, sink feasibility
```

If the pipeline only says “`executeQuery` is dangerous” without tracking the data source, confidence in a specific SQL injection is lower. Conversely, failing to craft an exploit payload in tests **is not enough** to call it a false positive.

Fix the root cause for **data values**:

```java
String sql = "SELECT id FROM docs WHERE title = ?";
try (PreparedStatement st = connection.prepareStatement(sql)) {
    st.setString(1, keyword);
    try (ResultSet rows = st.executeQuery()) {
        // Read results...
    }
}
```

After fixing, run integration tests with special inputs and compare results, while verifying the analyzer no longer finds an untrusted data path into **SQL syntax** at that sink. Do not suppress `Statement.executeQuery` repository-wide because of one specific warning.

## 21. Exceptions and Suppressions Must Be Governed

A suppression can:
- Silence a proven false warning.
- Hide an accepted style violation.
- Hide a real bug for which the team temporarily accepts the risk.
- Or **accidentally hide new bugs** when scoped too broadly.

Therefore, a minimum record should include:

| Field | Meaning |
| --- | --- |
| **Finding identity** | Rule ID, path/symbol, fingerprint if available |
| **Technical verdict** | `TRUE_POSITIVE`, `FALSE_POSITIVE`, or `UNKNOWN` |
| **Disposition** | Fix, improve model, suppress FP, temporarily accept TP |
| **Reason** | Why the decision is appropriate |
| **Evidence** | Trace, test, contract, CFG reasoning, configuration |
| **Owner/approver** | Who is accountable, who has approval authority |
| **Scope** | Specific finding/method/module and deployment target |
| **Review trigger** | Expiration date, new callers, contract change, analyzer upgrade |
| **Follow-up** | Bug fix, rule regression test, or migration ticket |

**Never convert an accepted true positive into a false positive** to lower open security issue counts. They answer two separate questions: whether the tool was right, and whether the organization accepts keeping the violation.

### Testing exception scope

If suppressing a rule on one line, create a **positive control** with a similar violation outside the scope and verify the rule still fires. This is especially important when suppressions use path regexes, global ignores, or broad rule categories.

Not every engine has the same waiver mechanism; translate governance principles into the syntax supported by the actual tool rather than using one generic annotation for everything.

## 22. Distinguishing Code Failures from Infrastructure Failures

A pipeline can turn **red** for many reasons:

| Situation | Example | Remediation direction |
| --- | --- | --- |
| **Code violation** | Naming rule or bug pattern configured to fail gate | Fix code/triage exception per policy |
| **Compilation error** | Type mismatch, invalid Java syntax | Fix build/code before trusting bytecode reports |
| **Analyzer configuration error** | Invalid XML ruleset, rule class fails to load | Fix configuration; no valid scan result yet |
| **Infrastructure failure** | Cannot download dependencies, runner disconnected | Rerun/fix infra; do not call bug an FP |
| **Timeout / resource exhaustion** | SAST scanned only half a module | Record `INCOMPLETE`; increase resources/partition scope safely |
| **Task skipped** | `checkstyleMain SKIPPED` due to wrong source root or task condition | Investigate cause and require coverage |
| **Report upload failure** | Engine finished but artifact failed to publish | Keep code check status and publish status separate |
| **Policy gate failure** | Valid findings exceed threshold | Triage rules and approvals; do not disable engine |

If the system does not distinguish failure kinds, reviewers may “fix CI” by disabling the analysis step. This turns an environment error into an **observability blind spot**.

**Fail-open** on scanner failure may suit non-critical rules under a dedicated policy, but never silently treat an incomplete critical security scan as clean. Document when fail-open applies and who approved it.

## 23. CI Performance: Do Not Turn Checks into a Burden

Static analysis can be expensive, especially with call graphs, points-to, path sensitivity, or SMT. A pipeline can be tiered:

- **Fast tier:** compile, essential unit tests, Checkstyle/formatting, fast source rules.
- **Medium tier:** PMD/SpotBugs, deeper checks on every PR or main build.
- **Deep tier:** interprocedural SAST, security, dependency review, or scheduled/branch scans aligned with risk policy.

Tiering does not mean “SAST runs rarely so security bugs may slip into production”. For sensitive components, a deep quality gate may be **mandatory before release**. Design based on risk and team commitments.

### Performance optimization techniques

1. **Incremental analysis** in the IDE when supported and properly cached.
2. **Build cache** for deterministic inputs; never reuse reports from the wrong commit/ruleset.
3. **Parallel task execution** when no artifact dependency exists.
4. **Selective scan** on PRs paired with periodic/full scans to guard against cross-module misses.
5. **Pin versions and cache dependencies** to avoid repeat work, while checking cache integrity.
6. **Explicit budgets:** timeout, memory, max path depth; if hit, the report must declare the analysis incomplete.
7. **Deduplicate findings** in the aggregator rather than running redundant noisy rules.
8. **Track per-step duration**, skip rates, and tool failures by module.

### Risk of diff-only scanning

A bug can live in an old file yet become reachable only after a PR adds a new caller. If only edited lines are scanned, an interprocedural source–sink path can be missed. Thus, **new-code gating** is a prioritization mechanism, not necessarily the **entire scope of data-flow analysis**.

## 24. Reproducibility and Version Changes

Reports can only be compared fairly across two runs when you know:

- **Commit and branch** analyzed.
- **JDK/toolchain** and language level.
- **Build tool/Wrapper** and plugin versions.
- **Analyzer version**, rule IDs, enabled rules, and configuration hash.
- **Classpath/dependency versions**, generated sources, and annotation processing.
- **Entrypoints**, source roots, bytecode artifacts, and environment profile.
- **Resource budgets**, timeouts, and analysis mode.
- **Policy gate**, baseline, and applied suppressions.

For example, after upgrading SpotBugs, warnings drop 100→40. This could happen because the engine reduced false positives, a rule was removed/recategorized, an artifact was skipped, a timeout was shortened, or suppression matching changed. **Do not conclude the code improved from the number 40** without comparing configurations.

### Positive/negative control suite

When changing rules/configs, keep a set of sample cases:

```java
// Positive control for nullness:
static int unsafe(String x) {
    return x.length();      // If null is a valid input, this is an NPE risk.
}

// Negative control at dereference:
static int guarded(String x) {
    Objects.requireNonNull(x);
    return x.length();      // Cannot dereference null on the normal path.
}
```

Specify the **input contract** and rule claim. Rule tests must verify that defective cases are detected and safe cases are not misreported, while confirming the analyzer actually runs on the sample code.

## 25. Generated Code, Tests, and Multiple Modules: Scope Must Be Explicit

A large Java system may have:

```text
root
├── api
├── domain
├── application
├── infrastructure
└── worker
```

It may contain:
- Generated DTOs, mappers, or sources from annotation processing.
- Test utilities with conventions different from production.
- Modules that do not produce executables but provide **library APIs**.
- Modules packaged separately by deployment unit.
- Dependency bytecode loaded across multiple class loaders.
- Framework configurations generating callbacks or proxies.

A `PASS` report for `api` and `domain` **does not automatically apply** to `worker`. Even if `worker` is not an HTTP entrypoint, it can be a scheduled task or message listener.

### Generated code: do not apply one blanket policy

You can exempt generated code from some **style rules** because manual edits do not persist, while keeping generated code in **data-flow context** if it handles input or connects flows to sinks. Excluding generated sources from every scanner just to cut noise can cause false negatives.

### Test code: distinct goals

Naming/import rules and some bug checks can apply to tests, without necessarily applying every production security assumption. Test code may deliberately contain dangerous inputs to test validators. Even so, dangerous commands in tests can still leak secrets or break CI environments; never assume tests are always “harmless”.

## 26. Securing the Analysis Pipeline Itself

A scanner running in CI is also **software** reading source, artifacts, and sometimes sensitive data. Therefore:

- Use plugins/analyzers/dependencies from trusted sources; pin and review updates.
- Minimize permissions and secrets on jobs processing untrusted PR code.
- Do not send source or sensitive results to unapproved external endpoints.
- Control report access: traces may reveal internal paths, code fragments, or component names.
- Separate read-only code jobs from jobs authorized to upload reports or update PR status.
- Never execute scripts extracted from reports as shell commands.
- Check vulnerabilities in build plugins as well as application dependencies.
- Enforce artifact retention policies to avoid leaking reports or losing evidence too early.

This is **supply-chain and CI security** governance. It complements static analysis; it does not prove the Java source is safe.

## 27. Roadmap for Introducing Static Analysis to an Existing Project

A phased rollout approach:

### Phase 1 — Survey current state

- Identify Java modules, source sets, JDKs, and build tools.
- Inventory existing checks: compiler warnings, Checkstyle, PMD, bytecode scanners, SAST, dependency checks.
- Record which checks run only locally/in IDE versus in CI.
- Measure modules actually scanned, durations, and task failure/skip rates.
- Identify critical risks: public APIs, HTTP handling, SQL, financial logic, user data.

### Phase 2 — Standardize rules and configs

- Select valuable rulesets, avoiding duplicate or conflicting rules.
- Pin engine/plugin versions and JDK.
- Set source/style policies for main/test/generated code.
- Build positive and negative controls.
- Define report format, rule IDs, and severity/confidence mapping.

### Phase 3 — Feedback in IDE and local build

- Enable fast, useful warnings in the IDE.
- Document how developers run consistent local tasks.
- Train on classifying false positives, true positives, and accepted risks.
- Do not enforce everything at once if the backlog is huge.

### Phase 4 — CI in observe mode

- Run scans on the exact artifacts in pull requests.
- Archive reports; measure FP rate, new issues, and scan time.
- Verify scope completeness and ensure tasks are not skipped.
- Capture a baseline of legacy findings without auto-accepting their risk.

### Phase 5 — Evidence-based quality gates

- Block compilation errors and selected high-confidence/high-impact rules.
- Require review on high-risk security findings.
- Maintain narrow exceptions with owners and review milestones.
- Monitor impact on PR lead time, suppression rate, and real defects prevented.

### Phase 6 — Continuous improvement

- Analyze noisy warnings and improve models/rules.
- Turn recurring findings into appropriate unit/integration tests.
- Audit misses after incidents.
- Review baselines, expired waivers, and new entrypoints.
- Track metrics against production defect history, not just total warning counts.

## 28. Common Configuration and Interpretation Mistakes

| Misconception | Why it is wrong | What to do |
| --- | --- | --- |
| “Green in IDE means green in CI.” | Engine, project model, and scope may differ | Compare config, classpath, rules, and reports |
| “Compile succeeded so there are no bugs.” | Compiler does not check all runtime properties | Add tests and appropriate bug/security analysis |
| “`check` ran so every scanner ran.” | External plugins may not be wired as tasks | Inspect task graph and reports |
| “SpotBugs scans source so no build needed.” | Tool analyzes bytecode | Compile first; verify class files |
| “HTML report exists so gate blocked.” | Reporting and fail policy differ | Check exit status and lifecycle binding |
| “0 warnings means safe code.” | Rules/files may be missing or suppressed | Verify scan validity |
| “High warning is a certain security bug.” | Severity/confidence are not uniform | Read claim, trace, and contract |
| “Every warning must fail the build.” | Style/smell/metric differ from bugs | Design policy by impact |
| “Diff-only scan misses no new bugs.” | New call paths can traverse legacy code | Combine broad analysis with new-code gating |
| “Baselines erase old debt.” | They only classify discovery timing | Assign owners and debt-reduction plan |
| “Suppression fixes the bug.” | It only changes the report | Fix code/model or govern exception |
| “Generated code needs no analysis.” | It can participate in data flows and sinks | Partition policy by tool/property |
| “Upgrading analyzer only changes counts.” | Rules, AST, call graph, and fingerprints change | Run regression tests and record metadata |
| “Scanning `main` covers all services.” | Framework callbacks may be unmodeled | Verify HTTP/listener/scheduler roots |
| “Task skipped with job success is fine.” | Critical modules may be unscanned | Report incomplete or fix scope |
| “Lowering timeout for speed is harmless.” | Results may be truncated | Tier scans, set budgets, and report limits |

## 29. Practice Exercises and Answers

### Exercise 1 — Choosing the right tier

A Java project has two needs: checking `UpperCamelCase` class names and detecting SQL injection risks from HTTP parameters to JDBC sinks. Which tool types and execution tiers do you choose?

**Suggested answer:** Naming is a source/style rule suited for IDE and local builds, then gated in CI if policy requires. SQL injection requires source–sink/data-flow and framework/API models; it can provide IDE feedback if the engine supports it, but an appropriate scan in CI or before release is essential. A formatter does not replace taint analysis.

### Exercise 2 — What does Checkstyle PASS mean?

The pipeline runs Checkstyle on `src/main/java` and reports no violations. Can you conclude that test code follows conventions and the application has no NPEs?

**Suggested answer:** No. You only know the enabled conventions reported nothing within the scanned scope. `src/test/java` is unverified; runtime NPE properties require different checks.

### Exercise 3 — Gradle check task

A project has the `java`, `checkstyle`, and `pmd` plugins, and CI runs `./gradlew check`. Why must you still inspect the task graph/logs?

**Suggested answer:** You must confirm source sets, tasks created/skipped, configs, and rule versions. External scanners like SpotBugs/SAST do not appear automatically just because `check` passed; some modules may also lack the plugin.

### Exercise 4 — Bytecode scanner reports no classes found

CI runs a bytecode analyzer before `compileJava` and reports 0 classes scanned. Is this a safe result or a pipeline error?

**Suggested answer:** This is an **incomplete/invalid scan**, not “no bugs”. Compile the right artifact and wire dependency order before scanning.

### Exercise 5 — Maven generates report while build stays green

`mvn verify` succeeds, and the report directory shows 14 Checkstyle warnings. Did the build necessarily check and block those warnings?

**Suggested answer:** No. Only a reporting goal may have run, or the gate config did not fail. Inspect goals, execution bindings, fail options, logs, and exit code—not just report existence.

### Exercise 6 — What is SARIF?

Why cannot an arbitrary JSON file automatically be treated as valid SARIF?

**Suggested answer:** SARIF has a standard schema requiring specific data structures such as version info, runs, tool/results, and specified locations. Arbitrary JSON lacking these fields/shapes does not become compatible merely by changing the file extension.

### Exercise 7 — “0 findings” after config change

After enabling caching and refactoring the pipeline, findings drop from 80 to 0. What do you verify before reporting success?

**Suggested answer:** Compare commit, analyzer/rule version, ruleset, source sets, classpath, roots, compiled artifacts, timeouts, task status, suppressions/baseline, and scanner output. Use a positive control to confirm real defects are still detected.

### Exercise 8 — Warning after guard

```java
static int length(String x) {
    Objects.requireNonNull(x);
    return x.length();
}
```

The scanner warns about NPE at `x.length()`. Should you automatically add another `if (x != null)`?

**Suggested answer:** Not needed if the guard semantics hold and there is no reassignment. On the path to `length()`, `x` is non-null. Check the rule claim and model summary, and use a narrow waiver if needed. Still, `length(null)` throws NPE at the guard.

### Exercise 9 — New code and bug in legacy code

A PR modifies only a controller to call a legacy method containing a SQL sink with request input. A diff scan inspects only the controller lines without entering the old callee. Why might it miss the bug?

**Suggested answer:** The source–sink flow traverses **legacy code** yet becomes reachable from a new entrypoint. A gate evaluating “new bugs” does not mean the engine only needs to analyze new lines. Call graph/data-flow analysis beyond the diff is required when the property demands it.

### Exercise 10 — When to fail for infrastructure?

The analyzer cannot download a dependency and skips the `worker` module, then outputs “SUCCESS/0 warnings”. Should a critical security gate pass?

**Suggested answer:** Do not treat this as a clean scan. Report incomplete or fail per policy, fix dependency/classpath issues, and rerun. Distinguish infrastructure failure from code violations and record the missing metadata.

### Exercise 11 — Two warnings on the same line

Checkstyle warns about a non-conforming variable name while SAST warns that input may reach a SQL sink on the same line. Can they be merged into one finding?

**Suggested answer:** No. The two rules check **different properties**, with different remediation and impact. Deduplicate only when confirmed to represent the same defect/root cause, not merely sharing `file:line`.

### Exercise 12 — Baseline decisions

A project has 400 legacy warnings and 5 new warnings. Can the 400 warnings be placed in a baseline so CI focuses on new code? What must be done to avoid hiding real risks?

**Suggested answer:** A baseline can be used to manage legacy debt, provided version/scope are stored, high-risk items are triaged, and owners plus a backlog reduction plan exist. Do not label them all false positives. Ensure new findings do not falsely match old baseline entries.

### Exercise 13 — Generated source

A generated mapper has many `LineLength` violations, yet sits between an HTTP request and a SQL sink. Should the entire generated module be excluded from every scanner?

**Suggested answer:** No. You can apply style exemptions to generated code to reduce noise, while retaining the code/bytecode or summaries in data-flow tools to preserve source–sink paths. Verify each tool's scope.

### Exercise 14 — Choosing merge criteria

A PR has one unverified high-impact security finding, two definite naming violations, and one complexity metric above threshold. How do you prioritize?

**Suggested answer:** Review the security finding and source–sink path first; decide fail/review per risk policy. Naming can use a formatter/lint gate. Complexity metrics are maintainability signals, not proof of bugs. Never let style severity replace security risk verification.

### Exercise 15 — SpotBugs and classpath

A bytecode analyzer scans a module successfully without required dependency JARs. How can reliability be affected?

**Suggested answer:** A missing classpath can break or omit type/call resolution, degrading inference and producing FPs or FNs depending on the rule. Inspect missing-class logs, classpath, and artifacts before trusting the result.

### Exercise 16 — Exception policy

A nullness finding is confirmed as an FP because the analyzer does not understand `requireNonNull`. The team wants to disable the entire nullness rule so CI goes green. What do you recommend?

**Suggested answer:** Prefer fixing the model/library summary with positive/negative regression cases. If not possible yet, suppress that specific finding with evidence, an owner, and a trigger when the guard/analyzer changes; keep the rule active for other nullness defects.

### Exercise 17 — Result transparency

CI reports 12 warnings: 7 have approved waivers, 3 are verified FPs, and 2 are unknown. Can you write “5 real defects remaining”?

**Suggested answer:** No. Approved waivers could be TPs or FPs; 3 verified FPs are not runtime bugs; 2 unknowns are inconclusive. Separate **technical verdict** from **disposition** before summing TP/FP counts.

### Exercise 18 — Creating a rollout checklist

You own a multi-module Java project with no analyzers in CI yet. List verifiable setup steps.

**Suggested answer:** Choose goals/rules, inventory modules/source sets, pin JDK and tool versions, create shared configs, enable fast IDE feedback, configure Gradle/Maven tasks and bytecode dependencies, use positive/negative controls, run CI in observe mode, verify coverage, establish an accountable baseline, define gates/risk owners, archive reports, and re-verify on version upgrades.

## 30. Daily Operations Checklist

Before treating Java static analysis results as trustworthy, confirm:

- **Right target:** Is the rule checking style, program bugs, security, or metrics?
- **Right code:** Do commit, modules, source sets, generated sources, and bytecode artifacts match?
- **Right environment:** Are JDK, Gradle/Maven, classpath, framework config, and entrypoints accurate?
- **Right tool:** Are analyzer version, ruleset, disabled rules, exclusions, and library summaries verified?
- **Actually executed:** Did the task finish without skips, timeouts, or unapproved fail-open behavior?
- **Useful reports:** Are rule ID, location, source/sink and trace (when available), and severity/confidence included?
- **Reasonable gate:** Are compilation errors, high-risk issues, style, smells, and metrics distinguished?
- **Transparent exceptions:** Is it a proven FP or accepted TP, with owner/approver and review trigger?
- **Regression coverage:** Are similar real defects still detected after model/suppression edits?
- **Follow-up plan:** Is there a code fix, model fix, investigation, or controlled risk acceptance?

## 31. Summary

Integrating static analysis means building **a feedback and decision system**, not just installing a plugin and counting warnings.

- **IDE** catches issues early and surfaces warnings on the right line; it needs speed and low noise.
- **Build** provides reproducible execution, wiring source checks, compiler plugins, tests, and bytecode analyzers in the right order.
- **CI** enforces merge/release conditions, publishes reports, tracks scope, and manages baselines and evidence-backed exceptions.
- **Reports** must tell not only *how many findings exist*, but *what the tool scanned, which version ran, what evidence was found, and what limits applied*.
- **Quality gates** should separate scan validity from finding severity, confidence, and disposition; never assume a warning count of 0 means safety.
- **Continuous improvement** requires testing rules/models, reviewing false positives/negatives, upgrading tools with verification, and preserving real bug detection.

**Remember:** A good static analysis pipeline helps developers **fix real bugs early**, keeps teams from **drowning in false warnings**, and prevents CI from **missing scope or silently hiding risk**. Its value lies in **semantics, evidence, scope, and post-warning action**, not merely a green badge on a pull request.
