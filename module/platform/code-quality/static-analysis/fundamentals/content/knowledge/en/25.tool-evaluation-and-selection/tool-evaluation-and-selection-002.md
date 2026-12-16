# Precision, Recall, and What Useful Alert Rate Means

## 1. A Tool Reporting Many Warnings Is Not Necessarily Effective

A Java static analyzer can produce thousands of warnings in a single scan. A large number alone does not indicate whether a tool is good or bad: it might be catching many real defects, or most warnings might be irrelevant, duplicated, or non-actionable. Conversely, a tool reporting only a handful of warnings may look "clean" yet silently miss numerous real bugs.

Evaluating a tool requires answering at least two questions:

- **Precision (accuracy of reported alerts):** among the warnings the tool emits, how many are actually correct under the evaluation criteria?
- **Recall (detection coverage):** among the real issues within the evaluation scope, how many does the tool detect?

These two metrics capture distinct aspects. Low precision wastes team time triaging false positives; low recall leaves real defects undetected. Looking only at warning counts, total findings, or percent "fixed" reveals neither dimension.

The lesson **Precision, Recall, and What Useful Alert Rate Means** belongs to the **Tool Evaluation and Selection** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It uses Java and static analysis examples to explain confusion matrices, precision/recall, base rate, F1, useful alert rate, coverage, severity, ground truth, evaluations on fixtures and real repositories, and applying results to tool selection for IDE, build, and CI.

After this lesson, you will be able to:

- Distinguish true positive, false positive, false negative, and true negative.
- Calculate precision, recall, specificity, F1, and useful alert rate.
- Explain why a low base rate can make most warnings false positives even when a tool appears "accurate."
- Interpret metrics in light of scope, rule sets, severity, duplicate findings, and incomplete states.
- Design reliable labeled evaluation datasets and avoid triage bias.
- Compare tools using detection capability, remediation/triage cost, and risk of missed defects.

> **Scope of interpretation:** Precision and recall are always computed relative to a **specific definition of positive, dataset, scope, rule set, version, and point in time**. No single precision/recall figure applies universally across languages, projects, or bug classes.

## 2. Define Positive and Negative Before Computing Metrics

Precision and recall are meaningless until "positive" is defined. For a SQL injection rule, a positive might be **an untrusted data flow reaching a SQL sink without context-appropriate protection**. For a `String` identity comparison rule, a positive might simply be **an `==` expression between two `String` operands**, even without proving a runtime bug.

This distinction matters: a warning can be valid under a **pattern rule** without necessarily being a security vulnerability. Therefore, before assigning TP/FP labels, document the **oracle** against which the rule is evaluated.

### 2.1. The Four Fundamental Cases

| Ground Truth Reality | Tool Reports Positive | Tool Does Not Report Positive |
| --- | --- | --- |
| **Actual positive** | True Positive (TP) | False Negative (FN) |
| **Actual negative** | False Positive (FP) | True Negative (TN) |

- **TP:** the tool reports a valid issue under the defined criteria.
- **FP:** the tool reports an issue that does not exist under the defined criteria.
- **FN:** a real issue exists, but the tool fails to detect it.
- **TN:** the tool does not report an issue, and ground truth confirms no issue under the criteria for the evaluated unit.

Do not treat "not useful alert" as an automatic synonym for FP. A warning can be a **TP that is not immediately actionable** due to missing ownership, belonging to code the team does not maintain, or duplicating another issue. Conversely, an FP can still be valuable for improving models or rule tests.

### 2.2. Simple Example with Null Dereference

Suppose a fixture suite contains 100 independently reviewed methods:

- 20 methods have a feasible path causing a null dereference.
- 80 methods have no defect path under the fixture assumptions.
- The analyzer flags 15 of the 20 buggy methods.
- The analyzer also falsely flags 10 safe methods.

Then:

| Outcome | Count |
| --- | ---: |
| TP | 15 |
| FN | 5 |
| FP | 10 |
| TN | 70 |
| Total actual positives | 20 |
| Total actual negatives | 80 |

Precision is `15/(15+10)=60%`. Recall is `15/(15+5)=75%`. The tool catches 3/4 of real bugs, yet out of every 4 warnings only about 2.4 are true according to the oracle.

### 2.3. The Unit of Counting Can Change Results

A report might contain:

- 1 finding for a source-to-sink path.
- 3 findings at three different sinks in the same method.
- 10 findings pointing to a single root cause copied across modules.
- 1 issue after server-side deduplication.

If Tool A counts by **path** while Tool B counts by **root cause**, precision and recall cannot be directly compared until the counting unit is normalized. Decide whether to measure by **finding, sink, method, vulnerability instance, root cause, or file**, and apply the exact same rule to every tool.

## 3. Confusion Matrix: The Foundational Table for Metrics

A confusion matrix summarizes predictions against ground truth:

| | Ground truth positive | Ground truth negative |
| --- | ---: | ---: |
| **Predicted positive** | TP | FP |
| **Predicted negative** | FN | TN |

Example: a SAST tool runs on a test suite with 40 positive cases and 160 negative cases:

| | Actual defect | No actual defect | Total predicted |
| --- | ---: | ---: | ---: |
| Alert reported | 32 TP | 24 FP | 56 |
| No alert reported | 8 FN | 136 TN | 144 |
| Total ground truth | 40 | 160 | 200 |

Multiple metrics can be computed from this table. Each answers a different question; never pick a single metric to represent every aspect of quality.

### 3.1. Precision

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

Precision answers: **among all emitted alerts, what fraction are correct?**

From the table above:

\[
\frac{32}{32+24}=\frac{32}{56}\approx57.1\%
\]

High precision generally reduces the cost of reviewing false alerts. However, high precision can be achieved by setting overly strict thresholds or enabling only trivial rules, which lowers recall.

### 3.2. Recall (Sensitivity)

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

