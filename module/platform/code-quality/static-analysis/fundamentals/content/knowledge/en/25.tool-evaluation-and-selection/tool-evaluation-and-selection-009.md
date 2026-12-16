# Avoiding Inferring Quality Solely from Total Alert Counts or Composite Scores

## Learning Objectives

When evaluating Java static analysis tools, dashboards often present eye-catching numbers: total alerts, critical alerts, new issues, remediation percentages, or a **composite quality score**. These figures help track surface trends, yet fail to answer the core question: **does the tool accurately detect and address the system's real risks within the protected scope?**

Two tools can report 40 and 400 findings on the same repository without the first necessarily being better. One may emit fewer alerts thanks to higher rule accuracy and smart deduplication; or it may emit fewer because it lacks security rules, skipped key modules, or failed to model frameworks. A high composite score can hide a tool's failure to catch a critical flaw in a sensitive data flow.

This lesson belongs to the **Tool Evaluation and Selection** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. We will establish an evaluation method grounded in **scope, finding quality, rule coverage, false-positive/false-negative evidence, integration capability, and operational cost**. The concepts apply to source/AST, bytecode, control-flow, data-flow, and abstract-interpretation analysis and Java tools across IDE, build, and CI.

After this lesson, you will be able to:

1. Distinguish **finding, issue, bug pattern, occurrence, duplicate, and accepted risk**.
2. Explain why raw alert counts depend on scope, rule sets, versions, configurations, and grouping rules.
3. Build evaluation sets with positives, negatives, boundaries, and real bugs; measure precision systematically and recognize recall estimation limits.
4. Interpret severity, confidence, exploitability, exposure, and impact as distinct dimensions.
5. Spot risks when normalizing or summing multiple metrics into a single score.
6. Compare tools via requirement matrices, evidence, and non-compensable disqualifying gates.
7. Design quality gates aligned with risk, new issues, baselines, and scan completion statuses.

## 1. Why Is Total Alert Count Not a Measure of Quality?

Suppose two analyzers scan the same application:

```text
Analyzer A: 38 findings
Analyzer B: 310 findings
```

You cannot conclude A is better because it emits fewer alerts, nor B is better because it finds more issues. Many explanations exist:

- B enables more detectors covering bug patterns A does not support.
- B emits separate occurrences per call site while A groups them into one issue.
- A skipped a module or failed to resolve dependencies.
- B has higher false positives, costing developers verification time.
- A suppressed more patterns or applied a broad legacy baseline.
- Both tools classify identical issues at different severities.
- One analyzes source while the other analyzes bytecode over a different scope.
- Differing rule or compiler versions altered outputs.

**Finding count is merely the output of a specific analysis configuration**, not a direct count of real program defects.

### 1.1. Separate Three Questions

| Question | Evidence to Inspect |
| --- | --- |
| Did the tool analyze the intended scope? | Modules, source sets, class targets, classpath, entry points, rule set, completion status |
| Are findings accurate and useful? | Traces, pattern IDs, locations, false positives, false negatives, reproducibility |
| Is the tool viable long-term? | Speed, resources, IDE/build/CI integration, reports, triage effort, licensing, governance |

Without verifying the first question, comparing finding counts in the second is premature. A tool scanning less code naturally emits fewer alerts.

### 1.2. Fewer Alerts Can Be a Good Sign or a Red Flag

**Positive signals:** more accurate detectors, sensible duplicate grouping, fixed code, disciplined baseline management.

**Negative signals:** disabled rules, missing scope, unresolved dependencies, broken models, timeouts, overly broad filters, or blind spots for key patterns.

Distinguishing the two requires checking **why counts changed**, never staring at one headline number.

## 2. Understand the Exact Unit Being Counted

Dashboards may label items "warning," "issue," "bug," "finding," "violation," or "problem." Tools assign inconsistent meanings to these terms.

### 2.1. Common Units

| Unit | Meaning | Example |
| --- | --- | --- |
| **Rule / detector** | A check or analysis rule | Rule finding null dereferences |
| **Bug pattern** | A risky behavioral pattern | Dereferencing a potentially null value |
| **Finding / occurrence** | One concrete flagged location | Method A dereferences variable `x` at line 42 |
| **Issue** | Management unit grouping one or more findings | One design flaw reported across call sites |
| **Duplicate** | Repeated finding sharing a cause under grouping policy | Same bug pattern across similar branches |
| **Suppression** | Finding hidden/excluded via configured mechanisms | Annotations or filters |
| **Baseline item** | Legacy finding recorded to isolate new issues | Pre-existing alert debt before gating |
| **Accepted risk** | Reviewed risk temporarily accepted with rationale | Unfixable warning with owner and expiry |

For example, one defect in a helper called from 30 places can yield:

- 1 finding at the helper.
- 30 findings at callers.
- 1 issue grouped by shared cause.
- 30 occurrences preserved to audit each call path.

Each counting method makes sense for specific goals. Yet **you cannot compare Tool A's "1" directly against Tool B's "30"** without normalizing definitions.

### 2.2. Unique Bug Patterns Do Not Equal Unique Bugs

If a repository has 20 findings matching a null-dereference pattern, we know 20 occurrences triggered that detector. We still do not know:

- How many independent bugs exist?
- How many occurrences trace back to one API contract?
- How many execution paths are actually feasible?
- How many findings are false positives?
- Were any findings grouped or suppressed?

