# Building Labeled Datasets and Defining Pass/Fail Criteria

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study the principles of static analysis for Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug-detection rules and security risks. When evaluating or selecting a tool, the key question is not merely how many features it offers or how fast it runs, but **which real issues it accurately detects, what it misses, and what evidence verifies those results**.

This lesson belongs to the **Tool Evaluation and Selection** chapter, titled **"Building Labeled Datasets and Defining Pass/Fail Criteria"**. We will design a labeled corpus of Java programs, construct independent ground truth, specify the unit of evaluation, and establish how to handle cases with insufficient evidence. A labeled dataset provides the foundation for comparing scanners, tracking regressions after rule changes or version upgrades, and selecting a tool aligned with project risk.

A codebase with many warnings is not automatically a good benchmark. If labels are derived from the very scanner under evaluation, if every file without warnings is labeled "safe," or if only small, trivial examples are selected, metrics may look impressive while failing to reflect performance on real projects.

**Core principle:** labels must be based on independent evidence; criteria must be defined before running any tool; and unverified results must remain in an **unknown/unlabeled** state rather than being forced into negatives.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define the **evaluation purpose**, target audience, and scope of properties to test for a Java analyzer.
2. Select an appropriate **unit of evaluation**: project, module, file, method, sink, finding, or root cause.
3. Design a label taxonomy for bugs, nullness, resource leaks, taint/security, style, and architectural issues.
4. Distinguish between **positive, negative, unknown, not applicable, and out of scope**.
5. Build ground truth from code review, contracts, tests, bug witnesses, data-flow analysis, and independent verification sources.
6. Design a labeling workflow with two reviewers, disagreement adjudication, and evidence documentation.
7. Sample representatively while controlling class imbalance, duplicates, data leakage across train/dev/test splits, and project-level bias.
8. Standardize the Java environment: JDK, source level, compiler flags, classpath, dependencies, generated code, and bytecode.
9. Define an oracle to match scanner output against labels, including rule ID matching, location, data-flow path, and root cause.
10. Compute and interpret precision, recall, specificity, F1, unknown rate, triage cost, and risk-weighted metrics.
11. Compare tools under fair, reproducible conditions without obscuring analysis limitations.
12. Maintain versioned datasets for tool selection and regression testing.

## 2. Why Do We Need a Labeled Dataset?

A static analyzer typically outputs a list of findings. By itself, that list **does not tell you how many warnings are true, how many are false, or how many real defects went undetected**.

For example, suppose two tools are run on the same Java module:

~~~text
Tool A:
  findings reported: 120
  confirmed true positives: 72
  confirmed false positives: 48

Tool B:
  findings reported: 60
  confirmed true positives: 54
  confirmed false positives: 6
~~~

Looking solely at total findings, Tool A appears to "find more." With independent labels, Tool B has higher precision. However, we still cannot conclude that Tool B is better overall: we need **false negative counts**, coverage, risk categories, runtime, and rule scope.

A labeled dataset helps answer:

- Does the tool detect known bugs?
- Does the tool produce false alarms on cases proven safe?
- Does the tool accurately model sources, sinks, guards, aliases, exceptions, and library contracts?
- Does the tool miss interprocedural defects or issues that occur only on rare paths?
- Are results reproducible across runs on the same revision and configuration?
- Is the cost of triaging findings acceptable for the development team?

### 2.1. A Dataset Is Not a List of Scanner Outputs

Two types of data must be kept separate:

1. **Dataset/oracle:** programs, metadata, labels, and evidence prepared independently.
2. **Scanner result:** the output of a specific tool on that dataset.

If Tool A's output is used to label a dataset and Tool A is then evaluated on that same dataset, the evaluation suffers from **label leakage** and can end up validating the tool's own errors.

### 2.2. Datasets Serve Multiple Purposes

| Objective | Priority Dataset Characteristics |
| --- | --- |
| Testing a new rule | Small fixtures, contrasting positive/negative pairs, and boundary cases |
| Selecting a tool for a repository | Realistic projects/modules with representative dependencies and frameworks |
| Measuring security detection capability | Sources/sinks, taint flows, exploitability, and negative controls |
| Evaluating nullness/resource analysis | Guards, aliases, exceptional exits, and contracts |
| Verifying version upgrades | Stable regression corpus under identical environment settings |
| Measuring total operational cost | Labeled findings, triage effort, execution time, and resource usage |

No single dataset fits every question. A micro-fixture suite ideal for debugging rules may not represent an enterprise codebase.

## 3. Defining the Evaluation Question and Scope

Before collecting code, write the evaluation question in concrete terms.

Example:

~~~text
Question:
  Which tool better detects SQL injection in Java services
  using JDBC and our current web framework?

Population:
  The organization's production Java modules.

Target property:
  Untrusted data can influence SQL structure at an execution sink.

Required behavior:
  Detect source-to-sink paths that are not safely handled.
  Do not report false positives when values are bound via PreparedStatement
  or when identifiers are selected from a verified allowlist.

Constraints:
  JDK/source level, build tool, CI time budget, license and integration.
~~~

This is a guiding example. In an actual evaluation, specify the exact frameworks, APIs, and dependency versions used in the repository.

### 3.1. Distinguishing Evaluation Objectives

- **Detection capability:** can the tool detect the target property?
- **Precision:** among reported findings, how many are true?
- **Recall:** among actual issues in the evaluation set, how many are found?
- **Coverage:** how much of the required scope did the tool actually analyze?
- **Usability:** can developers understand and verify the findings?
- **Performance:** what are runtime, CPU, peak memory, and stability?
- **Integration:** does it work properly in Gradle/Maven, IDE, and CI?
- **Governance:** does it support suppressions, baselines, auditing, and versioning?

Do not rely on a single composite score if it masks a mandatory requirement—such as the tool being unable to parse the project's Java version.

### 3.2. Defining What Is Out of Scope

For example, a SQL injection benchmark might evaluate only:

- JDBC string concatenation.
- PreparedStatement value binding.
- Dynamic identifier allowlisting.
- Flows through helpers and fields.

It might **not** evaluate authorization, stored procedure semantics, ORM-specific query construction, or other injection classes. Explicitly state these boundaries so results are not interpreted beyond what the dataset tests.

## 4. Choosing the Unit of Evaluation

A defect can be reported at multiple levels. Without a defined unit, metrics between two tools are difficult to compare.