Recall answers: **among all real issues, what fraction were detected?**

From the table above:

\[
\frac{32}{32+8}=\frac{32}{40}=80\%
\]

High recall is vital for security flaws or high-impact defects. Yet high recall accompanied by massive FPs can cause developers to ignore alerts, reducing real-world effectiveness.

### 3.3. Specificity and False Positive Rate

\[
\text{Specificity}=\frac{TN}{TN+FP}
\]

\[
\text{FPR}=\frac{FP}{FP+TN}=1-\text{Specificity}
\]

Specificity measures the proportion of true negatives kept negative. FPR measures the proportion of true negatives falsely flagged. From the table above:

\[
\text{Specificity}=\frac{136}{160}=85\%,\qquad
\text{FPR}=\frac{24}{160}=15\%
\]

### 3.4. Negative Predictive Value

\[
\text{NPV}=\frac{TN}{TN+FN}
\]

NPV answers: **among cases the tool did not flag, what fraction are genuinely negative?** This is not recall. High NPV does not prove high recall, especially when true positives are rare.

### 3.5. Accuracy

\[
\text{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}
\]

Accuracy measures the fraction of correct predictions across all units. It is easily misleading on imbalanced data. If only 1% of methods contain bugs, a classifier that always predicts "no bug" achieves 99% accuracy with 0% recall. Therefore, **accuracy does not replace precision and recall** in static analysis evaluation.

## 4. What Is Useful Alert Rate?

In practice, development teams ask: "Out of 100 alerts, how many are worth an engineer's effort to act on?" This is close to precision, yet **useful** often encompasses more than technical correctness.

An alert may be:

1. **True and actionable:** clear location, root cause, and remediation path.
2. **True but hard to act on:** missing call path, unclear input, or environment-dependent.
3. **True but duplicate:** multiple findings describing the same root cause.
4. **True but outside ownership:** belongs to vendor/generated code the team cannot directly edit.
5. **False under the oracle:** false positive.
6. **Undetermined:** incomplete/unknown due to unresolved targets or timeouts.

Therefore, two separate metrics can be tracked:

- **Technical precision:** proportion of findings true under the rule definition.
- **Actionable/useful rate:** proportion of findings the recipient can understand, verify, and act on appropriately per policy.

### 4.1. Explicit Formula for Useful Rate

\[
\text{Useful Rate}=
\frac{\text{Findings confirmed and actionable}}
{\text{Total findings presented to reviewers}}
\]

For example, given 100 findings: 62 TP, of which 50 are immediately actionable; 20 other TPs needing further investigation; and 18 FP. Technical precision is 82/100 if 82 are confirmed true; actionable rate is 50/100. The two numbers measure different things.

If an organization chooses to include only **actionable TPs** in the numerator, name the metric clearly—such as `Actionable Precision`—and document the labeling rules. Never silently alter definitions across evaluations just to make a dashboard look better.

### 4.2. Why "Useful Alert" Is Not a Simple Ground Truth

Usefulness depends on:

- Whether the reviewer has sufficient context.
- Whether the alert provides clear call paths/sources/sinks and fix guidance.
- Whether the issue falls within the team's ownership and scope.
- Issue severity and deadlines.
- Whether it is an isolated finding or grouped with another issue.

Thus, useful rate requires a consistent **triage rubric**. Otherwise, two reviewers may score the same finding differently based solely on experience or role.

### 4.3. Separating "Correct," "Useful," and "Priority"

| Question | Appropriate Metric/Label |
| --- | --- |
| Does the rule detect the property accurately? | TP/FP, precision |
| Does the rule miss real bugs? | FN, recall |
| Does the alert contain enough evidence to fix? | Actionable / diagnostic quality |
| Does it require immediate action? | Severity, exploitability, business risk, priority |
| Is it a new issue? | Baseline/diff classification |
| Does it share a root cause? | Deduplication/root-cause grouping |

A true low-severity alert can be useful for maintainability; a true, exploitable security alert may require top priority. **Usefulness does not equal severity**, and **severity does not prove TP**.

## 5. Base Rate: Why Precision Depends on Real-World Defect Prevalence

Base rate (prevalence) is the proportion of actual positives in the evaluated set:

\[
\text{Prevalence}=\frac{TP+FN}{N}
\]

Precision depends not only on sensitivity/recall and FPR, but also on prevalence. Formula:

\[
\text{Precision}=
\frac{\text{Recall}\times\text{Prevalence}}
{\text{Recall}\times\text{Prevalence}+
\text{FPR}\times(1-\text{Prevalence})}
\]

### 5.1. Example When Real Bugs Are Very Rare

Suppose a rule runs across 10,000 Java methods:

- 1% of methods actually contain the bug: 100 positives.
- Recall = 90%: detects 90 TPs, misses 10 FNs.
- FPR = 5% across 9,900 negatives: falsely flags 495 FPs.

Then:

\[
\text{Precision}=\frac{90}{90+495}\approx15.4\%
\]

Even with 90% recall and only 5% FPR, **most alerts are still false** because true bugs are far rarer than safe code. This explains why a benchmark with a high positive ratio does not automatically reflect production experience.

### 5.2. Same Analyzer, Same Recall/FPR, Different Precision

| Prevalence | Recall | FPR | Approximate Precision |
| ---: | ---: | ---: | ---: |
| 50% | 90% | 5% | 94.7% |
| 10% | 90% | 5% | 66.7% |
| 1% | 90% | 5% | 15.4% |
| 0.1% | 90% | 5% | 1.8% |

Nothing in the analyzer changes across this table; only the base rate changes. Consequently, precision on a balanced positive/negative benchmark can be dramatically higher than in a real repository.

### 5.3. Implications for Tool Selection

