# Reporting Limitations, Accuracy, and Evidence of an Analysis Run

A static analysis report is more than a list of warnings. It is a record of **what was analyzed, with which tool and configuration, which results were observed, what evidence supports the conclusions, and what remains unknown**. If a report states only "0 critical bugs" without saying which modules were scanned, whether the classpath was complete, which rules were disabled, or whether any module timed out, readers can mistake an incomplete run for proof of safe code.

Likewise, a drop in finding count does not by itself prove code quality improved. Perhaps the team fixed real bugs; perhaps the profile changed, scope narrowed, the parser skipped new sources, suppressions widened, or the analyzer stopped midway. To make comparisons meaningful, reports must preserve **provenance, coverage, completion status, evidence, and limitations** alongside results.

This practice lesson belongs to the **Comprehensive Practice** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. We will write a report for a Java analysis run, properly define coverage/precision/recall metrics, record traces and evidence for findings, separate false positives/false negatives from unanalyzed areas, and produce a report template suitable for builds, IDEs, CI, or security reviews.

> **Principle:** A trustworthy report states both results and the limits of those results. "No findings found" is meaningful only when scope, rules, dependencies, diagnostics, and scan completeness are confirmed.

## 1. Expected Outcomes

After this lesson, you will be able to:

1. Produce reports recording run identity, commit, analyzer/rule versions, configuration, environment, and scope.
2. Distinguish **findings**, **diagnostics**, **coverage gaps**, **waivers/suppressions**, and **scan status**.
3. Compute and interpret coverage, precision, recall, and F1 on evaluation sets with ground truth.
4. Explain why recall or "zero false negatives" cannot be inferred from an analyzer report alone.
5. Document finding evidence including primary/related locations, source-to-sink traces, path conditions, and assumptions.
6. Distinguish analyzer confidence, risk severity, and reviewer certainty.
7. Report false positives, confirmed issues, accepted risks, unresolved items, and not-analyzed items with distinct statuses.
8. Identify limitations due to missing classpath, unsupported language/bytecode, generated code, reflection, native methods, timeouts, and modeling gaps.
9. Compare two runs on matching scope/config or explain differences when they cannot be held identical.
10. Produce concise summaries for management and deep evidence appendices for developers/security reviewers.

## 2. Which Questions Does a Static Analysis Report Answer?

A good report answers at least six questions:

| Question | Required information |
| --- | --- |
| **What was analyzed?** | Repository, commit, modules, source sets, file/class/method scope |
| **How was it analyzed?** | Tool/version, rule pack, config, JDK, compiler, classpath, exclusions |
| **Did the run complete?** | Status, diagnostics, timeouts, failed targets, skipped files |
| **What was found?** | Findings by rule, severity, location, status, and fingerprint |
| **How strong is the evidence?** | Trace, path, source/sink, models, assumptions, reviewer disposition |
| **What cannot be concluded yet?** | Coverage gaps, unsupported features, missing models, limitations |

### 2.1. Three Layers of Information

You can organize a report into three layers:

1. **Run facts:** facts needed to reproduce the run.
2. **Analysis results:** findings, diagnostics, metrics, and dispositions.
3. **Interpretation:** grounded conclusions, limitations, decisions, and next actions.

Do not mix facts with judgments. For example:

- Fact: "18 of 20 modules were analyzed successfully."
- Judgment: "Results are insufficient to conclude the entire repository is free of defects."
- Action: "Fix build errors in the two remaining modules and rerun."

### 2.2. Different Audiences

| Audience | What they need |
| --- | --- |
| Developer | Rule, location, trace, reproduction steps, and remediation guidance |
| Reviewer | Evidence, assumptions, regression risk, and test results |
| Security engineer | Source/sink paths, trust boundaries, sanitizers/models, exploitability context |
| Tech lead | Coverage, trends, owners, blockers, and priorities |
| Engineering manager | Completion status, residual risk, progress, and decisions needing support |
| Auditor | Provenance, policy, suppression/waiver history, and artifacts |

A report can have a brief executive summary and a detailed technical appendix. Do not strip evidence merely to make a dashboard look tidy; link summaries to traceable finding records.

## 3. Run Identity and Provenance

Two reports can be compared directly only when we know what inputs produced them. Record the following facts.

### 3.1. Source Identity

- Repository/project identifier;
- Branch/tag or pull request;
- Exact commit SHA;
- Working tree state (clean/dirty);
- Submodule revisions;
- Generated source revisions or generator inputs when relevant;
- File list/scope manifest if the scan does not cover the entire repository.

The commit SHA is critical. If the working tree has uncommitted changes, record the patch/diff identity or mark the result non-reproducible from SHA alone.

### 3.2. Toolchain Identity

- Analyzer name and version;
- Rule pack/plugin version;
- Rule IDs and configuration/profile;
- JDK running the analyzer;
- Compiler version and source release;
- Target bytecode level;
- Preview flags;
- Build tool/wrapper and plugin versions;
- Classpath/module path or dependency lock state.

### 3.3. Run Configuration

- Start/end timestamps and timezone;
- Runner/OS/container image;
- Command/task executed;
- Included/excluded paths;
- Enabled/disabled rules;
- Suppression/baseline version;
- Timeout, memory, and parallelism limits;
- Cache state if it affects results;
- Key environment variables, with secrets removed.

### 3.4. Sample Run Manifest

This is an illustrative structure, not a native schema of a specific analyzer:

```yaml
analysisRun:
  runId: "static-analysis-2026-12-14-pr-482"
  project: "orders-service"
  repositoryRevision:
    commit: "8f2c1a7..."
    branch: "feature/order-search"
    workingTree: "clean"
  toolchain:
    analyzer: "ExampleAnalyzer"
    analyzerVersion: "4.2.1"
    rulePackVersion: "2026.12"
    jdkRuntime: "21"
    sourceRelease: "17"
    targetBytecode: "17"
    buildTool: "Gradle Wrapper 8.x"
  configuration:
    profile: "java-security-and-correctness"
    configDigest: "sha256:..."
    suppressionDigest: "sha256:..."
  scope:
    modulesExpected: 20
    modulesIncluded: 20
    generatedCodePolicy: "analysis-context"
  execution:
    startedAt: "2026-12-14T09:00:00+07:00"
    completedAt: "2026-12-14T09:04:32+07:00"
    status: "complete"
    timedOutTargets: 0
```

Values in the example are illustrative. Real reports should store exact version/build identifiers and digests derived from normalized configurations; do not write generic versions like "latest".

### 3.5. Do Not Put Secrets in Reports

Reports may contain source snippets, absolute paths, query fragments, or environment metadata. Before archiving artifacts:

