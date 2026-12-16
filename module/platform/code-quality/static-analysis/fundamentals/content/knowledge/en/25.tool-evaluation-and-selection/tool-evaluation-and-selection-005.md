# Comparing Tools on the Same Sources, Configuration, and Issue Family

In the **Tool Evaluation and Selection** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a static analysis tool comparison is valid only when we know **the tools were tested on the same program, the same build context, the same issue family, and the same evaluation criteria**.

If you run SpotBugs on compiled bytecode, run Checkstyle on part of the source, and compare total warning counts against PMD configured with a different ruleset, you have no basis to conclude which tool is better. Differences can stem from **inputs, scan scope, enabled rules, severity classification, versions, classpaths, generated code, or report formats** rather than detection quality.

The goal of this lesson is to build a repeatable experiment to evaluate Java tools using **the same sources, goal-equivalent configurations, and issue families**. We will see how to prepare a labeled corpus, verify true/false positives and negatives, measure accuracy and coverage, control performance measurements, evaluate IDE/build/CI integration, and make an evidence-based tool selection decision.

Tool names, configurations, and figures in this lesson are **illustrative**. Actual capabilities depend on product versions, editions, plugins, rulesets, Java/JDK support, and input models.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why scanners must be compared on **the same source revision, dependency graph, build settings, and scan scope**.
2. Select **the same issue family** and identify semantically equivalent rules across tools.
3. Design a Java test corpus with both **positive cases** and **negative cases**, accompanied by reviewed ground truth.
4. Distinguish **true positive, false positive, false negative, and true negative** in a labeled corpus.
5. Compute and interpret **precision, recall, F1**, false-positive rate when the denominator is valid, and triage cost.
6. Normalize findings by rule, severity, location, trace, and tool provenance before comparing.
7. Measure runtime, memory, cache behavior, incremental analysis capability, and cross-run stability.
8. Evaluate IDE, Gradle/Maven, and CI integration, report formats, baselines, suppressions, and operational viability.
9. Spot unfair comparisons—such as one tool lacking an equivalent rule or missing its classpath.
10. Write a weighted scorecard and make a selection fit for project requirements rather than relying solely on warning counts.

## 2. Why Must Comparison Conditions Be Controlled?

Imagine three tools running on the same repository:

- Tool A analyzes source for the `web` module.
- Tool B analyzes bytecode across both `web` and `service` modules.
- Tool C runs only style rules on files modified in a pull request.

Results:

~~~text
Tool A: 18 findings
Tool B: 31 findings
Tool C: 6 findings
~~~

You cannot conclude Tool B detects best because it found 31 findings. Tool B scanned an extra module using a different frontend; Tool C scanned only a diff with different style goals. **Finding count is not an independent measure of quality.**

### 2.1. Factors That Must Be Fixed or Explicitly Recorded

| Factor | Why Does It Affect Results? |
|---|---|
| Source revision/commit | Code changes can add or remove defect paths |
| Dependency versions and lockfile | APIs, bytecode, annotations, and method behaviors change |
| JDK/compiler version | Parsers, type resolution, and bytecode targets differ |
| Compiler options | Generated classes, debug info, source/target levels |
| Source sets/modules | Main, test, generated, and module scopes differ |
| Classpath/module path | Call graphs and type resolution depend on dependencies |
| Analyzer version | Parsers, engines, rules, and bug fixes can change |
| Rule set/configuration | Enabled/disabled rules, thresholds, models, exclusions |
| Input kind | Source AST, compiler symbols, bytecode, JAR, or hybrid |
| Suppressions/exclusions | Can hide findings or skip code |
| Baseline | Affects existing/new classification and gates |
| Execution budget | Timeout/memory limits can make scans partial |
| Environment | OS, locale, paths, environment variables can affect runs |
| Cache state | Warm/cold runs alter timings; stale caches can affect outputs |

A fair experiment does not strictly require **identical command-line flags** since tools have different CLIs and models. What must be pinned is **the same evaluation goal and equivalent input conditions**, with unavoidable differences explicitly recorded.

## 3. What Does "Same Sources" Mean?

"Same sources" means more than the same repository name or branch. Pin exact details:

- Commit hash or immutable source snapshot;
- Submodules and generated sources;
- Dependency lockfile/resolution;
- JDK and compiler options;
- Main/test/generated source sets;
- Included modules;
- File exclusions and generated-code policies;
- Artifact digests if a tool reads bytecode/JARs.

Example input manifest:

~~~yaml
evaluation_input:
  repository: "java-commerce-service"
  commit: "<immutable-commit-id>"
  jdk: "<pinned-jdk-version>"
  compiler:
    source_level: "<configured-level>"
    target_level: "<configured-level>"
    encoding: "UTF-8"
  dependency_lock_digest: "<digest>"
  modules:
    - web
    - service
    - persistence
  source_sets:
    - main
  generated_sources: "included-after-generation"
  excluded_paths: []
~~~

This is an **illustrative manifest**, not a universal tool schema. Populate values from real builds—never invent numbers to make a report look complete.

### 3.1. Do Not Alter Sources Between Runs

If Tool A runs before a method is patched and Tool B runs afterward, findings cannot be compared directly. Safe workflow:

1. Pin the commit/snapshot.
2. Create a clean workspace or immutable checkout.
3. Resolve dependencies via the lockfile.
4. Generate sources and compile properly.
5. Supply matching sources/bytecode to each analyzer.
6. Record digests of inputs and reports.

Tools need not read the exact same **physical format**: a source checker reads `.java`, a bytecode checker reads `.class` compiled from that exact snapshot. What must be proven is that both inputs share **the same logical origin and scope**.

### 3.2. Watch Out for Generated Code

If one tool scans generated sources while another excludes them, scopes no longer match. Choose one approach:

- Require all tools to scan the same set of generated sources;
- Or explicitly state that generated code is excluded from the comparison and why.

Because generated bytecode can affect production behavior, excluding generated sources from style checks does not automatically justify excluding them from bug/security analysis.

## 4. "Same Configuration" Does Not Mean Identical Rule Names

Each tool defines its own rule IDs, taxonomies, and parameters. A PMD rule may check code smells, while SpotBugs checks bytecode bug patterns; Checkstyle targets style/structure; Error Prone runs inside the compiler to catch Java-specific patterns.

Therefore, fair comparison means **goal- and scope-equivalent configurations**, not copying one config file across every tool.

### 4.1. Example Issue Family: Null Dereference

Shared objective:

> Detect dereferences that can receive null along a feasible execution path.