- Evaluating on **balanced fixtures** is useful for measuring rule capabilities, but must be paired with **realistic prevalence** assessments.
- Never extrapolate production precision directly from a benchmark if data distributions differ.
- When a rule runs across millions of methods, even a tiny FPR can generate huge volumes of findings.
- Examine actual positive rates by **rule, severity, module, and project type**, not a single global rate.

## 6. F1 and Composite Metrics

F1 is the harmonic mean of precision and recall:

\[
F_1=2\times\frac{Precision\times Recall}{Precision+Recall}
\]

F1 is high when both precision and recall are high; if either side is low, F1 drops sharply.

Using the confusion matrix example from Section 3:

\[
F_1=2\times\frac{0.571\times0.8}{0.571+0.8}
\approx66.7\%
\]

### 6.1. When Is F1 Useful?

F1 helps compare single configurations when balancing precision and recall, and when **false positives and false negatives are treated with equal weight**. In security analysis, however, missing a critical SQL injection may carry a far higher cost than reviewing one false alarm. F1 does not directly represent that cost asymmetry.

### 6.2. F-beta When Recall or Precision Should Be Prioritized

\[
F_\beta=(1+\beta^2)\times
\frac{Precision\times Recall}{\beta^2\times Precision+Recall}
\]

- \(\beta>1\): emphasizes recall.
- \(\beta<1\): emphasizes precision.
- \(\beta=1\): reduces to F1.

For example, F2 is often used when prioritizing recall over precision. However, choosing beta must stem from **goals and error costs**, not merely because one metric looks higher.

### 6.3. F1 Does Not Directly Account for TN

F1 uses only TP, FP, and FN. In many static analysis tasks, TN is huge and hard to define because reviewers cannot inspect every unflagged expression/method. F1 can be useful, but it does not replace measuring **specificity, FPR, coverage, unresolved targets, and completeness** where those data matter.

### 6.4. Micro- and Macro-Averaged Metrics

When evaluating multiple rules:

- **Micro-average:** sum TP/FP/FN across all rules, then compute metrics. Rules with many findings dominate the result.
- **Macro-average:** compute metrics per rule, then average them. Each rule gets equal weight, even those with few findings.

For example, a SQL injection rule has 500 findings and a path traversal rule has 5 findings. Micro-averaging almost entirely reflects SQL injection; macro-averaging weights path traversal equally. Disclose the aggregation method and always retain a **per-rule metric breakdown** so weak rules are not hidden.

## 7. Thresholds and the Precision–Recall Trade-Off

Many tools expose confidence scores, severities, rule thresholds, or analysis depths. Adjusting thresholds changes both finding volume and TP/FP/FN proportions.

### 7.1. Lowering Thresholds Typically Increases Findings, Not Necessarily Useful Recall

Suppose a rule assigns scores to candidates:

| Candidate | Ground Truth | Score |
| --- | --- | ---: |
| A | Positive | 0.98 |
| B | Positive | 0.91 |
| C | Negative | 0.88 |
| D | Positive | 0.76 |
| E | Negative | 0.71 |
| F | Negative | 0.42 |

At threshold 0.90, the tool flags A and B: TP=2, FP=0, FN=1, precision=100%, recall=66.7%. Lowering the threshold to 0.70 flags A, B, C, D, E: TP=3, FP=2, FN=0, precision=60%, recall=100%.

In this example, lowering the threshold raises recall at the expense of precision. This trade-off is common; actual behavior depends on score calibration and data distribution.

### 7.2. ROC and Precision–Recall Curves

An ROC curve plots True Positive Rate (recall) against False Positive Rate across thresholds. A Precision–Recall (PR) curve plots precision against recall. When positives are rare, the PR curve usually reveals positive prediction quality in security alerting much more clearly.

**Never compare AUC in isolation from base rate and use case.** ROC-AUC can look impressive on imbalanced data even when absolute false positive counts remain huge; PR-AUC depends on prevalence and the evaluation set.

### 7.3. Choosing Thresholds by Triage Budget

A team may set a cap: each pull request can review at most 10 new alerts. A threshold is chosen to fit that budget, but you must check:

- Do alerts pushed below the threshold contain severe bugs?
- Does recall on individual security rules still meet minimum targets?
- Does the budget allow one large module or noisy rule group to consume all slots?
- Do hidden findings remain in raw reports for scheduled triage?

Do not lower severity or raise thresholds solely to hit a desired alert count if doing so hides high-risk bugs. **Reviewer budget is an operational constraint; it does not alter ground truth.**

### 7.4. Confidence Scores Are Not True Probabilities Without Calibration

A tool displaying `confidence=0.9` does not automatically mean 90% of findings will be confirmed true. To interpret a score as a probability, it must be **calibrated** on representative data: among findings scored near 0.9, the actual positive rate should approach that level under the evaluation definition. Otherwise, treat the score strictly as an **internal ranking order**, not a probability.

## 8. Precision and Recall by Rule Type

An aggregate figure can hide one stellar rule alongside a virtually non-functional rule. For Java static analysis, break down metrics at least by **rule ID, category, severity, language construct, and module**.

### 8.1. Per-Rule Metric Example

| Rule | TP | FP | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Null dereference | 90 | 10 | 10 | 90% | 90% |
| SQL injection | 18 | 12 | 2 | 60% | 90% |
| Path traversal | 4 | 1 | 6 | 80% | 40% |

A simple average obscures low path traversal recall. Summing raw counts lets the high-volume nullness rule dominate. Reports should therefore include **micro, macro, and per-rule breakdowns** where appropriate.

### 8.2. Severity Does Not Alter TP/FP Status

A SQL injection warning marked Critical that turns out to be a false positive is still an FP. A null dereference marked Low that has a real crash path is still a TP under the nullness rule. Severity is an **impact/priority estimate**, whereas TP/FP reflects **correctness against the oracle**.

### 8.3. New-Finding Precision vs Full-Backlog Precision

In CI, a team may only want to measure new findings on a pull request. Separate:

- Precision of **new findings** introduced by the current change.
- Precision of **all findings** across the entire project.
- Recall on ground-truth fixtures or confirmed bug sets.

New-finding precision can look high because a baseline filters out most legacy issues, yet it says nothing about full-tool recall. Never use diff-level metrics to advertise full-scope quality.

### 8.4. Rules with Insufficient Samples Must Be Flagged

If a rule has only two positive fixtures and catches both, 100% recall on that set carries **low statistical confidence**. Reports should show support/sample counts and uncertainty intervals rather than ranking rules by ceiling percentages.

## 9. Severity, Exploitability, and Risk-Weighted Evaluation

Precision and recall treat every positive or negative as equal units, yet defect consequences vary dramatically. Missing a SQL injection exposing sensitive data costs far more than missing a style warning.

### 9.1. Risk-Weighted Evaluation

A complementary approach weights defects by **impact, exploitability, exposure, and business context**:

\[
\text{Weighted FN Cost}=\sum_{i\in FN} w_i
\]

Where \(w_i\) is a policy-defined risk weight. A similar weight can represent FP triage cost. Weights must be justified, disclosed, and held consistent across tools.

### 9.2. Example: Two Tools with Similar Precision/Recall but Different Risk

| | Tool A | Tool B |
| --- | ---: | ---: |
| TP | 90 | 90 |
| FP | 20 | 20 |
| FN | 10 | 10 |
| Critical FN | 8 | 1 |
| Medium/Low FN | 2 | 9 |

Both tools share identical count-based precision and recall. Yet if the goal is protecting severely exploitable flows, Tool B may be preferable because it misses fewer Critical issues. Inspect **risk-weighted recall** or severity breakdowns while verifying that severity assignment is consistent and unmanipulated.

### 9.3. Do Not Let Weighting Hide Base Metrics

Report separately:

- Standard precision/recall.
- TP/FP/FN by severity/category.
- Weighted cost or risk-weighted recall, including weighting rules.
- Actionable rate and triage effort.

Never replace precision/recall with an opaque proprietary "quality score." Composite scores are a decision-aid layer, not a substitute for raw data.

## 10. Coverage and Completeness: Recall Requires Knowing the Denominator

Recall requires knowing the **total number of actual positives**. In a real repository, nobody knows every existing defect without reliable ground truth. Hence, recall measured on fixtures or benchmarks is recall **on that specific set**, not absolute product recall.

### 10.1. Coverage Questions to Record

| Aspect | Question |
| --- | --- |
| Source coverage | Were all required source roots, modules, and generated sources scanned? |
| Bytecode coverage | Were the right classfile versions and build artifacts analyzed? |
| Dependency coverage | Were the classpath/module path complete? |
| Entry-point coverage | Were controllers, scheduled jobs, message listeners, CLI, and callbacks recognized? |
| Rule coverage | Were the evaluated rules enabled and executed? |
| Path/model coverage | Were there unresolved calls, unsupported APIs, reflection, or native code? |
| Budget completeness | Were there timeouts, depth limits, solver UNKNOWNs, or truncated paths? |

### 10.2. Not Running a Rule Is Not Zero FNs in Scanned Code

If the SQL injection rule is disabled, a report with zero SQL injection findings proves neither 0% nor 100% recall. In fact, there are **no predictions** from that rule. When evaluating tools, distinguish:

- Rule ran and missed a positive fixture: potential FN.
- Rule did not run or fixture was skipped: **no valid measurement**.
- Rule ran but paths were unresolved: result may be incomplete/unknown.

### 10.3. Coverage Does Not Replace Recall

An analyzer can parse 100% of files while its taint rule fails to model `StringBuilder` propagation: high source coverage, low SQL injection recall. Conversely, a specialized rule might catch every fixture yet run on only one small module. Report **coverage and detection metrics side by side**.

## 11. Ground Truth: How Do We Know an Alert Is Correct?

Ground truth is the reference label used to decide whether a candidate is a true positive. In static analysis, building ground truth is hard because code behavior can depend on runtime configuration, frameworks, native calls, database semantics, or unstated assumptions.

### 11.1. Usable Ground-Truth Sources

1. **Curated fixtures:** Java examples designed with explicit oracles, including positive, negative, and boundary cases.
2. **Known vulnerabilities:** bugs verified and fixed in project history with reproduction evidence or reviews.
3. **Expert adjudication:** independent specialists inspect code, call paths, and deployment assumptions to classify cases.
4. **Mutation testing:** introducing buggy/fixed variants to check whether rules respond appropriately.
5. **Reproducible runtime witnesses:** tests or exploit-safe reproductions proving a specific path, when safe and applicable.

No single source is perfect. Fixtures can be overly artificial; bug histories are biased toward previously discovered bugs; expert reviews may miss production config nuances; runtime tests exercise only executed inputs/paths.

### 11.2. Labels Should Have More Than Two States

A practical triage rubric can use:

| Label | Meaning |
| --- | --- |
| `CONFIRMED_TRUE` | Evidence confirms property violation under scope/assumptions. |
| `CONFIRMED_FALSE` | Evidence shows path does not violate property or detector misunderstood. |
| `DUPLICATE` | Same root cause already recorded under another issue; link preserved. |
| `OUT_OF_SCOPE` | Outside defined evaluation scope/ownership. |
| `UNKNOWN` | Insufficient evidence to conclude. |
| `INCOMPLETE` | Missing build/model/target or analyzer failed to finish. |

When computing binary precision/recall, state explicitly how `UNKNOWN`, `OUT_OF_SCOPE`, and `DUPLICATE` are handled. Never automatically push all `UNKNOWN` cases into FP or TN; that introduces bias.

### 11.3. Adjudication and Reviewer Disagreements

Use at least two reviewers for critical samples, a consistent rubric, documented rationales, and an adjudication mechanism. Inter-rater agreement can be measured, though high agreement alone does not guarantee ground-truth quality; two reviewers sharing a wrong assumption will still agree.