**Counting by pattern** shows rule distribution; **counting by root cause** guides remediation priority; **counting by occurrence** checks every path. All three serve distinct needs.

### 2.3. Define Metrics Before Comparing

Every metric requires:

```text
Metric name:
Unit:
Numerator:
Denominator:
Inclusion / exclusion rules:
Grouping / deduplication policy:
Analysis scope:
Tool and rule version:
Time window:
Data source:
Known limitations:
```

For example, "findings per KLOC" is ambiguous unless you specify:

- Does KLOC count handwritten source or generated code?
- Is test code included?
- Does a multi-line finding count once or multiple times?
- Is excluded code inside the denominator?
- Did both tools scan identical modules and languages?

## 3. Scope and Denominators: Compare on Equal Footing

Fair comparison starts by locking **the code and rules each tool is expected to analyze**.

### 3.1. Scope Manifest

Before benchmarking, record:

```text
Repository commit:
Build modules:
Source sets: main / test / generated / integration
Analysis targets:
Excluded packages and generated code:
JDK / compiler version:
Dependency lockfile and classpath:
Framework entry points:
Enabled rules / categories:
External models / annotations:
Suppressions / filters / baseline:
Analyzer and plugin versions:
Run completion status:
```

If Tool A scans `main` while Tool B scans `main`, `test`, and generated code, differing total findings reflect scope rather than detector quality.

### 3.2. Match Denominators to Metrics

| Metric | Suitable Denominator Example | Pitfall to Avoid |
| --- | --- | --- |
| Findings per KLOC | KLOC within exact target scope | Dividing `main + test` findings by `main`-only KLOC |
| Findings per class | Classes actually analyzed | Using total repo classes when many were skipped |
| Rule coverage | Required rules evidenced as executed / total required rules | Counting rules merely enabled in config |
| Positive-control pass rate | Detected positive fixtures / supported in-scope positives | Placing unsupported fixtures in denominator unlabeled |
| Review precision | Reviewer-confirmed true findings / adjudicated findings | Treating unreviewed findings as false positives |
| Triage effort | Total review time / reviewed findings | Comparing groups of different skill without controlling complexity |

### 3.3. Coverage Is More Than File Count

In Java static analysis, scope can be bounded by:

- Uncompiled class files or files outside target dirs.
- Reflection and dynamic loading.
- Unmodeled framework callbacks/entry points.
- Native methods and external libraries.
- Call-graph, alias, heap, or context sensitivity limits.
- Rules lacking support for specific APIs/frameworks.
- Timeouts, path budgets, and solver unknowns.

Hence "100% of classes scanned" reflects class-level target coverage, not uniform analytical depth across every method, rule, or execution path.

## 4. Severity, Confidence, and Impact Are Distinct Dimensions

Interpret every finding across multiple axes:

- **Severity:** consequence level under the tool's or policy's scale.
- **Confidence:** detector certainty that the pattern matched accurately.
- **Exploitability:** preconditions for external actors or environments to trigger it.
- **Exposure:** affected system/data and reachability of the defect path.
- **Reachability:** whether a feasible path exists from entry points to the site.
- **Business impact:** consequences for services, users, data, or operations.
- **Remediation cost:** effort and scope required to fix.

Never let one field stand in for all others.

### 4.1. Example: Two Findings with Similar Severity

| Finding | Policy-Assigned Severity | Confidence | Exposure/Condition | Triage Action |
| --- | --- | --- | --- | --- |
| SQL string concatenating request data | High | High if source-to-sink trace is clear | Public endpoint, client-controlled input | Prioritize immediate fix |
| Internal API may return null | Medium | Low if models are missing | Caller runs only in rare migrations | Verify contract and call paths |

High severity alone does not prove exploitability; low confidence does not mean useless. Always inspect evidence and conditions.

### 4.2. Tool Priority Is Not Organizational Risk

SpotBugs and other analyzers assign tool-specific priorities/categories. Organizations must map tool fields onto internal policy while recording:

- Original priority/category.
- Mapping version.
- Application context modifiers.
- Who raised/lowered risk and why.

Never silently tweak priorities to make dashboards prettier or pass gates artificially.

## 5. Precision: Measuring the Share of Confirmed True Findings

Across a reviewed sample, define:

```text
Precision = TP / (TP + FP)
```

Where:

- **TP (true positive):** confirmed finding reflecting a valid rule/policy violation.
- **FP (false positive):** finding lacking a feasible violating path under defined semantics and scope.

Example: review 100 findings; 82 confirm as TP and 18 as FP:

```text
Precision = 82 / (82 + 18) = 0.82 = 82%
```

That 82% describes only the **reviewed sample** under that adjudication rubric. It does not automatically hold across the full repo, all categories, or future tool versions.

### 5.1. Sampling Must Avoid Bias

If reviewers inspect only high-severity findings, measured precision applies strictly to that **sampled high-severity slice**, not all findings.

Sampling strategies:

- **Random sample:** uniform random draw within uniformly defined groups.
- **Stratified sample:** partition by category, severity, priority, module, or rule, then sample within each stratum.
- **Risk-based sample:** prioritize high-impact findings, clearly labeled as risk-prioritized.
- **New-finding sample:** focus on findings introduced relative to baseline to gauge gate quality.

Record stratum counts, selection rules, and unreviewed volumes. Never mix incompatible samples and compare percentages as if drawn from the same population.

### 5.2. Adjudication: Who Decides True vs False?

Findings often hinge on contracts or business context unfamiliar to the first reviewer. Define a workflow:

1. Reviewer verifies rule ID, source location, and trace.
2. Checks inputs, path conditions, API contracts, models, and classpath.
3. Seeks a witness or counterexample.
4. Classifies as TP, FP, inconclusive, or accepted risk.
5. For disagreements, escalate to a second reviewer or domain owner.
6. Preserve rationales and evidence for future regressions.

**Never merge inconclusive findings into FP** solely because no crash was reproduced. Static findings often reflect rare paths or configurations absent from current tests.

## 6. Recall: Harder to Measure Than Precision

On a set with known ground truth:

```text
Recall = TP / (TP + FN)
```

**FN (false negative)** is an in-scope defect the tool should have detected but missed.

For example, in a 40-bug fixture set, the analyzer detects 34 and misses 6:

```text
Recall = 34 / (34 + 6) = 85%
```

This is recall strictly on **that fixture set and those rules**. In real repositories, total undetected bugs are unknown—so current findings cannot form a denominator for system-wide recall.

### 6.1. Why Are Total FNs Unknown?

Missed defects may:

- Have never surfaced in tests or incidents.
- Reside in out-of-scope modules, rules, or frameworks.
- Depend on reflection, native code, or runtime config.
- Break taint/null/alias flows due to inaccurate models.
- Lie on rare paths or deep multi-method chains.
- Fall outside bug patterns supported by the tool.

Without complete ground truth, true FNs are **not directly observable**. Use multiple evidence sources rather than citing fabricated recall precision.

### 6.2. Useful Ground-Truth Sources

| Source | Value | Limitation |
| --- | --- | --- |
| Fixed historical repo bugs | Anchored in real bugs and patches | Not all old bugs reconstruct cleanly as fixtures |
| Dependency security advisories / bug reports | Clear root causes and versions | May mismatch the project's frameworks/configs |
| Intentionally injected/mutated bugs | Exact planted locations known | Often simpler than production bugs |
| Rule positive-control suites | Confirms detectors catch canonical patterns | Does not represent all variants |
| Post-incident regression tests | Clear inputs and expected behavior | Covers only known incidents |
| Independent expert audits | Uncovers risks missed by tools | Time-intensive and human-fallible |

### 6.3. Do Not Equate Fixture Pass Rate with Global Recall

If an analyzer catches 19/20 injected bugs:

```text
Fixture detection rate = 19/20 = 95%
```

Call it **fixture detection rate**, not "the tool's recall is 95%." Fixtures may skew toward easy patterns, one framework, or narrow inputs. Disclose:

- Tested defect classes.
- Variants omitted from tests.
- Positive/negative/boundary counts.
- Versions and configurations.
- Why any fixture was marked unsupported.

## 7. F-Score and Composite Scores: Convenient for Reports, Dangerous as Sole Decisions

Precision and recall are sometimes combined into F1:

```text
F1 = 2 × Precision × Recall / (Precision + Recall)
```

F1 summarizes trade-offs on a well-defined ground-truth set. Yet if recall is unmeasured or fixtures lack representativeness, F1 does not magically measure overall tool quality.

### 7.1. Composite Score Example

Suppose an evaluation team sets illustrative weights:

```text
Overall score =
    0.35 × Detection evidence
  + 0.25 × Precision
  + 0.15 × Coverage
  + 0.15 × Integration
  + 0.10 × Performance
```

Suppose Tool X scores:

| Component | Hypothetical Score | Weight | Contribution |
| --- | ---: | ---: | ---: |
| Detection evidence | 90 | 0.35 | 31.50 |
| Precision | 88 | 0.25 | 22.00 |
| Coverage | 60 | 0.15 | 9.00 |
| Integration | 95 | 0.15 | 14.25 |
| Performance | 92 | 0.10 | 9.20 |
| **Total** |  |  | **85.95/100** |

85.95 looks impressive, yet a coverage score of 60 could mean a critical security API or core module went unanalyzed. If that coverage is mandatory, strong integration/performance **must never compensate** for missing coverage.

### 7.2. The Compensability Problem

Weighted sums allow strength on one axis to offset weakness on another. That works for tradable factors like runtime vs operational cost. It fails for **mandatory requirements** such as:

- Never skipping payment or sensitive-data modules.
- Covering critical vulnerability classes.
- Exporting raw findings and run statuses.
- Rejecting silent timeouts.
- Validating models for core APIs.

Apply **hard gates** before composite scoring:

```text
If mandatory security coverage < threshold:
    tool is NOT ELIGIBLE

If required targets are skipped or completion is unknown:
    evaluation is INCOMPLETE

Only eligible tools:
    compare quality, integration, cost and performance
```

### 7.3. Weights Are Policy Choices

Weights like 35% detection and 25% precision are policy decisions, not universal scientific truth. A financial system, an internal app, and an open-source library prioritize differently.

When using weighted scores:

1. Publish weights before viewing results whenever possible.
2. Anchor every score to verifiable data and rubrics.
3. Report component scores alongside totals.
4. Run sensitivity checks under plausible weight shifts.
5. Enforce hard gates for non-compensable requirements.
6. Never let a high composite score waive a confirmed critical finding.

## 8. Metric Normalization: Numbers Shift with the Denominator

### 8.1. Findings per KLOC

A common metric:

```text
Finding density = findings / KLOC
```

Suppose:

| Project | Findings | KLOC | Density |
| --- | ---: | ---: | ---: |
| A | 80 | 40 | 2.0 |
| B | 120 | 120 | 1.0 |