One tool may use a dedicated nullness rule, another may infer from bytecode data flow, and another may require annotations or method contracts. Before comparing:

1. Confirm each tool's rule actually checks null dereference.
2. Verify the corresponding rule or rule group is enabled.
3. Confirm the tool recognizes the annotations/contracts in use.
4. Provide complete classpaths and generated sources.
5. Check whether the rule inspects only locals or also fields/returns/parameters.
6. Record if a tool does not support a particular flow pattern.

Never mark a tool as having a "false negative" solely because it lacks a corresponding rule or that rule was left disabled.

### 4.2. Semantic Rule Mapping Table

| Property to Evaluate | Tool A | Tool B | Tool C | Notes to Record |
|---|---|---|---|---|
| Null dereference | Rule ID/version | Pattern ID/version | Compiler checker | Nullness sources/contracts |
| Resource leak | Rule ID/version | Bug pattern | Not supported | Ownership/close semantics |
| SQL injection | Taint rule | Security query | No equivalent rule | HTTP source, JDBC sink, sanitizers |
| Unchecked cast | Compiler warning | Bytecode pattern | Source rule | Runtime/type assumptions |
| Unused imports/style | Style rule | Source rule | Out of scope | Never compare as security detection |

Mapping tables must be reviewed by someone who understands **each rule's semantics**, not matched solely by similar names.

## 5. "Same Issue Family" and Rule Coverage

An evaluation should target one or a few **issue families** meaningful to the project, such as:

- Nullness and null dereference;
- Resource lifecycles/leaks;
- Injection and taint propagation;
- API misuse;
- Bounds/index errors;
- Concurrency misuse;
- Type safety/casts;
- Error handling;
- Maintainability/style (evaluated separately from bugs/security).

Never collapse everything into one "static analysis quality" total without inspecting each family. One tool may excel at style without SQL taint support; another may offer deep security analysis without checking import ordering.

### 5.1. Breaking an Issue Family into Scenarios

Nullness example:

| Scenario | Example | Evaluation Question |
|---|---|---|
| Direct null dereference | Null parameter has method called | Does the rule catch it? |
| Guarded dereference | Null branch returns | Any false positive? |
| Interprocedural return | Callee can return null | Are call graph/summaries accurate? |
| Field alias | Field can change via alias | Is the heap model sufficient? |
| Branch correlation | Two variables correlated across branches | Does correlation get lost at join points? |
| Library boundary | API lacks nullness contract | How does the tool handle unknowns? |
| Exception path | Value/ownership shifts on throw | Does the CFG model exceptional edges? |

This prevents a single trivial fixture from misrepresenting an entire issue family.

## 6. Building a Corpus with Ground Truth

A **corpus** is the collection of programs or fixtures used for evaluation. Computing precision/recall requires knowing which fixtures genuinely violate the chosen property.

A useful corpus contains:

1. **Positive cases:** confirmed defects/violations.
2. **Negative cases:** structurally similar code that does not violate the property.
3. **Boundary cases:** dependent on assumptions, configuration, or contracts.
4. **Regression cases:** past project bugs or false positives.
5. **Real-world cases:** findings from real repositories reviewed by experts.
6. **Generated/library cases:** dependency and generated-code cases if in scope.

### 6.1. Positives and Negatives Must Form Contrasting Pairs

Example:

~~~java
// Positive: null dereference is possible.
static int unsafeLength(String value) {
    return value.length();
}

// Negative: the null branch exits before dereference.
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

With only positive cases, a tool flagging every `.length()` scores high recall yet terrible precision. Near-miss negative cases test whether tools distinguish feasible defect paths from infeasible ones.

### 6.2. Ground Truth Must Be Reviewed

A test case should record:

~~~yaml
case:
  id: "NULL-INTERPROC-003"
  issue_family: "nullness"
  expected: "TRUE_POSITIVE"
  source_revision: "<fixture-version>"
  entry_point: "ExampleController.handle"
  expected_location: "ExampleService.lookup"
  rationale: "The callee can return null on a feasible branch"
  reviewer: "<review-role-or-id>"
~~~

This is an illustrative academic structure. Never record `TRUE_POSITIVE` merely because a scanner flagged it. Base ground truth on Java semantics, call paths, API contracts, assumptions, and review.

### 6.3. Avoid Leakage Between Tuning and Evaluation

If you tune rule thresholds on the same fixtures used to report final scores, metrics skew optimistic. Separate:

- **Calibration/tuning set:** used to configure and tune rules;
- **Evaluation set:** used for final comparison;
- **Holdout/regression set:** kept aside for post-upgrade checks.

With small corpora, document limitations and avoid sweeping accuracy claims across all projects.

## 7. A Repeatable Experimental Workflow

~~~mermaid
flowchart TD
    A["Select issue family and evaluation questions"] --> B["Pin source snapshot and dependencies"]
    B --> C["Prepare corpus + ground truth"]
    C --> D["Select tool versions and rule mapping"]
    D --> E["Standardize environment/build inputs"]
    E --> F["Run each tool on the same scope"]
    F --> G["Collect raw reports and execution status"]
    G --> H["Normalize findings, locations, severity"]
    H --> I["Match findings against ground truth"]
    I --> J["Compute metrics and operational costs"]
    J --> K["Review false positives/negatives"]
    K --> L["Scorecard + conditional decision"]
~~~

### 7.1. Run Tools Separately to Avoid Interference

Run each tool under equivalent machine or runner conditions. Running tools concurrently on the same runner causes CPU/memory contention that skews timings and timeouts.

Record:

- Tool/plugin version;
- JDK/compiler version;
- Command/task and exit status;
- Wall-clock time and CPU time if available;
- Peak memory if measurable;
- Warm/cold cache state;
- Scan scope and excluded files;
- Report output path/digest;
- Complete/partial/failed scanner status.

If a tool requires prior compilation, build bytecode from the exact same source snapshot and record artifact digests. Never let Tool A use an incremental cache while Tool B runs cold and then draw unqualified performance conclusions.

## 8. Normalizing Findings Before Comparison

Tools differ in severities, locations, and messages. Use an adapter to convert outputs into an internal model while preserving raw fields:

~~~json
{
  "tool": "ToolA",
  "toolVersion": "1.x",
  "ruleId": "JAVA_NULL_DEREF",
  "rawSeverity": "High",
  "normalizedSeverity": "HIGH",
  "message": "Possible null dereference",
  "primaryLocation": {
    "uri": "src/main/java/com/demo/Service.java",
    "startLine": 42,
    "startColumn": 16
  },
  "fingerprint": "tool-specific-value",
  "scanStatus": "COMPLETE"
}
~~~

