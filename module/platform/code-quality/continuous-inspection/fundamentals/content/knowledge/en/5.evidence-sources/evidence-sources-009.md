# Distinguishing Measured Data, Tool Inference, and Manual Assessment

In continuous code quality evaluation, a warning or number is meaningful only when the team understands **which evidence produced it and what the limits of that evidence are**. Coverage reports, duplication percentages, complexity metrics, issues detected by static analyzers, and reviewer comments are not the same type of information. They answer different questions and must be interpreted differently.

Evidence can be divided into three main categories:

- **Measured data** records what was observed or counted during a run, such as executed statements, analyzed lines, or failed test runs.
- **Tool inference** is a conclusion a scanner or analyzer draws from code, configuration, and its model, such as a warning about potential null dereference, duplicated code blocks, or dependency rule violations.
- **Manual assessment** is human judgment based on business context, architecture, operational risk, and evidence that tools may not see.

These three categories complement each other. Measured data shows what happened within observed scope; tool inference helps uncover issues likely to exist; manual assessment determines significance and criticality in real context. A sound process clearly records source, timestamp, scope, and owner for each conclusion, then uses rules, quality profiles, and quality gates to enforce policy consistently.

## 1. Three Evidence Types Answer Three Questions

| Evidence type | Primary question | Examples | Common limitations |
|---|---|---|---|
| Measured data | What was observed or counted during the run? | Test pass/fail, executed lines/branches, lines of code, build duration | Reflects only the scope, inputs, and environment executed |
| Tool inference | From code and analysis models, what does the tool believe may be wrong or violated? | Null dereference warnings, maintainability issues, duplication, vulnerable dependencies, architecture violations | May lack context, miss issues, or report false alarms; depends on rules and tool version |
| Manual assessment | What does the issue mean in the specific business and system? | Reviewer evaluating payment flow, approving time-bound exceptions, assessing impact severity | Depends on expertise, available info, and consistency across reviewers |

Some results contain both measurement and inference parts. For example, a tool may count executed lines from a coverage report and calculate a coverage percentage; the ratio is a metric computed from measured data. A tool may also analyze code structure and infer a block has high complexity. Therefore, when precision is needed, explicitly state input data, calculation, and conclusion instead of calling everything a “measurement.”

## 2. Measured Data: Recording What Was Observed

Measured data originates from an observable activity, such as running tests, building, instrumentation, or counting code structures. Its value depends on collection method, scope, and execution conditions.

### Common examples

- **Test results:** count of tests run, passed, failed, skipped, or errored; run duration; logs and stack traces of failed tests.
- **Coverage:** set of lines or branches executed in a test run, covered line/branch counts, and total lines/branches within calculation scope.
- **Code size:** file count, lines of code, module count, or component count analyzed under the tool's counting rules.
- **Pipeline timing:** start/end timestamps, build, test, and analysis durations; retry counts.
- **Dependency inventory:** package list, resolved versions, and dependency relationships read from manifests/lockfiles or build environments.
- **Check rule execution results:** number of times a check condition triggered or locations counted per configured definitions.

### Measurements require context

A number without scope easily misleads. 82% coverage might be line coverage of the entire repository, branch coverage of one module, or coverage of new code alone. These three figures are not interchangeable. When storing metrics, record:

1. Metric name and exact definition.
2. Value, unit, and component figures if available, such as numerator and denominator.
3. Scope: repository, module, file, new code, or entire codebase.
4. Corresponding commit SHA, baseline, timestamp, and run.
5. Tool, version, configuration, and excluded paths.
6. Execution conditions, such as which test suite ran and which environment produced the report.

For example, instead of merely recording `coverage = 82%`, a record can explicitly express:

```json
{
  "metric": "line_coverage",
  "covered_lines": 820,
  "coverable_lines": 1000,
  "value": 82.0,
  "unit": "percent",
  "scope": "new_code",
  "commit_sha": "8f2c1a7d...",
  "test_suite": "required-pr-tests",
  "report_status": "present"
}
```

This is a structural example, not a recommended quality threshold. When a report is missing, you cannot conclude coverage is 0 or reaches 100%; the accurate status is missing data or unevaluated.

## 3. Tool Inference: Conclusions by Rules and Analysis Models

Static analyzers, linters, dependency scanners, and architecture checking tools do not just record events. They apply rules, data models, and algorithms to identify suspicious structures or policy violations.

Examples:

- A static analyzer detects a variable that may be null at a method call site.
- A complexity rule warns that a function has too many control branches or is hard to follow.
- A duplication detector concludes several code blocks are identical per its matching algorithm.
- A dependency scanner matches packages and versions against vulnerability databases, then flags a dependency inside an affected version range.
- An architecture test detects module `domain` directly importing package `infrastructure`, violating dependency rules.

This result is a **finding requiring verification in context**, not automatically proof that a bug occurred in production. Tools can analyze statically without executing the program; therefore, they typically predict possibilities or highlight structural violations. On the other hand, tools can also miss bugs if rules do not cover implementation patterns, input data, or execution flows.

### Why can tools report inaccurately or miss issues?

- **Missing context:** the tool does not know a value was validated in an earlier layer, a branch runs only after authorization, or an API has a specialized contract.
- **Model limitations:** analysis of data flow, reflection, dynamic dispatch, macros, generated code, or frameworks may be incomplete.
- **Improper configuration:** rules are disabled, parameters are too loose/strict, paths are excluded, or profiles are misapplied across modules.
- **Stale reference data:** dependency scanners may use unsynced vulnerability feeds or misidentify packages/versions.
- **Inaccurate IDs or mapping:** renamed files, wrong source maps, or parsers misinterpreting reports can point findings to wrong locations.
- **Version differences:** scanner or rule algorithm changes can alter results even when the commit stays unchanged.

A finding should retain rule ID, description, location, severity, fingerprint, scanner version, profile, and source artifact. These details help reviewers understand what the tool inferred from and re-verify when needed.

### Severity does not equal probability or actual risk

Severity usually indicates how serious the rule or tool rates an issue category under its taxonomy. Severity is not necessarily the probability of failure, ease of exploitation, or concrete impact in the current system. A high-severity warning still needs inspection of execution conditions and impact scope; a low-severity warning can also matter if it sits on a sensitive business path.

Teams should separate attributes such as `severity`, `confidence`, `exploitability`, or `business_impact` when tools and processes provide them. Do not infer confidence from severity. If the scanner provides no confidence, leave it blank or state data is absent.

## 4. Manual Assessment: Placing Results in System Context

Humans can evaluate information tools lack, such as business rules, customer commitments, data sensitivity, operations, and architectural rationale. Manual assessment commonly appears in code reviews, root cause analysis, threat/risk reviews, exception decisions, and false positive confirmation.

A sound manual assessment should state:

- **Subject under review:** specific commit/PR, file, finding, metric, or decision.
- **Evidence reviewed:** code snippets, tests, logs, contract docs, architecture diagrams, or related check results.
- **Context:** business flow, deployment conditions, input data, and affected components.
- **Judgment:** whether the issue is real, impact level, exploitability, or operational impact.
- **Decision and rationale:** fix immediately, create tracking work, accept risk with deadline, or mark false positive.
- **Reviewer and timestamp:** who is accountable and when the judgment was made.

For instance, a scanner reports a vulnerable dependency. The reviewer inspects the dependency tree and confirms the package is pulled in transitively. The team checks execution paths further and confirms the affected feature accepts untrusted input. The final judgment must preserve the checked evidence and conditions. If the team decides to defer upgrading, the exception must have an owner, mitigations, and a review date.

Manual assessment can also err. Reviewers might miss rare branches, misunderstand contracts, or rely on outdated details. For high-impact decisions, require appropriate specialists, peer cross-checks, or executable evidence such as tests and reproduction steps.

## 5. Distinguishing Evidence, Metrics, and Conclusions

Quality reports often contain multiple layers of information. Separate them to avoid presenting a conclusion as if it were direct observation.

```mermaid
flowchart TD
    A[Input data and observations] --> B[Calculations / metric aggregation]
    A --> C[Rules and analysis models]
    B --> D[Quality metrics]
    C --> E[Findings / tool inference]
    D --> F[Policy evaluation]
    E --> F
    G[Context and manual assessment] --> F
    F --> H[Decision: fix, accept, monitor, or block]
```

Example with coverage:

1. **Observed data:** test reports record which lines/branches were executed.
2. **Metric:** the tool computes the percentage of covered lines/branches within chosen scope.
3. **Policy evaluation:** the quality gate compares the metric against configured conditions.
4. **Manual assessment:** reviewers inspect whether untested branches affect critical behavior and whether current tests have appropriate assertions.

Coverage is an execution metric, not direct proof that tests checked correct outcomes. Tests can run through a line without meaningful assertions. Conversely, a rarely executed branch might be non-critical in the current change, though that decision must stem from risk analysis rather than ignoring it just because the overall percentage is high.