| Unit | Meaning | When Useful | Risk |
| --- | --- | --- | --- |
| **Project** | A repository or product | Evaluating real-world rollout | Too coarse to analyze individual rules |
| **Module** | A build component | Measuring per-module coverage | May split a cross-module issue |
| **File** | A source/bytecode file | Measuring parser scope | One file may contain multiple issues |
| **Method/site** | A method or risky location | Comparing rules and locations | One root cause may have multiple sites |
| **Finding** | A diagnostic emitted by a tool | Evaluating output and triage | Tools may group or split findings differently |
| **Root cause** | A verified underlying defect | Evaluating real issues | Requires deduplication/adjudication rules |
| **Source-to-sink path** | A specific data flow | Taint/security analysis | One defect may have multiple valid paths |

### 4.1. Choosing the Unit Based on the Question

If the question is "Does the tool report the right null dereference location?", use **site-level**. If the question is "Does the tool help the team find distinct SQL injection bugs?", use **root-cause-level**. If the question is "How many modules were scanned?", use **module coverage**.

Multiple units may be reported in parallel, but never add or divide across incompatible units.

### 4.2. One Defect Can Generate Multiple Findings

For example, the same untrusted variable flows into three SQL queries across three methods. A scanner might:

- Report three diagnostics at the three sinks.
- Group them into one issue by source/root cause.
- Report a single combined path.
- Report only the first location.

The oracle must specify the **target unit** and deduplication rules before calculating precision and recall.

## 5. Taxonomy: Classifying Defects and Properties

A dataset should have a stable taxonomy to group results. A taxonomy is not merely a list of severity levels; it describes **program properties**.

| Category | Example Property | Information to Label |
| --- | --- | --- |
| **Nullness** | Possible null dereference | Source of null, guard, call path |
| **Bounds** | Array/list index out of range | Index range, length, branch condition |
| **Arithmetic** | Divide by zero, overflow | Java numeric semantics, path condition |
| **Resource** | File/stream/socket leak | Ownership, close, exceptional path |
| **Taint/security** | SQL/command/path injection | Source, propagation, sanitizer, sink |
| **Concurrency** | Data race, unsafe publication | Thread context, synchronization |
| **API misuse** | Invalid lifecycle/order | Contract, call sequence |
| **Error handling** | Swallowed exception, invalid fallback | Exception flow and intended behavior |
| **Architecture** | Forbidden dependency/cycle | Module boundary and policy |
| **Style/maintainability** | Naming, braces, complexity | Rule profile and source scope |

### 5.1. Separating Category from Severity

`Null dereference` is a category; `High` is a severity assessment defined by a policy or tool. The same category can have different impacts depending on the endpoint, data, and triggerability.

Do not label severity solely by rule name. Define explicit criteria, such as:

- **Impact:** consequence if the defect occurs.
- **Reachability/exposure:** can external users or systems trigger the call path?
- **Exploitability:** is there evidence of exploitable conditions?
- **Confidence:** how thoroughly are the ground truth and analysis path verified?
- **Asset sensitivity:** is the affected data or service critical?

### 5.2. Labeling Outcome Classification

A useful schema might include:

- `CONFIRMED_VIOLATION`: sufficiently strong evidence of a violation.
- `CONFIRMED_NO_VIOLATION`: inspected and no violation of the evaluated property exists.
- `POTENTIAL`: suspicious path exists but evidence is insufficient.
- `UNKNOWN`: cannot yet reach a conclusion.
- `NOT_APPLICABLE`: rule does not apply to the fixture.
- `OUT_OF_SCOPE`: case falls outside benchmark objectives.
- `INVALID_FIXTURE`: invalid or non-reproducible fixture/setup.

Never force `UNKNOWN` into negative. Doing so artificially skews recall and precision.

## 6. Ground Truth: Determining Labels with Independent Evidence

**Ground truth** is the evaluation's reference conclusion on whether a property is violated, accompanied by evidence and assumptions.

It is not necessarily an "absolute truth" for every program. Some properties depend on environment, framework, configuration, or input. Therefore, ground truth must **explicitly record scope and conditions**.

### 6.1. Suggested Evidence Hierarchy

| Evidence | Value | Limitation |
| --- | --- | --- |
| **Reproducible witness** | Provides an input/path triggering the defect in a defined environment | Proves only that specific case |
| **Semantic/CFG analysis** | Identifies the violating path and condition | Requires accurate Java/framework modeling |
| **Verified API/contract** | Input/output/side-effect constraints | Contracts may not be runtime-enforced |
| **Test with concrete assertions** | Reproduces expected behavior/exception | Tests do not cover all possible inputs |
| **Independent code review** | Combines domain understanding and technical analysis | Depends on reviewer expertise |
| **Linked incident/CVE/bug report** | Real-world evidence of a defect | Must map to the exact version/code path |
| **Output of the evaluated scanner** | Shows what the tool reported | Must never be used as the sole ground truth |

### 6.2. Ground Truth Example for NPE

~~~java
final class NullWitness {
    static int length() {
        String name = null;
        return name.length();
    }
}
~~~

The defect path is directly established: `name` receives null and is dereferenced. This is a **confirmed violation** for the null dereference rule at the corresponding site.

A negative example:

~~~java
final class NullGuard {
    static int length(String name) {
        if (name == null) {
            return 0;
        }
        return name.length();
    }
}
~~~

At the `name.length()` site, the null branch has already returned. This is a **confirmed no violation** for NPE at this site, assuming the variable is not mutated via side effects between the guard and the dereference.

### 6.3. A Single Error-Free Run Does Not Establish a Negative Ground Truth

For example, a test passing `input != null` does not prove a method can never receive null. Labeling a case as negative requires proving it via contract/flow or verifying all relevant paths within the defined scope.

**"No evidence of a bug found" is not the same as "verified bug-free."**

## 7. Positive, Negative, Unknown, and Not Applicable

A dataset should clearly distinguish among these states:

| Label | Interpretation | Used as Negative in Metrics? |
| --- | --- | --- |
| **Positive** | Verified violation | No |
| **Negative** | No violation within the defined property and scope | Yes |
| **Unknown** | Insufficient evidence | No |
| **Not applicable** | Rule does not apply under defined conditions | Typically excluded from denominator |
| **Out of scope** | Outside the target evaluation scope | No |
| **Invalid** | Invalid fixture or setup | Excluded from evaluation, reported separately |

A file with zero findings in a report **is not automatically negative**. It might not have been scanned, the rule might be disabled, the scanner might have timed out, or the file might be out of scope.

### 7.1. Unknown Is Not a Defect Category

For example, a method calls a proprietary library without source, bytecode, or contract:

~~~java
String value = vendorClient.fetch(key);
return value.length();
~~~

If it is unknown whether `fetch` can return null, the NPE ground truth may be `UNKNOWN`. A separate fixture with a concrete witness implementation or verified contract can be created to establish a definitive label.

### 7.2. Not Applicable Requires Clear Conditions

A `MissingJavadoc` rule might apply only to public APIs; a fixture file containing only local private helpers could be `NOT_APPLICABLE` by policy. It must not be counted as a TN if the goal is to measure detection on targets the rule is supposed to process.