Project B has more total findings yet lower density. This **does not prove B has higher code quality** because:

- Projects A and B can differ in complexity, language idioms, domain, and exposure.
- Findings may cluster inside one tiny critical module.
- Tools, rules, or scopes may differ.
- KLOC ignores entry points, path complexity, and sensitive data density.
- Generated or test code can bloat denominators.

Density serves only to observe **trends inside a stable scope**, never to rank disparate systems independently.

### 8.2. Z-Score and Min-Max

Normalization puts unlike units on common scales, yet introduces risks:

- **Min-max** depends on the min/max across evaluated tools. Adding one extreme outlier shifts every other tool's score.
- **Z-score** depends on sample mean and standard deviation. Changing the candidate pool changes scores even for unchanged tools.
- Skewed distributions or outliers distort interpretation.
- Normalization never fixes non-comparable inputs.

When normalizing, preserve **raw values**, formulas, populations, timestamps, and outlier rules.

### 8.3. Avoid Double-Counting

One finding can simultaneously alter:

- Total findings.
- High-severity findings.
- Category counts.
- New issues.
- Risk-weighted scores.

Feeding all of these into a composite score as if independent counts the same finding repeatedly, subtly favoring tools with different grouping or classification schemes.

## 9. Comparing Tools with Controlled Test Suites

Sound evaluations go beyond running two tools on one repository and comparing reports. They require repeatable **datasets and evaluation questions**.

### 9.1. Three Test Program Groups

**A. Positive corpus — known defects**

- Real bugs fixed in repository history.
- Purpose-built fixtures for null dereference, resource leaks, SQL injection, path traversal, or concurrency flaws.
- Bug patterns along direct and interprocedural paths.
- Cases exercising overloads, generics, inheritance, aliases, and framework calls.

**B. Negative corpus — safe patterns**

- Proper defensive copies.
- Proper try-with-resources.
- Proper parameterized SQL.
- Null guards dominating the same value.
- Context-matched validation.
- Code with suspicious method names yet safe semantics.

**C. Boundary/unknown corpus — hard cases**

- Reflection, native methods, dynamic plugins.
- Missing dependencies or unresolved symbols.
- Asynchronous callbacks.
- Generic erasure and bridge methods.
- Path explosion/timeouts.
- Framework entry points and external models.

### 9.2. Sample Matrix

| Group | Java Example | Evaluation Objective |
| --- | --- | --- |
| Nullness | Calling `length()` on a potentially null branch | Nullness detector and path reasoning |
| Resource | Opening a stream unclosed on exceptional paths | Ownership and cleanup modeling |
| Security | Concatenating user input into SQL | Source-to-sink/taint tracking |
| Safe security | `PreparedStatement` with placeholders | Negative control |
| Alias | Getter returning a field byte array | Heap/points-to analysis |
| Safe alias | Defensive clone | Copy summaries |
| Dynamic dispatch | Interface with safe and unsafe implementations | Call graph resolution |
| Generic | Holder containing a byte array | Type metadata and erasure |
| Callback | Executor running a lambda post-return | Async modeling |
| Unknown | Unmodeled native method | Inconclusive status handling |

### 9.3. Run Under Equivalent Conditions

For every tool, record:

```text
Tool and version:
Plugin / runtime version:
JDK / compiler:
Repository commit:
Build artifacts and dependency hashes:
Target modules / source sets / classes:
Rule IDs and categories enabled:
Models / annotations / entry points:
Suppressions / filters / baseline:
Path / time / memory budgets:
Cache mode:
Completion / skipped / timeout / unknown:
Raw findings:
Machine-readable report:
```

If a tool lacks support for a rule group, record **unsupported**. Never quietly drop that group and claim equal coverage.

## 10. Java Example: Same Defect, Multiple Evaluation Angles

Consider division by zero:

```java
final class PriceCalculator {
    private PriceCalculator() {}

    static int discount(int amount, int divisor) {
        return amount / divisor;
    }
}
```

One tool flags the division because `divisor` is not proven nonzero. Another flags only when a specific call path passes `0`. A third lacks an applicable rule.

### 10.1. Three Distinct Outcome Levels

| Outcome | Interpretation |
| --- | --- |
| Possible division by zero at method | Method-level warning: parameter could receive 0 under abstraction |
| Trace from `calculateInvoice` passing 0 | Concrete interprocedural witness |
| Zero findings | Could be safe, out of scope, missing rule, missing summary, or unsupported |

You cannot rank these three purely by alert counts. Inspect **evidence depth** and rule objectives.

### 10.2. Positive and Negative Call Sites

```java
static int safeInvoice(int amount) {
    return PriceCalculator.discount(amount, 2);
}

static int unsafeInvoice(int amount, int configuredDivisor) {
    return PriceCalculator.discount(amount, configuredDivisor);
}
```

A context-sensitive analyzer distinguishes both callers better than one merging inputs into one summary. Even so, a method-level warning on `discount` can still be valid under a method-contract view allowing `0`.

**Evaluations must specify the target unit:** method-level contracts vs entry-point-specific defect paths.

## 11. Evaluating Finding Quality: From Report to Conclusion

A useful finding supplies enough context for developers to verify:

- Rule/pattern ID and description.
- Class, method, location, and artifact revision.
- Source, sink, or risky operation.
- Data-flow trace or branch conditions where applicable.
- Severity/priority and confidence.
- Semantically relevant remediation guidance.
- Model, suppression, and rule version states.