This is illustrative JSON, not a universal standard schema.

### 8.1. Preserve Raw Severity and Mapping Version

One tool uses priorities 1–5 while another uses `error/warning/note`. Do not assume `priority=2` equals `HIGH` without an explicit mapping. Retain:

- Raw severity/priority;
- Normalized severity;
- Policy mapping version;
- Mapping rationale.

Changing a mapping can alter quality gates even when the scanner itself has not changed.

### 8.2. Locations and Fingerprints Must Be Verified

- Source AST checkers may report token locations;
- Bytecode checkers may report class/method/offsets or line tables;
- One finding may have multiple related locations;
- Two tools may flag the same defect on different lines;
- Fingerprints across tools are not necessarily compatible.

Never deduplicate solely by `file+line` or message text. Compare rule semantics, code context, and traces; retain raw findings for auditing.
## 9. Measuring Precision, Recall, and F1

With reviewed ground truth, classify each **issue instance**:

- **True Positive (TP):** tool accurately flags a real corpus issue.
- **False Positive (FP):** tool flags an issue where ground truth confirms no violation under chosen property/assumptions.
- **False Negative (FN):** corpus contains a verified issue the tool fails to report.
- **True Negative (TN):** negative case unflagged by the tool within defined corpus and counting rules.

Formulas:

\[
Precision=\frac{TP}{TP+FP}
\]

\[
Recall=\frac{TP}{TP+FN}
\]

\[
F1=2\times\frac{Precision\times Recall}{Precision+Recall}
\]

Precision answers **among emitted alerts, how many are right**. Recall answers **among real issues in the corpus, how many did the tool find**. F1 is their harmonic mean—useful for balanced comparison, though it can obscure critical differences between precision and recall.

### 9.1. Calculation Example

Suppose a nullness corpus has **40 verified issue instances** and **30 reviewed negative cases**:

~~~text
Positive cases: 40
Negative cases: 30

Tool findings matched to real issues: 24  (TP)
Tool findings on negative cases:    6  (FP)
Real issues not reported:          16 (FN)
Negative cases with no finding:     24 (TN)
~~~

Then:

\[
Precision=\frac{24}{24+6}=0.80=80\%
\]

\[
Recall=\frac{24}{24+16}=0.60=60\%
\]

\[
F1=2\times\frac{0.8\times0.6}{0.8+0.6}\approx0.686
\]

Interpretation: in this corpus, 80% of matched findings are true, yet the tool finds only 60% of known issue instances. A high-precision tool can still miss many bugs; a high-recall tool can flood teams with unmanageable false positives.

### 9.2. Use Caution with TN and False-Positive Rate

In a real repository, there is no finite, easily enumerable set of "every non-buggy location." Thus **TN and false-positive rate** carry meaning only when negative units and corpus boundaries are cleanly defined. Never divide false positives by total lines of code and call it FPR unless each line is an independent negative test case.

In static analysis, it is usually more practical to report:

- Precision on **adjudicated findings**;
- Recall on **known issue instances** in the corpus;
- FPs per KLOC or per module as an operational metric, with explicit definitions;
- Volume of findings requiring triage and triage duration;
- Unsupported issue classes as a separate limitation.

### 9.3. Count by Finding or by Issue Instance?

A SQL injection bug may be flagged by two rules at two locations, or a taint trace may span many steps. Counting every record as a TP rewards tools for emitting duplicate findings.

Define the **unit of analysis**:

- **Issue-instance level:** one logical defect confirmed by ground truth.
- **Finding-record level:** one output record emitted by the tool.
- **File/rule level:** file–rule pairs containing findings.
- **Scenario level:** a fixture with/without a bug.

Matching should map multiple finding records to one issue instance when warranted, while keeping duplicate count as a separate noise metric.

## 10. Evaluating Severity and Detection by Impact Level

Not all findings carry equal impact. A tool might catch plentiful style warnings while missing high-impact security flaws.

A scorecard can report by severity:

| Normalized Level | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Critical | 4 | 0 | 1 | 100% | 80% |
| High | 8 | 2 | 4 | 80% | 66.7% |
| Medium | 10 | 5 | 6 | 66.7% | 62.5% |
| Low | 12 | 14 | 9 | 46.2% | 57.1% |

Figures are illustrative. Map severities using a **versioned policy**, never arbitrarily pitting Tool A's raw priority against Tool B's raw rank.

### 10.1. Do Not Rely Only on a Weighted Score

You can compute weighted recall to emphasize severe flaws, where weights are an organizational policy decision:

\[
WeightedRecall=
\frac{\sum_i w_i TP_i}
{\sum_i w_i(TP_i+FN_i)}
\]

When `w_{critical}` exceeds `w_{low}`, missing a critical issue hurts more than missing a low issue. However, weighted scores **must never mask mandatory gates**: policy may require zero missed critical cases in the corpus for certain rule families.

Report **metrics per issue family/severity** alongside aggregates so no single score hides weaknesses.

## 11. Triage Cost: Accurate but Hard-to-Use Alerts Are Still Expensive

Precision alone does not capture developer experience. A true finding lacking clear locations, traces, or repeated across files can still burn hours of review time.

Measure additionally:

- **Actionable rate:** share of findings leading to concrete action (fix, model update, documented FP).
- **Triage time:** median/mean time to classify a finding.
- **Duplicate rate:** repeated findings for the same issue instance.
- **Trace usefulness:** can reviewers identify source, propagation, and sink?
- **Location accuracy:** does the reported position point to the right code?
- **Fix guidance:** are suggested fixes accurate and safe?
- **Stability:** do findings vanish or churn IDs unexpectedly across refactors or upgrades?
- **Developer acceptance:** does the team keep using the tool post-pilot?

A tool with 85% precision costing 20 minutes per finding to triage can be costlier than one with 80% precision, crisp traces, and 3-minute triage. Measure on real tasks rather than inferring from demo reports.

## 12. Measuring Performance Fairly

Common measurements:

| Metric | Meaning | Measurement Condition |
|---|---|---|
| Wall-clock time | Total elapsed time from start to finish | Equivalent runner and workload |
| CPU time | Total CPU time consumed | Appropriate profiling/OS tools |
| Peak memory | Maximum RAM used | Identical limits and environment |
| Cold scan | Run with no relevant cached data | Cache cleared/reset cleanly |
| Warm scan | Re-run with valid cache | Identical commit/config |
| Incremental scan | Run after a small change | Identical change set and baseline |
| Startup/config time | Tool/plugin initialization cost | Separated from analysis time if needed |
| Throughput | Modules/KLOC/bytecode units per minute | Compare only if units match |
| Timeout/partial rate | Frequency of incomplete runs | Never count as clean scans |
| Resource cost | Runner minutes, memory, storage | Include report upload/processing |

### 12.1. Cold and Warm Runs Must Not Be Mixed

A measurement protocol can include:

1. Run cold after preparing inputs;
2. Run warm on identical inputs;
3. Run incremental after a defined change set;
4. Repeat enough times to capture variance;
5. Report median and appropriate percentiles rather than one lucky run.

If Tool A uses caches while Tool B is forced cold every run, timings do not reflect equivalent operating modes. Likewise, never report only warm timings without cold initialization if CI routinely runs cold.

### 12.2. Do Not Trade Accuracy for Speed Silently

If a tool offers fast/preview and thorough/full modes, benchmark them as **two distinct profiles**. Document:

- Is interprocedural analysis enabled?
- Is context/path sensitivity reduced?
- Are call graphs pruned or dependencies excluded?
- What are timeout/memory budgets?
- Are partial results emitted?

A fast mode may suit IDEs while release CI requires a deeper profile. Never call two profiles equivalent if their analysis scopes differ.

## 13. Evaluating Java Tool Families by Purpose

The examples below illustrate **typical roles**, not absolute rankings. Versions, plugins, and configurations dictate actual capabilities.

| Tool/Family | Typical Input/Approach | Good Fit to Evaluate | Do Not Assume |
|---|---|---|---|
| **Checkstyle** | Java source and conventions | Formatting, naming, structural conventions | Replaces taint/security analyzers |
| **PMD** | Source-oriented rules | Code patterns, design issues, some bug/security rules per ruleset | All rules share equal interprocedural depth |
| **SpotBugs** | Compiled JVM bytecode | Bug patterns, nullness/resource/API misuse per pattern support | Scans uncompiled source |
| **Error Prone** | javac integration, AST/types | Fast compile-time Java checks and API misuse | Built-in security traces or every report format |
| **Sonar analyzers/platform** | Multi-language analyzers and platform | Quality rules, issue workflows, reporting per edition/config | Every rule/feature ships in every edition |
| **CodeQL** | Database representation and query analysis | Security/data-flow queries, interprocedural patterns per query | Default query pack covers every custom source/sink |
| **Semgrep** | Pattern-based source analysis with engine/edition features | Pattern rules, framework/API patterns, and taint cases | Every query matches depth/coverage of other engines |

### 13.1. Compare by Issue Family, Not Brand Name

For example, when evaluating **SQL injection**:

- Checkstyle may lack taint-analysis equivalents; record **not in scope/not supported**.
- PMD offers certain security rules, but check exact rules and data-flow depth.
- SpotBugs checks specific bytecode bug patterns; do not assume full HTTP-source-to-JDBC-sink coverage.
- CodeQL or a taint-capable analyzer can trace across methods when queries/models fit.
- Semgrep supports pattern rules and taint capabilities depending on engine/version/config.

If a tool lacks an equivalent rule, do not penalize its recall denominator as if it ran an unsupported rule. Instead, record the **functional gap** in the selection decision.

### 13.2. One Tool May Lead in One Issue Family and Trail in Another

Example:

~~~text
Style / conventions:
    Checkstyle may fit the need well.

Bytecode bug patterns:
    SpotBugs may provide useful coverage.

Compiler-time Java misuse:
    Error Prone may provide fast feedback.

Cross-layer security data flow:
    A taint-capable engine/query set may be more appropriate.
~~~

This illustrates **role division**, not benchmark outcomes. Many projects pair complementary tools rather than hunting for one "winner-take-all" tool.
## 14. Evaluating Finding Quality by Issue Family

A scorecard can follow this format:

~~~text
Issue family: nullness
Corpus: 40 positive, 30 negative
Tool: Tool A / version 1.x
TP: 24
FP: 6
FN: 16
Precision: 80%
Recall: 60%
F1: 68.6%
Median triage time: 4 minutes
Critical cases missed: 0
Scan status: COMPLETE
~~~

Never merge metrics across nullness, taint, and style before inspecting each family. A tool can score high F1 on naming/style yet have zero resource-leak capability.

### 14.1. Case-Level vs Finding-Level Evaluation

One case may hold multiple bugs; one bug may emit multiple findings. Before counting, decide:

- **Case-level:** did the tool emit at least one matching finding in the fixture?
- **Issue-level:** was each confirmed issue recognized?
- **Finding-level:** was each tool record adjudicated properly?
- **Location-level:** did the finding pinpoint the right source/sink or line?

For taint analysis, a finding pointing to the right sink without a source trace still detects the issue, yet offers lower **explainability**. Detection and trace quality can be scored separately rather than collapsing everything into binary TP/FP.

### 14.2. Recording Unsupported and Out-of-Scope Capabilities

A tool lacking a rule or input support should not receive FNs for properties outside its stated scope. Yet this remains vital selection data:

~~~text
Issue family: SQL injection
Tool: StyleChecker
Capability: no comparable taint rule in evaluated edition
Detection metric: NOT_EVALUATED
Selection note: requires complementary security analyzer
~~~

**NOT_EVALUATED differs from 0% recall.** Never misjudge a tool designed for a different job using an inappropriate denominator.

## 15. Java Examples for Building a Comparison Corpus

A corpus needs contrasting positive and negative pairs. The snippets below illustrate standalone fixtures, not full applications.

### 15.1. Nullness: Positive and Negative

~~~java
final class NullnessCases {
    static int positive(String value) {
        // Positive: caller may pass null.
        return value.length();
    }

    static int negative(String value) {
        // Negative: null branch exits before dereference.
        if (value == null) {
            return 0;
        }
        return value.length();
    }

    static int interprocedural(String value) {
        // Depends on whether normalize can return null.
        return normalize(value).length();
    }

    static String normalize(String value) {
        return value == null ? null : value.trim();
    }
}
~~~

A ground-truth review should specify:

- For `positive`, do callers pass null or does the parameter contract allow null?
- For `negative`, is there any reassignment/field mutation? Here it is a local parameter.
- `interprocedural` can be null because `normalize` returns null on its null branch.
- Does the tool understand nullness contracts or analyze callee bodies?

