# Evaluating Message Quality, Path Traces, and Reproducibility

Two static analysis tools both emit a warning at `UserService.java:42`, yet they may not supply the same level of evidence. The first tool merely says "value may be null"; the second highlights the input parameter, assignments across two variables, a conditional branch, and the dereference call. Another tool may trace a path built on a false assumption about a callback. All three results count as one finding, yet their practical value to a reviewer differs drastically.

Selecting a Java static analysis tool should therefore never rest solely on warning counts, speed, or UI polish. You must simultaneously evaluate **message quality**, **path/evidence trace quality**, and **reproducibility**. A strong finding helps readers determine what the rule claims, inspect the analyzer's inferred path, understand assumptions, and re-run the analysis on the exact code revision.

This lesson belongs to the **Tool Evaluation and Selection** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It situates analysis outputs within Java source code and bytecode, control flow, data flow, abstract interpretation, false positives/false negatives, and workflows integrating tools into IDE, build, and CI.

> **Principle:** A readable message is not necessarily accurate; a long trace is not necessarily feasible; a consistently reproducible run does not prove a real bug. Evaluate these three questions separately before combining them into a tool selection decision.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish finding, logical defect, trace, witness, false positive, false negative, and reproducibility.
2. Build a labeled dataset to evaluate alert quality across one or more analyzers.
3. Compute and interpret precision, recall, F1, and duplicate finding counts under a consistent unit of evaluation.
4. Evaluate traces by location, data source, propagation steps, sink, branch conditions, call chain, and assumptions.
5. Verify path feasibility under Java semantics, including guards, aliases, field mutations, exceptions, and dynamic dispatch.
6. Create minimal reproducers without accidentally stripping away the defect-triggering condition.
7. Record sufficient provenance so others can re-run on the exact commit, JDK, classpath, ruleset, and artifacts.
8. Compare tools by analysis type, scope, accuracy, explainability, cost, and integration capability.
9. Feed evaluation results into auditable selection, configuration, and CI rollout decisions.

## 1. Three Independent Questions When Evaluating a Finding

When an analyzer reports an issue, separate three questions:

| Evaluation Dimension | Primary Question | Evidence to Inspect |
|---|---|---|
| **Message quality** | Does the finding accurately describe the defect type and a helpful location? | Rule ID, message, location, severity/priority, symbol |
| **Path quality** | How well does the analyzer explain the data or conditions leading to the issue? | Source, propagation, sink, CFG path, call chain, aliases, path conditions |
| **Reproducibility** | Can someone else re-run and verify the result on the exact same inputs? | Commit, tool/version, ruleset, classpath, JDK, command, artifacts, report |

A tool can produce crisp messages with zero trace. Another can emit detailed traces containing infeasible branches. Another can produce deterministic results across runs while consistently emitting the same false positive.

### 1.1. Message Quality Is More Than Wording

A message like "Possible null dereference" is more useful than a generic "Potential issue" when it specifies:

- Which rule and version produced the warning.
- The exact dereference location.
- Which variable/receiver may be null.
- Which condition or state triggered suspicion.
- Priority level and what that level means in the tool.
- Links to rule documentation and remediation guidance.

Messages should not definitively assert "NPE occurs" if the analyzer merely inferred possibility via an abstraction prone to false positives.

### 1.2. A Detailed Trace Does Not Guarantee Correctness

A multi-step trace can still be invalid if:

- It combines states from mutually exclusive branches.
- The call graph retains an implementation unreachable for the call-site receiver.
- The analyzer assumes a method leaves fields untouched when it actually has side effects.
- Sanitizers or ownership transfers are mis-modeled.
- Alias abstractions are overly coarse.
- Missing classpath entries cause callees to fall back to default summaries.

Reviewers must verify path feasibility rather than merely counting trace steps.

### 1.3. Deterministic Re-Runs Do Not Confirm a Real Bug

If the same commit and config always emit a warning, you have run stability. Yet if that warning is a false positive caused by an ignored guard, it remains a false positive on every run.

Conversely, if a finding appears in only one run due to shifting classpaths, caches, or source mappings, results lack sufficient reliability to drive policy.

## 2. Distinguishing Finding, Bug, and Unit of Evaluation

A **finding** is an output reported by an analyzer. A **logical defect** is the underlying flaw in the program. One defect can generate many findings:

- Multiple rules flagging the same bug.
- One rule flagging multiple call sites of one bug.
- One taint flow producing multiple results across sinks.
- One warning shifting line numbers after refactoring while remaining the same logical issue.

Conversely, two findings sharing the same rule and file can represent two completely distinct defects.

### 2.1. Pick the Unit Before Computing Metrics

| Unit | Appropriate When | Risk |
|---|---|---|
| Finding instance | Measuring volume of alerts developers must read | Double-counts a single defect |
| Logical defect | Measuring number of real bugs caught | Hard to align equivalent findings across tools |
| (rule, symbol, location, commit) | Evaluating stability across versions | Locations shift during refactoring |
| (target, rule) | Assessing detection opportunity over a defined scope | Must define mandatory targets and rules |

Never compare Tool A's call-site finding counts against Tool B's logical defect counts to claim one tool is more accurate.

### 2.2. Duplicate Counting Example

Suppose one nullness defect is flagged at three usage sites:

```text
CustomerService.java
  F1: formatName() -> value.trim()
  F2: auditName()  -> value.length()
  F3: exportName() -> value.toLowerCase()

Root cause: caller passes a nullable value without checking.
```

At the finding level, there are three warnings. At the defect level, there may be one root flaw in the caller contract. Evaluation reports should state both finding counts and logical defect counts instead of picking one and hiding context.

## 3. Building a Labeled Dataset to Evaluate Tools

You cannot measure alert quality solely by reading alerts a tool emitted. Without real bugs the analyzer missed, recall stays unknown.

A labeled dataset needs:

- Verified real bugs.
- Safe cases where analyzers commonly false-alarm.
- Hard cases: callbacks, aliases, reflection, exception paths, generated code.
- Alert-free targets to verify scope and false negatives.
- Records of rules, commits, tool versions, classpaths, and labeling evidence.

### 3.1. Labels Need at Least Three States

