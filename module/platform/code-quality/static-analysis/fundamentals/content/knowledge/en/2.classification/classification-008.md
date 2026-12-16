# Distinguishing Code Analysis from Clone Detection and Dependency Checking

> **Context:** This lesson belongs to the **Classification** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers static analysis of source code and bytecode, control flow, data flow, abstract interpretation, bug and security-risk detection, false-positive evaluation, and integrating Java tools into IDE, build, and CI. This lesson explains how to distinguish three result types often lumped together on a single software quality dashboard: **code analysis**, **clone detection**, and **dependency checking**.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the target, primary question, and output of the three inspection groups.
2. Identify which group a report belongs to, even when they appear together on the same dashboard.
3. Understand points of overlap: clone detection can be a form of static analysis; dependency scanning can combine with code analysis, though it usually relies on component metadata and advisories.
4. Properly evaluate a warning, verify evidence, and choose an action—avoiding confusion between "duplication," "defect," and "affected version."
5. Propose appropriate placement for each type of check in a Java project's IDE, build, and CI.

## 1. Three Different Questions in the Same Java Project

Suppose the quality report for a Java service shows three findings:

- **A:** `OrderService.java` has a path calling `customer.getName()` when `customer == null`.
- **B:** `CustomerFormatter.java` and `VendorFormatter.java` contain two nearly identical 22-line processing blocks.
- **C:** The build pulls in a transitive dependency whose version falls within the range cited in a security advisory.

These three findings correspond to the following questions:

| Activity | Primary question | Analysis target | Typical output |
| --- | --- | --- | --- |
| **Code analysis** | Does the code have behavior, paths, states, or API usage that could cause bugs or violate rules? | Source code, AST, bytecode, types, control-flow and data-flow graphs | Rule ID, code line, path, or risking condition |
| **Clone detection** | Which code regions are identical or similar to each other? | Source snippets, tokens, AST, some structural/semantic representations | Pairs/groups of duplicated blocks, locations, line counts, similarity score |
| **Dependency analysis/scanning** | Which components does the application use, and what known issues do those components have? | Dependency graph, package coordinates, resolved versions, SBOM, advisories, or licenses | Artifact name/version, dependency path, advisory, remediation options |

**Distinguish goals without imposing artificial absolutes.** Clone detection is still a form of static analysis because it reads code without running the application. A SAST or quality platform may integrate all three groups. Yet a **logic-bug warning**, a **duplication percentage**, and a **library matching an advisory** are three distinct kinds of evidence and cannot automatically substitute for one another.

A quick way to remember:

- **Code analysis:** "What could this snippet **do wrong**?"
- **Clone detection:** "What other snippet does this one **look like**?"
- **Dependency checking:** "What components does this build **bring along, and with what risks**?"

## 2. Code Analysis: Reasoning About the Program

Code analysis spans simple syntax- or type-based rules up to interprocedural analysis using **CFG (control-flow graph)**, **data flow**, **abstract interpretation**, security source–sink tracing, and **JVM bytecode** analysis. Its goal is to deduce properties of a program from code representations **without executing the target program on test inputs**.

Consider a Java example:

```java
final class OrderService {
    static String customerLabel(Customer customer, boolean showLabel) {
        if (customer == null && !showLabel) {
            return "No customer";
        }
        return customer.getName().trim();
    }
}
```

If `customer == null` and `showLabel == true`, the `if` condition evaluates to false; execution reaches `customer.getName()` and throws `NullPointerException`. A sufficiently capable analyzer can deduce this from control-flow branches and reference states.

The fault condition is a **feasible execution path**, unrelated to whether the code was copied into another file. One possible fix is:

```java
static String customerLabel(Customer customer, boolean showLabel) {
    if (!showLabel) {
        return "";
    }
    if (customer == null) {
        return "No customer";
    }
    return customer.getName().trim();
}
```

The returned string and meaning of `showLabel` must be confirmed against business requirements. The tool points out missing protection; it cannot decide the API contract on the developer's behalf.

### How Does the Tool Reason?

```mermaid
flowchart TD
    A["Java source or JVM bytecode"] --> B["AST / CFG / call graph representation"]
    B --> C["Track conditions, values, and data flow"]
    C --> D["Check rules"]
    D --> E["Warning at code location with related evidence"]
```