### 11.4. Preventing Label Leakage

Do not let labelers know which tool produced a finding if that could bias them. When benchmarking multiple tools, normalize finding formats, hide vendor names during adjudication where possible, and apply identical criteria to every candidate.

## 12. Designing a Java Static Analysis Benchmark

A valuable benchmark must mirror **situations the tool will face in the target environment**, not just easy examples known to rule authors beforehand. Combine controlled fixtures with reviewed real repositories.

### 12.1. Two Complementary Dataset Types

| Dataset Type | Strengths | Limitations |
| --- | --- | --- |
| **Curated fixture suite** | Clear oracle, easy to reproduce, intentional positive/negative/boundary cases. | Can oversimplify; limited framework and library behavior. |
| **Real-world repository corpus** | Real builds, dependencies, frameworks, generated code, and architecture. | Hard ground truth; known bugs skew toward previously detected issues. |

Fixtures test whether a rule handles a specific pattern; repository corpora test whether the tool operates effectively in real settings. Neither alone warrants an overall conclusion.

### 12.2. Selecting Fixtures by Semantic Category

For nullness rules, fixtures should include:

- Unguarded dereference.
- Proper guard with return/throw.
- Guard that continues along the null branch.
- Reassignment after guard.
- Alias/field mutation and callbacks if within rule scope.
- Return summaries from callees and multiple interface implementations.

For SQL injection:

- HTTP source flowing directly into SQL concatenation.
- Source flowing through helpers/StringBuilder/DTO mappers.
- Proper parameterized queries.
- Dynamic SQL structure (table/column/order) without an allowlist.
- Context-mismatched sanitizer (HTML escaping instead of SQL parameterization).
- Reflection/wrappers or unresolved library targets.

A fixture suite containing only source + concatenation + `executeQuery` in one method fails to evaluate call graphs, aliasing, or JDBC object modeling.

### 12.3. Selecting Repositories Aligned with Target Usage

The corpus should represent:

- Java/JDK versions and build systems the organization uses.
- Project sizes, module counts, dependency graphs, and generated sources.
- Real frameworks such as web controllers, dependency injection, messaging, and persistence.
- Architecture styles (monoliths, microservices, libraries, CLI, Android if in scope).
- Target rule families and their prevalence.

Do not pick only a "clean" project or a bug-ridden project. Include repositories with **varying technical debt**, maturity levels, and ownership.

### 12.4. Preventing Train/Test Leakage in Benchmarks

If rules or models are tuned on the same fixtures used to report final metrics, precision/recall can become overly optimistic. Separate:

1. **Development set:** used to write and tune rules.
2. **Validation set:** used to select thresholds/configs.
3. **Held-out test set:** opened only for final evaluation.

When a pattern is copied across multiple fixtures, group by root cause/template before splitting. If copies of the same pattern appear in both train and test, results may measure memorization rather than generalization.

### 12.5. Stratified Sampling and Negative Samples

Do not randomly sample findings in a way that starves rare rules. Stratify by **rule, severity, module, source type, framework, finding age, and confidence bucket**. For negative examples, include:

- Common code structurally similar to dangerous patterns.
- Code with context-appropriate sanitizers.
- Unreachable code or valid guards.
- APIs with matching names but different owners/types.
- Generated/third-party code per scope policy.

Negative samples consisting only of code completely unlike target patterns artificially inflate precision because the tool faces no hard cases.

### 12.6. Small Samples Require Uncertainty Reporting

If only 10 positive cases exist and a tool catches 9, 90% recall is a small-sample estimate. Flipping a single case shifts the percentage dramatically. Reports should include **support counts**, appropriate confidence intervals, and sampling methodology; avoid ranking tools by context-free percentages.

## 13. Duplicate Findings and Choosing the Counting Unit

A static analyzer can emit multiple findings from one root cause. Without normalization, a tool generating multiple paths or sites may appear to have lower precision even though they describe the same defect.

### 13.1. Example: One Root Cause, Multiple Findings

```java
static void queryA(Statement statement, String input) throws SQLException {
    statement.executeQuery("SELECT * FROM a WHERE name='" + input + "'");
}

static void queryB(Statement statement, String input) throws SQLException {
    statement.executeQuery("SELECT * FROM b WHERE owner='" + input + "'");
}
```

Suppose both methods were copied from the same buggy template and the team plans a single fix via a safe abstraction. Tool A emits two sink findings; Tool B groups them into one helper issue. To compare fairly, align on the goal:

- **Finding-level:** each sink/flow is counted individually.
- **Root-cause-level:** findings sharing the same underlying cause are grouped.
- **Fix-level:** number of independent remediation actions required.

No single unit fits all use cases. For security coverage, sink/flow counting matters because each endpoint is an attack vector. For triage workload, root-cause grouping measures actual engineering effort.

### 13.2. Over-Broad Deduplication Distorts Precision

If two findings share the same rule ID and file but hit two distinct sinks, merging them into one issue can mask an unfixed vulnerability. Merging solely by message text can conflate unrelated root causes. Define explicit fingerprints and verify grouping never **drops paths or locations**.

### 13.3. Report Counts Both Before and After Deduplication

| Metric | Question |
| --- | --- |
| Raw findings | How many findings/paths did the analyzer emit? |
| Deduplicated issues | How many issues remain after grouping? |
| Confirmed root causes | How many verified underlying causes exist? |
| Action items | How many independent fixes are needed? |

Precision can be computed per finding or per issue, but state which clearly. If one tool merges issues and another does not, comparing raw counts is unfair; conversely, comparing only merged counts can obscure per-sink coverage.

## 14. Triage Rubric: Turning Alerts into Usable Labels

### 14.1. Finding Review Workflow