| Label | Meaning | Example |
|---|---|---|
| `CONFIRMED_BUG` | Violates rule definition with sufficient evidence | Nullable input has a path to dereference |
| `CONFIRMED_NOT_BUG` | Evidence confirms property is not violated | Dominating guard on unchanged local before dereference |
| `UNDETERMINED` | Insufficient information to conclude | Unclear stream ownership or dynamic implementation |

Never force `UNDETERMINED` into negatives merely for simpler math. For security rules, "no exploit found yet" does not equal "proven safe."

### 3.2. Sources for Building Datasets

You can combine:

1. Historical bugs fixed with reproducible commits/tests.
2. Manual reviews of independently sampled code.
3. Small team-created fixtures testing specific rules.
4. Mutation/seeded bugs in test environments.
5. Safe cases with confirmed guards, sanitizers, or ownership contracts.
6. Adjudicated findings across multiple projects/modules.

Each source carries distinct biases. Simple seeded bugs can be easier to catch than production flaws spanning framework callbacks. Disclose dataset origins and representativeness limits.

### 3.3. Avoid Sampling Only from Existing Findings

Sampling 100 alerts emitted by Analyzer A lets you estimate A's precision on that sample. Yet you remain blind to:

- Bugs for which Analyzer A generated no candidates.
- Bugs inside excluded files.
- Disabled rules.
- Paths truncated by timeouts.
- Whether alert-free targets were actually analyzed.

Measuring end-to-end recall requires a positive set independent of the analyzer's filtered output.

## 4. Confusion Matrix and Core Metrics

For a labeled evaluation set and specific rule:

| | Actual Bug | No Actual Bug |
|---|---:|---:|
| Analyzer reports | TP – true positive | FP – false positive |
| Analyzer does not report | FN – false negative | TN – true negative |

Formulas:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2TP}{2TP+FP+FN}
\]

Precision answers: among reported findings, what proportion are true under the labels? Recall answers: among real bugs in the corpus, what proportion were detected?

### 4.1. Calculation Example

Suppose a dataset has 40 real bugs and 60 non-buggy cases. The analyzer flags 32 real bugs and 12 non-buggy cases:

- TP = 32
- FP = 12
- FN = 8
- TN = 48

Then:

\[
\mathrm{Precision}=\frac{32}{44}\approx72.73\%
\]

\[
\mathrm{Recall}=\frac{32}{40}=80\%
\]

\[
F_1=\frac{64}{64+12+8}\approx76.19\%
\]

These ratios apply strictly to the stated dataset and sampling design. If a corpus is intentionally balanced at 40 positive / 60 negative, precision does not automatically reflect production precision.

### 4.2. Report Counts Alongside Percentages

Report 32/40 (80%) rather than 80% alone. If a rule has 2 positives and catches both, recall is 100% across 2 samples—yet evidence remains thin.

When a denominator equals 0, the metric is undefined by reporting convention; never fill in 100%.

### 4.3. Do Not Optimize Solely for F1

A high-precision tool that misses critical bugs may fail as a security gate. A high-recall tool emitting many FPs may fit nightly advisory scans better than blocking every PR.

Align metrics with objectives:

- Reduce triage time: precision and duplicate counts.
- Catch critical vulnerabilities: recall on high-risk rules/categories.
- Catch logical defects: detection rate on a witness-backed bug corpus.
- Assess operational readiness: completion, runtime, memory, and re-run stability.

## 5. Evaluating by Rule and Risk Group

Never collapse all rules into one average score. A tool may excel on unused variables and empty catches yet struggle with interprocedural taint.

Stratify by:

- Rule ID or rule family: nullness, taint, resource, concurrency, API misuse, architecture.
- Policy-defined severity/impact.
- Module: gateway, billing, core library, tests.
- Source-level vs bytecode-level.
- Call-chain depth and code constructs: lambdas, callbacks, reflection, generated source.
- Path complexity: simple guards, multi-branch, exceptions, aliases.

### 5.1. Example Comparison of Two Tools

On the same corpus of 50 real bugs and 100 non-buggy cases:

| Metric | Tool A | Tool B |
|---|---:|---:|
| TP | 42 | 38 |
| FP | 18 | 6 |
| FN | 8 | 12 |
| TN | 82 | 94 |
| Precision | 70.00% | 86.36% |
| Recall | 84.00% | 76.00% |
| F1 | 76.36% | 80.85% |

Tool B achieves higher precision and F1; Tool A catches more real bugs. If the corpus holds critical auth/SQL flaws, the team may favor Tool A's recall on those rules while using Tool B to curb noise elsewhere.

Never declare "A is better" or "B is better" without stating goals, rules, risk levels, and review costs.

## 6. Trace Quality: From Location to Path Evidence

Traces convey varying richness of information. An internal rubric can grade them as:

| Level | Content | Value to Reviewer |
|---|---|---|
| 0 | Only rule name or generic message | Difficult to verify |
| 1 | Accurate primary location | Pinpoints the line to read |
| 2 | Related locations or source/sink | Highlights involved points |
| 3 | Propagation chain / call chain | Clarifies how data flows |
| 4 | Path conditions/assumptions and state explanations | Better feasibility assessment |
| 5 | Concrete witness or independent reproduction test | Strong proof for that case |

This is a suggested internal rubric, not an official hierarchy in SARIF or any specific analyzer. Not every rule needs Level 5; structural rules like empty catch blocks are well explained by one location and AST node.

### 6.1. What Questions Must a Good Trace Answer?

For nullness:

- Where did the value originate?
- Which contract permits it to be null?
- Do any guards eliminate the null state?
- Does the guard apply to the exact symbol/alias?
- Are there assignments or callbacks between guard and dereference?

For taint:

- Which source introduces untrusted data?
- Through which parameters, returns, fields, or collections does it pass?
- Is any sanitizer truly appropriate for the sink context?
- Does the sink use data as syntax or merely as a bound value?
- Which control-flow edges and call targets make the path feasible?

For resources:

- Who owns the resource?
- Where was the resource allocated?
- Which return/throw paths exit the scope?
- Is it closed or transferred along all relevant paths?
- Do aliases or wrappers alter closing obligations?

### 6.2. Overly Long Traces Hurt Readability