### 11.1. Review Rubric

| Criterion | Question | Example Grades |
| --- | --- | --- |
| Correctness | Is there a feasible violation path? | Confirmed / disproved / unknown |
| Trace quality | Can source-to-sink flow be followed clearly? | Complete / partial / absent |
| Context | Are APIs, ownership, and frameworks understood? | Correct / missing model / incorrect |
| Actionability | Do developers know where and why to fix? | Direct / needs investigation / vague |
| Duplication | Does it duplicate another finding's root cause? | Unique / duplicate / related |
| Risk relevance | Does impact matter under project policy? | Critical / material / low / none |

You do not need to collapse this rubric into a single numeric score. Qualitative statuses preserve why reviewers decided as they did.

### 11.2. Separating False Positives from Accepted Risks

**False positive:** the tool claims a violation, yet investigation proves no violation can occur under defined scope and contracts.

**Accepted risk:** a genuine flaw or risk exists, yet the organization temporarily accepts it after reviewing trade-offs.

**Won't fix** is not synonymous with false positive. If dashboards lump all three into "dismissed," precision and open-risk counts become misleading.

### 11.3. Reviewer Disagreement

When two reviewers disagree:

1. Hold the status as inconclusive.
2. Gather inputs, traces, contracts, or reproductions.
3. Involve domain owners or security reviewers where needed.
4. Record final rationale and evidence.
5. Feed findings back into fixtures, models, or rules.

Never pressure reviewers into picking TP/FP just to close out dashboard counts.

## 12. Evaluate by Category, Not Only Aggregate Scores

One tool may shine at correctness yet lag on security; another packs security detectors yet spams duplicate issues.

Break results down by category:

| Category | Example Questions |
| --- | --- |
| **Correctness** | Are nullness, bounds, and API contract errors caught? |
| **Resource management** | Are streams, connections, and locks handled on all exit paths? |
| **Security** | Are source-to-sink flows, sanitizer contexts, and framework sources modeled? |
| **Concurrency** | Are shared state, synchronization, and async callbacks modeled? |
| **API misuse** | Are overloads, generics, inheritance, and version-specific contracts understood? |
| **Maintainability/design** | Are code-smell/complexity rules aligned with policy? |
| **Performance** | Are allocation/hot-path patterns detected in useful scope? |

### 12.1. Never Let Average Scores Hide a Mandatory Category

For example, a payment service may require:

- Minimum security source-to-sink coverage.
- Usable traces for nullness/resource findings.
- Zero unaddressed critical bugs.
- Reliable build/CI runs within budget.

If a tool scores 95 in maintainability while missing a core framework source, **its high average never qualifies it**.

### 12.2. Pareto Frontiers Instead of Forced Single Rankings

A tool may be:

- More accurate yet slower.
- Broader in coverage yet costlier to triage.
- Stronger in IDE integration yet weaker in CI reports.
- Easier to customize models for yet heavier to maintain.

When no tool dominates every axis, plotting options along a **Pareto frontier** is far more honest than a 1–N ranking. Option A is Pareto-dominated only if another tool performs at least as well on every axis and strictly better on at least one, under identical measurement conditions.

## 13. Example: Comparing Two Tools by Evidence Instead of Total Findings

Suppose Tool A and Tool B run on the exact same snapshot and target scope. Data below are **hypothetical teaching figures**, not real product benchmarks:

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| Mandatory target classes | 1,000 | 1,000 |
| Processed or valid-cache targets | 1,000 | 1,000 |
| Mandatory rules with evidence | 42/45 | 45/45 |
| Raw findings | 72 | 180 |
| Adjudicated findings | 60 | 100 |
| Confirmed TP in reviewed sample | 51 | 70 |
| Confirmed FP in reviewed sample | 9 | 30 |
| Inconclusive in sample | 0 | 0 |
| Positive fixtures detected | 27/30 | 29/30 |
| Negative fixtures falsely flagged | 2/30 | 8/30 |
| Median wall time | 4 min | 9 min |
| Machine-readable CI report | Yes | Yes |

Precision on **adjudicated samples**:

```text
Tool A: 51 / (51 + 9) = 85%
Tool B: 70 / (70 + 30) = 70%
```

Positive fixture detection rate:

```text
Tool A: 27 / 30 = 90%
Tool B: 29 / 30 ≈ 96.7%
```

Negative fixture false-alert rate in test suite:

```text
Tool A: 2 / 30 ≈ 6.7%
Tool B: 8 / 30 ≈ 26.7%
```

### 13.1. Proper Interpretation

- Tool B demonstrates coverage on more mandatory rules and catches more positive fixtures here.
- Tool A achieves higher sample precision, fewer false alerts on negative fixtures, and faster runtime.
- Tool B emits more findings, yet a larger share of its reviewed sample consists of false positives.
- Both processed all target classes under these assumptions, so gaps cannot be blamed simply on missing class scope.
- Neither yields repository-wide recall; fixture detection rates apply strictly to the selected fixtures.

Neither A nor B is universally superior. If 45/45 security rule coverage is a hard requirement, Tool A falls short; if CI allows only 5 minutes, Tool B needs optimization or fails fit. If the team has strong triage capacity and needs broader rule coverage, Tool B warrants closer review.

### 13.2. Remaining Questions Before Deciding