1. Verify **rule ID, location, version, and scope**.
2. Read the diagnostic, call path, source/sink, or abstract state.
3. Identify the inputs and path conditions causing the issue.
4. Cross-check contracts, API semantics, framework configs, and deployment assumptions.
5. Label TP/FP/unknown/out-of-scope/duplicate per rubric.
6. Record severity, exploitability, owner, actionability, and rationale.
7. When unsure, escalate to a second reviewer rather than forcing TP/FP.

### 14.2. Technical Labeling Rubric

| Label | Minimum Criteria | Included in TP/FP? |
| --- | --- | --- |
| `TP_CONFIRMED` | Path/evidence confirms property violation under assumptions. | TP |
| `FP_CONFIRMED` | Evidence shows rule misunderstood or path is infeasible. | FP |
| `UNKNOWN` | Unable to resolve input/target/contract. | Excluded until explicit handling policy applies |
| `INCOMPLETE` | Scan unfinished; parser/model/budget missing. | Never treated as negative |
| `DUPLICATE` | Duplicates an already recorded root cause. | Handled per chosen counting unit |
| `OUT_OF_SCOPE` | Outside evaluation scope/ownership. | Excluded per policy; count must be reported |

### 14.3. Usefulness Rubric

Alongside technical labels, rate:

| Level | Description |
| --- | --- |
| **Actionable now** | Location, evidence, owner, and fix direction are clear enough to start work. |
| **Actionable after context** | Requires one follow-up discussion or environment verification. |
| **Low actionability** | Vague diagnostic, missing path, or lacks model evidence. |
| **Not actionable by this team** | Vendor/generated/outside ownership, though still potentially TP. |

A non-actionable TP still counts as TP in technical precision if the oracle confirms it. It scores lower in useful rate under a separate definition. Do not conflate the two labels.

### 14.4. Reviewer Agreement and Adjudication

When reviewers disagree, save original rationales, final decisions, and evidence. Cohen's kappa or similar agreement statistics can be computed when study design permits, keeping in mind agreement metrics depend on prevalence and label distributions. High agreement never substitutes for ground-truth quality.

### 14.5. Consistency Over Time

Version the rubric. Whenever positive definitions, scopes, or deduplication rules change, recompute historical metrics if possible or clearly mark comparison breaks. If a finding previously labeled FP later falls under a broadened rule definition, never silently relabel it without documenting why.

## 15. Worked Example: Computing Precision, Recall, and Useful Rate

A team evaluates a SAST tool on a Java fixture suite with independent ground truth:

| Component | Count |
| --- | ---: |
| Positive cases | 50 |
| Negative cases | 450 |
| Tool reported positive | 70 |
| TP | 40 |
| FP | 30 |
| FN | 10 |
| TN | 420 |

### 15.1. Computing Precision

\[
\text{Precision}=\frac{40}{40+30}=\frac{40}{70}\approx57.1\%
\]

### 15.2. Computing Recall

\[
\text{Recall}=\frac{40}{40+10}=\frac{40}{50}=80\%
\]

### 15.3. Computing Specificity and Accuracy

\[
\text{Specificity}=\frac{420}{420+30}=\frac{420}{450}\approx93.3\%
\]

\[
\text{Accuracy}=\frac{40+420}{500}=92\%
\]

Accuracy of 92% appears high, yet precision is only 57.1%. This illustrates class imbalance: abundant negatives keep accuracy high even when a large share of alerts are FPs.

### 15.4. Computing F1

\[
F_1=2\times\frac{0.571\times0.8}{0.571+0.8}\approx66.7\%
\]

### 15.5. Computing Useful Rate Using the Rubric

Among the 40 TPs:

- 28 findings are confirmed and immediately actionable.
- 8 findings are true but require additional context.
- 4 findings are true but owned by another team.
- 30 findings are FPs.

Using "actionable now" as the numerator:

\[
\text{Actionable Rate}=\frac{28}{70}=40\%
\]

Technical precision remains 57.1%. The 40% actionable rate shows reviewers can immediately start fixing 28/70 alerts. If the team wants to count context-dependent findings as useful too, define a separate metric name and specify the numerator.

### 15.6. Interpreting Results Properly

- 80% recall means 10/50 positive fixture cases were missed.
- 57.1% precision means 30/70 alerts are FPs under the oracle.
- 93.3% specificity does not make FPs vanish; 30 false positives still require triage.
- 92% accuracy is insufficient to conclude the tool is good.
- 40% useful rate reflects actionability, not technical precision.

## 16. Comparing Two Tools: Do Not Select by a Single Metric

Suppose two tools run on the same corpus, scope, and ground truth:

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| TP | 45 | 42 |
| FP | 55 | 18 |
| FN | 5 | 8 |
| Precision | 45% | 70% |
| Recall | 90% | 84% |
| Actionable-now findings | 30 | 35 |
| Median triage time/finding | 12 min | 6 min |
| Critical FN | 1 | 0 |

Tool A has 6 percentage points higher recall; Tool B has 25 points higher precision, more actionable findings, and zero Critical misses in this sample. The decision depends on goals:

- If the organization demands **zero misses** and has a large triage team, Tool A or running both may fit.
- If reviewer capacity is the bottleneck, Tool B may create a more effective workflow.
- If Critical misses are a blocking criterion, Tool B has an advantage here, assuming sufficient sample size and confidence checks.

### 16.1. Compare Under Identical Conditions

Ensure tools share the same:

- Revision, source roots, generated sources, and bytecode artifacts.
- JDK, compiler flags, dependencies/classpath/module path.
- Entry points, framework configs, and equivalent library models.
- Rule categories and equivalent property definitions.
- Ground truth, counting unit, dedup policy, and triage rubric.

If equivalent rule sets are impossible, the report must highlight **differences in rule scope**; never merge metrics to claim one tool is "generally more accurate."

### 16.2. Separate Quality from Operational Fit