A 40-step trace is not automatically superior to an 8-step trace if packed with irrelevant or redundant steps. Evaluate:

- **Relevance:** does every step contribute to the conclusion?
- **Continuity:** is the data/object tracked accurately across steps?
- **Readability:** can reviewers spot source, sink, and key branches?
- **Transparency:** does the tool separate known facts from assumptions?
- **Navigability:** can reviewers inspect source/callees to verify?

Trace length alone is a weak metric.

## 7. Verifying Path Feasibility via CFG and Java Semantics

A trace is a path hypothesis. Confirming it requires checking conditions and states at each step.

### 7.1. Guards Must Dominate the Dereference

Code:

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If `value` is a local parameter with no reassignment after the guard, paths reaching `value.length()` traverse only `value != null`. An NPE finding here is likely a false positive if the analyzer drops path refinement.

Diagram:

```text
             value == null?
               /       \
            true       false
             |           |
          return 0   value.length()
```

### 7.2. Mutable Fields Differ from Unchanged Locals

```java
final class Holder {
    String value;

    int length(Runnable callback) {
        if (value == null) {
            return 0;
        }
        callback.run();
        return value.length();
    }
}
```

`callback` can mutate `value` via aliasing; another thread might modify it without proper synchronization. An initial guard does not guarantee field safety after a callback.

During review, inspect symbols, aliases, mutations, callbacks, and concurrency rather than trusting a guard blindly.

### 7.3. Exception Paths Are Execution Paths Too

```java
static int readFirst(java.io.InputStream input)
        throws java.io.IOException {
    int value = input.read();
    input.close();
    return value;
}
```

If `read()` throws `IOException`, `close()` never runs. A resource-leak trace checking only normal returns is incomplete. Exceptional CFG edges must be considered.

### 7.4. Dynamic Dispatch and Reflection

When a trace traverses an interface:

```java
interface Transformer {
    String transform(String input);
}

static String process(Transformer transformer, String input) {
    return transformer.transform(input);
}
```

Confirming taint or sanitizer behavior requires knowing which implementation executes. Retaining every possible implementation yields conservative traces. Missing implementations on the classpath produce incomplete or unknown results.

## 8. Evaluating Source, Propagation, and Sink in Taint Alerts

For SQL injection, inspect more than the `executeQuery` line. Check how input enters and shapes the query.

Unsafe pattern:

```java
static java.sql.ResultSet unsafeQuery(
        java.sql.Connection connection, String externalOwner)
        throws java.sql.SQLException {

    String sql = "SELECT id FROM accounts WHERE owner = '"
            + externalOwner + "'";

    try (java.sql.Statement statement = connection.createStatement()) {
        return statement.executeQuery(sql);
    }
}
```

If `externalOwner` is untrusted, it gets concatenated into SQL command text. A clear trace identifies:

1. The source receiving input.
2. Assignments/returns propagating data.
3. String concatenation constructing SQL.
4. The sink executing the query.
5. Assumptions about sources, sanitizers, and call paths.

Standard remediation binds values:

```java
static int countByOwner(
        java.sql.Connection connection, String externalOwner)
        throws java.sql.SQLException {

    String sql = "SELECT id FROM accounts WHERE owner = ?";
    int count = 0;

    try (java.sql.PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setString(1, externalOwner);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                count++;
            }
        }
    }
    return count;
}
```

### 8.1. Evaluating Context-Appropriate Sanitizers

A method named `sanitize` does not clean data for every sink. HTML escaping does not sanitize SQL; URL encoding does not sanitize shell commands.

Reviewers should check:

- Was the sanitizer applied before the sink?
- Does it match the sink's exact context?
- Was data concatenated further after sanitization?
- Can any branch bypass the sanitizer?
- Does the tool model the exact API and library version?

A trace missing a valid sanitizer is a false positive; a trace treating an unrelated validator as a sanitizer causes a false negative.

## 9. Evaluating Resource and Ownership Findings

Resource analysis hinges on ownership contracts:

```java
static java.io.InputStream openForCaller(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

If the method transfers stream ownership to its caller, returning without closing can be valid. A tool lacking ownership models may emit a false positive.

Conversely:

```java
static int unsafeRead(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream input = java.nio.file.Files.newInputStream(path);
    int result = input.read();
    input.close();
    return result;
}
```

If `read()` throws, the resource leaks. A solid trace exposes the allocation/open, exception edge, and non-releasing exit.

Include both in evaluation corpora: a real leak and a valid ownership transfer. Leak-only corpora fail to measure whether an analyzer tells them apart.

## 10. Three Layers of Reproducibility

"Reproducible" means different things across contexts:

| Layer | Question | Example |
|---|---|---|
| **Run reproducibility** | Do repeated runs on identical inputs/configs yield equivalent outputs? | Same commit and ruleset produce stable findings/fingerprints |
| **Environment reproducibility** | Can another person rebuild the exact analysis environment? | JDK, dependencies, classpath, plugins, container |
| **Defect reproducibility** | Can the behavior or defect path be independently verified? | Unit test, integration test, witness input, or proof review |

A finding may repeat deterministically across runs without a runtime witness. A bug may be reproducible by a test yet missed by an analyzer due to misconfiguration. Always state which layer you mean.

### 10.1. Run Reproducibility

Run the exact same analyzer repeatedly on identical inputs. Compare:

- Finding counts by rule and logical issue.
- Rule IDs, locations, and fingerprints.
- Code flows/related locations.
- Configured severities/levels.
- Parse, timeout, and skipped-unit statuses.
- Differences from concurrency or caching.

Do not demand byte-for-byte identical reports when timestamps, run IDs, or non-deterministic result ordering vary. Compare semantic content after normalization.

### 10.2. Environment Reproducibility

To let another reviewer re-run, record:

- Repository URL or snapshot and commit SHA.
- JDK vendor/version, compiler flags, and target bytecode.
- Maven/Gradle wrapper versions and plugin versions.
- Dependency lock/resolution and auxiliary classpath.
- Analyzer version, ruleset, rule properties, and custom rules.
- Source/sink/sanitizer models, annotations, and suppressions.
- Source sets, includes/excludes, and entry points.
- OS/container image, encoding, and working directory where relevant.
- Command line and non-secret environment variables.
- Cache state or invalidation rules.
- Artifact checksums and report checksums if needed.

### 10.3. Defect Reproducibility

Can be demonstrated via:

- A test failing on the buggy code and passing after fixing.
- An integration test with real dependencies or appropriate test doubles.
- A concrete witness input exercising the path.
- An independently reviewed path-condition/ownership proof.
- A minimal fixture preserving the defect-triggering conditions.

Not every static finding easily produces a runtime test. When dynamic reproduction is infeasible, provide explicit analytical evidence and assumptions rather than assuming FP.

## 11. Creating Minimal Reproducers Without Losing the Bug

A good reproducer shrinks a program while retaining every condition required to trigger the finding.

Workflow:

1. Save the original commit and report.
2. Identify involved sources, sinks, methods, and call chains.
3. Create an isolated branch/worktree or standalone fixture.
4. Strip unrelated dependencies step by step.
5. After each reduction, re-run tests/analyzers to ensure the finding persists.
6. Note which dependencies, annotations, configs, or callbacks cannot be removed.
7. Once minimal, package a test or reproduction artifact.
8. Cross-check against original code to ensure reduction did not invent a different bug.

### 11.1. Over-Minimization

Suppose a bug occurs only when a callback mutates a field between guard and use. Replacing the callback with a no-op makes the finding vanish. You cannot conclude the original finding was wrong; the reproducer deleted the triggering condition.

### 11.2. Under-Minimization

Keeping the entire application, database, network, and framework makes it hard for reviewers to see what actually triggers the bug. Build a small reproducer preserving:

- Data types and contracts.
- Call ordering.
- Mutations/aliases.
- Exception paths.
- Relevant classpaths/APIs.
- Analyzer config and source/sink models.

### 11.3. Example Test for Nullness

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

final class NameFormatterTest {
    @Test
    void nullInputReproducesDereference() {
        assertThrows(
                NullPointerException.class,
                () -> NameFormatter.unsafeLength(null));
    }
}
```