- Which 3 rules did Tool A lack evidence for, and how critical are they?
- Do Tool B's 30 FPs stem from one fixable model or scattered detectors?
- Did the 3 positive fixtures missed by Tool A fall outside supported scope?
- Did both miss any critical historical bugs?
- Are results stable across repeated runs and upgrades?
- How do IDE feedback, onboarding, licensing, and custom rule upkeep compare?

A metric table is a **starting point for investigation**, not a purchasing verdict.

## 14. Evaluating Quality Across the Operational Lifecycle

A selected analyzer lives alongside the team for years. Assess how cleanly findings integrate into daily work.

### 14.1. IDE

Verify:

- Do findings appear near source with clean navigation?
- Are patterns, severities, confidences, and traces separated?
- Do local results align with CI?
- Can developers inspect effective models/configs?
- Are suppressions supported with mandatory justifications?
- Does scanning lag IDE responsiveness or exhaust memory?

### 14.2. Build

Verify:

- Do plugins support the project's JDK, build tool, and versions?
- Are target bytecode and source sets configured properly?
- Are incremental scans/caches and invalidation sound?
- Are machine-readable reports emitted?
- Do builds fail on policy violations or merely print warnings?
- Are skipped tasks and timeouts clearly distinguished?

### 14.3. CI

Verify:

- Can analyzer, plugin, and rule versions be pinned?
- Are raw reports, artifact digests, and scope manifests archived?
- Do baselines manage legacy debt while gating new issues?
- Are partial/unknown results separated from completed runs?
- Do parallel runs fit memory and time budgets?
- Do APIs/exports consolidate findings and review statuses?

### 14.4. Governance

Verify:

- Who owns custom rules and library models?
- Who approves suppressions and accepted risks?
- Are upgrades reviewed systematically?
- Is there a workflow to handle FP/FNs and update regression suites?
- Where are sources/reports stored, and who holds access?
- Do licenses, support, maintenance, and total cost fit?

## 15. A Two-Tier Scoring Framework with Hard Gates

If an organization uses a scorecard, structure it in two tiers.

### 15.1. Tier 1: Mandatory Hard Gates

Examples:

| Gate | Criterion | If Failed |
| --- | --- | --- |
| Scope | Scans mandatory modules/source sets | Ineligible |
| Critical rules | Provides detectors/models or compensating controls for key risks | Ineligible or requires verified compensating control |
| Completion | Separates completed, partial, skipped, unknown | Cannot PASS quality gate without evidence |
| Reporting | Exports raw findings and stable identifiers | Insufficient auditability |
| Integration | Fits build/CI within maximum budget | Unviable operationally |
| Governance | Versioning, justified suppressions, ownership | Not ready for wide rollout |

### 15.2. Tier 2: Weighted Comparison

Once hard gates pass, evaluate:

| Group | Illustrative Weight | Evidence |
| --- | ---: | --- |
| Detection quality | 30% | Positive corpus, historical bugs, trace quality |
| Precision / triage effort | 20% | Adjudicated samples, review duration |
| Category coverage | 15% | Rule matrix aligned with risk needs |
| Developer experience | 10% | IDE navigation, actionable messages |
| CI/build integration | 10% | Stability, reports, quality gates |
| Performance/cost | 10% | Median/p95, CPU/RSS, runner cost |
| Governance/customization | 5% | Model lifecycle, rule ownership, auditability |

These weights are **illustrative only**. Tailor them to threat models, architecture, and ops capacity. Report group scores, raw evidence, and limitations—never publish a lone composite score.

### 15.3. Sensitivity Analysis

Test weight shifts across plausible priorities:

```text
Scenario 1: prioritize detection/security coverage
Scenario 2: prioritize precision and developer adoption
Scenario 3: prioritize CI runtime/cost
Scenario 4: stricter hard gates on sensitive modules
```

If rankings flip sharply on minor weight tweaks, the selection is **unstable**. Present trade-offs so decision-makers choose aligned with real priorities.

## 16. Risk-Weighted Prioritization: More Than Adding Severities

Backlogs should be prioritized across multiple dimensions:

```text
Priority decision considers:
    severity
    confidence
    reachability / exposure
    asset and data sensitivity
    exploit preconditions
    business impact
    remediation cost
    existing compensating controls
```

Do not compress everything into one formula if factors lack calibrated scales. A qualitative matrix works well:

| Severity | Confidence | Exposure | Action |
| --- | --- | --- | --- |
| Critical | High | Public entry point | Urgent fix; block release per policy |
| High | Medium | Internal service, sensitive data | Priority investigation; add witness/model |
| Medium | High | Narrow path | Schedule in near sprint; add regression |
| Low | Low | Unclear reachability | Hold inconclusive; gather evidence |

Rows are illustrative. Real policies tie directly to asset classification, security mandates, and exploitability.

### 16.1. Do Not Let Low-Impact Scores Dilute Critical Findings

If dashboards compute an overall risk score, a critical finding can get diluted by hundreds of passing checks elsewhere. Enforce **non-compensatory gates**: confirmed release-blocking findings trigger policy action regardless of how high overall scores look.

## 17. Tracking Trends Over Time

Metrics useful for internal team tracking are not automatically suited for cross-tool comparisons. Teams can track trends when definitions and scopes stay stable:

- New findings by category/severity.
- Findings confirmed TP/FP/inconclusive.
- Time from finding to triage and remediation.
- Re-introduced issues after refactoring.
- New and expired suppressions.
- Module/rule coverage.
- Run completion, timeouts, and cache validity.
- Median/p95 CI duration and peak memory.