Not every tool goes through every step. Style checks may use the AST; compiled-code analysis can read bytecode; security analysis also needs models of `source`, `sink`, and `sanitizer`. Some methods track abstract values like `Null`, `NonNull`, `MaybeNull` to cover many states.

Key characteristics to remember:

| Aspect | For code analysis |
| --- | --- |
| **Inputs** | Source, AST, bytecode, symbols/types, and rule configuration |
| **Output** | Violated rule; path or value that may cause a defect |
| **Verification** | Inspect branches, data, preconditions, calls, and reachability to the reported point |
| **Remediation** | Fix logic, guard conditions, API usage, type contracts, or analysis models |
| **False positives** | E.g., the tool misses an invariant so an infeasible faulty path appears feasible |
| **Limitations** | Reflection, unmodeled libraries, dynamic loading, analysis cost, false negatives |

**Zero warnings is not proof that code is completely bug-free.** Tools may use heuristics, depth limits, or lack models for certain execution mechanisms.

## 3. Clone Detection: Finding Similarity Across Implementations

**Clone detection** finds code snippets with identical or near-identical representations. It helps uncover manual copy-pasting, maintenance cost when fixing the same logic in multiple places, and cases where a bug was duplicated across files.

Example:

```java
final class CustomerFormatter {
    static int normalizeLevel(int level) {
        if (level < 0) return 0;
        if (level > 5) return 5;
        return level;
    }
}

final class VendorFormatter {
    static int normalizeLevel(int level) {
        if (level < 0) return 0;
        if (level > 5) return 5;
        return level;
    }
}
```

A tool can flag the two method bodies as duplicates. **That does not prove an exception, security bug, or wrong output exists.** It merely provides a basis to examine whether shared logic should be extracted.

If both business domains truly follow one shared rule, we can extract:

```java
final class LevelRules {
    private LevelRules() {}

    static int clampToFive(int level) {
        return Math.max(0, Math.min(5, level));
    }
}
```

If customer levels and vendor levels are expected to evolve independently, merging them creates coupling: changing limits for one group can accidentally alter the other. **Do not refactor solely because duplication scores are high; inspect business relationships and reasons for change.**

### Clone Classification

| Clone type | Meaning | Example |
| --- | --- | --- |
| **Type 1** | Nearly exact match after ignoring whitespace/comment differences | Two corresponding code blocks are identical |
| **Type 2** | Same structure, differing identifier names or literals | `total = price * qty` and `sum = cost * count` |
| **Type 3** | Near-match with some statements inserted, deleted, or modified | One copy has an added check or log statement |
| **Type 4** | Functionally equivalent but implemented differently | Two ways of computing the same result over the same input domain |

This taxonomy is widely used in research and practice, **not a guarantee** that every tool detects all four types. Type 4 is very difficult to detect reliably in general programs because it requires semantic reasoning.

### Common Matching Techniques

- **Line/text comparison:** simple and easy to explain, can be sensitive to formatting.
- **Token comparison:** normalizes formatting, sometimes normalizes variable names/literals to detect more variants.
- **AST comparison:** uses syntactic structure to match code segments.
- **Deeper structural comparison:** leverages dependency graphs or semantic features, often resource-intensive and accuracy-limited.

Scanners typically let you configure **minimum line/token thresholds**, **similarity thresholds**, **file scope**, and **excluded paths**. Thresholds set too low produce unhelpful noise; thresholds set too high miss slightly edited copies. Auto-generated code, test fixtures, and boilerplate can inflate duplication metrics without necessarily creating maintenance issues.

A clone report may include file path pairs, line ranges, similarity score, and duplicated line count. Distinguish between:

- **True clone:** two segments are genuinely similar per the tool's definition.
- **Whether refactoring is advisable:** depends on business independence, abstraction stability, and cost of change.

These two questions are **not equivalent**. A true clone finding can still lead to an **intentional decision to keep the code separate**.

## 4. Dependency Checking: Which Components Are in the Build?

A Java application may use direct libraries, transitive dependencies, build plugins, and components across multiple scopes. **Dependency checking** focuses on the component graph, coordinates, *resolved versions*, licenses, policies, and security advisory data.

**Software Composition Analysis (SCA)** commonly refers to identifying third-party software components and matching them against vulnerabilities or policies. In practice, "dependency checking" can go beyond CVE scanning: it also covers version inventory, licensing issues, end-of-life status, conflicts, and **SBOM (Software Bill of Materials)** data.