This test proves a specific input triggers an NPE in that implementation. It does not prove all nullness findings project-wide are true, nor does it measure analyzer coverage.

## 12. Assessing Trace Reproducibility

Classify trace evidence levels:

| Evidence Type | What It Supports | Limitation |
|---|---|---|
| Primary location | Locating the alert point | Explains no cause |
| Related locations | Viewing callers, declarations, or sources | Not necessarily execution order |
| Data-flow trace | Tracking propagation per model | May show abstract paths |
| Path conditions | Inspecting branches and assumptions | Must be verified against Java semantics |
| Call chain | Inspecting callees and context | Dynamic dispatch/reflection may be incomplete |
| Concrete witness | Input/sequence triggering the bug | May cover only one instance |
| Regression test | Re-runnable inside builds | Does not prove other paths |
| Independent proof/review | Reasoning via CFG, contracts, ownership | Depends on assumption and reviewer quality |

A trace is valuable when reviewers can work backward from conclusion to code, verify each step, and pinpoint exactly what is feasible or infeasible.

## 13. Measuring Stability Across Repeated Runs

A straightforward check:

- Identical commit, tool version, ruleset, and classpath.
- Run multiple times in the same environment.
- Re-run with cold cache and warm cache if caching applies.
- Vary concurrency settings within supported bounds.
- Normalize result ordering and strip per-run metadata.
- Compare logical fingerprints, locations, traces, and completion.

### 13.1. Unstable Results Require Investigation

If a finding appears in 3 out of 5 runs:

- A custom rule may have a race or shared mutable state.
- Random timeouts may prevent some modules from finishing.
- Cache or incremental invalidation may be broken.
- Processing order may influence heuristics.
- Converters/uploaders may drop or merge results inconsistently.

Never report only the cleanest run. Classify nondeterminism, partial execution, and semantic output variation.

### 13.2. Compare Semantics Rather Than Raw JSON

Fields like run IDs, timestamps, result ordering, or absolute workspace paths can change while the logical finding remains identical. Conversely, matching line numbers and messages do not guarantee identical logical issues.

An internal comparison key can combine:

```text
tool identity + tool version
rule ID + ruleset/config hash
logical symbol/location
source-to-sink or resource trace identity
stable partial fingerprint
commit and artifact provenance
```

This is a comparison design, not a mandatory fingerprint formula for SARIF or every analyzer.

## 14. Choosing Tools by Analysis Type Rather Than Overall Rankings

Tool families carry distinct strengths:

| Tool Family | Prominent Input/Representation | Suitable to Evaluate For | Verification Questions |
|---|---|---|---|
| Source AST/rules | Java source, AST, symbols/types per rule | Structure, API usage, style, some bug patterns | Do rules understand required types and paths? |
| Compiler-integrated checks | AST/type/semantic info during compilation | Early bug patterns, type contracts | Runs across all modules and compiler versions? |
| Bytecode analysis | class/jar, bytecode graphs | Post-compile bug patterns, some data-flow checks | Do artifacts/classpaths match the commit? |
| Query/database analysis | Database modeling source, call graphs, data flow | Interprocedural queries, security paths | Do queries/models match frameworks and sinks? |
| Pattern + data-flow tools | Source patterns and configurable data flow | Rapid pattern matching, some source-to-sink flows | Do rules carry taint semantics or only structural matches? |
| Architecture/dependency analysis | Module/class/dependency graphs | Layering and dependency direction violations | Does the graph include generated/reflection edges? |

Examples in the Java ecosystem include PMD, Checkstyle, Error Prone, SpotBugs, CodeQL, and Semgrep. These illustrate tool families, not rankings or equivalence claims. Always evaluate actual versions, rules, plugins, queries, classpaths, and configurations.

### 14.1. Do Not Expect One Tool to Prove Every Property

- Style rules are not built to prove absence of SQL injection.
- Bytecode analyzers may miss source intent and source-only annotations.
- AST rules may not follow taint across helper chains.
- Interprocedural queries consume more resources and need framework models.
- Compiler checks excel at specific API misuse without replacing full security reviews.

Combining complementary tools often beats a single tool, provided duplicates and finding provenance are managed.

## 15. Tool Evaluation Matrix