A tool with strong precision/recall that fails to integrate into build, IDE, or CI will not be used effectively. Selection evaluations should also include:

- Runtime, memory, and stability.
- Java/JDK/build system and framework support.
- Diagnostic quality, source mapping, and call paths.
- Baselines, deduplication, suppression, and policy gates.
- SARIF/JSON export or integrable formats.
- Licensing, operational, model-maintenance, and support costs.

These are **operational fit criteria**, not components of precision/recall. Keep both metric groups separate so precision/recall remain unambiguous.

## 17. Bringing Metrics into IDE, Build, and CI

### 17.1. IDE: Prioritize Speed and In-Code Context

IDEs typically run local or incremental rules for fast feedback. Because code may not yet compile cleanly, results can be provisional or lack full classpath info. When displaying diagnostics:

- Provide clear locations and rule IDs.
- Distinguish well-evidenced findings from incomplete-context warnings if the tool supports doing so.
- Never interpret zero warnings in an open file as high project-wide recall.
- Collect rubric-based user feedback (confirmed, false positive, duplicate, unknown), not just a bare "dismiss" button.

IDE feedback can inform useful rate, but dismissal does not prove FP. Developers often dismiss warnings due to time pressure rather than inaccuracy.

### 17.2. Build: Reproducible Checks on Defined Artifacts

Builds should record:

- Revision, JDK, compiler options, and dependency graph.
- Analyzer/rule/model versions.
- File/module scope and exclusions.
- Raw finding counts, deduplicated counts, and completeness status.
- Runtime, memory, parser failures, and unresolved targets.

If a build runs only a rule subset or partial source roots, state that exact subset. Never use fixture precision/recall to imply the entire build was fully analyzed.

### 17.3. CI: Measure Change Quality and Backlog Separately

CI can track:

| Metric Group | Question |
| --- | --- |
| New finding precision | Are new alerts on PRs accurate and actionable? |
| Required fixture recall | Do rules still detect positive controls? |
| Baseline/backlog | How is legacy debt evolving? |
| Coverage/completeness | Were any files/rules/paths skipped or unknown? |
| Triage workload | How long do reviewers spend and how many findings are bounced back? |
| Risk | Were any Critical/High positives missed or filtered out by the gate? |

Do not optimize solely for zero new alerts. A pipeline can achieve "zero new findings" by disabling rules or dropping modules from scope. Positive controls catch such regressions.

### 17.4. Define Gates Using Both Quality and Completeness

A policy might require:

1. Scanner runs successfully and mandatory rules are enabled.
2. Required positive controls continue to be detected.
3. No new findings exceed agreed severity thresholds.
4. Unknown/incomplete findings in mandatory scope are reported separately or fail the gate.
5. Baselined/suppressed findings include clear rationale, owner, and scope.

These conditions are not universal defaults; they illustrate a **quality contract** a team must tailor.

### 17.5. Track Metrics Over Time

Production precision/useful rate requires periodic triage sampling. Whenever tool versions, rule sets, scopes, thresholds, or repository mixes change, metrics can shift even if rule quality stays constant. Record versions and analyze causes before comparing across time.

## 18. Self-Check Exercises: Computing and Interpreting Metrics

### Exercise 1 — Computing Precision and Recall

An analyzer has TP=72, FP=18, FN=8, TN=402. Compute precision and recall.

### Exercise 2 — Computing Specificity and FPR

Using Exercise 1's data, compute specificity and false positive rate.

### Exercise 3 — Misleading Accuracy

Out of 10,000 methods, 100 are buggy. A tool flags zero methods. What are accuracy and recall? Can we conclude the tool is useful?

### Exercise 4 — Low Base Rate

A rule has 90% recall, 5% FPR, and 1% prevalence. Compute approximate precision. Why is it low despite high recall?

### Exercise 5 — Useful Alert Rate

A tool emits 80 findings. Review confirms 50 TP and 30 FP; among the 50 TPs, 35 are immediately actionable. Compute technical precision and actionable rate using total findings as the denominator.

### Exercise 6 — F1

Precision=0.8 and recall=0.6. Compute F1. If recall drops to 0.3 while precision stays constant, how does F1 change?

### Exercise 7 — Thresholds

A tool raises its threshold and findings drop from 100 to 30. Can we conclude precision rose and recall fell? What must be measured?

### Exercise 8 — Rare Rules

A rule has 3 positive fixtures and detects all 3. Should 100% recall be published as strong evidence? What should be added?

### Exercise 9 — Severity

A SQL injection finding is marked Critical, but review proves the source is an internal constant not controlled by users with no taint path. Is this finding TP or FP under the taint rule? Does severity change the label?

### Exercise 10 — Unknown

A finding passes through an unresolved reflection call target. The reviewer lacks enough information to confirm it. Should it be counted as FP to adjust precision? What is the proper label?

### Exercise 11 — Duplicates

Tool A reports 4 sink paths from one root cause; Tool B merges them into one issue. When computing root-cause precision, what must be normalized before comparing?

### Exercise 12 — Micro vs Macro

Rule A has 100 TP, 0 FP, 0 FN. Rule B has 1 TP, 9 FP, 9 FN. Why can micro-averaging hide Rule B's poor quality? What perspective does macro-averaging provide?

### Exercise 13 — Ground Truth and Leakage

A team uses 30 fixtures to tune a sanitizer model, then uses those exact 30 fixtures to report recall. What is the problem? How should the dataset be redesigned?

### Exercise 14 — Reviewer Dismissals

Developers dismiss 40 warnings in the IDE. Can those 40 warnings be treated as FPs? What workflow is needed to turn dismissals into evaluation labels?

### Exercise 15 — Coverage and Recall

A tool parses 100% of source files yet skips generated mappers in taint analysis. Can system-wide SQL injection recall be considered fully measured? Why or why not?

### Exercise 16 — Tool A vs Tool B