### Direct and Transitive Dependencies

Suppose `pom.xml` has the following illustrative declaration:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>order-client</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
```

`com.example:order-client` is strictly a **fictional coordinate** for illustration and does not refer to any real library or advisory. A dependency graph could look like:

```text
order-service
└── order-client:2.0.0        (direct)
    └── json-helper:1.4.0     (transitive)
```

Suppose an advisory states that `json-helper:1.4.0` falls within an affected version range. Even though the team never declared `json-helper` in `pom.xml`, it still enters the build via `order-client`. Therefore, inspecting only directly declared `<dependency>` tags is **not enough** to determine actual components.

Note: **all names, versions, and advisories in this example are hypothetical**. Do not assume they exist or are vulnerable.

### A Typical Dependency Checking Workflow

```mermaid
flowchart TD
    A["POM/Gradle, lockfile, artifact, SBOM"] --> B["Resolve actual components and versions"]
    B --> C["Match advisories, licenses, policies"]
    C --> D["Verify scope and usage context"]
    D --> E["Report component, dependency path, remediation"]
```

Depending on the tool, inputs may be Maven/Gradle manifests, resolved graphs, JAR files, container images, or SBOMs. Know whether the scanner analyzes **declarations** or **final artifacts**, because dependencies in `test` scope are not necessarily present at runtime, and conflict resolution may select a different version than originally requested.

Fields a report should include:

| Data field | Meaning |
| --- | --- |
| Component coordinates and **resolved version** | Identifies the exact artifact |
| Dependency path | Shows where the component enters, direct or transitive |
| Advisory ID / advisory source | Check affected version range and triggering conditions |
| Severity | Aids prioritization but does not prove the app is exploitable |
| Fixed version or workaround | Plan upgrades, replacements, or mitigations |
| Scope / configuration / license | Assess runtime exposure, policy, or legal impact |

**Distinguish three statements:**

1. **"Outdated library"** only means the version is not the latest; it does not prove a vulnerability.
2. **"Library matches an advisory"** is evidence the component falls within a recorded range; it does not by itself prove the app has a live exploit path.
3. **"Application can reach the vulnerable code"** requires evidence of usage, call paths, and operating conditions, which may require combining code analysis with SCA.

Conversely, failing to find a direct call to the affected API is **not enough** to dismiss a warning: the application might invoke it indirectly via a framework, reflection, or an intermediate library.

### Core Difference from Code Analysis

An SCA tool can accurately report components and advisories **without reasoning over the application's full control flow**; it relies on metadata, dependency graphs, and advisory feeds. A code analyzer can report a logic defect **when every dependency is completely up to date**. *Reachability* checking techniques combine both sources to evaluate whether the app can reach affected code; conclusions depend on call-graph quality and environment assumptions.

## 5. Comprehensive Comparison: Data, Evidence, and Action

| Aspect | Code analysis | Clone detection | Dependency checking |
| --- | --- | --- | --- |
| **Focus** | Bugs/risks/behavior or code rules | Similarity across implementations | Components, versions, and known risks |
| **Data sources** | Source, AST, bytecode, symbols, CFG | Source, tokens, AST, code features | POM/Gradle, resolved graph, artifacts, SBOM, advisories |
| **Reasoning** | Rule matching, data flow, abstract interpretation | Matching/normalization/similarity metrics | Version identification, database and policy matching |
| **Reporting unit** | Statement, path, rule ID | Pair/group of code blocks | Artifact + version + dependency path |
| **Example** | Possible `NullPointerException` | Two methods 90% similar | JAR in an advisory's version range |
| **Verification** | Reconstruct risking inputs, branches, and values | Check if both blocks share the same responsibility | Verify build artifact, advisory, runtime scope |
| **Remediation** | Fix code/contract/types/APIs | Extract sensibly or keep separate with rationale | Upgrade, remove, replace, mitigate |
| **Do not infer** | Every warning is guaranteed to trigger | Every duplicate must be merged | Every outdated library is vulnerable |

**One metric cannot substitute for another.** Duplication rate is not runtime failure probability; advisory count is not exploitable vulnerability count; code smell count does not directly tell you how many libraries are affected.

### Where They Overlap

**One platform, multiple engines.** A quality dashboard may display bugs, code smells, security findings, duplication, and dependency advisories. Check the finding type and data source before interpreting.

**Copy-pasting can clone bugs.** Two duplicated blocks may share the same `null`-handling bug; a clone detector locates the copy, while code analysis explains the faulty path.

**SCA can leverage code analysis.** When assessing exploitability of a vulnerable dependency, some tools trace calls from the application to the vulnerable method; that is combining evidence.

**No advisories does not mean safe.** Advisory databases only contain what is known/indexed; a library can still contain undisclosed flaws.

**Generated code alters scan scope.** Excluding generated code helps duplication metrics reflect hand-maintained code, but blindly applying exclusions across all checks can hide real defects.

## 6. Reading Reports to Avoid Wrong Decisions

A CI run returns:

```text
[CODE]        OrderService.java:31
              POSSIBLE_NULL_DEREFERENCE
              Customer can be null at getName()