## 8. Designing a Label Schema

Each fixture or issue needs a stable identifier, label, scope, and evidence. Example **conceptual** schema:

~~~yaml
dataset_id: java-static-analysis-eval
dataset_version: "1.0"

case_id: NULL-INTERPROC-001
language: Java
source_level: 17
category: nullness
rule_property: possible-null-dereference

unit:
  kind: method-site
  symbol: "NullPositiveCall.length(java.lang.String)"
  expression: "value.length()"

label:
  status: CONFIRMED_VIOLATION
  confidence: HIGH
  rationale: "Caller passes null and callee dereferences it."
  evidence:
    - "call path: trigger -> length(null)"
    - "dereference site: value.length()"

scope:
  requires_interprocedural: true
  required_files:
    - "NullPositiveCall.java"
  dependencies: []

expected:
  diagnostic_category: nullness
  primary_site: "value.length()"
  finding_count: 1

provenance:
  reviewed_by:
    - "reviewer-a"
    - "reviewer-b"
  adjudication: "accepted"
~~~

This is an **illustrative schema**, not a standard scanner format. In implementation, version the schema and specify required fields.

### 8.1. Important Fields to Include

- `dataset_id`, `dataset_version`, `case_id`.
- `project/module/revision` or appropriate provenance.
- `language/source level`, JDK, build configuration.
- `category/rule_property`.
- `unit kind` and primary location/symbol.
- `label status` and confidence.
- `rationale/evidence`.
- `scope/capabilities required`.
- `expected diagnostic` or negative assertion.
- `reviewers/adjudication`.
- `license/privacy constraints` if data comes from external sources.

### 8.2. Separating Ground Truth from Expected Output

Do not store a single `expected_warning=true` field without explanation. Separate them:

~~~text
Ground truth:
  CONFIRMED_VIOLATION

Evidence:
  untrusted parameter reaches SQL concatenation sink

Tool-specific oracle:
  rule category = SQL injection
  expected sink = executeQuery argument
  expected path = requestName -> query string -> sink
~~~

A tool may report a real violation while choosing a different primary location. Ground truth about the **actual defect** and an oracle for the **expected behavior of a tool/rule** are related but not identical.

## 9. Labeling Workflow and Disagreement Adjudication

A labeling workflow can include:

1. **Prepare the case:** pin revision, build, dependencies, and scope.
2. **Hide scanner output:** reviewers do not view the evaluated tool's results during initial labeling.
3. **Reviewer A labels:** records status, rationale, evidence, and confidence.
4. **Reviewer B labels independently:** does not copy Reviewer A's conclusion.
5. **Compare disagreements:** differences in positive/negative, location, severity, or scope.
6. **Adjudication:** a designated adjudicator reviews the evidence and decides or keeps the case unknown.
7. **Lock dataset version:** store labels, reviewers, and change history.

### 9.1. Why Must Reviewers Be Independent?

If the second reviewer simply reads Reviewer A's label and agrees, the process does not measure consistency. Both reviewers must evaluate the **same evidence without being led by a prior conclusion**, at least in the first round.

### 9.2. Disagreements Do Not Always Have an Immediate Answer

A case may depend on an unclear contract, production settings differing from test settings, or a framework-managed callback. Instead of forcing consensus, record:

- Unknown conditions.
- Missing contracts/models.
- Labels that would hold under each assumption.
- Evidence required to adjudicate.
- Keep `UNKNOWN` temporarily until sufficient evidence exists.

### 9.3. Measuring Inter-Rater Agreement

You can report:

- **Raw agreement:** proportion of cases where both reviewers assign the same label.
- **Cohen's kappa:** partially corrects for chance agreement between two raters on categorical labels.
- **Reviewer confusion matrix:** identifies which types of disagreements are most common.

Agreement metrics also have limitations, especially under heavy class imbalance. Never use a single kappa number as a substitute for reviewing evidence quality.

## 10. Sampling: The Dataset Must Represent the Question

A dataset of 20 simple SQL injection examples can test a basic rule, but it cannot evaluate a tool for a Java monorepo with Spring, JDBC, JPA, message queues, reflection, and generated clients.

### 10.1. Sampling Dimensions

| Dimension | Stratification Examples |
| --- | --- |
| **Bug category** | Nullness, bounds, resource, injection, concurrency |
| **Flow complexity** | Local, intra-method branches, interprocedural |
| **Control flow** | Straight-line, branches, loops, exceptions, recursion |
| **Data flow** | Parameter, return, field, array, collection |
| **Dispatch** | Static, virtual, interface, reflection/proxy |
| **Dependency** | JDK, internal module, third-party JAR, opaque library |
| **Java version** | The source/bytecode levels the project actually uses |
| **Build type** | Gradle, Maven, multi-module |
| **Code origin** | Handwritten, generated, legacy, test |
| **Issue status** | New, historical, fixed regression, accepted risk |
| **Complexity** | Minimal fixture, realistic module, full project |

Not every benchmark needs every dimension. Select based on **tool selection goals** and disclose which dimensions are missing.

### 10.2. Stratified Sampling

If a repository is 70% business services, 20% adapters, and 10% generated code, stratified sampling prevents accidentally testing only one group.

You may also **oversample** rare defect classes such as deserialization, reflection, or command injection. When doing so, aggregate metrics must disclose the weighting method; do not treat the oversampled benchmark ratio as production prevalence.

### 10.3. Positives and Negatives Need Both Easy and Hard Cases

For example, in the nullness category:

- Positive via direct null assignment.
- Positive via method parameter.
- Positive via nullable library return.
- Negative via guard before dereference.
- Negative via short-circuit guard.
- Negative via non-null overwrite.
- Boundary with guard after dereference.
- Boundary with side effect/callback mutating a field.
- Unknown when library contract is missing.

With only direct positives and direct negatives, a tool may pass the benchmark yet fail on realistic interprocedural paths.

## 11. Negative Sampling: Do Not Label "Safe" Too Easily

Negative samples are often harder to construct than positive samples. Proving a program does not violate a property requires clearly bounded scope and assumptions.

### 11.1. High-Quality Sources of Negatives

- A guard proven to dominate the dereference/sink.
- Proper parameter binding for SQL values.
- A verified finite allowlist check prior to the sink.
- try-with-resources or documented ownership transfer by contract.
- Overwriting tainted data before the sink.
- Two objects proven not to alias.
- A branch proven unsatisfiable (UNSAT) under the modeled semantics.

### 11.2. Common False Negatives in Labeling (Invalid Negatives)