Tool A has 55% precision and 95% recall; Tool B has 82% precision and 78% recall. The team has few reviewers yet cannot afford to miss Critical SQL injections. Should one be picked immediately? What extra benchmarks are needed?

### Exercise 17 — Triage Cost

Tool A has 120 findings at 10 min/finding median triage. Tool B has 70 findings at 8 min/finding median triage. Estimate total triage time using the median as an approximation. Why is this only an estimate?

### Exercise 18 — PR Gate

CI reports 0 new findings, yet the scanner skipped the SQL injection rule due to a missing dependency model. Can the PR pass the security gate? What status should be recorded?

### Exercise 19 — Risk-Weighted Recall

Both tools miss 5/100 positives. Tool A misses 4 Critical and 1 Low; Tool B misses 0 Critical and 5 Low. Do standard precision/recall differ? Which additional metric clarifies the risk?

### Exercise 20 — Writing a Tool Selection Report

List at least 8 items required in a comparison report between two SAST tools so a team can fairly evaluate precision, recall, useful rate, and operational fit.

<details>
<summary>Answers and Explanations</summary>

1. Precision = 72/(72+18) = **80%**. Recall = 72/(72+8) = **90%**.
2. Specificity = 402/(402+18) = 402/420 = **95.7%**. FPR = 18/420 = **4.3%**.
3. Accuracy = 9,900/10,000 = **99%**; recall = **0%**. Not useful because the tool detects zero positives.
4. Precision = (0.9×0.01)/[(0.9×0.01)+(0.05×0.99)] = 0.009/0.0585 ≈ **15.4%**. Positives are rare, so FPs from the large negative pool outnumber TPs.
5. Technical precision = 50/80 = **62.5%**. Actionable rate = 35/80 = **43.75%**. If using TPs as the denominator, actionable TP share is 35/50 = 70%; name it distinctly and state the denominator.
6. F1 = 2×(0.8×0.6)/(0.8+0.6) ≈ **0.686**. When recall=0.3, F1=2×(0.8×0.3)/(1.1) ≈ **0.436**; it drops due to lower recall.
7. Cannot conclude solely from counts. Label TP/FP/FN at each threshold, compute precision/recall, and inspect positive controls below the new threshold.
8. Do not treat as strong evidence. Add diverse positive cases, boundary cases, real repositories, and report uncertainty/sample counts.
9. **FP** under the stated SQL taint oracle, as there is no untrusted source/path. Critical severity does not alter TP/FP; it is a separate impact classification.
10. No. Label **UNKNOWN** or incomplete per rubric, record the unresolved target, and never push automatically into TN/FP.
11. Normalize **unit of counting**, root-cause grouping, fingerprints, scope, and multi-sink handling. Report both raw findings and deduplicated issues.
12. Rule A has many samples and strong results, dominating micro-average. Macro-average weights Rule B equally and exposes low precision/recall; always check per-rule support counts too.
13. This is **test leakage**: the model was tuned on the same set used for reporting. Separate development, validation, and held-out test sets; cluster fixtures sharing root causes before splitting.
14. No. Dismissals can stem from time pressure or ownership issues. Reviewers must verify under the rubric, recording TP/FP/unknown and rationale; include in metrics only after adjudication.
15. No. Generated mappers can be a key part of data flow; omitting them creates a coverage gap. Report scope, supply artifacts/models, or document justified incomplete/out-of-scope status.
16. Cannot choose immediately. Tool A has high recall, but Critical FNs and triage cost must be checked; Tool B has higher precision yet may miss more issues. Benchmark by severity/risk, ensure enough Critical positives, measure useful rate, runtime, and coverage.
17. Tool A: 120×10 = **1,200 min (20 hours)**. Tool B: 70×8 = **560 min (9 hours 20 min)**. This is only an estimate because median is not mean; triage times are often skewed, grouping applies, and findings vary in difficulty.
18. No. This is **INCOMPLETE** or a rule coverage failure; zero new findings when a rule did not run is not proof of no SQL injection.
19. Standard precision/recall are **identical** if total TP/FP/FN match. Use severity breakdowns or risk-weighted FN cost/recall to show Tool B misses fewer Critical flaws.
20. At minimum: revision/corpus; JDK/build/classpath; rule/property scope; per-rule TP/FP/FN/TN; precision/recall and support counts; useful/actionable rate; dedup/counting unit; severity/risk breakdown; coverage/completeness; runtime/memory; triage effort; tool/rule/model versions and thresholds.

</details>

## 19. Summary: Metrics Matter Only When Definitions and Data Are Sound

**Precision** measures the share of correct alerts among emitted alerts; **recall** measures the share of real issues detected. Confusion matrices separate TP, FP, FN, and TN. Specificity, FPR, NPV, accuracy, F1, and F-beta add complementary perspectives, yet no metric replaces properly defining positives, scope, and ground truth.

Useful alert rate should be measured separately from technical precision. A finding can be correct yet hard to act on, duplicate a root cause, or fall outside team ownership. Low base rates can drive production precision down even when recall and FPR look strong; thresholds, severity, and deduplication also shape how users experience outputs. Therefore, report **metrics by rule, severity, sample count, coverage, completeness, and triage cost**, never just a single aggregate percentage.

When evaluating Java static analysis tools, combine **curated fixtures** with **real repositories**, split development/validation/held-out tests, build ground truth via an independent rubric, and keep unknown/incomplete as distinct states. Compare tools on the same revision, JDK, classpath, rule scope, and counting unit; verify positive controls to ensure rules are neither disabled nor missing critical paths.

A strong choice does more than score high precision/recall on a benchmark. It produces clear diagnostics, covers target code and dependencies, runs reliably in IDE/build/CI, and keeps triage effort sustainable for the team. **Useful alert rate stems from both detection quality and the ability to turn evidence into action**, not low alert counts or a green dashboard.