A scorecard can group criteria into categories:

| Criterion Group | Question | Evidence |
|---|---|---|
| Detection quality | What are precision/recall per rule? | Labeled corpus, confusion matrix |
| Trace quality | Are sources/sinks, call chains, and path conditions shown? | Sample trace reviews |
| Reproducibility | Do others get identical logical results on re-runs? | Manifests and repeated runs |
| Coverage | Do mandatory modules/rules complete? | Expected vs analyzed inventory |
| Explainability | Are messages and rule docs clear enough? | Triage time and reviewer feedback |
| Integration | Does it work in IDE/build/CI? | Real pipelines, exit codes, reports |
| Performance | What are wall time, peak memory, and stability? | Benchmarks on real runners |
| Maintenance | How easy are rule/config upgrades and reviews? | Versioning, custom rules, ownership |
| Security/privacy | Do reports safeguard sensitive data and access? | Access policies, artifact retention |
| Cost | Total license, compute, triage, and maintenance costs? | Actual operational costs |

### 15.1. Do Not Collapse Criteria into a Single Score Too Early

You can score criteria 1–5 to guide discussion, while preserving:

- Raw metrics and sample sizes.
- Unsupported critical rules.
- Impact of critical false negatives.
- Incomplete/timeout statuses.
- Configuration and maintenance costs.

A 4.2/5 total score can hide failure to analyze a key source-to-sink flaw. Enforce mandatory conditions before ranking remaining criteria.

## 16. Fair Benchmarking Workflow Across Tools

A benchmark can proceed as follows:

1. Lock objectives: defect classes, rule families, modules, and target decisions.
2. Lock the corpus: positive/negative/unknown, unit of evaluation, label evidence.
3. Lock scope: identical commit/source/bytecode, or disclose input differences.
4. Equivalent configurations: rules/queries/models targeting the same properties.
5. Record provenance: versions, JDK, classpath, rulesets, commands, environment.
6. Run each tool: collect raw reports, errors, timeouts, skipped units, resource metrics.
7. Normalize outputs: map rules/locations/fingerprints while retaining raw data.
8. Adjudicate: reviewers grade findings and traces blinded to tool identity if possible.
9. Compute metrics: overall and by rule/impact/module.
10. Evaluate reproducibility: re-run, build reproducers, verify path feasibility.
11. Assess operations: triage effort, runtime, RAM, integration, maintenance.
12. Decide: document suitable scope, gaps, and rollout conditions.

### 16.1. Fair Comparison Does Not Force Identical Rule Configs

A source AST tool and a bytecode tool require different setups. What matters is testing the same target property while documenting input/model differences.

If a tool does not support a rule family, record `NOT_SUPPORTED` or `OUT_OF_SCOPE` rather than counting every unreported case as an FN. If a tool claims support yet the task skipped or timed out, record `INCOMPLETE`, not `NOT_SUPPORTED`.

### 16.2. Keep Both Raw and Normalized Results

Retain both formats:

- Raw report: original tool output for verification and reconstruction.
- Normalized view: unified schema for dashboards, comparisons, and statistics.

Normalization can strip traces, severities, or rule identities. Never discard raw reports if audits or disputed-finding investigations are needed.

## 17. Reproducing False Positives Systematically

When a finding is suspected to be a false positive:

1. Freeze commit, tool version, ruleset, and classpath.
2. Re-run the analyzer to confirm the finding persists.
3. Open the primary location and full trace.
4. Identify the exact proposition the rule asserts.
5. Inspect CFG, guards, aliases, call targets, exceptions, and contracts.
6. Construct a safe variant preserving key conditions.
7. Re-run the tool and compare findings.
8. Record the conclusion rationale with reviewers.
9. Suppress/baseline narrowly per logical finding only if necessary.
10. Keep tests or fixtures to guard against rule/config regressions.

### 17.1. Example: Valid Guard Still Flagged

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If a tool flags NPE on the final line, false-positive evidence includes:

- Guard checks the exact local `value`.
- Null branch terminates with `return`.
- Local is not reassigned between guard and dereference.
- No alias mutation alters the local reference.
- The rule specifically claims nullable receiver at that instruction.

This argument is far stronger than "my test didn't fail." If the alert involves a mutable field or re-invoked getter, the argument must change accordingly.

## 18. Reproducing False Negatives and Detection Limits

False negatives are elusive because tools emit nothing to inspect. Actively check for:

- Fixed historical bugs that current tools miss on buggy commits.
- Seeded bugs across every rule family.
- Source/sink paths through callbacks or multi-layer helpers.
- Nullness through fields, aliases, or collections.
- Resource leaks along exception edges.
- Dynamic dispatch, reflection, and generated code.
- Excluded files or skipped tasks.
- Disabled rules or missing models.

### 18.1. Three Causes of Missed Defects

| Cause | Meaning | Action |
|---|---|---|
| Detection limitation | Rule misses the defect pattern inside analyzed scope | Pick another rule/tool or improve models |
| Scope/configuration gap | File, module, entry point, or rule was omitted | Fix inventory/config/build |
| Execution incompleteness | Timeout, OOM, parser error, or cancellation | Mark incomplete and re-run |

All three produce "zero findings," yet remediation and metric accounting differ completely.

## 19. Verifying Reproducibility Through a Manifest

Illustrative evaluation manifest:

```yaml
evaluationId: "java-static-analysis-2026-01"
repository: "example/shop"
commit: "0123456789abcdef"
java:
  vendor: "Example JDK distribution"
  version: "17"
  target: "17"
build:
  system: "Gradle"
  wrapperVersion: "recorded-project-version"
  dependencyLockHash: "sha256:example"
analyzer:
  name: "ExampleAnalyzer"
  version: "1.2.3"
  rulesetHash: "sha256:ruleset"
  customRuleRevision: "reviewed-revision"
scope:
  modules:
    - "gateway"
    - "billing"
  sourceSets:
    - "main"
  requiredRuleGroups:
    - "nullness"
    - "taint"
    - "resource"
execution:
  status: "COMPLETE"
  wallTimeSeconds: 740
  peakRssMiB: 4200
report:
  rawReportHash: "sha256:report"
  normalizedReportHash: "sha256:normalized"
```