### 17.1. Never Read Trends Without Tracking Config Changes

If findings drop 25% after an upgrade:

1. Did the code actually change?
2. Did tool/rule versions change?
3. Did pattern IDs or grouping change?
4. Did scopes, exclusions, baselines, or suppressions change?
5. Did models or library dependencies change?
6. Were new timeouts or skipped tasks introduced?

Without manifests, it is nearly impossible to tell code improvements apart from measurement shifts.

### 17.2. Baselines Are Not Permanent Holding Pens

Baselines let teams adopt analyzers without failing on entire legacy backlogs on day one. However:

- Pin snapshots and auditable fingerprints.
- Separate legacy issues from new issues.
- Review legacy issues by risk level.
- Never fold new findings into baselines merely to pass builds.
- Assign owners and remediation timelines for accepted risks.
- Re-audit baselines whenever tool/rule versions change.

Unmanaged baselines turn "new issues = 0" into an illusion where findings are simply swept under suppressions.

## 18. Questions to Ask During Tool Demos

Never let a vendor or demo team simply run a scan and show a dashboard. Ask:

### On Detection Capability

- Which rules detect nullness, resources, taint, concurrency, and API misuse?
- Are source-to-sink traces or interprocedural paths provided?
- Are our specific frameworks and entry points supported?
- Can we supply custom models/annotations/stubs for internal libraries?
- Which rules are unsupported or heuristic-only?

### On Finding Quality

- Can raw findings be exported prior to suppressions/baselines?
- How are finding identity, grouping, and deduplication defined?
- Are confidence and severity separated?
- Are traces and evidence rich enough for reviewers to verify?
- How do we report FPs and receive rule/model fixes?

### On Completeness

- How do we verify which modules, classes, and rules ran?
- How are timeouts, unknowns, and unresolved dependencies reported?
- Which inputs compose cache keys?
- How do incremental scans handle unchanged callers/consumers?
- Can we run full scans and diff against incremental findings?

### On Operations

- Which JDK and build tool versions do plugins support?
- Which machine-readable report formats exist?
- Can CI gates fail by pattern, severity, or new issues?
- Can versions be pinned and results reproduced?
- What are resource usage, runner costs, and typical triage times?

### On Governance

- Who owns custom models and rules?
- What are licensing and source/report data usage terms?
- How do upgrades, support, and vulnerability disclosures work?
- Can data be exported/migrated if we switch tools later?

## 19. Tool Evaluation Report Template

Use a template like this:

```text
Evaluation ID:
Repository / commit:
Business and technical scope:
Mandatory requirements:

Tool:
Version / plugin / JDK:
Rule configuration:
Target scope / exclusions:
Models / dependencies:
Run completion:
Raw findings:
Grouping / dedup policy:
Baseline / suppressions:

Positive corpus:
    Supported cases:
    Detected:
    Missed:

Negative corpus:
    Cases:
    Incorrect alerts:

Human review sample:
    Sampling strategy:
    TP:
    FP:
    Inconclusive:
    Reviewers / adjudication:

Performance:
    Median / p95:
    CPU / memory:
    CI cost:

Coverage gaps:
Integration and governance:
Hard gates: PASS / FAIL / UNKNOWN
Trade-offs:
Decision and rationale:
Re-evaluation triggers:
```

This template promotes evidence-based conclusions and surfaces unknowns. If a metric is unreported by a tool, write `NOT_REPORTED`—never enter 0.

## 20. Step-by-Step Tool Selection Process

**Step 1 — Define risks to reduce.** List priority assets, data, entry points, frameworks, and defect classes.

**Step 2 — Write mandatory requirements.** Specify required security rules, mandatory modules, report exports, and build/CI support.

**Step 3 — Assemble a representative corpus.** Include historical bugs and positive, negative, and boundary fixtures covering real project APIs/frameworks.

**Step 4 — Lock scope and configs.** Pin commit, JDK, dependencies, analyzers/rules, targets, and budgets.

**Step 5 — Run trials and save raw evidence.** Do not rely on dashboard screenshots; save reports, run statuses, manifests, and logs.

**Step 6 — Review findings via a sampling plan.** Classify TP, FP, inconclusive, and accepted risks; avoid biased sampling.

**Step 7 — Assess detection evidence.** Check positive/negative corpora and historical bugs; never claim global recall without complete ground truth.

**Step 8 — Assess operational fit.** Evaluate IDE, build, CI, latency, resources, triage effort, model upkeep, and governance.

**Step 9 — Apply hard gates.** Disqualify tools missing mandatory capabilities that speed or UI cannot compensate for.

**Step 10 — Compare trade-offs.** Use weighted scorecards where helpful, alongside component scores, sensitivity checks, and Pareto alternatives.

**Step 11 — Pilot on a live project.** Run long enough to measure adoption, FP burden, and regressions.

**Step 12 — Decide and plan re-evaluations.** Document rationale, accepted risks, owners, and triggers for JDK/tool/framework upgrades.

## 21. Common Mistakes

