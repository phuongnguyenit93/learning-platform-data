# Verifying Which Files, Classes, and Rules Were Actually Analyzed

## Learning Objectives

A Java static analysis run ending with **“0 findings”** can mean many things: the code was scanned and no violations were found, the buggy file was out of scope, the class was never compiled, the rule was disabled, warnings were filtered from the report, or analysis never completed. Therefore, before trusting a clean result, verify **exactly which targets and rules the tool processed**.

In the **Analysis Scope** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this lesson focuses on proving that a file, a Java class, and a bug-detection rule actually participated in an analysis run. The material connects source/bytecode, CFGs, control–data flow, interprocedural analysis, false positives/false negatives, and integrating tools into IDEs, builds, and CI.

After this lesson, you can:

1. Distinguish **a file existing on disk in the repository**, **a file selected for analysis**, **a compiled class**, and **a class scanned by the analyzer**.
2. Verify three separate conditions: **code target included**, **rule enabled**, and **analysis run completed without hiding results**.
3. Distinguish classpaths used for **dependency resolution** from class sets treated as **analysis targets**.
4. Pinpoint the cause of a “0 issues” report when source code contains a clear bug path.
5. Design **positive controls** and **negative controls** to calibrate rule configuration without risking production code.
6. Record scan scope evidence in pull requests and CI so “no errors reported” is not confused with “proven safe.”

## 1. Three Layers of Questions Before Trusting a Report

For an expected warning in `ScopeProbe.unsafeLength`, we need three layers of evidence:

| Verification layer | Question to verify | Appropriate evidence |
| --- | --- | --- |
| **File / source code** | Is the Java file in the source set or file list scanned by the task? | Task input list, include/exclude config, normalized paths |
| **Class / analyzed code** | Was the corresponding class compiled and passed as an **analysis target**? | Matching `.class` artifact, target class list, tool processing logs or stats |
| **Rule / detection capability** | Is the needed rule enabled, applicable to this code, and run to completion? | Effective rule configuration, logs/rule metadata, positive control, completion status |

Beyond these three lies a fourth crucial layer: **whether the warning actually surfaced in the output**. A finding may have been generated yet hidden from the UI by baselines, suppressions, severity thresholds, or display filters.

Never equate:

```text
File exists on disk
    ≠ File is an analyzer input
    ≠ Class was compiled
    ≠ Class is an analysis target
    ≠ Rule executed on that class
    ≠ Rule explored all feasible bug paths
    ≠ Finding is displayed in the final report
```

**Core takeaway:** seeing no warnings is merely an observation at the **output**. Proper interpretation requires walking backward through the pipeline with evidence at each link.

## 2. Understanding the Java Analysis Pipeline

Two kinds of tools take inputs differently:

- **Source/AST analysis:** consumes `.java` files, syntax trees, or compiler state; can run in IDEs or during builds.
- **Bytecode analysis:** consumes compiled classes in `.class` files or JARs, reasoning over instructions/CFGs; one Java file can produce multiple class files.

A conceptual pipeline:

```mermaid
flowchart TD
    S["Repository: source / generated source / tests"] --> B["Build selects source sets, compiler, and dependencies"]
    B --> I{"Analyzer type?"}
    I -- "Source / AST" --> T["Target is selected files/ASTs"]
    I -- "Bytecode" --> C["Compile to .class / JAR"]
    C --> K["Select target classes to scan"]
    T --> R["Effective rule set and configuration"]
    K --> R
    R --> E["Execute applicable rules"]
    E --> F["Raw findings + run status"]
    F --> L["Suppressions, baseline, severity, report filters"]
    L --> O["IDE / build / CI report"]
```

This diagram is a general model, **not a claim that every analyzer follows these exact steps in this order**. Some tools lint directly inside the compiler, some process bytecode post-build, and some apply suppressions before emitting findings. What remains constant is verifying **the inputs, rules, and outputs** of the specific tool in use.

### 2.1. `.java` Files Do Not Correspond One-to-One with `.class` Files

```java
// Source file: ScopeProbe.java
package example.audit;

public final class ScopeProbe {
    private ScopeProbe() {}

    static final class Holder {
        String name;
    }

    public static int unsafeLength(boolean missing) {
        String value = missing ? null : "ok";
        return value.length();
    }
}
```

After compilation, outputs may include:

```text
example/audit/ScopeProbe.class
example/audit/ScopeProbe$Holder.class
```

One source file can produce multiple classes (nested/anonymous/local classes, compiler-generated members). Conversely, classes from dependency JARs can be seen by the analyzer **without any `.java` file in the repository**.