[DUPLICATION] CustomerFormatter.java:10-31
              Similar block in VendorFormatter.java:8-29
              22 lines above configured similarity threshold

[DEPENDENCY] com.example:order-client:2.0.0
              Transitive json-helper:1.4.0 matches an advisory range
```

This is an **illustrative report**, not output from a real project.

| Finding | Questions to verify | Action once confirmed |
| --- | --- | --- |
| **CODE** | Which inputs and branches make `customer == null` before dereference? | Add an appropriate guard/contract and re-test |
| **DUPLICATION** | Do both blocks truly share the same rule and reason to change? | Extract where appropriate; if domains differ, keep separate with justification |
| **DEPENDENCY** | Which version was resolved, in what scope, and what conditions does the advisory state? | Upgrade/replace/mitigate and verify compatibility and impact |

### "False Positive" Does Not Mean the Same Thing Across the Three Reports

- **Code analysis:** the tool lacked information about an invariant or condition, so it treated an infeasible path as feasible.
- **Clone detection:** two blocks genuinely look alike yet **should not be refactored** due to differing contracts. This is usually a **correctly detected clone where refactoring is inappropriate**, rather than a technical false positive.
- **Dependency checking:** the scanner misidentified an artifact or mismatched a version/advisory, leading to an erroneous finding.
- **Advisory matches accurately, yet no exploit path exists in the current configuration:** that can still be a **rule-accurate SCA finding**, just with **lower actual impact/priority** after contextual evaluation.

Separate **detection accuracy**, **real-world impact**, and **action decision**. Marking false positives without explanation can mask risk if the environment changes later.

## 7. The Three Check Types in Java IDE, Build, and CI

| Stage | Code analysis | Clone detection | Dependency checking |
| --- | --- | --- | --- |
| **IDE** | Fast inline warnings while writing code | Hints on similar blocks if integrated | Displays version/advisory info from plugins |
| **Local build** | Runs source/bytecode rules with Maven or Gradle | Scans selected sources | Resolves graph and runs scanner |
| **PR/CI** | Checks new bugs by rule/confidence | Tracks duplication in changed code or baseline | Detects new components/advisories |
| **Scheduled** | Deep scans and rule updates | Reviews maintenance trends | Re-scans when new advisories appear **even with no commits** |

### Illustrative Tools

- **Checkstyle:** Java style/structure rules.
- **PMD:** many rules detecting quality issues in source code.
- **SpotBugs:** finds potential bug patterns in Java bytecode.
- **Error Prone:** catches certain bugs during Java compilation.
- **PMD CPD (Copy/Paste Detector):** compares source blocks to find duplicate code.
- **OWASP Dependency-Check** and **SCA** products: identify dependencies and match against known vulnerabilities.
- **Maven/Gradle dependency reporting:** inspects the dependency graph; by itself it is **not** a vulnerability database.

Example inspecting the dependency tree in Maven:

```bash
mvn dependency:tree
```

With Gradle, you can inspect resolved dependencies for a specific configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` instead of `./gradlew`. These commands **inspect the dependency graph**, not scan for CVEs automatically. In real projects, choose the right module, scope/configuration, plugins, and distributed artifact.

### Setting Sensible Quality Gates

A policy can separate:

1. **Code issues:** prioritize bugs with clear evidence, high risk, or introduced in new code; verify paths and reproducibility.
2. **Duplication:** track duplicated line counts or percentages within a defined scope; consider excluding valid generated/boilerplate code.
3. **Dependency risk:** verify resolved versions and advisory sources; prioritize by runtime exposure, impact, and remediation availability.
4. **Baselines:** keep legacy metrics tracked, avoid demanding removal of all technical debt in an unrelated PR; block newly introduced severe issues.
5. **Periodic review:** update rules/advisories and re-scan dependencies even without code edits, because security knowledge changes over time.

The following three metrics have different units and should not be summed into a single "bugs" total:

```text
Code defects        : 2 findings to verify
New duplicated lines: 80 lines
Dependency advisories: 1 component to inspect
```

Build-blocking thresholds should reflect each check's goal and confidence. A large duplicated block is rarely as urgent as a data-leaking bug; a critically affected dependency may require action even if internal code did not change.

## 8. Quick Triage Guide

When you receive a finding, check in sequence:

**Step 1 — Identify the type.** Does the report point to a risky statement, a pair of similar blocks, or an artifact/version?

**Step 2 — Verify input data.** Which source and bytecode were analyzed? What thresholds and scope measured duplication? Is the dependency merely declared or the actual resolved version in the built artifact?

**Step 3 — Inspect evidence.** For code, reconstruct conditions and paths; for clones, compare logic and reasons to change; for dependencies, inspect advisory details, version ranges, and dependency paths.

**Step 4 — Assess impact.** Can the bug happen in operation? Does duplication create real maintenance cost? Can the advisory affect the app given current APIs/configuration?

**Step 5 — Fix the root cause.** Guard the path or change the contract; extract or intentionally keep separate; upgrade/mitigate the dependency and check compatibility.

**Step 6 — Re-verify.** Run the relevant scanner, write targeted tests, and document notes for suppressions or risk acceptance. Avoid using suppressions just to improve metrics without investigating root causes.

## 9. Self-Check Exercises

**Exercise 1 — Classify evidence.** Match each report to its inspection group:

A. "`user.getEmail()` may be called when `user == null`."

B. "Two methods in two packages are 85% token-similar."

C. "The build contains a library version within an advisory's affected range."

For each report, what evidence should you check before fixing?

**Exercise 2 — Intentional duplication.** Two methods normalizing customer levels and vendor levels currently both use `0..5`. Next month, the vendor limit changes to `0..10`. Should you immediately extract a shared method just because the scanner reports a clone?

**Exercise 3 — Transitive dependency.** Consider the hypothetical graph:

```text
billing-app
├── billing-sdk:3.0.0
│   └── parser-core:1.0.0
└── logging-api:2.0.0
```

If an advisory affects `parser-core:1.0.0`, why is inspecting only direct dependencies insufficient? What should you verify to assess impact?

**Exercise 4 — Interpreting metrics.** A project has 0% duplication. Can you conclude the code has no logic bugs or the libraries have no vulnerabilities? Name two additional checks needed.

### Suggested Answers

- **Exercise 1:** A is code analysis: inspect control flow and value at the dereference. B is clone detection: compare the blocks and business contracts. C is dependency/SCA checking: verify the artifact, resolved version, dependency path, advisory source, and impact conditions.
- **Exercise 2:** Do not extract just to lower duplication percentage. The two domains will change independently; keep abstractions aligned with business boundaries to avoid coupling.
- **Exercise 3:** `parser-core` is a transitive dependency. Check the actual resolved version, runtime/test scope, packaged artifact, advisory conditions, reachable call paths, and upgrade options.
- **Exercise 4:** No. Duplication percentage does not measure logic bugs or library status. You need source/bytecode code analysis to detect bugs and dependency/SCA checking to spot components with advisories; testing remains essential.

## 10. Summary

- **Code analysis:** asks about **program behavior and properties**; evidence is typically a rule, location, or path.
- **Clone detection:** asks about **similarity between code blocks**; an accurate detection does not obligate extraction.
- **Dependency checking:** asks about **components, versions, and known risks**; requires verifying resolved versions, usage scope, and advisories.
- They overlap within static analysis and can be delivered on one platform, yet each has **distinct inputs, evidence, limitations, and remediation workflows**.
- Java projects should combine all three alongside testing, code review, and other security activities across IDE, build, and CI for comprehensive quality.

**Glossary:** static code analysis, clone detection, Type 1–4 clone, AST, CFG, bytecode, direct dependency, transitive dependency, resolved dependency, SCA, SBOM, advisory, CVE, reachability, false positive, baseline, quality gate.