| Mistake | Why Is It Wrong? | Sound Practice |
| --- | --- | --- |
| Picking the tool with fewest findings | May lack scope/rules | Verify targets, rules, and completion first |
| Picking the tool with most findings | May be noisy with FPs/duplicates | Review samples and traces |
| Comparing issue counts without grouping rules | Mismatched units | Normalize findings/issues/occurrences |
| Ranking code quality by findings/KLOC | KLOC ignores exposure/complexity | Use only as a trend in fixed scope |
| Letting high-severity precision stand for all findings | Sampling bias | Stratified/random sampling |
| Claiming recall from injected bugs | Fixtures fail to cover all real bugs | Call it fixture detection rate |
| Summing all metrics into one score | High metrics hide mandatory gaps | Hard gates + scorecard |
| Hiding raw findings | Filters/baselines obscure outputs | Archive both raw and visible reports |
| Mixing FPs with accepted risks | Distorts precision and backlog | Track separately |
| Failing to pin rule/tool versions | Irreproducible results | Maintain manifests/versions |
| Ignoring timeouts/unknowns | Reports may be incomplete | Enforce completeness gates |
| Testing only one demo repo | Unrepresentative of frameworks/domains | Multiple corpora and live pilots |
| Ignoring models | Wrong sanitizer/nullness/alias hides flaws | Model fixtures and version audits |
| Letting average scores mask critical bugs | Diluted risk | Non-compensatory gates |

## 22. Self-Check Questions

**Question 1.** Why is a tool reporting 38 findings not automatically better than one reporting 310 findings?

**Answer:** Scope, rule sets, grouping, suppressions, detector capabilities, and FP rates may differ. Compare identical tasks and inspect evidence.

**Question 2.** Are finding, issue, and bug pattern identical?

**Answer:** No. Pattern is the defect template; finding is a concrete occurrence; issue may group multiple findings by root cause or policy.

**Question 3.** Why must denominators be stated when reporting findings/KLOC?

**Answer:** Readers must know which scope KLOC measures, whether generated/test code is included, and which unit findings count by.

**Question 4.** How do severity and confidence differ?

**Answer:** Severity reflects policy impact; confidence reflects detector certainty on a match. High severity never proves a finding true.

**Question 5.** A reviewed sample has 51 TP and 9 FP. What is precision?

**Answer:** `51 / (51 + 9) = 85%`, strictly within the adjudicated sample and under that rubric.

**Question 6.** Why can repository-wide recall not be computed solely from finding counts?

**Answer:** Undetected false negatives are unknown, leaving no complete ground-truth denominator.

**Question 7.** How should detecting 19/20 injected bugs be described?

**Answer:** A 95% fixture detection rate, not global recall of the tool.

**Question 8.** What can a weighted score obscure?

**Answer:** Missing mandatory requirements compensated by strong performance/integration scores. Enforce hard gates for non-compensable needs.

**Question 9.** What does min-max normalization depend on?

**Answer:** The min/max of the compared tool pool. Adding one outlier shifts relative scores for all other tools.

**Question 10.** Why do equal finding counts not prove two tools found the same bugs?

**Answer:** Sets may contain distinct rule IDs, classes, methods, or paths; compare identities and traces.

**Question 11.** Do `Collections.unmodifiableList` and `List.copyOf` share identical alias semantics?

**Answer:** No. One wraps a live view over the source list while the other creates a structural snapshot; neither deep-copies elements.

**Question 12.** If a tool lacks a rule for a critical framework source, can high performance scores compensate?

**Answer:** No, if it is a hard requirement. Either disqualify the tool or verify an approved compensating control.

**Question 13.** Why separate false positives from accepted risks?

**Answer:** An FP is an inaccurate alert; an accepted risk is a real confirmed issue tolerated by policy. Merging them skews precision and risk backlogs.

**Question 14.** Can a task returning exit code 0 with a skipped module count as a full scan?

**Answer:** No. Verify target coverage and completion evidence.

**Question 15.** If rankings swing sharply on minor weight tweaks, what should you conclude?

**Answer:** The decision is unstable; present trade-offs, hard gates, and Pareto alternatives rather than declaring one clear winner.

**Question 16.** Why do we need both positive and negative corpora?

**Answer:** Positives verify detection capability; negatives verify quietness on safe code. Positives alone leave FP burden unmeasured.

**Question 17.** If a tool drops to 0 findings after disabling security rules, does that show stronger security posture?

**Answer:** No. Disabled rules mean outputs reveal nothing about security issues.

**Question 18.** Which metric best compares CI runtime?

**Answer:** Under identical scope and conditions, measure multiple runs and report median/p95 or variance; separate compile, analysis, reporting, and cache modes.

**Question 19.** Why should a confirmed critical finding never be waived by a high composite score?

**Answer:** Composite scores are compensatory; critical issues are distinct risk conditions governed by policy hard gates.

**Question 20.** When a finding lacks enough evidence to classify, should it be labeled FP or TP?

**Answer:** Inconclusive/unknown. Never force a verdict without witnesses or counterproof.

## Key Takeaways

- **Total alert counts and composite scores do not directly measure quality**: first verify scope, rules, counting units, grouping, and completion status.
- **Precision is measurable on adjudicated samples; recall requires ground truth** and typically applies only to specific corpora—never claim repo-wide recall when FNs are unknown.
- **Severity, confidence, exploitability, exposure, and impact are separate axes**; never substitute one score for all of them.
- **Weighted scores can hide mandatory failures**; apply hard gates first, then weigh trade-offs via transparent scorecards or Pareto frontiers.
- **Tool evaluations require positive, negative, and boundary corpora, raw findings, model/version evidence, and operational pilots** across IDE, build, and CI.
- Sound conclusions always state **what was measured, what scope was scanned, what remains unknown, and why the choice was made**—never letting pretty numbers replace evidence.