- Redact credentials, tokens, connection strings, and personal data;
- Restrict source snippets according to access permissions;
- Normalize absolute paths where possible;
- Keep secrets out of command lines/report metadata;
- Enforce retention periods and access controls on artifacts.

Evidence must suffice for review without exposing sensitive data.

## 4. Distinguishing Findings, Diagnostics, and Coverage Gaps

These are three distinct record types.

### 4.1. Finding

A finding is a rule-based analysis result, such as:

- Possible null dereference;
- SQL injection;
- Resource leak;
- Unchecked return value;
- Unsafe deserialization;
- Insecure cryptographic configuration.

Findings typically carry rule ID, severity/level, location, message, evidence, and fingerprint.

### 4.2. Diagnostic

Diagnostics indicate issues encountered by the analyzer or build while performing analysis:

- Unparseable source file;
- Unresolvable type;
- Missing classpath/module dependency;
- Unsupported bytecode version;
- Faulty rule/model configuration;
- Internal analyzer error;
- Timeout or out-of-memory;
- File skipped due to limits.

A diagnostic is not automatically a security finding. However, diagnostics can undermine confidence in results and must be reported.

### 4.3. Coverage Gap

A coverage gap is code/rules/paths expected to be analyzed yet not fully analyzed:

- Module outside scope;
- Generated sources excluded despite affecting dataflow;
- Dependencies lacking bodies/summaries;
- Unmodeled native/reflection/dynamic dispatch;
- Unsupported syntax or bytecode;
- Timed-out methods;
- Required rules disabled.

Never convert a coverage gap into "zero findings".

### 4.4. Overall Run Status

| Status | Meaning |
| --- | --- |
| **Complete** | All required scope ran per policy, with no unaccepted gaps |
| **Complete with limitations** | Finished running with documented limitations |
| **Partial** | Part of required scope was not analyzed |
| **Failed** | Run failed to produce reliable results as required |
| **Cancelled** | Stopped before completion |

A project may define its own policy for "complete with limitations". Document which gaps are accepted, who approved them, and how conclusions are constrained.

## 5. Measuring Coverage: The Denominator Matters More Than the Percentage

"95% coverage" is meaningless without stating 95% of what.

### 5.1. Coverage Dimensions

| Dimension | Possible denominator | Caveats |
| --- | --- | --- |
| Module coverage | Required modules | Unbuildable modules must remain in the denominator |
| File coverage | Eligible source files | Must state generated/test/vendor exclusions |
| Class coverage | Expected compiled classes | Classpath and compile failures affect the denominator |
| Method coverage | Eligible methods/bytecode methods | Bridge/synthetic methods need explicit policy |
| Rule coverage | Required rules enabled and executed | Enabled does not guarantee successful execution on every target |
| Language coverage | Supported source/bytecode versions | Unsupported syntax must appear as a gap |
| Dataflow coverage | Relevant paths/summaries modeled | Hard to measure directly; define proxies clearly |
| Changed-code coverage | Changed files/lines analyzed | Does not replace full repository coverage |

### 5.2. Basic Coverage Formula

Example for modules:

\[
\text{Module coverage}
=
\frac{\text{Required modules analyzed successfully}}
{\text{Total required modules}}
\times 100\%.
\]

If 18/20 required modules succeed:

\[
\frac{18}{20}\times 100\%=90\%.
\]

The report must list the remaining two modules and the cause. Do not show only 90% while hiding the skipped module names.

### 5.3. Avoid Silently Shrinking Denominators

If last run's denominator was 20 modules and this run's is 18 because two modules were excluded, coverage may rise even though less code was analyzed. Therefore:

- Maintain an expected scope manifest;
- Record exclusions with reasons and approvers;
- Compare before/after denominators;
- Distinguish "out of scope by policy" from "failed/skipped unexpectedly".

### 5.4. Coverage Is Not Proof of Completeness

100% file coverage does not prove every path was examined. A file may be parsed while:

- Methods timed out;
- Call graph lacked dependency bodies;
- Reflection targets stayed unresolved;
- Native methods lacked models;
- Rules did not support corresponding patterns.

Therefore, reports should track multi-dimensional coverage and diagnostics rather than collapsing everything into one percentage.

## 6. Precision, Recall, and F1 for Static Analysis

These metrics are useful when an evaluation set has trustworthy ground truth.

### 6.1. Confusion Matrix

| | Actually has issue | Actually has no issue |
| --- | --- | --- |
| Analyzer reports | True Positive (TP) | False Positive (FP) |
| Analyzer silent | False Negative (FN) | True Negative (TN) |

- **TP:** Finding confirmed as a defect/risk belonging to the rule.
- **FP:** Finding not applicable under defined semantics and assumptions.
- **FN:** Known issue in ground truth missed by the analyzer.
- **TN:** Case verified to have no issue and analyzer stayed silent.

In practice, static analysis ground truth is hard to build. A method with no findings is not automatically a TN; it could be an FN or uninspected.

### 6.2. Precision

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

Precision answers: among reported and adjudicated findings, what fraction are real issues?

Example: 80 findings reviewed, 60 TP and 20 FP:

\[
\text{Precision}=\frac{60}{60+20}=75\%.
\]

### 6.3. Recall

\[
\text{Recall}=\frac{TP}{TP+FN}.
\]

Recall answers: among issues actually existing in ground truth, how many did the analyzer find?

Example: corpus has 75 confirmed issues, analyzer finds 60 and misses 15:

\[
\text{Recall}=\frac{60}{60+15}=80\%.
\]

**Recall cannot be computed from the findings list alone.** You also need FN, i.e., real issues the analyzer did not report. Ground truth can come from benchmarks, seeded defects, independent code reviews, bug history, or methodical manual audits.

### 6.4. F1 Score

\[
F1=2\times\frac{\text{Precision}\times\text{Recall}}
{\text{Precision}+\text{Recall}}.
\]

With 75% precision and 80% recall:

\[
F1=2\times\frac{0.75\times0.80}{0.75+0.80}
\approx 77.4\%.
\]

F1 balances precision and recall, yet can mask severity differences. For security rules, false negatives may carry much higher cost than false positives; reports should retain both metrics and break them down by rule/risk category.

### 6.5. Do Not Mistake "Reviewed Findings" for Complete Ground Truth

If a team reviews only the findings emitted by the analyzer, you can estimate precision on the reviewed set. Without information on FN, however, **recall cannot be inferred**. Nor should unreviewed findings be counted as TP or FP.

### 6.6. FP Share Is Not Statistical FPR

If FP rate is defined as:

\[
\text{FP share}=\frac{FP}{TP+FP},
\]