| Invalid Labeling Practice | Why Is It Invalid? |
| --- | --- |
| Scanner reported nothing, so mark negative | Uses tool output as ground truth |
| A test passed on one input | Other inputs/paths have not been checked |
| No exploit demo available | A defect path may still exist without an exploit |
| File had no findings | The file might not have been scanned |
| Library source unavailable | Missing contract; typically unknown |
| `@Nonnull` annotation is present | Annotations can be wrong or unenforced |
| `close()` is called at the end of a method | An exception could skip `close()` |
| Uses `trim`/`escape` with unclear semantics | Sanitizer safety is unproven |

**Absence of evidence is not evidence of absence.** Negatives require justification, not just empty scanner output.

## 12. Handling Class Imbalance

In a real codebase, safe locations far outnumber true defects. A dataset with 99% negatives can make accuracy appear high even when a scanner finds zero bugs.

Example:

~~~text
1,000 evaluated sites
  990 negatives
   10 positives

Tool reports no findings:
  TN = 990
  FN = 10
  accuracy = 99%
  recall = 0%
~~~

99% accuracy **does not mean the tool is good**.

### 12.1. Report Metrics by Category and Strata

Do not report only a single overall precision/recall. Report separately for:

- Nullness.
- SQL injection.
- Resource leaks.
- Bounds/arithmetic.
- Local vs interprocedural.
- Main vs test.
- Handwritten vs generated.
- Framework/model available vs unavailable.

A tool may excel at local nullness yet struggle with reflection-heavy taint. Aggregate scores obscure these differences.

### 12.2. Weighted Sampling and Deployment Prevalence

If a dataset intentionally selects many positives to measure recall, it no longer reflects actual production prevalence. To estimate FP volume or real-world triage workload, apply realistic prevalence or disclosed sampling weights.

Never infer "10% positive in the benchmark" means "10% of production code has bugs."

## 13. Splitting Datasets: Avoiding Leakage Between Train, Dev, and Test

If a benchmark is used to tune rules, near-identical samples must not appear in both the tuning set and the final evaluation set.

### 13.1. Why Can Random File-Level Splitting Fail?

Suppose the same SQL helper is copied across 30 modules. If 20 copies go into train and 10 into test, a tool or rule can learn or be tuned to that exact pattern. Test results will not reflect generalization.

### 13.2. Splitting Strategies

| Split Strategy | Purpose | Limitation |
| --- | --- | --- |
| **Project-level split** | Measures performance on unseen codebases | Requires enough similar projects |
| **Module-level split** | Measures generalization across modules | Shared code/contracts can leak |
| **Temporal split** | Train/dev on earlier revisions, test on future revisions | Tools/models may also change over time |
| **Pattern/family split** | Keeps variants of the same root cause in one split | Requires solid clustering |
| **Random site split** | Quick benchmark creation | High risk of leakage via copy/paste |

### 13.3. Keep a Fixed Holdout Test Set

- **Train/development:** used to develop rules, configs, and models.
- **Validation:** used to select thresholds and configurations.
- **Test/holdout:** run only for final evaluation once decisions are locked.

If you repeatedly inspect holdout outputs and tweak rules for each miss, the holdout gradually becomes a validation set. Create a fresh holdout or explicitly document the process.

### 13.4. Temporal Splits for Static Analysis

You can use older revisions for baseline/development and future revisions for testing, provided that:

- Sources/dependencies truly match each commit.
- Later-discovered issues are accurately linked to specific code/versions.
- Bug fixes do not inadvertently land in train while test contains the buggy version, or vice versa.
- Tool/rule upgrades are tracked separately from source code changes.

## 14. Detecting Duplicates and Near-Duplicates

A bug may be copied across modules; multiple issues may share a single root cause. Without deduplication, a single simple pattern can dominate all metrics.

### 14.1. Levels of Duplication

- **Exact duplicate:** identical file content/hash.
- **Near duplicate:** different variable names, packages, or formatting, but identical structure.
- **Template duplicate:** produced by the same code generator/template.
- **Root-cause duplicate:** multiple sites stemming from a single design flaw.
- **Independent issue:** same rule/category, distinct underlying causes.

### 14.2. Handling Duplicates

1. Generate fingerprints from AST/normalized source or finding identity.
2. Review duplicate clusters to determine whether they share a root cause or are independent.
3. Keep an entire cluster within the same split when evaluating generalization.
4. Report both finding-level and root-cause-level metrics when needed.
5. Do not delete duplicates merely for convenience; they may reflect actual repetition in the codebase.

## 15. Source and Bytecode: Pinning the Exact Evaluation Target

A source-based tool and a bytecode-based tool may not analyze the same representation.

| Layer | Input | What to Record |
| --- | --- | --- |
| **Source** | `.java` | Source level, encoding, parser version |
| **Bytecode** | `.class` | Compiler/JDK target, debug info, class version |
| **Dependency** | JAR/module path | Artifact version, classpath, summaries |
| **Generated source** | Processor-generated source | Generator version and source roots |
| **Runtime/config** | Framework config, annotations | Entry points, injection, routes, sources/sinks |

### 15.1. Compile the Exact Revision

If a scanner reads bytecode, verify that `.class` files were built from the **exact source commit** being labeled. Stale build outputs can cause source ground truth and scanner input to diverge.

Record:

- Commit hash.
- JDK distribution/version.
- `--release` or source/target compatibility.
- Compiler flags and annotation processors.
- Dependency lockfile/versions.
- Generated source/class outputs.
- Classpath/module path passed to the scanner.

### 15.2. Debug Metadata and Source Mapping

Some bytecode diagnostics rely on debug info to map back to source lines. Missing metadata can degrade location accuracy without implying the engine failed to detect the issue.

Benchmarks should separate **detection correctness** from **location quality** when comparing different compilation modes.

## 16. Building Ground-Truth Examples: Nullness and Data Flow

A positive fixture:

~~~java
final class NullPositive {
    static int length() {
        String name = null;
        return name.length();
    }
}
~~~

Ground truth: direct null dereference at `name.length()`.

A negative fixture:

~~~java
final class NullNegative {
    static int length(String name) {
        if (name == null) {
            return 0;
        }
        return name.length();
    }
}
~~~

Ground truth: at the dereference site, the null branch has returned, assuming no side effect alters the parameter value.

A boundary fixture:

~~~java
final class NullBoundary {
    static int length(String name) {
        int result = name.length();
        if (name == null) {
            return 0;
        }
        return result;
    }
}
~~~

Ground truth: positive; the guard comes after the dereference.

**A good dataset keeps all three cases in the same category** to measure both detection capability and guard comprehension.

## 17. Building Ground-Truth Examples: SQL Injection

Positive, assuming `requestName` is modeled as untrusted input:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPositive {
    static void find(Statement statement, String requestName)
            throws SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + requestName + "'";
        statement.executeQuery(sql);
    }
}
~~~