This is a custom metadata example, not a Gradle or analyzer standard schema. Never put secrets, tokens, or real customer data in manifests.

### 19.1. Why Record Scope?

A report with 12 findings in `gateway` cannot prove `billing` is clean if `billing` went unscanned. Manifests must show:

- Which modules/source sets were mandatory.
- Which modules/rules succeeded.
- Which files were skipped or failed to parse.
- Which rules timed out or were disabled.
- Which artifacts were analyzed.
- Which commit the report belongs to.

### 19.2. Reproduction Recipe

A reproduction recipe specifies commands, working directory, and input state. Illustrative example:

```bash
# Project must provide wrapper and matching configuration.
./gradlew --no-daemon :gateway:compileJava
./gradlew --no-daemon :gateway:test
./gradlew --no-daemon :gateway:check
```

These tasks are examples only. They do not prove an analyzer ran unless the build wires the plugin/task into its lifecycle. Recipes must record exact analyzer commands, report paths, expected scope, and completion checks.

## 20. Location Quality and Source Mapping

An accurate finding pointing to the wrong file or line wastes triage time and risks mislabeling as FP.

Source analyzers map locations via source ranges. Bytecode analyzers rely on debug line tables and reverse mapping. If classes compile without line metadata or mismatch the source commit, locations drift.

Verify:

- Do URIs resolve to real repository files?
- Do line/column coordinates match the exact commit?
- Is the file generated or transformed?
- Were bytecode artifacts built from the matching source commit?
- Are source maps/line tables present?
- Do IDE/PR consumers render the same locations as raw reports?

### 20.1. Evaluating Location Accuracy by Sample

Sample confirmed findings and grade:

- Exact: points to the precise offending expression/instruction.
- Relevant: points to the enclosing method or related statement; requires reading nearby lines.
- Misleading: points to an unrelated caller/callee or unhelpful line.
- Unresolvable: path fails to open or does not belong to the commit.

Report percentages per group alongside sample size. Never lump "right file, wrong line" into exact locations.

## 21. Evaluating Rule Explainability

A strong rule provides:

- A stable ID across versions/tools.
- Clear description of detection conditions.
- Positive and negative examples.
- Explanation of priority or severity.
- Documented known limitations.
- Configurable parameters and defaults.
- Model/assumption details where applicable.
- Guidance for controlled false-positive handling.

A bare message like "Bad practice" is harder to review than one naming the API, condition, and rationale. Still, not every rule can emit formal path proofs; judge against each rule's intended purpose.

### 21.1. Questions Reviewers Should Ask

1. Does the rule detect syntactic structure, API misuse, data flow, or runtime-like properties?
2. What is the exact positive condition?
3. Are there safe constructs with identical syntax?
4. Are there equivalent code idioms the rule misses?
5. Which classpaths, annotations, or framework models does the rule rely on?
6. Can the finding be reproduced via a test or independent reasoning?

## 22. Measure Triage Cost Instead of Only Counting Warnings

A tool with 90% precision requiring 30 minutes per trace to verify can cost more than a tool with 82% precision whose clear findings take 3 minutes each.

Measure:

- Time from opening a finding to `BUG`/`NOT_BUG`/`UNKNOWN` disposition.
- Time from finding to reviewed fix.
- Share of findings classified accurately on first pass.
- Back-and-forth rounds between developers and security reviewers.
- Duplicate findings per logical defect.
- Share of findings needing reproducers.
- New waivers/suppressions created.
- Reviewer agreement rate on labels.

### 22.1. Triage Time Example

| Metric | Tool A | Tool B |
|---|---:|---:|
| Findings reviewed | 40 | 40 |
| Median triage time | 7 min | 3 min |
| UNKNOWN | 8 | 3 |
| Duplicate findings | 9 | 4 |
| Confirmed bugs | 24 | 25 |

Numbers are illustrative. They show Tool B helps teams reach decisions faster for roughly equal confirmed bugs. Always pair triage speed with precision/recall; being fast solely because findings are hidden is no improvement.

## 23. Delivering Findings into IDE, Build, and CI

Analysis quality does not stop at algorithms. Good findings must reach the right person, commit, and moment.

| Integration Point | Goal | Evidence to Check |
|---|---|---|
| IDE | Early inline feedback | Synced rules/profiles, exact locations |
| Local build | Developer re-runs on modules | Tasks, reports, commands, classpaths |
| Pull request | Review new findings | Commit mapping, baseline, diffs |
| CI full scan | Verify mandatory scope | Manifests, completion, raw reports |
| Release gate | Enforce risk policy | Severity mapping, exceptions, approvals |

IDEs may run rule subsets while CI adds taint/interprocedural scans. Consistency across both is not always required, provided differences are intentional and documented.

### 23.1. Do Not Equate Exit Codes with Analysis Outcomes

One CLI returns nonzero when findings exceed a gate; another returns zero and simply writes a report. When integrating, separate:

- Did the process run and terminate?
- Did the analyzer complete?
- Were findings detected?
- Which findings violated policy?
- Is the report valid and linked to the right commit?

A wrapper inspecting only exit codes misclassifies both FAIL and INCOMPLETE states.

## 24. SARIF and Output Normalization

SARIF helps tools exchange results, locations, rule metadata, code flows, and fingerprints under a common schema. When normalizing:

- Retain tool identity and version.
- Retain original rule IDs and metadata.
- Preserve raw severity/priority.
- Preserve code flows and related locations.
- Never merge two logical issues solely by matching file/rule.
- Verify URIs and source mappings.
- Link reports to commit/build provenance.
- Keep suppressed findings separate from fixed findings.

Valid SARIF does not prove an analyzer is accurate or complete. It is merely an exchange format; detection and trace quality still demand separate evaluation.

## 25. Common Mistakes When Selecting Tools