Example with duplication:

1. **Input data:** the scanner reads files within analysis scope.
2. **Tool inference:** the algorithm detects two or more similar code blocks per configured thresholds.
3. **Metric:** the system calculates duplicated lines or duplication percentage over total analyzable scope.
4. **Manual assessment:** reviewers determine whether similar blocks share business meaning or merely match syntactically; whether extracting an abstraction makes the design easier to understand.

A duplication warning does not by itself prove a shared function should be created. Some similar snippets belong to two distinct business policies and should evolve independently.

Example with complexity:

1. **Input data:** function structure and control flow in source code.
2. **Tool inference/measurement:** calculates cyclomatic complexity or cognitive complexity per tool definitions.
3. **Finding:** warns that the function exceeds configured thresholds.
4. **Manual assessment:** inspect which branches represent business rules, whether responsibilities can be split, or whether keeping them together keeps logic easier to follow.

High complexity is a signal to review, not automatic proof a function is buggy. Low complexity likewise does not guarantee logic is correct or understandable.

## 6. Using Evidence to Classify Warnings

When a warning appears, inspect in sequence to avoid hasty decisions:

1. **Identify source:** is this measured data, a tool-inferred finding, or a reviewer comment? If aggregated, locate input data and calculation.
2. **Confirm exact version:** verify commit SHA, scanner version, rule/profile version, baseline, and run timestamp.
3. **Read scope:** determine module, file, new code, or entire codebase; check exclusions and missing data.
4. **Inspect raw evidence:** open the code line, test report, dependency tree, logs, or related artifacts rather than relying solely on summary messages.
5. **Reproduce when needed:** run targeted tests, build a minimal reproduction, or re-run the scanner with identical config if results are unclear.
6. **Add manual context:** identify business flow, execution conditions, impact, and existing safeguards.
7. **Record decision:** fix, monitor, grant exception, false positive, or request more data; clearly state rationale and owner.

| Classification | Required evidence | Appropriate handling |
|---|---|---|
| Confirmed issue | Finding has plausible location and path; tests or reproduction support when applicable | Fix, add tests, and re-verify on the new commit |
| False positive | Evidence shows warning condition cannot occur or rule does not apply in this context | Record rationale, verifier, and narrow suppression if needed |
| Insufficient data warning | Missing reports, dependency trees, source mapping, or required context | Gather additional data; keep unevaluated status |
| Accepted risk | Impact assessment, mitigations, owner, and review deadline | Create controlled exception, log trail, and review on time |
| Pre-existing out-of-scope issue | Run history or baseline proves the issue existed before the PR | Log and prioritize per plan; avoid misattributing to new changes |

Do not apply the false positive label merely because fixing takes time or because a gate is blocking a PR. False positive means the warning does not reflect an issue in the inspected context; that decision requires technical rationale.

## 7. Connecting Evidence to Rules, Quality Profiles, and Quality Gates

**Rules** define conditions to search for. **Quality profiles** select the rule set and configuration applied to a language or scope. **Quality gates** evaluate results against agreed quality conditions. These three components form automated policy, yet do not eliminate the need to inspect evidence sources.

For example, a profile enables a rule detecting ignored error results from an API. The scanner reports a finding on a code line. The gate is configured to block new issues at a certain severity. When the gate fails, the team must examine the finding, rule ID, code snippet, and processing flow to confirm impact level. The gate delivers a policy decision; it does not replace reviewers performing contextual analysis.

For metrics, quality gates must clearly state which metric, scope, baseline, and condition apply. If the gate checks new code coverage, reports must prove new code scope was identified accurately. If the gate checks duplication, it must be clear which generated code or files the tool excludes. If the gate checks complexity, it must be clear which complexity type and unit are measured.

Not every manual judgment can be turned into a rule. Assessments relying on business context or risk appetite often need human decisions. However, standardizable parts should be automated: for example, requiring an owner and expiration date when accepting an exception, or requiring an issue link to the PR before closing a warning.

## 8. Recording Provenance and Confidence Levels

Every result should carry provenance so others know who or what produced it, from which data, and under which conditions.

For measured data, store collection tool, timestamp, scope, version, and raw report. For tool inference, store scanner, rule ID, profile, parameters, fingerprint, and location. For manual assessment, store reviewer, timestamp, referenced evidence, judgment, and decision.

An assessment record can be represented as follows:

```yaml
assessment:
  subject:
    repository: payments-service
    commit: 8f2c1a7d
    pull_request: 248
  evidence:
    type: tool_finding
    source: static-analyzer
    scanner_version: x.y.z
    rule_id: error-handling-required
    profile_version: backend-profile-17
    artifact: reports/static-analysis.json
  review:
    status: confirmed
    rationale: "Error result from payment gateway is ignored in main processing flow."
    reviewer_role: code-owner
    reviewed_at: "2026-04-18T09:10:00Z"
  decision:
    action: fix_required
```

This example only illustrates structure. In real systems, avoid recording unnecessary personal information; reviewer IDs or roles can be stored per audit policy. If using confidence labels, clearly define how they are generated and what they mean. Do not assign an arbitrary confidence number just to make reports look quantitative.

## 9. Tracking Trends Without Conflating Evidence Types

Quality dashboards should present measured data, automated findings, and manual assessments distinctly. They can be combined on one screen provided sources and update timestamps are shown.

Useful views include:

- **Measured data:** line/branch coverage, test pass/fail counts, pipeline duration, and analyzed file scope.
- **Tool inference:** new issues by rule/severity, detected duplication, functions exceeding complexity thresholds, flagged dependencies, and architecture violations.
- **Manual assessment:** confirmed findings, false positives, active exceptions, overdue exceptions, and decisions awaiting owners.
- **Policy outcomes:** PR gate pass rate, frequently failing gate conditions, and time from detection to resolution.

When comparing over time, keep identical metric definitions and scanner versions or mark milestone changes. If quality profiles, rules, or baselines change, annotate that event on the chart. A spike in issue counts could come from lower-quality new code, or from upgrading the scanner and enabling new rules. Configuration history distinguishes the two causes.

Do not use a single composite score to rank quality across teams if measurement methods, application types, and check scopes differ. If a score is needed, publish formula, weights, input data, and interpretation limits. Metrics should support improvement decisions instead of becoming targets that incentivize teams to game numbers while overlooking real risks.

## 10. Combined Example: A PR Adding Payment Functionality

A PR adds payment functionality. CI runs tests and produces a coverage report; the report records 840 out of 1,000 coverable lines executed. This is input data for an 84% line coverage metric within the chosen scope. In the same run, the static analyzer finds that error results from the payment API may be ignored. The dependency scanner warns of an HTTP library inside a vulnerable version range. A reviewer notices the business module calls the provider's adapter directly, violating agreed architectural boundaries.

The team classifies each piece of evidence:

1. **Coverage:** inspect report and baseline to confirm scope; check which critical branches lack tests. If tests merely execute lines without verifying business outcomes, add assertions.
2. **Error handling finding:** read rule and code flow; run tests for API error responses. If the path genuinely ignores errors, confirm the finding and fix it.
3. **Dependency warning:** inspect dependency tree, affected version, and patch; evaluate how the application uses the library, then upgrade or record a controlled exception if unable to update immediately.
4. **Architecture comment:** cross-reference dependency rules and module diagrams; route communication through permitted interfaces/ports and have adapters implement that contract.

After fixing, CI runs on the new commit and stores a new inspection run. The team compares metrics and findings between the two runs, checks whether configuration stayed identical, and evaluates the quality gate. History preserves prior reports and decisions to explain why the PR was previously blocked.

The example shows why results must not be lumped together as “the scanner says code is bad.” Coverage is a metric grounded in execution data; a finding is an inference by rules; an architecture comment is an assessment grounded in system conventions. Each needs its own verification method, yet all contribute to the final quality decision.

## 11. Principles for Team Adoption

- Tie every metric and finding to commit, inspection run, scope, tool version, and applied configuration.
- Distinguish raw data, calculations, inferences, and human decisions in reports.
- Do not treat high coverage as proof of correct testing; do not treat automated findings as confirmed bugs; do not treat manual remarks as accurate without backing.
- When classifying warnings, open relevant artifacts and context; reproduce issues when impact or accuracy is unclear.
- Record rationale, owner, and review date for false positives or exceptions.
- Retain run history and configuration snapshots to explain shifts in results over time.
- Use quality gates for automatically verifiable conditions; route decisions needing business context to accountable people.
- View trends as improvement signals while checking scanner, rule, baseline, and scope changes before concluding quality shifted.

When teams distinguish clearly between what is measured, what tools infer, and what humans evaluate, they can read reports more accurately, reduce subjective debates, and make defensible decisions. That is the foundation for integrating code quality evaluation into commits, PRs, and CI consistently and improving based on evidence.