Negative for SQL injection via value binding:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class SqlNegative {
    static void find(Connection connection, String requestName)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, requestName);
            statement.executeQuery();
        }
    }
}
~~~

Boundary: `trim()` followed by concatenation is still positive; a dynamic identifier is safe only when selected from a verified constant allowlist.

### 17.1. Ground Truth Depends on Source/Sink Models

If a scanner does not know which method is an HTTP source or JDBC sink, failing to report does not suffice to conclude the rule engine is weak. The benchmark must provide **shared models/configs or evaluate custom model integration** as a separate criterion.

## 18. Building Ground-Truth Examples: Resource Lifecycle

Positive:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourcePositive {
    static int read(Path path) throws IOException {
        InputStream input = Files.newInputStream(path);
        return input.read();
    }
}
~~~

Negative:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceNegative {
    static int read(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            return input.read();
        }
    }
}
~~~

Boundary: calling `input.close()` after `input.read()` can still leak if `read()` throws an exception before `close()`.

When labeling, identify **ownership** and the contract of the resource-opening API. A method returning a stream to its caller may represent valid ownership transfer; do not automatically label it positive simply because the method does not call close.

## 19. Building Architecture and Style Examples

Not every benchmark is security-focused. If a project needs Checkstyle or module architecture checks, ground truth typically comes from an **approved policy**.

Naming example:

~~~java
final class customer_service {
    void CalculateTotal() {
        // ...
    }
}
~~~

If the policy requires PascalCase classes and lowerCamelCase methods, this is a positive for naming violations.

Negative:

~~~java
final class CustomerService {
    void calculateTotal() {
        // ...
    }
}
~~~

Boundaries can include generated sources or overridden methods following external conventions. Policy must state whether generated code is in scope and what exceptions are valid.

### 19.1. Policy Violations Differ from Runtime Bugs

A long method exceeding a `MethodLength` threshold can be a true positive **under style policy**, yet not automatically a runtime defect. Do not lump all findings into one "bug" category when computing tool metrics.

## 20. Defining an Oracle for Scanner Output

Once the dataset and labels are locked, normalize each tool's output for comparison.

A conceptual oracle:

~~~text
Case ID:
  NULL-GUARD-001

Ground truth:
  CONFIRMED_NO_VIOLATION

Expected diagnostic for rule:
  none at NullNegative.length(String).value.length()

Allowed:
  unrelated diagnostics from other rule categories

Required scanner state:
  completed
  target included
  nullness rule enabled
~~~

For a positive case:

~~~text
Case ID:
  SQL-CONCAT-001

Ground truth:
  CONFIRMED_VIOLATION

Expected:
  category = SQL injection
  source = requestName
  sink = Statement.executeQuery argument
  path reaches sink without approved parameter binding
~~~

### 20.1. Do Not Over-Constrain Exact Message Text

Message text may vary across versions or locales. Depending on the goal, prefer matching on:

- Rule/category identity.
- Primary site or symbol.
- Source/sink endpoints.
- Root cause/fingerprint.
- Finding count per defined unit.

Assert exact message strings only when testing a **reporting contract**.

### 20.2. A Misplaced Finding Can Still Be Correct Detection with Poor Localization

If a tool reports SQL injection on the calling method rather than the sink, possible reasons include:

- Detection is correct, localization is imprecise.
- The finding aggregates multiple sinks.
- The output adapter maps lines differently.
- The tool chooses a different primary location than the oracle expects.

Report **detection** and **location accuracy** separately so differences are not obscured.

## 21. Confusion Matrix: Foundation for Pass/Fail Criteria

For a defined unit of evaluation, compare scanner predictions against ground truth:

| Ground Truth | Scanner Reports Violation | Scanner Does Not Report |
| --- | --- | --- |
| **Violation exists** | True Positive (TP) | False Negative (FN) |
| **No violation** | False Positive (FP) | True Negative (TN) |

Example:

~~~text
TP = 72
FP = 18
FN = 8
TN = 902
~~~

From this, basic metrics can be computed. Before computing, verify that:

- Every unit has a valid label.
- Unknown/out-of-scope cases are not counted as negatives.
- The scanner covered all target units.
- Findings are matched under the same unit.
- Duplicates are handled consistently.

### 21.1. Precision

~~~text
Precision = TP / (TP + FP)
~~~

Precision answers: **among scanner-reported results, what proportion are true according to ground truth?**

With the numbers above:

~~~text
72 / (72 + 18) = 80%
~~~

Low precision increases review/triage costs and can erode developer trust.

### 21.2. Recall

~~~text
Recall = TP / (TP + FN)
~~~

Recall answers: **among real labeled issues, how many did the scanner detect?**

With the numbers above:

~~~text
72 / (72 + 8) = 90%
~~~

Low recall means many benchmark issues were missed. However, recall is meaningful only when the positive set represents the target defect types and scope.

### 21.3. Specificity and False Positive Rate

~~~text
Specificity = TN / (TN + FP)
FPR         = FP / (FP + TN)
~~~

With the numbers above:

~~~text
Specificity = 902 / 920 ≈ 98.04%
FPR         = 18 / 920 ≈ 1.96%
~~~

High specificity can be misleading when negatives vastly outnumber positives. Always examine it alongside precision, recall, and class distribution.

### 21.4. F1

~~~text
F1 = 2 × Precision × Recall / (Precision + Recall)
~~~

F1 is the harmonic mean of precision and recall. It is useful when a balanced single number is needed, but **it does not reflect severity, triage cost, or the relative importance of different defect categories**.

## 22. Why Can Accuracy Be Misleading?

Suppose a dataset has 1,000 sites: 990 negatives and 10 positives. A tool never reports any finding:

~~~text
TN = 990
FN = 10
TP = 0
FP = 0

Accuracy = (TP + TN) / total = 99%
Recall = 0%
~~~

In this case, 99% accuracy does not prove the tool has any detection capability.

In static analysis, positives are typically much rarer than safe sites. Therefore:

- Never report accuracy alone.
- Report the confusion matrix and class distribution.
- Report precision/recall per category.
- Use sampling/weighting aligned with the evaluation question.
- Report unknown and excluded counts.
- Evaluate the costs of false positives and false negatives.

## 23. Class Imbalance and Prevalence

A benchmark may intentionally **oversample positives** to measure recall and include sufficient rare defect examples. In that case, the benchmark's positive rate does not reflect production prevalence.

Example:

~~~text
Benchmark:
  200 positives
  200 negatives
  positive prevalence = 50%

Production estimate:
  200 positives
  19,800 negatives
  positive prevalence = 1%
~~~