1. Picking the tool with the most findings and calling it high recall without a gold corpus.
2. Picking the tool with the fewest findings because its dashboard looks clean.
3. Comparing precision across corpora with mismatched sampling designs.
4. Collapsing all rules into one F1, masking security gaps.
5. Assuming long traces are accurate traces.
6. Assuming non-reproducible in tests means false positive.
7. Assuming deterministic outputs across runs mean accurate outputs.
8. Ignoring classpaths, source sets, and bytecode versions.
9. Omitting timeouts, skipped modules, or disabled rules.
10. Sharing one fingerprint across distinct logical issues.
11. Counting duplicate findings as multiple bugs.
12. Choosing tools from tiny demos instead of realistic codebase benchmarks.
13. Measuring only runtime while ignoring RAM, triage effort, and maintenance.
14. Trusting normalized reports while discarding raw outputs.
15. Letting broad suppressions hide new findings to inflate precision.

## 26. Example Auditable Evaluation Report

A concise report can follow this structure:

```text
Evaluation: Java static analysis pilot
Repository/commit: shop / <commit-sha>
Scope: gateway/main + billing/main
JDK/compiler: recorded version
Analyzer: Tool A / exact version
Ruleset/config hash: recorded
Expected units: 2,400 (unit, rule)
Completed units: 2,400
Timed out/skipped/errors: 0 / 0 / 0

Labeled corpus:
  Confirmed bugs: 50
  Confirmed non-bugs: 100
  Undetermined: 7 (excluded from binary metrics)

Results:
  TP=42, FP=18, FN=8, TN=82
  Precision=70.0%
  Recall=84.0%
  F1=76.36%

Trace review:
  Exact/relevant/misleading/unresolvable: recorded counts
Reproducibility:
  Same logical results in repeated runs: yes
  Minimal reproducers: 12/15 sampled findings
Operational:
  Wall time, peak RSS, median triage: recorded

Limitations:
  Reflection-heavy plugin module not in corpus.
Decision:
  Suitable for advisory use in declared rule groups.
  Additional evidence required before critical security gate.
```

This is an illustrative template, not real product measurements. It outperforms "Tool A scored 84%" by specifying units, corpus, scope, metrics, traces, reproducibility, and limitations.

## 27. Phased Tool Selection Process

### Phase A — Define Requirements

- Identify defects/risks to detect.
- Identify source vs bytecode, modules, and frameworks.
- Specify required trace depth for reviewers.
- Set mandatory limits on coverage, runtime, memory, and CI.

### Phase B — Prepare Evidence

- Build labeled corpus and rubric.
- Record commit, JDK, classpath, rulesets.
- Prepare positives, negatives, hard cases, and historical bugs.
- Isolate UNDETERMINED; prevent leakage between dev and holdout sets.

### Phase C — Benchmark

- Run tools on identical targets and equivalent scope.
- Collect raw reports, traces, errors, timeouts, and resource metrics.
- Normalize results while preserving provenance.
- Measure per-rule precision/recall, location quality, and triage effort.
- Re-run to verify stability and reproducibility.

### Phase D — Pilot

- Run in advisory/shadow mode in IDE or CI.
- Review new findings and missed cases.
- Evaluate false positives/negatives on the live codebase.
- Verify source mapping, report uploads, and baselines.

### Phase E — Rollout and Monitor

- Gate only validated rules with explicit policy.
- Retain manifests, raw reports, and tool/ruleset versions.
- Monitor drift across tool, JDK, dependency, and framework upgrades.
- Periodically review corpora and suppressed findings.
- Maintain rollback paths if precision, recall, completion, or performance degrades.

## 28. Synthesis Scenario: Choosing a Tool for the Gateway Module

A Java gateway module has controllers, services, callbacks, and repositories. The team must detect NPEs and SQL injection. Two tools are tested on the same labeled corpus.

| Criterion | Tool A | Tool B |
|---|---|---|
| Nullness TP/FP/FN | 18/7/2 | 16/3/4 |
| Taint TP/FP/FN | 9/5/3 | 6/2/6 |
| Trace | Shows source and sink, sparse path conditions | Shorter trace, clearer messages |
| Reproduction | 4/5 cases repeat deterministically | 5/5 cases deterministic |
| Scope | Full gateway | Skipped one test source set |
| Performance | 14 min, 4.8 GiB | 8 min, 3.1 GiB |

### 28.1. Interpretation

- Tool A catches more positives in both nullness and taint here, with higher FPs.
- Tool B yields higher precision in these illustrative figures, yet lower recall—especially on taint.
- Tool B runs faster, yet whether the skipped test source set violates policy must be checked.
- Tool A's traces need stronger path conditions for reviewers to verify certain warnings.
- Both repeat fairly reliably, which alone does not prove every finding valid.

### 28.2. Decisions Need Not Pick Only One Tool

A viable strategy might be:

- Use Tool B for a high-precision advisory rule group.
- Use Tool A for critical taint/nullness if trace quality and coverage improve.
- Supplement paths missed by Tool B with integration tests and security reviews.
- Do not gate source sets left unscanned by Tool B.
- Run a pilot, measure triage, and update the corpus before broad rollout.

This decision rests on capability boundaries and risk rather than a naive leaderboard.

## 29. Self-Check Exercises

### Exercise 1 — Three Quality Dimensions

One tool reports the right rule and line without a trace. Another emits a 12-step trace containing an infeasible branch. Distinguish message quality, trace quality, and correctness of both outputs.

### Exercise 2 — Computing Metrics

A corpus has 30 real bugs and 70 non-buggy cases. A tool flags 24 real bugs and 14 non-buggy cases. Compute TP, FP, FN, TN, precision, recall, and F1.

### Exercise 3 — Counting Findings and Defects

One root bug triggers 4 findings across 4 call sites. To evaluate triage volume and bugs caught, which numbers should be reported?

### Exercise 4 — Nullness Trace

```java
if (input == null) return 0;
return input.length();
```

Assume `input` is a local parameter that is never reassigned. Why might an NPE finding on the last line be a false positive? State conditions under which that conclusion breaks down.

### Exercise 5 — Field Mutation

A field is null-checked, a callback runs, and then the field is dereferenced. Why is the pre-callback guard insufficient? What evidence must be checked?

### Exercise 6 — SQL Taint

A trace has an HTTP source, two helper methods, and a SQL sink. List at least five items to verify before concluding the path is feasible.

### Exercise 7 — Resource Ownership

A factory returns an `InputStream` to its caller. The tool flags a resource leak at the `return`. Which contract must be verified before labeling it FP?