If a bytecode report lists only class names, you cannot directly infer that every source file in the package was processed. Some tools use `SourceFile` attributes, line numbers, or debug metadata to map findings back to source; metadata can be absent or incomplete.

## 3. Building a Java Scenario to Verify

Suppose a hypothetical repository has the layout:

```text
repository/
├── orders/
│   ├── src/main/java/example/orders/ScopeProbe.java
│   ├── src/main/java/example/orders/OrderService.java
│   ├── src/test/java/example/orders/ScopeProbeTest.java
│   └── build/classes/java/main/example/orders/ScopeProbe.class
└── shared/
    └── src/main/java/example/shared/NumberRules.java
```

These are **illustrative paths**, not files provided in the current workspace. Actual output directories depend on the build tool and project.

In `ScopeProbe.java`, a snippet is crafted intentionally to reproduce a bug:

```java
package example.orders;

public final class ScopeProbe {
    private ScopeProbe() {}

    public static int unsafeLength(boolean missing) {
        String value = missing ? null : "ok";
        return value.length();  // NPE if missing == true.
    }

    public static int safeLength(boolean missing) {
        String value = missing ? null : "ok";
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

On a Java runtime:

```java
ScopeProbe.unsafeLength(true);   // NullPointerException
ScopeProbe.unsafeLength(false);  // 2
ScopeProbe.safeLength(true);     // 0
ScopeProbe.safeLength(false);    // 2
```

**There is a real runtime bug** in `unsafeLength` when `missing=true`. Yet this **does not guarantee** any given analyzer will report it: it must see the class, have an appropriate rule, support the required inference, avoid filtering it out, and complete that portion.

### 3.1. Two Different Questions

**Question A:** “Does the program have a path that throws an NPE?”

**Answer:** Yes—the `missing=true` branch assigns `value=null` and calls `value.length()`.

**Question B:** “Why did scan X not report the NPE?”

**Cannot be answered from source code alone.** You must inspect scope, build, rules, and run/report. This lesson focuses on **Question B**.

## 4. Verifying That the **File** Is Actually an Input

For a source-scanning tool, the first step is confirming `ScopeProbe.java` belongs to the **actual input file set**.

### 4.1. Repository Paths Are Not Necessarily Tool-Processed Paths

For example, a task might scan only:

```text
includes:
    orders/src/main/java/**/*.java