then on the same adjudicated findings set:

\[
\text{Precision}=1-\text{FP share}.
\]

However, some tools/teams use "false positive rate" in its statistical definition:

\[
\text{FPR}=\frac{FP}{FP+TN}.
\]

The two denominators differ. Reports must state the exact formula rather than writing only "FP rate = 10%".

## 7. Designing Evaluation Sets and Ground Truth

### 7.1. Ground Truth Sources

- Labeled benchmarks with published methodology;
- Seeded defects intentionally planted in fixtures;
- Historical bugs with verified root causes;
- Independent manual reviews using consistent criteria;
- Security test cases with exploit/path evidence;
- Synthetic programs with simple verifiable semantics.

Each source has limits. Seeded defects may not represent real bugs; older benchmarks may not reflect current frameworks/versions; manual reviews can miss issues.

### 7.2. Stratified Sampling

Reviewing only easy-to-check findings biases precision estimates. Stratify samples by:

- Rule/category;
- Severity;
- Confidence;
- Module/language/framework;
- New vs. legacy findings;
- Source-only vs. interprocedural;
- Generated/reflection/framework-heavy code.

Record sampling method, sample size, review duration, and reviewer qualifications.

### 7.3. Do Not Mix Unreviewed Items into FP

A finding can have status:

| Disposition | Meaning |
| --- | --- |
| Confirmed issue | Verified TP |
| Confirmed false positive | Verified FP |
| Unresolved | Insufficient evidence |
| Accepted risk | Real issue temporarily accepted |
| Duplicate | Same cause as another finding; needs counting rule |
| Not applicable | Rule does not apply per proven scope/contract |

Precision calculations should use adjudicated records per policy. Report unresolved and duplicate counts separately; never silently drop them from reports without disclosure.

### 7.4. Evaluating Recall

To estimate recall:

1. Build a known-issues corpus independently of the analyzer being measured;
2. Ensure the corpus covers key rules/paths/frameworks;
3. Run the analyzer on the right source/config;
4. Match findings to ground-truth issues by root cause, not merely line number;
5. Review unmatched issues to confirm FN;
6. Document corpus limitations and sampling method.

Recall on a benchmark is recall **on that benchmark**, not automatically representative of the whole repository or production.

## 8. Severity, Confidence, and Evidence Are Three Distinct Dimensions

Do not use a single label to express all dimensions of a finding.

### 8.1. Severity

Severity describes how serious an issue is if valid and reachable:

- Critical/Blocker;
- High;
- Medium;
- Low;
- Informational.

Level names vary by tool/policy. Severity should reflect impact, exploitability context, and consequences, not merely ease of detection.

### 8.2. Confidence

Confidence describes how certain the analyzer is that a pattern/data path satisfies a rule. A tool may assign High/Medium/Low confidence, yet **this must not be interpreted as a statistical probability** unless the vendor defines and calibrates it that way.

### 8.3. Reviewer Confidence

Reviewers can assess evidence as:

- Verified;
- Likely true;
- Needs more context;
- Likely false positive;
- Verified false positive.

This is a human disposition and must be stored separately from the analyzer's initial confidence.

### 8.4. Example of the Three Dimensions

| Finding | Severity | Analyzer confidence | Reviewer disposition |
| --- | --- | --- | --- |
| Request input concatenated into SQL sink | High | High | Confirmed issue |
| Possible null dereference in framework code | Medium | Medium | Unresolved, needs model |
| Hard-coded test token in fixture | High per rule | High | Confirmed false positive per test scope |

A High-severity, Low-confidence finding still needs triage; a Low-severity, High-confidence finding may still warrant fixing under policy.

## 9. Finding Evidence: From Location to Data Path

A good finding helps reviewers answer:

1. Which rule detected it?
2. Where is the exact location?
3. What data/conditions led to the issue?
4. Is the path feasible under current assumptions?
5. Which models did the tool use?
6. Which parts remain unproven?

### 9.1. Components of Evidence

| Component | Purpose |
| --- | --- |
| Rule ID and rule version | Identifies semantics applied |
| Primary location | Main site of the finding |
| Related locations | Linked points such as source, propagation, sink |
| Code snippet/context | Shows reviewer the relevant expression/statement |
| Path/trace | Sequence of steps leading to the finding |
| Path conditions | Conditions that must hold along the path |
| Type/overload resolution | Confirms which API/method is actually invoked |
| Model references | Source, sink, sanitizer, ownership, nullness contracts |
| Assumptions | Assumptions made by the analyzer while reasoning |
| Limitations | Missing bodies, unknown calls, timeouts, reflection gaps |

### 9.2. Primary Location Is Not Complete Evidence

For SQL injection, the primary location may be `executeQuery(sql)`. Yet the reviewer needs to see:

- The untrusted source, e.g., request parameter;
- Concatenation or propagation steps;
- SQL sink;
- Presence or absence of sanitizers/binders;
- Conditions/path reaching the sink.

For null dereference, the primary location is the dereference; related locations may include parameter entry, null assignment, and unguarded branches.

### 9.3. Traces Should Be Short Enough to Read, Long Enough to Verify

The summary need not dump the entire call graph. It can display the relevant path:

```text
HTTP request parameter
  -> Controller.search(String query)
  -> SearchService.buildSql(String query)
  -> String concatenation
  -> Statement.executeQuery(String)
```

A technical appendix can preserve the full trace, call sites, source spans, and model IDs. If a trace is truncated, the report must explicitly note `truncated=true` or an equivalent limit indicator.

### 9.4. Path Conditions

Example:

```text
values != null
index < values.length
total < limit
current >= 0
current <= 100
```

Path conditions help reviewers check feasibility. If the tool drops conditions due to abstraction or path merging, state the precision level and assumptions.

### 9.5. Evidence Is Not Exploit Proof

A source-to-sink trace shows data can flow to a sink under the model. It does not by itself prove:

- An attacker controls the source in actual deployment;
- Authentication/authorization fails to block the request;
- The query/context is exploitable;
- Runtime configuration and database driver match the model;
- All required environmental conditions occur.

Reports should separate **static evidence**, **exploitability assessment**, and **runtime validation**. Do not label a finding "exploitable" without appropriate evidence.

## 10. Practice Example: Reporting SQL Injection

Consider two methods.

### 10.1. Risky Path

```java
final class UserSearch {
    void search(java.sql.Connection connection, String requestName)
            throws java.sql.SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + requestName + "'";
        try (java.sql.Statement statement = connection.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
```

Suppose the analyzer is configured with:

- `requestName` as untrusted source;
- String concatenation preserving taint;
- `Statement.executeQuery(String)` as SQL sink;
- No matching sanitizer/binding present.

### 10.2. Parameter-Bound Path

```java
final class SafeUserSearch {
    void search(java.sql.Connection connection, String requestName)
            throws java.sql.SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (java.sql.PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setString(1, requestName);
            statement.executeQuery();
        }
    }
}
```

In the second example, `requestName` is still untrusted data. Under an accurate JDBC model, the value is bound as a parameter and does not participate in SQL syntax construction. Do not mark the input "trusted" merely because it was bound; taint state and sink context must stay distinct.

### 10.3. Illustrative Finding Record

```yaml
finding:
  id: "F-2026-0042"
  ruleId: "JAVA.SQL.UNTRUSTED_CONCAT"
  ruleVersion: "3"
  severity: "high"
  analyzerConfidence: "high"
  message: "Untrusted data reaches a SQL text execution sink."
  primaryLocation:
    file: "src/main/java/example/UserSearch.java"
    line: 8
    column: 13
  relatedLocations:
    - kind: "source"
      file: "src/main/java/example/UserSearch.java"
      line: 2
      message: "requestName is configured as an untrusted source."
    - kind: "propagation"
      file: "src/main/java/example/UserSearch.java"
      line: 5
      message: "The value is concatenated into SQL text."
    - kind: "sink"
      file: "src/main/java/example/UserSearch.java"
      line: 8
      message: "Statement.executeQuery(String) receives the SQL text."
  pathConditions:
    - "search method is invoked"
    - "requestName reaches the concatenation"
  assumptions:
    - "JDBC Statement sink model is enabled."
    - "No context-appropriate sanitizer is applied."
  limitations:
    - "Deployment authentication/authorization was not evaluated."
  disposition: "unreviewed"
```

Line numbers and rule IDs here are examples. A real report must use source locations, model IDs, and rule versions from the actual run.

### 10.4. Evidence Review

Reviewers must verify:

1. Is `requestName` truly request-controlled, or constrained upstream by callers?
2. Do helpers/callers apply any validation or transformation?
3. Is the sink the overload taking a SQL string or a bound prepared statement?
4. Are there dynamic identifiers? If so, how are they allowlisted?
5. Does a framework wrapper alter JDBC semantics?
6. Is the finding a duplicate of a finding along another call path?

### 10.5. Disposition After Review

| Inspection outcome | Disposition |
| --- | --- |
| Request value concatenated into SQL text reaching sink | Confirmed issue |
| Input bound via `PreparedStatement` per accurate model | Potential FP if tool still reports |
| Caller validation unclear or model missing | Unresolved |
| Real vulnerability awaiting release fix | Accepted risk with waiver |
| Module failed to build so method was not analyzed | Not analyzed, not FP |

## 11. Reporting Limitations and Assumptions

Static analysis always operates on a model of the program and environment. Reports must state limitations that can affect conclusions.

### 11.1. Source and Language Limitations

- Source syntax unsupported by the parser;
- Preview features not enabled for the right release;
- Annotation processing/generated sources not executed;
- Macros/external code generation not reproduced;
- Kotlin/Groovy/Scala or other languages outside the Java analyzer's scope;
- Missing source maps or debug line information.

### 11.2. Type and Dependency Limitations

- Missing classpath/module path;
- Unresolved external symbols;
- Binary-only dependencies lacking needed models/bodies;
- Dependency versions differing between local and CI;
- Unrecognized framework annotations/contracts.

### 11.3. Control/Data Flow Limitations

- Reflection and dynamic class loading;
- Native methods/JNI;
- Unresolved dynamic dispatch targets;
- Interprocedural depth or call graph truncation;
- Path explosion and widening reducing precision;
- Bounded heap/alias analysis;
- Concurrency, thread scheduling, and asynchronous callbacks;
- External state, environment variables, and runtime configuration.

### 11.4. Execution Limitations

- Timeouts;
- Out-of-memory;
- Cancelled tasks;
- Partial module builds;
- Uninvalidated incremental caches;
- Analyzer internal errors;
- Network/dependency resolution failures.

### 11.5. Rule/Model Limitations

- Missing or overly broad source/sink/sanitizer models;
- Incomplete ownership/nullness contracts;
- Rules matching only narrow patterns;
- Rules lacking support for overloads or framework wrappers;
- Severity mapping ignoring deployment context;
- Suppressions/baselines hiding findings from summaries.

### 11.6. How to Phrase Limitations

Write:

```text
The analyzer did not resolve 12 external methods in module billing.
Findings whose paths cross those methods may be incomplete.
The report therefore does not claim full interprocedural coverage
for billing.
```

Avoid writing:

```text
No issues found in billing.
```

when the module was not completely analyzed.

## 12. False Positives, False Negatives, and Unknowns

### 12.1. False Positive

The analyzer reports an issue, yet upon review the faulty path does not apply. Examples:

- A framework contract guarantees a non-null receiver unknown to the analyzer;
- Data is bound as a SQL parameter yet the sink model is too broad;
- Resource ownership belongs to the caller yet the rule assumes the callee must close;
- Fixture code intentionally left unsafe to test the scanner.

### 12.2. False Negative

A real issue exists in ground truth yet the analyzer did not report it. Causes include:

- Source/sink unconfigured;
- Propagation through helpers/fields/aliases missed;
- Call graph missing targets;
- Rule lacks overload/framework support;
- Path lost due to abstraction;
- File/module out of scope;
- Suppression masking the finding;
- Analyzer timeout or internal failure.

### 12.3. Unknown/Unresolved Is Neither FP Nor FN

When the reviewer lacks evidence, record `unresolved`. When the analyzer failed to run or lacked coverage, record `not analyzed`/`incomplete`. Do not force every record into TP or FP.

### 12.4. Unified Disposition Table

| Status | Real issue? | Reported by analyzer? | Metric accounting |
| --- | --- | --- | --- |
| Confirmed TP | Yes | Yes | TP |
| Confirmed FP | No | Yes | FP |
| Confirmed FN | Yes | No | FN |
| Confirmed TN | No | No | TN |
| Unresolved finding | Unknown | Yes | Unadjudicated |
| Not analyzed | Unknown | No result | Coverage gap |
| Accepted risk | Yes | Usually yes | Still TP; waiver is governance disposition |
| Suppressed issue | Possibly yes | Hidden from standard report | Requires raw/suppression-aware inspection |

Accepted risk does not turn an issue into an FP. Nor does suppression prove an issue disappeared.

## 13. Comparing Two Runs

When reports track progress over time, compare on an equivalent basis.

### 13.1. Comparison Preconditions