Do not mark a tool as emitting false positives if it flags `positive` and `interprocedural` while staying quiet on `negative`; that is the intended behavior.

### 15.2. SQL Injection: Source-to-Sink and PreparedStatement

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class SqlCases {
    void unsafe(Connection db, String userInput)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + userInput + "'";
        try (Statement st = db.createStatement()) {
            st.executeQuery(sql);
        }
    }

    void safeValueBinding(Connection db, String userInput)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, userInput);
            ps.executeQuery();
        }
    }
}
~~~

To evaluate taint analyzers, specify whether `userInput` is modeled as an untrusted source in the harness and `Statement.executeQuery(String)` as a sink. `PreparedStatement.setString` properly binds SQL values, yet never claim dynamic SQL identifiers are safe when placeholders appear in unsupported syntax positions.

A strong corpus includes negative cases with **untrusted input properly bound** to ensure tools do not over-alert.

### 15.3. Resource Leak: Positive and Negative

~~~java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

final class ResourceCases {
    String leak(String path) throws IOException {
        BufferedReader reader =
            new BufferedReader(new FileReader(path));
        return reader.readLine();
    }

    String closed(String path) throws IOException {
        try (BufferedReader reader =
                 new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
~~~

Ground truth depends on resource ownership and exceptional paths. `closed` uses try-with-resources; `leak` never closes the reader. When evaluating tools, check whether they model `AutoCloseable`, wrapper constructors, and exception paths.

## 16. Example Rule Mapping and Results

An **illustrative** comparison table for nullness:

| Case ID | Ground Truth | Tool A | Tool B | Tool C |
|---|---|---|---|---|
| NULL-DIRECT-01 | True issue | Report | Report | Report |
| NULL-GUARD-02 | No issue | No report | Report | No report |
| NULL-CALLEE-03 | True issue | Report | No report | Report |
| NULL-FIELD-04 | Depends on concurrency model | Potential | No report | Potential |

From this:

- Tool B has an **FP** on the guarded case if ground truth confirms the null path is infeasible.
- Tool B has an **FN** on the interprocedural case if the rule is configured for that scenario and the scan completed.
- The field case requires explicit ground truth and concurrency assumptions before scoring.

Never label a finding FP merely because a reviewer could not trigger a crash in tests. Static analyzers typically flag **potential paths**, not only runtime-observed failures.

## 17. Weighted Tool Selection Scorecard

After measurements, teams can use a scorecard to decide. Example:

| Criterion | Illustrative Weight | How Scored |
|---|---:|---|
| Detection quality by issue family | 30% | Precision/recall and critical misses |
| False-positive/triage cost | 15% | FP density, median triage time |
| Coverage and model support | 15% | Source/bytecode, dependencies, frameworks |
| CI/build integration | 15% | Gradle/Maven, exit behavior, reports |
| Performance | 10% | Cold/warm/incremental, memory |
| Developer experience | 5% | IDE feedback, locations, fixes, explainability |
| Maintainability/support | 5% | Release cadence, docs, compatibility |
| Cost/privacy/licensing | 5% | License, hosted data, retention, support cost |

These weights are illustrative. A financial product may weight **security coverage and data handling** higher; a public library may prioritize compatibility, reproducibility, and low-noise CI.

### 17.1. Never Let Total Score Hide Mandatory Conditions

A tool scoring 92/100 that misses a mandatory critical vulnerability class may still be unsuitable. Apply **hard gates** before summing scores:

- Does it support required issue families?
- Does it run with the project's JDK/build system?
- Does it scan completely within budget?
- Does it preserve reports/provenance needed for audits?
- Does it meet data/licensing requirements?
- Do critical misses stay below allowed thresholds?

Only tools clearing all hard gates enter scorecard ranking.

### 17.2. Scoring Formula

\[
Score=\sum_i w_i\frac{s_i}{5}
\]

where `w_i` is the percentage weight and `s_i` is a 0-to-5 score. The final score lies in `0..100`. Scorecards must record **who evaluated, based on what evidence, and on what date**.

Never award high scores based on marketing claims; require **verified testing on the specific project and version**.

## 18. Example Scorecard Results (Hypothetical Figures)

~~~text
Evaluation snapshot: commit abc... (example)
Issue family: nullness
Scope: web, service, persistence / main source set

Metric                 Tool A    Tool B    Tool C
-------------------------------------------------
Precision                80%       72%       90%
Recall                   60%       85%       50%
F1                     68.6%     78.0%     64.3%
Median triage            4 min     9 min     3 min
Cold scan               2.1 min   5.4 min   1.7 min
Warm scan               0.8 min   1.2 min   0.7 min
Critical misses             0         0         1
Scan completeness        100%      100%      100%
~~~

This example shows:

- Tool A has better precision than Tool B but lower recall.
- Tool B finds more issues but takes longer to triage.
- Tool C is fast with high precision, yet has one critical miss—potentially disqualified by a hard gate.
- Selection cannot rely solely on F1 or speed.

### 18.1. Checking Metric Consistency

If a tool reports 0 findings on a corpus with positives, check:

1. Was the corresponding rule enabled?
2. Was scan status COMPLETE or PARTIAL?
3. Were source sets and dependency graphs right?
4. Were findings filtered by suppressions/baselines prior to export?
5. Did the adapter parse the schema and severities properly?
6. Does the evaluated edition/version support that scenario?

**Zero findings is not 100% precision.** Precision is undefined when a tool emits zero findings (denominator TP+FP is 0), while recall is 0 if the corpus has real issues and the scan completed.

## 19. Evaluating IDE, Build, and CI Integration

A tool strong at detection that breaks workflow integration will not be sustained. Test these paths:

| Integration Point | Experimental Questions |
|---|---|
| IDE | Inline diagnostics, quick navigation, local suppression? |
| Pre-commit | Fast diff runs without creating a false sense of full scan? |
| Gradle/Maven | Tasks with accurate source sets/classpaths, report outputs, incremental support? |
| CI pull request | Annotations/check summaries, exit behavior, retry semantics? |
| Main branch/nightly | Full scans and report history? |
| Dashboard | Filters, ownership, trends, triage states? |
| Baseline | Stable matching and reviewable updates? |
| SARIF/API | Real exporter/importer and compatible versions? |
| Offline/air-gapped | Runs without sending source code outside? |
| Monorepo | Module partitioning, parallelism, and cross-module analysis? |

### 19.1. Do Not Replace Full Scans with Diff-Only Scans

Scanning only changed files yields fast feedback, yet modifying a callee method can break callers in other modules. CI must know whether incremental scope updates cross-module dependencies. If not, treat diff scans as **early feedback** backed by full or broader scans at appropriate stages.

### 19.2. Exit Code and Report Semantics

Test scenarios:

- Complete scan, zero findings;
- Complete scan, findings below threshold;
- Complete scan, findings exceeding threshold;
- Invalid config;
- Compilation failure;
- Timeout/partial run;
- Report write/parse failure;
- Missing or invalid baseline file.

A tool is unsuited for CI if it cannot clearly distinguish **analysis failure** from **policy violation**, unless a reliable wrapper handles that distinction.

## 20. Operational Cost and Total Cost of Ownership

Costs go far beyond licensing:

- License/hosted analysis fees;
- Runner CPU/memory minutes;
- Build/IDE/CI setup time;
- Maintaining rule configs and custom models;
- Triaging false positives;
- Plugin upgrades and breaking-change remediation;
- Storage/report retention;
- Developer/security reviewer training;
- Token/credential governance and source data handling for external services;
- Handling duplicate findings and baseline drift.

A free tool can carry a high total cost if it requires heavy custom glue and FP triage. A paid platform may reduce ops overhead, though licensing, edition limits, data residency, and integration limits must be checked.

### 20.1. Measure Triage Effort Instead of Guessing

A lightweight experiment:

1. Sample 30 normalized findings.
2. Hide tool names from reviewers if feasible to curb bias.
3. Assign to the same reviewer group or peers of comparable skill.
4. Measure time from opening a finding to final disposition.
5. Record false positives, confirmed issues, needs-more-context, and duplicates.
6. Ask reviewers whether locations, traces, and fix guidance sufficed.

Blinding tool identity is not always possible due to distinctive messages/formats; when infeasible, note potential bias in conclusions.

## 21. Requirement-Driven Conclusions Instead of Leaderboards

A selection decision can take this form:

~~~text
Requirement:
    Detect cross-module HTTP-to-JDBC SQL injection.

Evidence:
    Tool A: no equivalent taint rule in evaluated configuration.
    Tool B: detects seeded direct flows, misses configured framework source.
    Tool C: detects framework source-to-sink flows, 2 reviewed false positives.

Decision:
    Tool C selected for security gate.
    Tool A retained for style checks.
    Tool B retained as complementary bytecode bug-pattern analysis.

Conditions:
    Add framework source model.
    Keep regression fixtures for missed flow and false positives.
    Review rule-pack changes on upgrades.
    Measure CI completeness and triage cost.
~~~

This is an **illustrative decision template**, not a real product verdict. Often the optimal outcome is a **complementary toolset** with explicit rule ownership and minimal redundant overlap.

## 22. Designing a Pilot Before Final Selection

Never turn on a tool org-wide based solely on a vendor demo. A pilot can follow these steps:

1. **Select a representative scope:** one business-logic module, one persistence module, and a test group.
2. **Choose issue families:** nullness, resource lifecycle, and SQL taint if critical.
3. **Build a ground-truth corpus:** positives/negatives, interprocedural flows, framework boundaries.
4. **Pin versions:** JDK, dependencies, analyzers, plugins, and rulesets.
5. **Configure equivalently:** map rules by property; record unsupported cases.
6. **Run tools separately:** retain raw reports and execution statuses.
7. **Adjudicate findings:** reviewers confirm TP/FP/unknown and duplicates.
8. **Measure performance/triage:** cold/warm/incremental, memory, and review time.
9. **Test in workflow:** IDE, local build, pull request, nightly scan.
10. **Review with the team:** inspect noise, critical misses, integration effort, and cost.
11. **Make a conditional decision:** tool, rule ownership, limitations, rollout plan.
12. **Schedule re-evaluation:** upon tool/JDK/framework upgrades or threat-model shifts.

### 22.1. Pilot Size and Representativeness

A 10-fixture corpus can catch configuration bugs yet cannot prove repository-wide recall. Combine:

- **Micro fixtures:** small, deterministic, clear ground truth.
- **Representative modules:** real frameworks, dependencies, and coding idioms.
- **Historical findings:** previously fixed or verified issues.
- **Adversarial/boundary cases:** guards, aliases, exceptions, reflection, sanitizers, and branch correlations.
- **Real PR sample:** assess daily workflow fit.

Document sample sizes, fixture sources, and selection criteria. If a corpus heavily favors patterns Tool A was built to match, results will skew.

## 23. Reproducibility and Evaluation Reporting

Every evaluation run needs a manifest:

~~~yaml
tool_evaluation:
  evaluation_id: "JAVA-SA-PILOT-01"
  source:
    commit: "<immutable-commit>"
    dependency_lock_digest: "<digest>"
    jdk: "<pinned-jdk>"
    modules:
      - web
      - service
      - persistence
  issue_family: "nullness"
  corpus:
    version: "corpus-v1"
    positive_cases: 40
    negative_cases: 30
    reviewer_process: "two-person-adjudication"
  tool:
    name: "ExampleAnalyzer"
    version: "<actual-version>"
    ruleset_digest: "<actual-digest>"
    input_kind: "source-and-bytecode"
  execution:
    status: "COMPLETE"
    cache_mode: "COLD"
    timeout_seconds: 900
  metrics:
    tp: 24
    fp: 6
    fn: 16
    precision: 0.80
    recall: 0.60
    f1: 0.686
~~~

This is an **illustrative schema**. Never present placeholders as completed benchmarks. A real report links to raw findings, reviewer decisions, rule mappings, and execution environments.

### 23.1. Record What Cannot Be Compared

One tool may read only bytecode while another reads source; one supports cross-module taint while another does not. Never conceal such differences—document:

- Equivalent scope shared across tools;
- Tool-specific scope differences;
- Rules without counterparts;
- Assumptions and library models;
- Partial/timed-out runs;
- Every report or severity transformation step.

An honest conclusion reads **"Tool A performed better for property X on corpus Y,"** never "Tool A is more accurate than all tools across every Java project."

## 24. Upgrades and Maintaining the Evaluation

An analyzer upgrade can alter parsers, rule semantics, default configs, fingerprints, and report schemas. Thus evaluation does not end at initial selection.

Before upgrading:

1. Preserve the golden corpus and expected labels.
2. Run current and new versions on **the exact same source/dependencies/config scope**.
3. Compare added, dropped, severity-shifted, and location-shifted findings.
4. Review new false positives and regressions on positive fixtures.
5. Check performance and memory.
6. Verify report schema/importer compatibility.
7. Evaluate baseline migration and suppression validity.
8. Commit version/ruleset updates only after review.

### 24.1. Never Auto-Accept Finding Shifts

If a new version cuts findings by 30%, possible reasons include:

- Improved precision;
- A rule disabled or default changed;
- A regression causing false negatives;
- Different scope or classpath;
- Changed fingerprints/matching;
- Some issues genuinely fixed in the source snapshot.

Compare **raw findings and execution manifests**, not just dashboard counts.

## 25. Optimizing Multi-Tool Combinations

A practical setup assigns **complementary roles** across a toolchain:

| Role | Illustrative Tool Family | Primary Output |
|---|---|---|
| Source conventions | Checkstyle | Formatting/naming findings |
| Source patterns | PMD | Code pattern and design findings |
| In-compiler checks | javac / Error Prone | Compiler diagnostics |
| Bytecode bug patterns | SpotBugs | Class/method findings |
| Security data flow | Taint-capable analyzer | Source-to-sink traces |
| Aggregation | CI/report platform | Normalized findings and gates |

### 25.1. Assigning Rule Ownership and Controlling Overlap

When multiple tools share overlapping rules:

- Pick one **primary** tool per issue family if it meets requirements;
- Retain another tool when it adds proven complementary detection;
- Match by issue instance and semantics, not just file/line;
- Retain raw findings with tool/rule provenance;
- Avoid filing duplicate tickets for one confirmed bug;
- Keep findings at the same line separate if they check different properties.

An ownership matrix should name who tunes rules, who reviews false positives, and who maintains models on upgrades.

### 25.2. Evaluating Ensembles by Issue Instances

Two tools flagging the same issue yield **one detected issue instance**, even with two finding records. Ensemble recall must be computed on the union of detected issue instances against ground truth. Precision requires controlled adjudication and deduplication; never sum individual tools' precision/recall figures directly.
## 26. Common Benchmarking Mistakes

1. Running tools on **different commits**.
2. Scanning the full repository with one tool and only the diff with another.
3. Comparing a style checker against a security analyzer by total findings.
4. Failing to check whether equivalent rules were enabled.
5. Using mismatched dependencies/JDKs/classpaths.
6. Using warm caches for one tool and cold caches for another without disclosure.
7. Treating every finding as a true positive.
8. Calling warnings without runtime reproduction false positives without inspecting paths/contracts.
9. Calling every missed issue an FN even when a tool does not support that rule.
10. Counting duplicate records as independent bugs.
11. Comparing severity labels across taxonomies without normalization.
12. Counting missing reports as zero findings.
13. Omitting tool versions/rulesets/configs.
14. Measuring runtime only once.
15. Choosing tools by highest warning count.
16. Tuning on the same corpus used to publish quality claims.
17. Ignoring triage, maintenance, and data-handling costs.
18. Using aggregate scores to hide critical misses or unsupported issue families.

## 27. Practice Exercises

### Exercise 1 — Same-Source Condition

Tool A runs on commit X; Tool B runs on commit Y after a method is patched. Can findings be compared directly? Which artifacts/settings must be pinned?

### Exercise 2 — Same Config or Equivalent Config?

Checkstyle has no taint rule matching a CodeQL SQL injection query. Should you enable a naming rule to pretend configurations match? How should results be recorded?

### Exercise 3 — Positive and Negative Pair

~~~java
static int unsafe(String s) {
    return s.length();
}

static int safe(String s) {
    if (s == null) return 0;
    return s.length();
}
~~~

Which method is positive and which is negative in a nullness corpus? Which assumptions must be documented?

### Exercise 4 — Computing Precision/Recall

A tool detects 18 out of 30 confirmed issue instances and emits 6 false positives. Compute TP, FP, FN, precision, and recall.

### Exercise 5 — Computing F1

Using Exercise 4's numbers, compute F1 and explain why F1 alone cannot select a tool.

### Exercise 6 — Tool Emitting Zero Findings

A scanner completes cleanly yet emits zero findings on a corpus with 10 positive cases. What is precision? What is recall? Which misinterpretations must be avoided?

### Exercise 7 — Unsupported Capability

A style checker has no taint rules. Should 20 missed SQL injection positives count as its FNs? What status should be recorded?

### Exercise 8 — Duplicate Findings

SpotBugs and PMD both flag a resource leak in the same method under two different rule IDs. When computing issue-level precision, how should this be counted?

### Exercise 9 — Severity Mapping

Tool A uses priorities 1–5; Tool B uses error/warning/note. What is required before comparing critical/high findings?

### Exercise 10 — Cold and Warm Performance

Tool A takes 4 min cold and 1 min warm. Tool B takes 2 min cold and 1.8 min warm. If CI runs cold on every PR, what conclusion fits? What additional data is needed?

### Exercise 11 — False Positive Due to Lost Correlation

Tool A flags null dereference after a guard; reviewers prove the null branch returned earlier. How should this be scored in the corpus? Which metric suffers?

### Exercise 12 — False Negative Due to Missing Classpath

Tool B fails to resolve a dependency and misses a SQL sink. Should this immediately count as an FN? What should scan status reflect?

### Exercise 13 — Evaluating SpotBugs

A team wants to run SpotBugs before compilation with only source code. What is mismatched about the input? How must the pipeline change?

### Exercise 14 — Scorecard with a Critical Miss

Tool A reaches 90% F1 yet misses a mandatory critical vulnerability. Tool B reaches 82% F1 with zero critical misses. How should the team choose?

### Exercise 15 — Concurrent Runs

Two tools are benchmarked simultaneously on the same runner, inflating runtimes and timing out one tool. Can wall times be compared with an earlier standalone run? How should the benchmark be redesigned?

### Exercise 16 — Version Upgrade

A tool upgrade drops findings by 30% while sources and dependencies stay fixed. Which causes must be verified before crediting improved precision?

### Exercise 17 — Triage Cost

Tool A has 90% precision and 15-min median triage. Tool B has 82% precision and 3-min median triage, with acceptable recall. Which additional criteria determine selection?

### Exercise 18 — CI Integration

A plugin outputs HTML, yet CI gates require machine-readable data. Should you scrape HTML DOM or look for structured reporters? When might an HTML adapter be acceptable?

### Exercise 19 — Ensemble

Tool A catches issue set `{1,2,3}`; Tool B catches `{2,3,4}`. Ground truth has `{1,2,3,4,5}`. Compute ensemble recall at the issue-instance level.

### Exercise 20 — Designing a Pilot

Outline a pilot plan for a multi-module Java app covering three issue families: nullness, resource leaks, and SQL injection. Include source snapshot, corpus, rule mapping, metrics, CI trial, and decision criteria.

## 28. Suggested Solutions

**Exercise 1.** No, they cannot be compared as identical inputs. Align commit/source snapshot, lockfile/dependencies, JDK/compiler options, generated sources, modules/source sets, rule configurations, and scope.

**Exercise 2.** No. Naming is not equivalent to SQL taint. Record `NOT_EVALUATED/UNSUPPORTED_FOR_THIS_ISSUE_FAMILY` for Checkstyle; select a taint-capable scanner to evaluate that property.

**Exercise 3.** `unsafe` is positive if parameters can be null; `safe` is negative assuming the local parameter is not reassigned and the guard dominates dereference. Document caller/contract assumptions.

**Exercise 4.** TP=18, FP=6, FN=12. Precision=18/(18+6)=75%; recall=18/(18+12)=60%.

**Exercise 5.** F1=2×0.75×0.60/(0.75+0.60)≈66.7%. F1 hides low recall; inspect critical misses, severity, and triage costs.

**Exercise 6.** Precision is undefined since TP+FP=0; recall=0/10=0 if scan completed and the tool was expected to support the rule. Never claim 100% precision or "zero bugs."

**Exercise 7.** No. The tool does not support that property, so record NOT_EVALUATED/unsupported; still note the functional gap in tool selection.

**Exercise 8.** If both records map to one issue instance, issue-level TP is 1 and duplicate records is 1; preserve separate provenance and rule IDs.

**Exercise 9.** Build a versioned severity mapping, retain raw severities, and review specific rules; never assume numeric priorities map trivially to text labels.

**Exercise 10.** If CI runs cold per PR, cold time matters more: Tool B is faster in this example. Still verify repeated runs, identical runners, scan completeness, memory, and finding quality.

**Exercise 11.** This is a negative case for nullness under verified assumptions. Tool A's finding is an FP; precision drops and triage cost rises.

**Exercise 12.** Do not score FN yet if missing dependencies prevented complete semantic analysis. Mark incomplete/unresolved input; fix the classpath and re-run.

**Exercise 13.** SpotBugs analyzes bytecode; source alone is insufficient. Compile the exact snapshot, supply class files/dependencies, then run the checker.

**Exercise 14.** A critical hard gate disqualifies Tool A despite higher F1. Tool B fits better if it meets other requirements and catches all critical corpus cases.

**Exercise 15.** No. CPU/memory contention invalidates runtimes. Run tools sequentially on equivalent runners or design a controlled concurrency benchmark.

**Exercise 16.** Check ruleset/defaults, scan scope, exclusions, severity filters, parser/classpath, execution status, report schema, fingerprints, and code/artifact digests. Only ground-truth review proves precision changed.

**Exercise 17.** Compute total effort = findings × triage time, plus critical misses, recall, coverage, developer workflow, cost, and team adoption. Tool B may yield lower total cost, subject to FP/recall verification.

**Exercise 18.** Prefer machine-readable reports. An HTML adapter is acceptable only when structured output is unavailable, DOM is controlled/versioned, parser has golden tests, and gates document limitations.

**Exercise 19.** Ensemble catches union `{1,2,3,4}` = 4 issue instances out of 5 positives. Recall=4/5=80%. Issues 2 and 3 count once each at the issue level.

**Exercise 20.** Pin commit/lockfile/JDK; build positive/negative fixtures and historical cases for all three families; map rules by semantic support; run tools separately with uniform scope; adjudicate TP/FP/FN; measure precision/recall/F1, critical misses, triage, cold/warm timings; trial in PR/nightly; enforce hard gates and scorecards; run a pilot with owners, version reviews, and rollback plans.
## 29. Tool Selection Checklist

1. **Sources:** did all tools run on the exact same commit and dependency graph?
2. **Build:** do JDK, compiler options, generated sources, and artifacts match?
3. **Scope:** are modules, source sets, tests, and exclusions equivalent?
4. **Issue family:** are we comparing the same property or merely similar names?
5. **Rule mapping:** were rule IDs/versions and assumptions reviewed?
6. **Corpus:** does it include positive, negative, boundary, and historical cases?
7. **Ground truth:** was it confirmed by domain specialists?
8. **Metrics:** are precision, recall, F1, critical misses, and triage costs reported separately?
9. **Unsupported:** are unsupported capabilities kept distinct from FNs?
10. **Duplicates:** are findings mapped accurately to issue instances?
11. **Performance:** were cold/warm/incremental runs measured under equivalent conditions?
12. **Completeness:** did any tool time out, partially scan, or miss inputs?
13. **Integration:** do IDE, Gradle/Maven, CI, report formats, and baselines work?
14. **Maintenance:** what are costs of rule tuning, models, upgrades, and compatibility?
15. **Governance:** are licenses, privacy, data residency, and access controls met?
16. **Hard gates:** are there critical misses or missing mandatory capabilities?
17. **Reproducibility:** are source/config/tool versions and raw reports preserved?
18. **Decision:** does the verdict specify scope, limitations, and review conditions?

## 30. Summary

- Tool comparisons are meaningful only when **source snapshots, dependencies, JDK, scope, and experimental conditions** are pinned or all differences are disclosed.
- **Same configuration** means equivalent objectives and rule semantics, not copying identical config files or CLI flags.
- **Same issue family** must be decomposed into concrete scenarios: direct, interprocedural, guarded, alias, exceptional path, and library boundary.
- Corpora must contain **positive, negative, boundary, and reviewed ground-truth cases**; tuning sets must not match evaluation sets.
- **Precision, recall, and F1** must be computed on an explicit unit of analysis; unsupported capability differs from false negative.
- **Critical misses, false-positive triage cost, trace quality, performance, and scan completeness** all matter—never inspect only finding counts.
- Checkstyle, PMD, SpotBugs, Error Prone, Sonar analyzers, CodeQL, and Semgrep serve distinct roles/engines; select by **issue family and evidence on real versions**.
- Scorecards require **hard gates** so high composite scores never mask critical omissions.
- A good pilot tests **IDE, build, CI, reports, baselines, upgrades, and operational costs**.
- Conclusions should specify **which tool fits which property, in which scope, with what limitations and conditions**, rather than declaring one product universally best.

**Key question:** "Given the exact same program revision, dependency/build context, and target property with clear rule mapping, which tool accurately finds the most real issues at a triage and operational cost the team can sustain?"**