excludes:
    **/generated/**
    **/legacy/**
```

The selection can include `orders/src/main/java/example/orders/ScopeProbe.java` while excluding `orders/src/test/java/example/orders/ScopeProbeTest.java`. If reconfigured to exclude `**/orders/**` or select only `shared`, `ScopeProbe.java` ceases to be a target.

**This is pseudo-configuration for explanation, not standard syntax shared across all analyzers.** To know which includes/excludes actually take effect, inspect the merged configuration after Gradle/Maven/plugin/IDE layers combine.

### 4.2. Common Ways a File Gets Skipped

- Task scans only `src/main`, while the bug sits in `src/test` or a custom source set.
- Bug is in module `orders`, while the pipeline invokes tasks only on `shared`.
- A plugin defines `include`/`exclude`, globs, or filters differing from the build compiler.
- The file is generated by an annotation processor after the source scan runs.
- Unsaved edits in the IDE; the analyzer reads a different on-disk vs. in-editor version.
- Source file lies outside selected roots or is a symlink handled per tool-specific rules.
- CI checks out a different revision than what is viewed locally.
- Environment-specific settings such as profiles, task variants, or changed-files-only mode.

### 4.3. Reliable Evidence That a File Was Inspected

Prioritize evidence from the **run itself**:

1. Resolved input source list after filters apply.
2. Logs naming the file or plugin task inputs/reports.
3. Per-file rule execution logs, if supported by the tool.
4. A report or analysis containing a finding tied to that file—noting that a finding **proves a code region was examined**, not automatically that every method/path in the file was fully analyzed.

If a tool emits no per-file scanned list, you can verify only **indirectly** via configuration, task inputs, artifacts, and control tests. Document the exact strength of evidence rather than inventing metrics the tool does not output.

## 5. Verifying That the **Class** Was Compiled and Targeted by the Analyzer

For bytecode analyzers, seeing `ScopeProbe.java` in the source tree is not enough. Verify:

```text
Correct source revision
    → compiler actually compiles relevant sources
    → produces matching .class/JAR
    → analyzer task selects that artifact as target
    → analyzer processes expected class or method
```

### 5.1. “On the Classpath” Differs from “Scanned”

Suppose `orders` depends on library `shared.jar`. Some analyzers use `shared.jar` **to resolve types or calls**, while scanning only `orders/build/classes/java/main` as targets.

Two input roles:

| Category | Role | What must not be inferred |
| --- | --- | --- |
| **Analysis targets** | Classes actively checked by rules | Does not by default include every JAR on the classpath |
| **Auxiliary classpath/dependencies** | Supplies type, method, hierarchy, or summary definitions | Presence for resolution does not mean dependency classes are scanned as targets |

A tool may use dependencies for interprocedural reasoning while still restricting **direct issue reporting** to project classes. How targets vs. auxiliary inputs are separated **depends on the tool**.

### 5.2. How to Verify a Target Class

1. Confirm the fully qualified name: `example.orders.ScopeProbe`, not just the filename.
2. Check the matching artifact, e.g. `example/orders/ScopeProbe.class`, in the output directory/JAR the analyzer is configured to read.
3. Verify the artifact was built from the **current source revision**, not a stale output.
4. Verify the analyzer task selects the right source set, variant, and output directory/JAR.
5. Check class/package/method filters in the analyzer, if any.
6. If verbose logs exist, look for evidence the tool actually processed `example.orders.ScopeProbe`.
7. Without verbose logs, verify via a **positive control** run on that class or an identically processed class under the matching rule type.

### 5.3. Avoid Inspecting Stale Artifacts by Mistake

A common reason developers think “the rule missed the bug” is that **the analyzer ran on stale bytecode**. For example, `ScopeProbe.java` was fixed or edited, yet the analysis task read an older JAR.

A clean build, when appropriate, helps verify the source → class relationship. Requiring `clean` on every build is not the only answer: sound incremental builds enforce valid input/output tracking; what matters is knowing **which artifact** the analyzer used.

### 5.4. Class Absent Because Compilation Failed

If compilation fails, a bytecode analysis task may:

- Not run because its dependency task failed.
- Run against some stale artifacts if the pipeline allows it.
- Run on an incomplete class set.
- Be skipped or marked failed.

Never interpret “0 warnings” in that scenario as a successful scan. Check **build and analyzer task statuses**, not merely a report file left on disk from an earlier run.

## 6. Verifying That the **Rule** Was Enabled and Applied

Proving `ScopeProbe.class` was a target is still **insufficient** to expect an NPE warning.

A rule detecting this path must:

- Be **enabled** in effective configuration, not excluded by rule ID, category, profile, or filter.
- Apply to the chosen code and behavior; e.g., a nullness rule may recognize only specific NPE patterns or require nullness contracts.
- Have enough control-flow and value info about `value`.
- Not be disabled on the method/file/class by an analyzer-recognized suppression.
- Run within budgets and scope sufficient to reach the sink.
- Survive into the final report after all filters/baselines (if a finding is emitted).

### 6.1. A “Seemingly Related” Rule May Not Recognize This Pattern

Suppose we enable a rule named “Avoid null return from methods.” That rule checks **returning null**, not **dereferencing null**. In `unsafeLength`, `length()` can throw an NPE, yet there is no `return null`.

To calibrate accurately, know the exact:

```text
Actual tool rule ID / name
Checked property
Supported / unsupported patterns
Applicability conditions (scope/types/APIs)
Severity / confidence
Suppression / filtering mechanism
Rule / analyzer version
```

**Never invent a rule ID and treat it as proof** that the tool implements that rule. In this lesson, names like `POSSIBLE_NULL_DEREFERENCE` are **conceptual names**, not official IDs of SpotBugs, Error Prone, or other tools.

### 6.2. Enabling a Rule Differs from Emitting a Finding

A rule may have **run without detecting** because the algorithm could not deduce the bug path, due to semantic limits, or because the pattern did not match. Conversely, the rule may have **detected it while the finding was hidden**.

| Stage | Example | Appropriate conclusion |
| --- | --- | --- |
| Rule disabled | Profile omits nullness rules | No analysis was performed for that rule |
| Rule enabled, code out of scope | Source/class is not a target | No conclusion on that code |
| Rule enabled and class is target | Ran, yet pattern lacked required conditions | Check scope, capabilities, and trace |
| Rule produced a finding | Baseline/suppression hides it from current report | Must not say “no violations were detected” |
| Rule ran, zero findings, run completed | No violations found within model and scope | Does not automatically prove entire program safe |
| Run timed out or incomplete | Lacks complete proof | Result is **inconclusive** for unexamined parts |

### 6.3. “Effective Configuration” Differs from Any Single Config File You Open

In a multi-module project, rule configuration can come from:

- Repository root config.
- Gradle/Maven plugins applied to a specific module.
- Environment profiles, CI variables, task arguments.
- Per-source-set, class, or file overrides.
- Suppression and baseline files.
- IDE settings independent of CLI tasks.

Opening one config file and seeing a rule name is **insufficient proof the rule actually ran**. Inspect the merged configuration logged at execution time or run a controlled experiment on the exact task.

## 7. Where Warnings Disappear: Detection, Suppression, and Reporting

A scanning pipeline can have multiple filtering layers:

```text
Feasible bug in code
    ↓
Can the rule analyze it?
    ↓
Does the rule emit a finding?
    ↓
Is the finding suppressed?
    ↓
Is the finding in baseline/accepted issues?
    ↓
Severity, confidence, category, or changed-files filter
    ↓
Report / UI / CI quality gate
```

Consequently:

- **“0 findings in the viewed report”** does not guarantee an empty raw result.
- **“CI pass”** may mean only that the quality gate had no findings above threshold, not that the analyzer found zero issues.
- **“No new issues”** can still leave old bugs in the baseline.
- **“Suppressed issue”** typically means the rule was instructed not to report/treat that site differently; suppression rationale must be reviewed.
- A report file on disk may be a **stale artifact** from an earlier run.

### 7.1. Do Not Confuse Severity with Whether the Rule Ran

Suppose CI fails only on high-severity findings. A medium-severity warning may be detected and saved in the report while the pipeline exits cleanly. Check **raw findings** and CI threshold policies, not merely the green job status.

Conversely, a tool will not emit findings for a disabled rule even if severity is configured high. Severity governs **prioritization/display**, not rule activation verification.

## 8. Three-Dimensional Verification Table: File × Class × Rule

Return to `ScopeProbe.unsafeLength(true)`. We can build a table of hypotheses:

| Scenario | File/source | Class target | Appropriate NPE rule | Interpretation if “0 findings” |
| --- | --- | --- | --- | --- |
| A | Yes | Yes | Yes, run completed | Check detection capabilities and filters |
| B | **No** (source analyzer) | N/A | Yes | No conclusion for that file |
| C | In repository | **No** (bytecode analyzer) | Yes | No conclusion for that class |
| D | Yes | Yes | **Disabled or inapplicable** | Cannot expect a warning from that rule |
| E | Yes | Yes | Yes, yet run **timed out** | Incomplete conclusion |
| F | Yes | Yes | Yes, raw finding suppressed | UI may look clean despite detection |
| G | Yes | Yes | Yes, bug path analyzable | A finding is plausible, not guaranteed across all tools |

Every cell requires **concrete evidence** rather than inferring from issue counts. For source tools, “Class target” may become “AST/method analyzed”; for bytecode tools, “File/source” may be source-mapping traceability rather than a direct input.

### 8.1. Method-Level Scope Sometimes Matters More Than Class-Level Scope

An analyzer may:

- Analyze every method in a class.
- Start from a set of entry points and follow only reachable methods.
- Select partial classes via changed-method mode or custom rules.
- Enforce call-depth, path, or state-count caps.

Even when `ScopeProbe.class` is in the target set, **method `unsafeLength` may not be explored deeply enough**. Check method-level coverage or rule limits where available.

## 9. Positive and Negative Controls for Calibrating Analysis

A **positive control** is code intentionally containing a clear violation of the rule being verified. A **negative control** is similar code satisfying the contract. Together they verify baseline configuration and behavior.

In an **isolated fixture, never mixed into production**, you might use:

```java
package example.auditfixture;

public final class NullRuleControl {
    private NullRuleControl() {}

    // Positive control: reproducible NPE.
    public static int violation() {
        String text = null;
        return text.length();
    }

    // Negative control: value guaranteed non-null.
    public static int compliant() {
        String text = "safe";
        return text.length();
    }
}
```

Controlled experiment:

1. Place the fixture in the **same source set and target scope** the rule is expected to scan, or intentionally create two source sets to compare.
2. Ensure the fixture is compiled/selected per the analyzer type in use.
3. Enable a rule **confirmed to support unconditional null dereferences**; check rule documentation.
4. Run the exact task with the exact effective configuration as the environment being verified.
5. Inspect raw reports, filters, and completion status.
6. If the positive control emits a warning, you have evidence the pipeline **can catch at least that pattern** in the fixture.
7. If the negative control stays quiet, you gain a signal of rule specificity on the chosen pattern.
8. Afterward, never leave intentional defects in production code or permanent baselines.

**Important limitation:** catching a positive control **does not prove** the analyzer catches every NPE, every class, or every interprocedural path. It is a minimal integration check for a **specific configuration and bug pattern**.

### 9.1. When the Positive Control Is Not Reported

Do not jump to “algorithm false negative.” Investigate step by step:

```text
Is fixture in the selected source set?
    ↓
Was fixture compiled to the latest class (if needed)?
    ↓
Is the class an analysis target?
    ↓
Is the rule enabled and supporting this pattern?
    ↓
Did the run complete without timeout/skip?
    ↓
Was the finding hidden by suppression/baseline/filter?
    ↓
If all checks PASS and no finding appears:
    only then investigate analyzer/rule limits or bugs.
```

If there is still no finding, that is grounds to **investigate further**, not proof the code is safe.

### 9.2. Runtime Testing Helps Yet Does Not Replace Scope Checks

With JUnit 5:

```java
package example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ScopeProbeTest {
    @Test
    void unsafeBranchHasARealException() {
        assertThrows(NullPointerException.class,
                () -> ScopeProbe.unsafeLength(true));
        assertEquals(2, ScopeProbe.unsafeLength(false));
    }

    @Test
    void safeBranchHandlesNull() {
        assertEquals(0, ScopeProbe.safeLength(true));
        assertEquals(2, ScopeProbe.safeLength(false));
    }
}
```

These tests prove behavior for **the tested inputs**, yet tell nothing about which static rules ran or which classes were scanned. Likewise, having an analyzer finding does not mean tests ever ran.

## 10. Example Verification Steps in a Gradle Java Project

This section **illustrates workflow only**; running Gradle is not required while authoring Knowledge content. Task names, reports, and configurations depend on plugins installed by the project.

### 10.1. First Inspect Which Tasks Actually Exist

```powershell
./gradlew tasks --all
```

A project using the SpotBugs plugin and Java plugin typically defines tasks like `spotbugsMain` and `spotbugsTest`; these are callable only if that plugin and task are configured. Do not copy task names from examples into a project without that plugin.

Example command to check production targets **if the task exists**:

```powershell
./gradlew clean classes spotbugsMain
```

Gather more than just the exit code:

- Did `classes` run cleanly and produce outputs?
- Was `spotbugsMain` actually **executed**, **up-to-date**, **from-cache**, or **skipped**? Each status must be interpreted against build inputs/outputs.
- Did task inputs include compiled classes of the expected source set?
- Is there a fresh report for the right task/commit, rather than a leftover report from an older run?
- Do plugin rules/filters allow the relevant bug pattern to run on the selected classes?
- If per-class proof is needed, check verbose/debug outputs or detailed reports if supported by the plugin/tool; **never assume** every task prints a class list.

For `up-to-date` or `from-cache` tasks, do not say “the rule just re-ran.” **Analysis results may have been reused** from an earlier execution over inputs deemed equivalent by the build system. To investigate suspected stale results, check cache keys, input declarations, versions, and permitted re-run options.

### 10.2. Tracing from Class Back to File

Suppose a task scans:

```text
orders/build/classes/java/main/example/orders/ScopeProbe.class
```

Reconcile against:

```text
orders/src/main/java/example/orders/ScopeProbe.java
FQN: example.orders.ScopeProbe
Source set: main
Compile target: classes/java/main
Analyzer target: exact output of main source set
Rule set: effective configuration of the main scan task
```

Some Java tools let you inspect bytecode via `javap` or class metadata, yet **seeing a class in a JAR does not prove the analyzer selected it**. You must still verify task inputs and execution logs.

### 10.3. Distinguishing Tool Categories

| Tool category | Primary input | Example scope verification |
| --- | --- | --- |
| **Source linter** | `.java` files/ASTs | Source roots, include/exclude, analyzer-processed files, rule set |
| **Compiler-integrated checker** | Compiler invocation and symbols/ASTs processed by compiler | Actual compile task, compiler flags, plugins/rules, source sets |
| **Bytecode checker** | `.class`/JAR | Current build artifacts, target set, auxiliary classpath, rules/filters |
| **Interprocedural SAST/taint** | Entry points, source/sink models, call graph, heap | Module/class scope, framework modeling, source/sink definitions, reachability |

SpotBugs is typically used for bytecode; Error Prone integrates checks into Java compilation. Still, **capabilities and detection coverage per rule** must be checked for the exact tool/version in use, not inferred from labels like “source” or “bytecode.”

## 11. Analyzing a “0 Issues” Case on CI

Suppose a reviewer sees:

```text
CI job: static-analysis
Status: SUCCESS
Reported issues: 0
Target suspected: example.orders.ScopeProbe.unsafeLength
Known runtime case: missing=true -> NullPointerException
```

This is merely a **hypothetical report**. Given a real runtime NPE path, we do not yet know why CI stayed silent.

### 11.1. Five Scenarios That Produce the Exact Same Screen

**Scenario A — Wrong module:** the pipeline ran analysis only on `shared`. `orders` never entered the task, leaving no conclusion for `ScopeProbe`.

**Scenario B — Wrong source set:** rules scanned only `main` while the buggy sample sat in `src/test`, or vice versa.

**Scenario C — Wrong artifact:** the task used classes compiled from an older commit lacking the NPE branch.

**Scenario D — Wrong rule/filter:** the class was scanned, yet nullness rules were disabled or the raw finding was suppressed via baseline.

**Scenario E — Right scope and rule, yet undetected:** the rule does not support that specific pattern, dropped path correlations, or hit depth/solver limits; check outputs and rule docs.

All five produce **“0 reported issues,”** yet require completely different fixes.

### 11.2. Evidence Verification Table

| What to verify | Expected evidence | If missing |
| --- | --- | --- |
| Revision | Matching CI commit SHA/source snapshot | Cannot accurately tie to code under review |
| Executed task | Task name and executed/skipped/cached status | Unknown whether scan ran or reused results |
| File scope | Effective source sets and includes/excludes | Unknown whether `ScopeProbe.java` was an input |
| Artifact | `.class`/JAR from the right revision | Uncertain whether analyzer saw new branches |
| Class target | `example.orders.ScopeProbe` in target set or suitable indirect proof | Cannot conclude the class was inspected |
| Rule | Rule ID and effective nullness config | Cannot expect an NPE warning |
| Completion | Run success/incomplete/timeout, skipped scope | “0” may stem from unfinished work |
| Finding pipeline | Raw findings, suppressions, baseline, UI filters | Unknown whether issue was hidden |
| Control test | Matching positive control caught on same pipeline | Must calibrate rule/task before trusting results |

After completing the table, state conclusions strictly within actual evidence:

```text
Insufficient: "Green build means all Java code is safe."

Better: "Bytecode check task for the main source set of module
orders completed on the artifact from commit X; rule R was enabled,
and no unsuppressed findings appeared within this scope."
```

Even the second statement **does not claim the program has no NPEs left**; it describes precisely what was checked.

## 12. Change-Based Analysis: Intentionally Narrowed Scope

Some pipelines analyze **only changed files or methods** to save time. This can be a reasonable operational choice, provided its limits are recognized:

- A change in a helper can affect **unchanged callers**, so interprocedural detection requires scope expansion or sound incremental analysis.
- A warning whose sink lives in an unchanged file may be hidden in a “new issues” view.
- A test or generated source file may sit outside the diff scanned.
- A baseline can hide pre-existing bugs from the gate report even though they still exist.

Distinguish two policies:

| Policy | Goal | What must not be inferred |
| --- | --- | --- |
| **Scan full defined scope** | Evaluate targets across modules/app | Does not mean all rules are complete or all libraries inspected |
| **Scan/display by changes** | Focus cost and review on new code | No new issues ≠ existing code has no issues |

A mature CI setup can pair fast PR checks with broader periodic scans, provided results carry **explicit scope labels**.

## 13. Does the Rule Apply? Check Semantic Conditions

Even when all pipeline checks pass, a rule may **not apply to a given snippet**.

### 13.1. Resource Leak Rule Example

```java
static String readBorrowed(java.io.BufferedReader reader)
        throws java.io.IOException {
    return reader.readLine();
}
```

If the contract says `reader` is **borrowed from the caller**, this method is not responsible for closing it. An ownership-tracking rule should not treat every method accepting `BufferedReader` without `close()` as a leak.

To conclude a rule does not apply, verify the **ownership contract** and call paths. Never substitute variable names like `reader` or type `Closeable` for real evidence.

### 13.2. Source-to-Sink Taint Rule Example

```java
static String fixedQuery() {
    return "SELECT id FROM accounts WHERE active = 1";
}
```

A **taint-flow SQL injection** rule requires an untrusted source reaching a sink. A literal with no user-controlled input **does not satisfy the rule's premise**. Yet that does not mean other SQL rules do not apply.

### 13.3. Annotation and Suppression Example

A non-null annotation, suppression file, or baseline alters how an analyzer treats findings. **Annotations may be trusted by the tool as assumptions** rather than proven across the entire implementation. Declaring `@NonNull` falsely on a method that actually returns `null` risks hiding a real bug path.

Therefore, when a scanned method produces no warning, distinguish **rule inapplicable under an accurate contract** from **rule misled by a wrong contract/annotation**.

## 14. Minimum Evidence to Store for a Trustworthy Scan

A practical “scope certificate” table:

| Field | What to record |
| --- | --- |
| **Revision** | Commit/tag or digest of code and artifacts |
| **Tool/version** | Analyzer name, plugins, JDK/toolchain, active configuration |
| **Task and mode** | Which task ran: IDE, compiler, source lint, bytecode scan |
| **Scope** | Modules, source sets, includes/excludes, target classes |
| **Dependencies** | Classpaths, JARs, and relevant library models |
| **Rule policy** | Rule IDs, profile, overrides, severity/confidence |
| **Completion** | Completed, skipped, cached, timed out, incomplete |
| **Raw findings** | Pre- and post-filter results, if supported by tool |
| **Suppressions** | Which annotations/filters/baselines applied |
| **Evidence sample** | A focal file/class/rule or positive control |
| **Known limits** | Reflection, native code, call depth, missing models, or uncovered scope |

For tools that do not emit certain fields, record **“no direct tool evidence”** and explain the indirect verification used. Never fill in metrics like “100% of classes scanned” solely because the build succeeded.

### 14.1. Pull Request Note Template

```text
Static analysis evidence (illustrative)
Commit: <commit-under-review>
Tool: <analyzer-and-version>
Task: <actual-task>
Target source set: main / module orders
Target class: example.orders.ScopeProbe
Rule: <actual-rule-id-and-version>
Effective configuration: <config artifact / run reference>
Scan status: completed / incomplete / skipped / cached
Raw finding: <finding or none>
Suppression/baseline: <none or identifiers>
Scope proof: <task inputs, class targets, logs, control>
Known gaps: <external dependencies, dynamic dispatch, ...>
Conclusion: <claim limited to verified scope>
```

This is an **evidence-based communication template**, not config syntax for any tool.

## 15. Common Confusions

| False statement | Why it is wrong | More accurate phrasing |
| --- | --- | --- |
| “The file is in Git, so it was scanned.” | Tasks may use excludes/different source sets | Inspect task inputs and file filters |
| “`.class` exists, so the analyzer processed it.” | Artifact may sit outside analysis targets | Verify target classes of the scan |
| “JAR is on classpath, so all its classes were scanned.” | Classpath may only resolve dependencies | Distinguish targets from auxiliary classpath |
| “Rule is in config, so it definitely ran.” | Overrides/profiles/other tasks may apply | Check effective configuration and actual task |
| “No warnings means no bugs.” | Rules/scope/coverage may be missing | Limit claim to actually completed analysis |
| “CI passed means the report has no issues.” | Quality gates have thresholds/baselines | Inspect raw findings and gate policy |
| “1 finding in a file means the whole file was analyzed.” | Proves only one region was touched | Method/path coverage needed for broader claims |
| “Positive control passed proves zero false negatives.” | Tests only one sample and config | It is a bounded calibration signal |
| “An `UP-TO-DATE` task means rules just re-ran.” | Build system may reuse cached outputs | Check inputs/caches and report from matching run |
| “No warnings on PR means repo is clean.” | View may show new/changed issues only | State PR scope vs. whole repository |

## 16. Scenario Exercises

### Scenario A: Bug Lives in `src/test`

CI invokes a task scanning only `main` bytecode. A developer spots an obvious NPE in `ScopeProbeTest.java` with no warning emitted.

**Question:** What conclusion is valid?

**Explanation:** Since `test` is not a target, **the rule has no conclusion on test classes**; scan the test source set with an appropriate task if the project wants test checks. Never call this an algorithm false negative when the class was out of scope.

### Scenario B: Class Lives in a Dependency JAR

`orders` depends on `shared.jar`, while the analyzer scans only `orders` classes and uses `shared.jar` to resolve methods.

**Question:** Does resolving `shared.NumberRules` mean all rules ran directly on that class?

**Explanation:** **No.** It may serve only as auxiliary classpath. To apply rules directly to `NumberRules`, verify that class is a target or that the tool supports and is configured to analyze dependencies.

### Scenario C: CI Passes While a Warning Is Suppressed

The rule generates a finding on `ScopeProbe.unsafeLength`, yet the baseline already accepted it and the quality gate checks only new issues.

**Question:** Does “0 new issues” mean no NPE was detected?

**Explanation:** **No.** The finding may still exist in raw or historical reports. Inspect baselines/suppressions and distinguish “previously detected” from “not found.”

### Scenario D: Positive Control Fails to Appear

A fixture has `String text=null; return text.length();`; the task finishes cleanly yet reports zero findings.

**Question:** Next step?

**Explanation:** Verify target/source set, current artifact, rule ID/real capability, task status, filters, and raw reports. Only afterward suspect analyzer or rule bugs/limitations.

### Scenario E: Zero Issues Due to Timeout

An interprocedural analyzer stops after a time budget, yet the pipeline still outputs a partial report with 0 warnings.

**Question:** Can we record “verified safe”?

**Explanation:** **No** for unfinished portions. Report `INCOMPLETE` or `UNKNOWN` for the affected scope and consider raising budgets, using summaries, or partitioning scope appropriately.

## 17. Self-Check

**Question 1.** What are the three core layers of evidence when verifying a rule's scope?

**Answer:** Selected file/source, class/method or AST actually targeted, and matching rule enabled/applied. Also inspect completion status and report filtering.

**Question 2.** Why does `ScopeProbe.java` existing in the repository not prove a bytecode tool scanned it?

**Answer:** It must be compiled to a current class, that output selected as target, and the analyzer executed on the class. Files can be excluded, uncompiled, or tasks may read different artifacts.

**Question 3.** Does a JAR used to resolve dependencies mean every class in that JAR is a scan target?

**Answer:** No. Auxiliary classpath and analysis targets play distinct roles; check tool configuration and mechanisms.

**Question 4.** What does an analyzer task showing `UP-TO-DATE` say about “the rule just ran”?

**Answer:** It does not prove the rule re-executed on this run; the build system may reuse outputs deemed valid. Check inputs, caches, and matching reports.

**Question 5.** If you enable a rule checking “do not return null” while the bug is a null dereference, can you expect a finding by default?

**Answer:** No. The rules target different properties. Read exact rule IDs, applicability conditions, and supported patterns.

**Question 6.** Does catching a positive control prove the tool catches all bugs of that category?

**Answer:** No. It confirms only that the pipeline catches **that specific test pattern** under the tested scope and configuration.

**Question 7.** Why does a finding hidden by a baseline differ from a rule not running?

**Answer:** With a baseline, the analyzer may have detected the issue and filtered it from views/gates; when a rule does not run, no analysis for that rule occurred.

**Question 8.** For source tools, what evidence is stronger than a file existing in `src/main/java`?

**Answer:** The task's actual resolved input list or file logs after include/exclude/effective config; if unsupported, use indirect evidence and positive controls.

**Question 9.** Why is one finding in `ScopeProbe.class` insufficient to prove `unsafeLength` was explored on all paths?

**Answer:** The analyzer may inspect only certain methods/paths or hit exploration caps. One finding proves a code region was touched, not full coverage.

**Question 10.** When a CI report shows 0 issues while the scan timed out, what should be concluded?

**Answer:** Unanalyzed portions are **inconclusive**; “0 issues in the available report” does not equal proof of safety.

**Question 11.** If a source file contains a nested class, can multiple `.class` files exist for one `.java` file?

**Answer:** Yes. For example, `ScopeProbe.java` can produce `ScopeProbe.class` and `ScopeProbe$Holder.class`; verify targets at the matching class level.

**Question 12.** Does a PR check inspecting only “new issues” and finding none prove the entire repository has no old bugs left?

**Answer:** No. That conclusion applies only to **the issue subset selected by PR policy**, distinct from scanning and verifying properties across the full codebase.

## Key Takeaways

- **File present ≠ file scanned; class exists ≠ class targeted; rule declared ≠ rule actually executed.**
- To trust a clean report, prove **scope/source sets, build artifacts, class/method targets, effective rule configuration, completion status, and finding filters**.
- **Dependency classpaths** do not equal **analyzed target sets**; source and bytecode tools select inputs and map files/classes differently.
- **Positive and negative controls** calibrate configuration without proving a rule catches every bug; never ship test bugs into production.
- Across **IDEs, builds, and CI**, interpret “0 findings” strictly within **the scope actually analyzed**, backed by run evidence and documented limits.