Prefer keeping identical:

- Repository revision or explicitly bounded code changes;
- Analyzer/rule pack versions;
- Rule configuration;
- Scope manifest;
- JDK/source release/bytecode target;
- Classpath/dependency resolution;
- Suppression/baseline policy;
- Timeout/resource budgets;
- Report normalization and fingerprinting rules.

If any dimension changes, state it explicitly and isolate its effect. For example, an analyzer upgrade requires a differential run on the same commit before tracking code-fix progress.

### 13.2. New, Fixed, Unchanged, and Changed

| Group | Meaning |
| --- | --- |
| New | Finding newly appeared relative to baseline |
| Fixed | Old finding gone after the same rule/scope ran successfully |
| Unchanged | Finding persists with the same root cause |
| Changed | Location/message/severity/path changed; needs matching/review |
| Suppressed | Finding hidden by policy suppression |
| Not comparable | Run config/scope differs too much for direct comparison |

Do not mark a vanished finding as fixed if the rule was disabled, the file was excluded, or the scan was incomplete.

### 13.3. Fingerprints

Fingerprints identify the same finding across runs. Do not hash line numbers alone because formatting or inserting lines shifts locations. A fingerprint can combine:

- Rule ID/version mapping;
- Normalized repository-relative path;
- Symbol/method identity;
- Operation/sink/source identity;
- Stable semantic anchors;
- Trace structure or finding-specific data.

Fingerprint design is tool-dependent. When rule IDs or semantics change, migration mappings and review are needed to avoid merging distinct findings or treating old findings as new.

### 13.4. A Baseline Is Not a Permanent Exemption List

A baseline can help block only new findings in legacy codebases. Yet it requires:

- Pinning the baseline revision;
- Recording owners and rationale;
- Reviewing expired/unused entries;
- Never claiming baselined findings are false positives;
- Having a risk-based baseline burn-down plan;
- Comparing raw pre-suppression/pre-baseline findings when auditing.

## 14. Standardizing Evidence and Report Formats

### 14.1. Minimal Finding Record

A finding record should include:

```text
runId
findingId / fingerprint
ruleId and ruleVersion
severity and analyzerConfidence
message
primaryLocation
relatedLocations
trace / codeFlow (when available)
pathConditions and assumptions
disposition and reviewer
limitations / suppressions
```

### 14.2. SARIF Conceptually

SARIF (Static Analysis Results Interchange Format) is a standard interchange format for static analysis results. Common elements:

- `runs`: one or more analysis runs;
- `tool.driver`: tool and rule metadata;
- `results`: findings;
- `ruleId` and `level`: rule identifier and result level;
- `message`: diagnostic text;
- `locations`: primary locations;
- `relatedLocations`: related sites;
- `codeFlows`/`threadFlows`: data/control paths when supported;
- `fingerprints`: stable identifiers;
- `suppressions`: suppression metadata;
- `invocations`: run details and execution success.

The SARIF schema has many fields and version-specific rules. The snippet below is a **simplified illustration**, not for production SARIF without validating against the matching schema version:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "version": "4.2.1",
          "rules": [
            {
              "id": "JAVA.SQL.UNTRUSTED_CONCAT",
              "shortDescription": {
                "text": "Untrusted data reaches SQL text."
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA.SQL.UNTRUSTED_CONCAT",
          "level": "error",
          "message": {
            "text": "Untrusted request data reaches a SQL execution sink."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/UserSearch.java"
                },
                "region": {
                  "startLine": 8,
                  "startColumn": 13
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-fingerprint"
          }
        }
      ],
      "invocations": [
        {
          "executionSuccessful": true
        }
      ]
    }
  ]
}
```

In real reports, `executionSuccessful: true` reflects invocation semantics and does not replace checking diagnostics/coverage. A process can exit cleanly while skipping targets; keep diagnostics and scope facts separate.

### 14.3. Do Not Lose Information During Format Conversion

If an analyzer emits proprietary JSON and converts to SARIF:

- Preserve original rule IDs or provide a mapping;
- Retain related locations/code flows needed for review;
- Keep severity and confidence in appropriate fields;
- Record diagnostics/scan status;
- Never convert unknown to pass;
- Verify URI/path normalization;
- Validate output against schema and consumers.

## 15. Writing Executive Summaries with Explicit Limitations

An executive summary should answer:

1. Did the run complete?
2. Which required scope was/was not analyzed?
3. What high-risk findings are confirmed?
4. Which findings remain unresolved/accepted risk?
5. Which limitations weaken conclusions?
6. What are the next actions, owners, and due dates?

### 15.1. Good Summary Example

```text
Run status: PARTIAL

Scope: 18 of 20 required modules analyzed successfully (90%).
Findings: 3 confirmed high-impact issues, 12 medium findings,
          7 confirmed false positives, 4 unresolved findings.
Diagnostics: 2 modules failed dependency resolution; one module
             has not been analyzed.

Conclusion:
The report confirms three issues in the analyzed scope.
It does not establish that the repository is free of similar issues
because two required modules were not analyzed.

Next actions:
1. Restore dependency resolution for billing and rerun.
2. Review the four unresolved findings.
3. Fix or formally accept the three confirmed high-impact issues.
```

### 15.2. Misleading Summary Example

```text
Security scan passed.
Only 3 high findings remain.
All other code is clean.
```

This summary omits scope, diagnostics, ground truth, suppressions, and module status. If the run was partial, claiming "all other code is clean" is unfounded.

## 16. Reporting Limitations by Impact Level

Not all limitations carry equal weight. You can rate them:

| Level | Example | How to report |
| --- | --- | --- |
| Critical gap | Module handling authentication/payment was not analyzed | No conclusions may be drawn for that area |
| High | Missing model on primary source-to-sink path | Findings crossing that API may be missed |
| Medium | Reflection targets incompletely resolved | Dynamic call paths remain unproven |
| Low | Source line mapping lacks debug info | Finding may still be valid yet location is imprecise |
| Informational | Certain test/generated files excluded per policy | State scope exclusion and rationale |

Impact ratings should reflect business/security context. A missing dependency in a rarely used module may matter less than a missing model at an authentication boundary.

### 16.1. Limitation Register

Each limitation should include:

- ID;
- Affected modules/files/rules;
- Root cause;
- Potential impact on findings/coverage;
- Mitigation;
- Owner;
- Target date;
- Status;
- Approval if accepted.

### 16.2. Limitations Are Not Generic Disclaimers

Do not merely write "static analysis has limitations". Be specific:

- Tool does not analyze JNI bodies;
- Reflection target resolution is limited to the configured classpath;
- 4 methods timed out in module X;
- Rule pack does not yet model API Y;
- Source level 21 preview features are unsupported.

Specific limitations are actionable; generic disclaimers do not help readers interpret results.

## 17. Report Template for an Analysis Run

The template below is vendor-neutral. Organizations can render it as Markdown, HTML, JSON, SARIF appendices, or dashboards while preserving key fields.

### 17.1. Report Template

```markdown
# Static Analysis Report