### Exercise 8 — Deterministic Re-Runs

A finding appears identically across 10 runs under the same config. Can we conclude it is a real bug? Why or why not?

### Exercise 9 — Environment Reproducibility

Another reviewer re-runs and does not see the finding. List at least six items to compare before blaming tool instability.

### Exercise 10 — Fair Benchmark

Tool A analyzes source; Tool B analyzes bytecode. How do you design the comparison so differing inputs do not skew conclusions?

### Exercise 11 — Scope and False Negatives

A module is unscanned because its task was skipped, and the report shows 0 findings. Classify this as detection limitation, scope gap, or execution incompleteness, and explain why.

### Exercise 12 — Trace Quality

A 30-step trace fails to explain guards and aliases. An 8-step trace clearly highlights source, path conditions, and sink. Which trace is more useful? What caveats apply?

### Exercise 13 — Labeled Corpus

Why do we need `UNDETERMINED`? What happens if all unclear cases are forced into `CONFIRMED_NOT_BUG`?

### Exercise 14 — Choosing by F1

Tool A has higher F1 yet misses a confirmed critical SQL injection; Tool B has lower F1 yet catches it. If policy forbids missing critical TPs, how should you decide?

### Exercise 15 — Fingerprints

Two findings share the same rule and file but reside in different methods with distinct source/sink traces. Why is a `(ruleId, filePath)` fingerprint inadequate?

### Suggested Answers

- **Exercise 1:** The first tool gives useful location/message with limited trace. The second gives rich detail with weak path feasibility. Never assume the second is more accurate merely due to trace length.
- **Exercise 2:** TP=24, FP=14, FN=6, TN=56. Precision = 24/38 ≈ 63.16%; recall = 24/30 = 80%; F1 = 48/(48+14+6) ≈ 70.59%.
- **Exercise 3:** Report 4 findings to reflect triage workload and 1 logical defect to reflect the root bug; explain the grouping rule.
- **Exercise 4:** Paths reaching the dereference require `input != null`; the local is unchanged. If `input` were a mutable field, or a callback/reassignment occurred between check and use, re-evaluate.
- **Exercise 5:** The callback can mutate the field via aliases or other threads. Check call graphs, side effects, aliases, synchronization, and post-callback field reads.
- **Exercise 6:** Genuine source, propagation through helpers, call targets, path conditions, context-appropriate sanitizers, sink semantics, classpath, and execution reachability.
- **Exercise 7:** Who owns the stream post-return, whether callers must close it, whether all callers actually close it on normal/exception paths, and whether contracts/annotations are clear.
- **Exercise 8:** No. Deterministic results can be deterministic false positives. Verify rule semantics and path feasibility.
- **Exercise 9:** Commit, JDK/compiler, dependencies/classpath, tool/plugin versions, ruleset/hash, source sets/modules, command, cache, generated sources, environment, and suppressions.
- **Exercise 10:** Share commit and target behavior; compile bytecode properly from source; state input/model differences explicitly; use a labeled corpus and evaluate by rule family without treating representation differences as identical runs.
- **Exercise 11:** Scope/configuration gap and execution incompleteness; there is zero evidence the detector processed that module.
- **Exercise 12:** The 8-step trace can be far more useful because it is relevant and verifiable. Check that it omits no vital steps or context.
- **Exercise 13:** Unknown preserves honesty about missing evidence. Forcing into negatives distorts precision/recall and masks risk.
- **Exercise 14:** Under policy, Tool A fails the mandatory requirement. Use Tool B for critical rules or combine tools, while addressing coverage/FPs and extra checks.
- **Exercise 15:** New findings may get mis-merged into old findings; require logical location, method, trace/fingerprint, and ambiguity checks.

## 30. Checklist for Evaluating Message Quality, Traces, and Reproducibility

- [ ] Unit of evaluation defined: finding, logical defect, or `(target, rule)`.
- [ ] Corpus includes positive, negative, and hard cases from sources independent of the evaluated tool.
- [ ] `CONFIRMED_BUG`, `CONFIRMED_NOT_BUG`, and `UNDETERMINED` labels backed by rubric and evidence.
- [ ] Precision/recall computed per rule family alongside raw counts.
- [ ] Average F1 never hides FNs on security-critical rules.
- [ ] Messages specify rule ID, conditions, and accurate locations.
- [ ] Traces include sources/sinks, propagation, path conditions, or ownership suited to the rule.
- [ ] CFG, aliases, mutations, exceptions, and dynamic dispatch checked where relevant.
- [ ] Traces never evaluated solely by step count or length.
- [ ] Findings distinguished from logical defects; duplicates tracked.
- [ ] Run reproducibility tested repeatedly on identical commit/config.
- [ ] Environment reproducibility documented via JDK, classpath, tool, ruleset, and build manifest.
- [ ] Defect reproducibility backed by tests/witnesses or independent proofs where feasible.
- [ ] Minimal reproducers preserve triggering conditions and essential dependencies.
- [ ] Source/bytecode artifacts and source mappings belong to the exact commit.
- [ ] Scope, skipped units, timeouts, parser errors, and rule enablement verified.
- [ ] Raw reports preserved alongside normalized outputs and provenance.
- [ ] Benchmarks compare shared target properties without forcing unnatural input types.
- [ ] Triage cost, runtime, peak memory, and maintenance measured.
- [ ] Mandatory conditions and explicit limits established before IDE/build/CI rollout.

## 31. Summary

**A static analysis tool's quality cannot be captured by one warning count or one passing run.** You must verify whether messages are accurate and helpful, whether paths are explainable and feasible under Java semantics, and whether others can reconstruct results on the exact commit, toolchain, classpath, and ruleset.

Labeled corpora measure precision/recall; trace reviews assess sources, propagation, sinks, guards, aliases, and exceptional paths; manifests and reproducers verify repeatability. Measurements must be stratified by rule and risk, retaining `UNDETERMINED`, timeouts, and scope gaps as distinct states.

When selecting tools, prioritize **fit for target properties, reviewable evidence, reproducibility, and complete execution scope**. Faster or quieter tools are not automatically better; longer traces are not automatically right. Sound decisions rest on corpora, provenance, independent reviews, and operational evidence across IDE, build, and CI.