If benchmark precision is 90%, you cannot directly use that figure to forecast production triage load without accounting for prevalence and sampling design.

### 23.1. Sampling Weights

If strata are sampled at different rates, record sampling probabilities/weights. When estimating population-level metrics, apply appropriate weighting and state assumptions.

Do not simply multiply or divide raw figures if the sampling design, clustering, and evaluation unit do not support it.

### 23.2. Stratified Measurement Is More Informative Than a Single Aggregate

Example:

| Stratum | Precision | Recall | Interpretation |
| --- | ---: | ---: | --- |
| Local nullness | 95% | 92% | Rule performs well within single methods |
| Interprocedural nullness | 78% | 70% | Context/models remain limited |
| SQL/JDBC | 88% | 90% | Reasonably aligned with stack |
| Reflection-heavy | 55% | 40% | Likely missing call targets/models |

Numbers in the table are illustrative. The goal is to uncover **contextual strengths and weaknesses**, not select purely by averages.

## 24. Confidence Intervals and Uncertainty

Metrics on small samples can fluctuate widely. If a tool catches 9/10 positives, sample recall is 90%, which is insufficient to claim 90% population recall.

You can report **confidence intervals** for precision/recall using an appropriate method—such as Wilson intervals for binomial proportions or project/cluster-level bootstrapping when observations are correlated.

### 24.1. Do Not Treat Every Finding as an Independent Observation

A project may contain hundreds of copies of the same defect; treating them as hundreds of independent observations produces overly narrow confidence intervals.

When units live inside projects/modules, consider:

- Bootstrapping by project or module.
- Cluster-robust estimation.
- Reporting project counts and root-cause counts separately.
- Comparing results within individual projects rather than pooling all sites blindly.

### 24.2. Report Unknowns and Adjudication Uncertainty

If 20% of cases remain unknown, report that rate and analyze them separately. Do not drop them without explanation, and do not force them into negatives just to pad sample counts.

Bounds/sensitivity analysis can be presented where appropriate, provided assumptions about unknowns are explicitly stated.

## 25. False Positives and False Negatives Have Different Costs

Not all errors carry the same cost.

| Error Type | Possible Consequence |
| --- | --- |
| **False positive** | Developer time wasted on review, alert fatigue, slower PRs |
| **False negative** | Bug/vulnerability reaches production, causing incidents and losses |
| **Localization error** | Extra time spent finding the actual defect site |
| **Severity error** | Misprioritized remediation |
| **Coverage failure** | Code areas go unassessed |
| **Incomplete scan** | Cannot draw conclusions as if the scan were complete |

A tool with many FPs can still be useful in nightly research scans, yet unsuitable as a blocking gate if triage cost exceeds team capacity.

Conversely, a tool with high recall on critical injection flaws and moderate precision may fit release reviews if the organization has an adjudication process.

### 25.1. Cost-Weighted Evaluation

A conceptual decision model:

~~~text
Expected evaluation cost =
    C_FP × FP
  + C_FN × FN
  + C_review × manual_reviews
  + C_runtime × analysis_time
  + C_incomplete × incomplete_runs
~~~

The coefficients `C` depend on organizational context; there is no universal weight set for all projects.

**Do not use a cost score to mask a mandatory requirement.** If policy demands a minimum recall for a critical category, a low overall cost score cannot be compensated by fast runtime.

### 25.2. Setting Risk-Based Thresholds

Selection criteria can specify:

- Minimum recall for defined critical categories.
- Minimum precision for blocking gates.
- Sufficient coverage of production modules.
- Timeout/incomplete rate below a threshold.
- Triage time within budget.
- Support for the project's Java/JDK/build toolchain.

Thresholds must be agreed upon **before viewing final results** to avoid shifting criteria to justify a preferred tool.

## 26. Evaluating Coverage and Completeness

A scanner reporting zero findings might mean the code is safe—or that the scanner failed to analyze it.

Track:

| Metric | Meaning |
| --- | --- |
| Expected modules vs analyzed modules | Were all modules included? |
| Expected files/classes vs analyzed | Were all targets processed? |
| Enabled rules vs executed rules | Did the rules actually run? |
| Resolved call targets | Were callees missed? |
| Missing library models | Are there opaque dependencies? |
| Timeout/UNKNOWN/truncated paths | Are there undecided regions? |
| Build/parse failures | Was input valid for the engine? |
| Suppressed/excluded count | Where were results filtered out? |

### 26.1. Separate Three Evaluation States

- **PASS:** scanner completed within scope and output matches the oracle/policy.
- **FAIL:** scanner ran sufficiently but had incorrect detections, missed findings, or mismatched oracle output.
- **INCOMPLETE:** scan did not complete adequately, fixture was invalid, target was missing, or comparison was impossible.

A negative fixture skipped by the scanner is **INCOMPLETE**, not TN. A positive fixture that fails to compile due to a test-setup error is not automatically an FN for the rule.

### 26.2. State the Exact Scope of Conclusions

Write:

> The tool detected 18/20 positive cases in the JDBC taint category across 4 analyzed modules; the remaining 2 cases require review due to incomplete reflection modeling.

Do not write:

> The tool detects 90% of all Java vulnerabilities.

The second statement overgeneralizes beyond the evaluated population, category, and scope.

## 27. Fair Comparison Between Two Tools

When selecting between tools, build a **shared benchmark matrix**:

| Component | Comparison Condition |
| --- | --- |
| Source/bytecode | Same commit and corresponding artifacts |
| Java toolchain | Same JDK/source level, or documented differences |
| Dependencies | Same versions/classpath |
| Scope | Same modules, source sets, and generated-code policy |
| Rule coverage | Map rules by property, not just similar names |
| Models | Equivalent source/sink/contract models, or reported separately |
| Timeout/budget | Record and compare under meaningful limits |
| Suppression | Same policy, or measured separately |
| Output matching | Same evaluation unit and ground truth |
| Resources | Same hardware/runner or normalized benchmark |
| Version | Record scanner/plugin/config versions |
| Completeness | Record skipped, unresolved, truncated, and timed-out units |

### 27.1. Rule Names Are Not Necessarily Equivalent

Tool A has rule `SQL_INJECTION`; Tool B has `JDBC_UNTRUSTED_QUERY`. You cannot assume both share the same:

- Source model.
- Sink coverage.
- Sanitizer recognition.
- Interprocedural depth.
- Heap sensitivity.
- SQL dialect handling.

Compare the **checked property and actual scope**, not just rule names.

### 27.2. Do Not Force Every Tool into an Artificial Identical Config

One tool uses taint models, another uses annotations or a query language. Fairness means equivalent **objectives, code, environment, and reasonable budgets**, not forcing identical configuration syntax.