## 1. Run identity
- Run ID:
- Project/repository:
- Commit SHA:
- Branch/PR:
- Working tree:
- Started/completed:
- Analyzer/version:
- Rule pack/profile:
- JDK/compiler/source release:
- Target bytecode:
- Build tool:
- Configuration digest:
- Suppression/baseline digest:

## 2. Scope and execution
- Required modules:
- Included modules:
- Excluded modules and reasons:
- Files/classes/methods expected:
- Files/classes/methods analyzed:
- Generated code policy:
- Run status: COMPLETE / COMPLETE_WITH_LIMITATIONS / PARTIAL / FAILED
- Timeouts:
- Build/parser/type-resolution diagnostics:
- Unsupported language/bytecode:

## 3. Results
- Findings by rule:
- Findings by severity:
- New / fixed / unchanged / changed:
- Confirmed TP:
- Confirmed FP:
- FN in evaluated corpus:
- Unresolved:
- Accepted risks:
- Suppressed:

## 4. Metrics
- Coverage definitions and denominators:
- Module/file/class/method coverage:
- Precision and evaluation sample:
- Recall and ground-truth corpus:
- F1:
- Performance and memory:

## 5. Evidence
- Finding ID/fingerprint:
- Rule ID/version:
- Primary and related locations:
- Trace/code flow:
- Path conditions:
- Type/API/model references:
- Assumptions:
- Reviewer disposition:

## 6. Limitations and gaps
- Gap ID:
- Affected scope/rules:
- Root cause:
- Impact on conclusions:
- Mitigation:
- Owner/due date:

## 7. Conclusion and actions
- What the run establishes:
- What the run does not establish:
- Required follow-up:
- Owners and due dates:
- Approval/waiver references:

## 8. Artifacts
- Raw report:
- SARIF:
- Build/test logs:
- Scope manifest:
- Tool/config manifest:
- Evidence attachments:
```

### 17.2. Filling the Template with an Example

Suppose a run analyzed 18/20 modules and reported 15 findings, of which 3 high-impact findings are confirmed, 7 are verified FP, and 4 are unresolved. Two modules failed analysis due to dependency resolution.

The report must state:

- Status is `PARTIAL`;
- Module coverage is 90% against denominator 20;
- The two failed modules and specific diagnostics;
- Precision is computed only over adjudicated findings under the stated sample/method;
- Recall is reported only if an independent ground-truth corpus exists;
- Conclusions apply solely to the analyzed scope;
- Next actions are restoring dependency resolution, reviewing unresolved items, and fixing/waiving real issues.

Do not report "15 issues found" when 7 are verified FPs and 4 are unadjudicated. Separate raw findings from dispositions.

## 18. End-to-End Reporting Workflow

```mermaid
flowchart TD
    A["Freeze source, tool and config identity"] --> B["Define required scope and denominators"]
    B --> C["Run analyzer and collect raw outputs"]
    C --> D["Collect diagnostics and scan status"]
    D --> E["Compute coverage and result counts"]
    E --> F["Attach locations, traces and assumptions"]
    F --> G["Review/adjudicate sampled findings"]
    G --> H["Measure precision/recall only with ground truth"]
    H --> I["Record limitations, gaps and waivers"]
    I --> J["Write conclusion and actions"]
    J --> K["Archive report and reproducibility artifacts"]