If a tool requires custom models to support the current framework, record the effort to author those models alongside post-configuration effectiveness. Model extensibility is itself a selection criterion.

### 27.3. Repeated Runs and Stability Measurement

A single run can be skewed by JIT, warm caches, filesystem state, CI load, or network dependencies. When benchmarking performance:

- Record cold/warm runs separately.
- Run enough repetitions within budget.
- Report median and percentiles rather than just the fastest run.
- Record failures/timeouts; never drop bad runs.
- Do not shrink scope between runs to manufacture faster timings.

## 28. Selecting a Tool for Real Java Team Needs

Beyond detection metrics, evaluate deployment criteria:

| Criterion | Question to Answer |
| --- | --- |
| **Java compatibility** | Which source/bytecode levels are supported? |
| **Framework models** | Does it understand required Spring/Jakarta/JDBC/message queues? |
| **Rule extensibility** | Does it support custom rules/models and a test harness? |
| **IDE integration** | Do developers get timely local feedback? |
| **Gradle/Maven** | Are tasks/goals stable with multi-module support? |
| **CI integration** | How are exit codes, SARIF/reports, baselines, and quality gates handled? |
| **Precision/recall** | What are per-category results on the labeled dataset? |
| **Completeness** | How are timeouts, unresolved symbols, and partial scans reported? |
| **Performance** | What are runtime, memory, caching, and incremental capabilities? |
| **Governance** | How are suppressions, waivers, audits, and policy versions managed? |
| **Maintainability** | How costly are version upgrades and model updates? |
| **License/support** | Does it fit organizational policy and support needs? |

### 28.1. An Aggregate Score Must Not Compensate for Hard Requirements

For example, Tool A has a polished UI, fast runtime, and high precision, but lacks support for the required bytecode/source level. If bytecode analysis is mandatory, Tool A may be disqualified regardless of an attractive aggregate score.

Apply **hard constraints** first, then compare remaining candidates using weighted metrics.

### 28.2. Evaluating Operational Effort

Also record:

- Setup and configuration time.
- Time to author custom models.
- Volume of findings requiring triage.
- Cost of handling false positives.
- Effort to upgrade versions.
- Dependence on specialized tool experts.
- Impact on developer workflows and CI.

A tool with high recall that demands a dedicated full-time specialist to maintain may not suit every team.

## 29. Dataset Manifest: Describing a Reproducible Evaluation Set

A **conceptual** manifest might record:

~~~yaml
dataset:
  id: java-static-analysis-evaluation
  version: "1.0"
  language: Java
  purpose:
    - nullness
    - sql-injection
    - resource-lifecycle

population:
  projects: 4
  modules: 18
  revisions: pinned
  source_sets:
    - main
    - test

environment:
  jdk: "17"
  build_tools:
    - Gradle
    - Maven

labeling:
  protocol_version: "2"
  independent_reviewers: 2
  unknown_allowed: true
  adjudication_required_for_disagreement: true

splits:
  strategy: project-level
  train: project-a
  validation: project-b
  test: project-c
  holdout: project-d

evaluation:
  unit: finding-site
  match_fields:
    - rule_category
    - primary_symbol
    - source_sink_when_applicable

provenance:
  dataset_revision: "pinned-commit-or-tag"
  license_review: complete
~~~

This is not the config for a specific scanner. A manifest ensures every run knows **which dataset, version, split, and label governance** were used.

### 29.1. Store Each Case with Its Hash

For each fixture/project:

- Source revision/hash.
- Dependency lockfile or artifact manifest hash.
- Build configuration.
- Dataset case ID.
- Label version.
- Evidence reference.
- Reviewer and review date.
- Distribution permissions/status.

When source contents change, hashes detect when old labels no longer match the code.

## 30. Reproducibility and Provenance

A reproducible benchmark run should store:

~~~text
Dataset ID/version
Case IDs and split
Source revision and artifact hashes
JDK/compiler/build tool
Scanner/plugin/rule profile versions
Custom models and suppression files
Environment and resource budget
Start/end status and logs
Normalized findings
Ground-truth and oracle version
Metric implementation/version
~~~

Do not save only PDF/HTML reports; retain structured data so metrics can be recomputed.

### 30.1. Reproducible Does Not Mean Byte-Identical Across All Environments

Many scanners vary finding ordering due to parallel execution or report sorting. If the finding set and semantics remain unchanged, tests should normalize by unit/rule rather than relying on output line ordering.

If outputs change across environments, record tool/JDK/config details to diagnose the cause.

## 31. Data Governance, Privacy, and Licensing

A Java dataset may contain proprietary source, secrets in fixtures, customer data, or third-party code. Before sharing:

- Check licenses and source usage rights.
- Remove secrets, tokens, private keys, and personal information.
- Use synthetic data in positive/negative fixtures.
- Restrict access to internal repositories.
- Record provenance and redistribution terms.
- Establish a process to remove or update cases when labels or usage rights change.
- Never place proprietary code in public benchmarks without authorization.

**Valuable ground truth does not imply a dataset is free to publish.**

## 32. Common Pitfalls When Building Labeled Datasets

| Pitfall | Consequence | Correct Practice |
| --- | --- | --- |
| Using scanner output as labels | Label leakage | Independent ground truth |
| No verified negatives | Cannot accurately measure FP/precision | Construct negatives with evidence |
| Treating all warning-free files as negative | Masks FNs and scan gaps | Keep unknown/out-of-scope separate |
| Relying solely on synthetic micro-fixtures | Lacks representativeness | Include real projects/modules |
| Random splitting across copied files | Leakage across splits | Split by project/family/time |
| Not recording Java/JDK/dependencies | Non-reproducible | Pin toolchain/artifacts |
| Conflating findings with root causes | Wrong unit in metrics | Define unit and deduplication |
| Ignoring duplicates | One pattern dominates metrics | Fingerprint and cluster |
| Omitting source/sink models | Unfair tool comparison | Provide models or report missing ones |
| Forcing unknowns into negatives | Inflated precision/recall | Retain unknown state |
| Reporting only accuracy | Hides low recall on rare classes | Confusion matrix and per-category metrics |
| Using a single run | Unstable results | Repeated runs and resource metrics |
| Treating warning count as quality | Noisy tool looks strong | Compare against ground truth |
| Editing holdout after inspecting results | Holdout becomes validation | Lock test set or create a new holdout |
| Not reviewing labels when source changes | Stale ground truth | Hashes, revisions, and relabeling |

## 33. Practice Exercises with Answers

### Exercise A — Is No Finding a Negative?

A Java file produces no warnings, but logs show its module was excluded from the scan target.

**Answer:** It cannot be labeled negative. The appropriate status is **INCOMPLETE/OUT_OF_SCOPE** depending on dataset objectives; the scanner provided no evidence regarding the property.

### Exercise B — Self-Confirming Scanner Labels

A team takes 500 findings from Tool A and labels all 500 as true positives to evaluate Tool B.

**Answer:** Invalid because ground truth depends on Tool A. Each issue must be verified independently; Tool A may have false positives and miss real issues.

### Exercise C — Which Unit Fits?

One SQL injection root cause creates three sinks across three methods. Tool A reports three diagnostics; Tool B merges them into one issue.

**Answer:** When evaluating root causes, both tools detect one issue after deduplication. When evaluating sink sites, three units are needed with separate location/path checks. Never compare raw finding counts without defining the unit.

### Exercise D — Accuracy on an Imbalanced Dataset

There are 990 negatives and 10 positives. A tool reports nothing.

**Answer:** Accuracy is 99%, but recall is 0%. Report the confusion matrix and per-category metrics; never use accuracy as the sole criterion.

### Exercise E — Unknown from an Opaque Library

A method calls an SDK without source, bytecode, or model; the return value is dereferenced.

**Answer:** Ground truth may be **UNKNOWN** if nullability is unverified. Do not force positive just because null is plausible, and do not force negative because the scanner stays silent.

### Exercise F — Train/Test Splitting

An unsafe helper is copied 20 times across 10 modules. A random file-level split puts copies in both train and test.

**Answer:** Pattern/root-cause leakage occurs. Cluster duplicates or split by project/family to keep all copies in the same split.

### Exercise G — Properly Scoped SQL Negative

A query uses `PreparedStatement` with `setString` for input values.

**Answer:** Negative for **SQL injection via value binding** in the fixture, provided JDBC contracts and sinks are verified. Do not claim the entire query or authorization logic is safe.

### Exercise H — Resource Close at End of Method

`input.close()` appears after `input.read()`.

**Answer:** Insufficient for a negative label. If `read()` throws an exception, `close()` may not execute. This is a boundary-positive for the exceptional path.

### Exercise I — Two Reviewers Disagree

Reviewer A marks positive; Reviewer B argues a guard eliminates the defect path.

**Answer:** Do not lock the label yet. Both reviewers record evidence independently, inspect CFG/side effects, and escalate to adjudication; if a contract is still missing, keep unknown.

### Exercise J — Tool A High Recall, Low Precision

Tool A has 95% recall and 40% precision; Tool B has 85% recall and 90% precision.

**Answer:** No universal choice exists without knowing FP/FN costs. A may fit deep audits with a strong triage team; B may fit a blocking gate. Apply hard constraints by risk category and evaluate operational effort.

### Exercise K — Fast Runtime but Missing Coverage

Tool B runs 50% faster but skips 3 modules due to a missing classpath.

**Answer:** Do not claim equivalent performance. Mark **INCOMPLETE** or missing coverage; fix the classpath before benchmarking on the same scope.

### Exercise L — Computing Precision/Recall

An evaluation has `TP=72`, `FP=18`, `FN=8`, `TN=902`.

**Answer:**

~~~text
Precision = 72 / (72 + 18) = 80%
Recall    = 72 / (72 + 8)  = 90%
Specificity = 902 / (902 + 18) ≈ 98.04%
F1 = 2 × 0.80 × 0.90 / (0.80 + 0.90) ≈ 84.71%
~~~

Also report positive/negative counts, unknowns, scope, and matching rules.

### Exercise M — Designing Labels for NPE

A method takes parameter `name` and checks for null before dereferencing it; however, the method invokes a callback that can mutate a field holding a similar value.

**Answer:** If the local parameter cannot be mutated by the callback, negative may be valid. If a mutable field updated by the callback is actually dereferenced, model the side effect—it may be boundary or unknown. Do not infer safety from a guard on one variable to another variable.

### Exercise N — Defining Criteria Before Running

A team wants to select a scanner for a Spring/JDBC service. List at least six benchmark requirements.

**Suggested Answer:**

~~~text
1. Same commit, JDK, build and dependency versions.
2. Same production modules and source sets.
3. JDBC/web source and sink models documented.
4. Labeled positive, negative and boundary cases.
5. Independent review and unknown label allowed.
6. Per-category precision/recall and completeness.
7. Runtime, peak memory and triage effort.
8. Reproducible scanner/config/model versions.
~~~

## 34. Pre-Publication Benchmark Checklist

1. Are the **evaluation question and population** clearly written?
2. Is the **unit of evaluation** (site, finding, root cause, project) consistent?
3. Are the **taxonomy and label schema** versioned?
4. Do positives have independent evidence and negatives have scope-bounded proof?
5. Are unknown, not applicable, out-of-scope, and invalid kept separate?
6. Did reviewers label independently with an adjudication process?
7. Does the dataset combine synthetic and realistic cases aligned with the goal?
8. Are sampling, duplicates, and class imbalance reported?
9. Do train/dev/test splits prevent project/family/time leakage?
10. Are source, bytecode, JDK, classpath, and generated code pinned?
11. Are scanner rule/model versions recorded?
12. Does the oracle match rule, location, source/sink, and unit properly?
13. Are precision/recall/specificity/F1 reported by category?
14. Are coverage, unknown, timeout, unresolved, and incomplete metrics included?
15. Are triage effort, runtime, memory, and integration costs measured?
16. Are results reproducible from the manifest, source revision, and normalized reports?
17. Have licensing, privacy, and dataset redistribution rights been reviewed?
18. Are conclusions strictly bounded to the evaluated population and properties?

## 35. Key Takeaways

- **A labeled dataset is an independent source of ground truth**, not a copy of outputs from the scanner under evaluation.
- **Define the unit before computing metrics:** finding, sink-site, root cause, method, and project can produce different counts.
- **Positive, negative, unknown, not applicable, and out-of-scope are distinct states.** Zero findings is not automatically a negative.
- **Ground truth requires evidence and assumptions:** CFG/data-flow paths, API contracts, defect witnesses, assertion-backed tests, and independent review.
- **Sampling must be representative:** diverse categories, flow complexities, Java versions, dependencies, source/bytecode, and frameworks; control duplicates, class imbalance, and leakage.
- **Split datasets by project/family/time** to keep near-identical copies from appearing in both train and holdout sets.
- **Precision, recall, specificity, and F1** must be accompanied by the confusion matrix, class distribution, unknown rate, and coverage; accuracy alone can mislead.
- **Tool comparisons must be fair:** identical code, toolchain, scope, rule properties, models, and budgets; capability differences must be reported separately.
- **Tool evaluation also covers performance, triage, integration, maintainability, and governance**, not just warning counts.
- In **IDE, build, and CI**, conclusions hold only within the published dataset, labels, versions, and environment; **never use a small benchmark to claim a tool detects all Java bugs**.