```

### 18.1. Before Running

1. Freeze commit/source tree;
2. Freeze toolchain, rule profile, and suppression policy;
3. Freeze required scope and expected denominators;
4. Verify dependencies/classpath;
5. Set timeout/resource budgets;
6. Record run ID and artifact destination.

### 18.2. During the Run

Collect:

- Raw findings;
- Build/parser/type diagnostics;
- Per-module completion status;
- Timeouts, OOMs, and cancelled tasks;
- Rule execution status if provided by the tool;
- Performance/resource metrics;
- Exact command, config, and environment identity.

### 18.3. After the Run

1. Determine run status from required scope and diagnostics;
2. Compute coverage against frozen denominators;
3. Normalize/fingerprint findings;
4. Attach evidence and model references;
5. Review/adjudicate findings per sampling policy;
6. Compute precision/recall only when ground truth suffices;
7. Record limitations and bounded conclusions;
8. Archive raw artifacts, reports, and approval records.

## 19. Reviewing Evidence Quality

You can use the rubric below to check a finding before using it to drive decisions.

| Evidence level | Characteristics | How to use |
| --- | --- | --- |
| **E0 — Message only** | Rule/message only, no reliable location | Needs investigation; do not use as proof |
| **E1 — Location** | Primary location and source context | Locates site yet does not explain failure path |
| **E2 — Semantic context** | Type/overload, related locations, and assumptions | Allows reviewing rule applicability |
| **E3 — Trace** | Checkable source/propagation/sink or path conditions | Stronger static evidence; still requires feasibility review |
| **E4 — Independently validated** | Independently reviewed trace, test/reproducer, or supporting runtime evidence | Strong grounds for concrete disposition |

This is an illustrative internal rubric, not a SARIF standard or universal scale across all analyzers.

### 19.1. Evidence Checklist for SQL Taint

- Does the source match the trust boundary?
- Does propagation preserve the right value/alias?
- Does the sanitizer/binder match the context?
- Does the sink match the right overload/type owner?
- Were dynamic dispatch/helper paths resolved?
- Are path conditions feasible?
- Do missing models/unknown calls affect the path?
- Is there duplication or trace truncation?

### 19.2. Evidence Checklist for Nullness

- Which variable/receiver can be null?
- Which latest definition can reach the dereference?
- Does a guard dominate the use site?
- Is branch correlation preserved?
- Are method contracts/annotations/framework guarantees modeled?
- Can fields/aliases be mutated by other calls?
- Can exception paths or concurrency alter state?

### 19.3. Evidence Checklist for Resource Leaks

- Who allocates the resource?
- Who owns closing responsibility?
- Is the resource transferred to a caller/field?
- Do all normal/exceptional paths close it?
- Can `close` throw an exception?
- Can the resource be double-closed or used after close?
- Does a framework/container manage lifecycle?

## 20. Presenting Metrics Without Misleading Readers

### 20.1. Report Both Numerator and Denominator

Instead of:

```text
Module coverage: 90%
```

write:

```text
Module coverage: 18 / 20 required modules (90%)
Not analyzed: billing-api, legacy-reporting
Reasons: dependency resolution failed in both modules
```

### 20.2. Report Sample Size and Confidence Intervals When Appropriate

If precision is estimated via sample review, state:

- Sampling frame;
- Sampling method;
- Sample size;
- TP/FP/unresolved counts;
- Confidence interval if supported by the sampling design;
- Reviewer/methodology.

Do not present 95% precision from 20 convenience-sampled findings as if it represents every rule and module with certainty.

### 20.3. Break Down Metrics by Rule/Category

An aggregate precision can hide:

- High precision on SQL taint rules;
- High FP rate on nullness rules;
- Missing models on resource ownership rules;
- Critical security rules lacking ground-truth evaluation.

Report per-rule/per-category when samples suffice. If samples are small, state "insufficient sample" instead of ranking overconfidently.

### 20.4. Do Not Compare Raw Finding Counts When Rules/Configs Differ

Finding counts can change because:

- New rules were enabled;
- Severity mapping changed;
- Finding deduplication changed;
- Fingerprinting algorithm changed;
- Suppressions/baselines differed;
- Scope or parser support changed.

In such cases, comparison requires normalization/migration mapping or marking `not comparable`.

## 21. Integrating Reports into Build and CI

### 21.1. Artifacts Must Bind to Commits

Every report should carry:

- Commit SHA;
- Run ID;
- Analyzer/rule versions;
- Scope/config digests;
- Timestamp;
- Artifact checksum if available;
- Execution status.

This identifies which PR commit produced which report and prevents using stale artifacts.

### 21.2. Quality Gates Must Check Scan Health

A gate can evaluate:

1. Were required targets fully analyzed?
2. Were there parser/type errors beyond policy limits?
3. Were there timeouts/OOMs/failed modules?
4. Were mandatory rules enabled and executed?
5. Are there new findings exceeding policy?
6. Are waivers/suppressions valid and properly scoped?

Do not pass a gate merely because finding count equals zero.

### 21.3. Distinguishing Exit Code from Scan Status

Process exit code 0 may mean only that the task finished per plugin convention. It does not guarantee:

- Every module was scanned;
- No targets were skipped;
- Every required rule executed;
- No warnings/diagnostics occurred;
- No suppressions hid findings.

Read machine-readable reports, diagnostics, and plugin semantics together.

### 21.4. Storing Reports Under Policy

Artifacts may contain source snippets, paths, and security details. Define:

- Who can read them;
- Retention duration;
- Whether public/private PR policies differ;
- Whether snippets must be redacted;
- Whether raw reports are retained longer than dashboard summaries;
- Separate retention for waiver/reviewer records.

## 22. Common Reporting Mistakes

| Mistake | Why it misleads | Fix |
| --- | --- | --- |
| Reporting "0 issues" on a partial scan | Required scope was not fully analyzed | Report `PARTIAL` and module gaps |
| Reporting coverage percentage only | Lacks denominator | Report numerator, denominator, and exclusions |
| Computing recall from reviewed findings | FN is unknown | Use an independent ground-truth corpus |
| Treating unresolved as FP | Inconclusive | Keep unresolved status |
| Treating accepted risk as FP | Real issue still exists | Keep TP and record waiver |
| Omitting tool/config versions | Not reproducible | Run manifest and config digest |
| Keeping summary only, discarding raw reports | Loses evidence and diagnostics | Archive raw artifacts with access control |
| Saving primary location only | Failure path invisible | Related locations/code flow |
| Using severity as confidence | Mixes impact with certainty | Report two separate fields |
| Treating trace as exploit proof | Static path does not prove runtime exploitability | Record assumptions and validation separately |
| Line-number-only fingerprints | Formatting breaks identity | Semantic anchors/mapping |
| Calling a vanished finding fixed | Could be rule/scope/suppression change | Compare run identity and scan health |
| Omitting specific limitations | Readers over-generalize | Module/rule limitation register |
| Leaking secrets in reports | Data exposure risk | Redaction and access controls |

### 22.1. Warnings When Dashboards Turn Green

A green dashboard may signify only that no finding crossed a threshold or the job exited 0. Before interpreting it as "safe", check:

- Scan status;
- Required scope;
- Diagnostics;
- Rule/profile versions;
- Suppression/waiver counts;
- Coverage gaps;
- Run freshness and commit identity.

## 23. Practice Exercises with Answers

### Exercise 1. Empty Report with Timeouts

The analyzer reports zero findings, yet 3 modules timed out.

**Question:** Can the result be recorded as "clean"?

**Answer:** No. The run must be `partial` or `complete with limitations` per policy; list the 3 modules and timeouts. Do not conclude those modules are issue-free.

### Exercise 2. 90% Coverage

18 of 20 required modules succeeded.

**Question:** What else must be recorded besides 90%?

**Answer:** Numerator/denominator, the two incomplete modules, causes, affected rules/scope, and next actions. If the denominator changed between runs, state it explicitly.

### Exercise 3. Precision from 60 TP and 20 FP

**Question:** What is the precision?

**Answer:** `60/(60+20) = 75%`. This is precision only over the adjudicated findings set, provided sampling and review methodology are stated.

### Exercise 4. Recall Without Ground Truth

A team reviews 100 findings, 80 TP and 20 FP, without inspecting other code paths.

**Question:** Can recall be reported as 80%?

**Answer:** No. 80% is precision. Recall requires knowing FN across an independent ground-truth set.

### Exercise 5. F1

Precision is 75%, recall is 80%.

**Question:** Approximately what is F1?

**Answer:** `2 × 0.75 × 0.80 / (0.75 + 0.80) ≈ 77.4%`.

### Exercise 6. FP Share and FPR

Given `TP=60`, `FP=20`, `TN=120`.

**Question:** How do FP share and statistical FPR differ?

**Answer:** FP share = `20/(60+20)=25%`; statistical FPR = `20/(20+120)≈14.3%`. Both formula and denominator must be stated.

### Exercise 7. Unresolved Finding

A reviewer cannot determine whether a framework guarantees a parameter is non-null.

**Question:** Should it be marked FP to reduce noise?

**Answer:** No. Record unresolved, supply framework contract/model or ask the owner to verify. Mark FP only with evidence proving the rule does not apply.

### Exercise 8. Accepted Risk

A confirmed SQL injection cannot be fixed before release.

**Question:** When computing precision, is this issue FP or TP?

**Answer:** TP. Accepted risk is a governance disposition for a real issue and does not change ground truth.

### Exercise 9. Suppressed Finding

A finding vanishes from the dashboard after adding a suppression.

**Question:** Can it be reported as fixed?

**Answer:** No. Record suppressed and retain raw/suppression-aware reports. Report fixed only after the same rule/scope runs successfully and the issue is gone.

### Exercise 10. Finding Vanishes After Module Exclusion

A module with 10 findings is excluded from scope, and the dashboard drops by 10.

**Question:** Were 10 findings fixed?

**Answer:** No. They were not analyzed in the new run. Mark not comparable or not analyzed per mapping; do not mark fixed.

### Exercise 11. Severity and Confidence

A finding has High severity and Low analyzer confidence.

**Question:** Is this contradictory?

**Answer:** No. Severity describes impact if valid; confidence describes analyzer certainty. Triage using both instead of collapsing into an arbitrary single score.

### Exercise 12. Truncated Trace

The tool displays only the first 5 steps of a call path due to report limits.

**Question:** What must the report record?

**Answer:** Note trace truncated, step count/limit if known, and store raw artifacts or full traces in an accessible location. Do not present 5 steps as the complete data path.

### Exercise 13. Missing Classpath

The analyzer failed to resolve 12 external methods in module `billing`.

**Question:** What is the appropriate conclusion?

**Answer:** Findings whose paths traverse those methods may be incomplete. Record affected scope and diagnostics, and do not claim full interprocedural coverage for `billing`.

### Exercise 14. SARIF Execution Success

SARIF contains `executionSuccessful=true` yet one target was skipped.

**Question:** Can diagnostics be ignored because the invocation succeeded?

**Answer:** No. Invocation success does not prove all targets were scanned. Record diagnostics, skipped targets, and scope facts separately.

### Exercise 15. Fingerprint After Formatting

After running a formatter, a finding in the same method shifts from line 80 to line 96.

**Question:** Should it be treated as a new finding?

**Answer:** Do not rely on line numbers alone. Use semantic fingerprints/matching by rule, path, method, and operation; verify the new location. If evidence is insufficient, mark changed/needs review.

### Exercise 16. Recall on a Benchmark

The analyzer detects 90 of 100 seeded defects in a benchmark.

**Question:** Can production recall be claimed as 90%?

**Answer:** No. You may report 90% recall on the benchmark alongside its methodology. Do not automatically extrapolate to production codebases.

### Exercise 17. Generated Code Exclusion

A generated mapper is excluded from source findings yet still needed for dataflow.

**Question:** How should the report describe the policy?

**Answer:** State clearly that generated code is excluded from one category of reporting while retained as analysis context if supported. If excluded from dataflow too, document the coverage gap and source-to-sink impact.

### Exercise 18. Biased Precision Sample

The team reviews only High-severity findings for quick prioritization.

**Question:** Is overall precision representative?

**Answer:** Not necessarily. The sample is skewed toward High severity. State the sampling frame/method and report precision for the High group; estimating overall precision requires proper sampling design.

### Exercise 19. Comparing Analyzer Versions

Run B upgrades the rule pack and adds 10 rules; finding count rises 15%.

**Question:** Can you conclude code quality dropped?

**Answer:** Not directly. Run differentially on the same commit, analyze rule additions/semantic changes, keep scope/config comparable, and classify new findings.

### Exercise 20. Writing a Bounded Conclusion

18/20 modules completed; 3 SQL issues confirmed; 4 findings unreviewed; 2 modules missing dependencies.

**Question:** What is an accurate conclusion?

**Answer:** "The analysis run succeeded on 18/20 required modules (90%). Three SQL issues were confirmed within the analyzed scope; four findings remain unresolved. Two modules were not analyzed due to dependency resolution failures. Therefore, the report confirms the stated issues yet does not prove the entire repository is free of similar issues. Restore dependencies and rerun those two modules."

## 24. Pre-Release Report Checklist

1. **Run identity:** Commit SHA, working tree state, run ID, and timestamp present?
2. **Toolchain:** Analyzer/rule pack, JDK, compiler, source/target levels, and build versions present?
3. **Configuration:** Profile/config/suppression digests and enabled/disabled rules present?
4. **Scope:** Required/included/excluded targets and reasons present?
5. **Completion:** Status complete/partial/failed, timeouts, and diagnostics present?
6. **Coverage:** Numerators, denominators, exclusions, and multi-dimensional coverage present?
7. **Findings:** Rule ID, severity, confidence, locations, and fingerprints present?
8. **Evidence:** Related locations, traces, path conditions, models, and assumptions present?
9. **Disposition:** TP/FP/FN/TN used only when adjudicated; unresolved/accepted/not analyzed separated?
10. **Metrics:** Precision/recall/F1 backed by ground truth, sampling method, and denominators?
11. **Limitations:** Missing classpath, reflection, native, timeout, unsupported syntax/models recorded?
12. **Comparison:** Baseline and current run have comparable scope/config?
13. **Suppressions:** Raw counts, scope, owner, expiry, and approval present?
14. **SARIF/report schema:** Output validated without dropping diagnostics/evidence?
15. **Security/privacy:** Secrets and personal data redacted; access/retention appropriate?
16. **Conclusion:** Distinguishes what the report establishes from what remains unproven?
17. **Actions:** Every major gap/finding has an owner and due date?
18. **Artifacts:** Raw reports, logs, manifests, and checksums archived?

## 25. Summary

1. A static analysis report is a record of **source, toolchain, configuration, scope, execution status, results, evidence, and limitations**.
2. Findings, diagnostics, and coverage gaps must be kept as distinct record types.
3. Coverage requires explicit denominators and does not prove every path was analyzed.
4. Precision measures the fraction of real issues among reported findings; recall requires an independent ground-truth issue set to know false negatives.
5. Severity, analyzer confidence, and reviewer disposition are three distinct dimensions.
6. Evidence should include primary/related locations, traces, path conditions, type/overload resolution, models, and assumptions.
7. A static trace does not by itself prove exploitability; runtime validation and deployment context are separate evidence.
8. False positive, false negative, unresolved, accepted risk, suppressed, and not analyzed must never be conflated.
9. Comparing runs requires identical scope/config or explained mappings; vanished findings are not automatically fixed.
10. A good report clearly states **what was proved, what was not analyzed, and who must do what next**.

**Conclusion:** Reporting limitations, accuracy, and evidence turns analyzer output into actionable decision-making data. When reports preserve provenance, denominators, diagnostics, traces, and review statuses, teams can evaluate findings on solid grounds, avoid overstating precision/recall, spot unanalyzed regions, and prioritize risk remediation. An analysis run is trustworthy only when both its results and its limits are presented honestly.
