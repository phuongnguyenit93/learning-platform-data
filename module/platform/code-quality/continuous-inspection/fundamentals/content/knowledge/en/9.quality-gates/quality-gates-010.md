# Policy for Missing Reports or Not-Applicable Metrics

A quality gate can only make reliable decisions when it receives valid data for the conditions it needs to evaluate. In real pipelines, sometimes a coverage report is not generated, the scanner cannot read a file, a module has no tests yet, or a metric does not fit the type of code being analyzed. If the system automatically treats missing data as passing, the gate may permit merging an unchecked change. If it treats every not-applicable metric as zero or failed, the gate may block valid changes and generate unnecessary exceptions.

Teams need distinct policies for data states: valid value, zero, not applicable, missing, invalid, partial, and stale. These states carry different meanings. In particular, "no report" does not mean "metric equals 0", and "not applicable" is valid only when there is evidence showing the measurement genuinely does not fit that scope. Gate policy must specify when to proceed, when to rerun, when to review manually, and when to block the change.

## Why Does Missing Data Change the Meaning of a Quality Gate?

A quality gate evaluates a set of conditions based on analysis results and supplied reports. For instance, a gate might require new-code coverage to meet a threshold, zero new critical vulnerabilities, and duplication within limits. Each condition requires an appropriate data source.

Suppose a pipeline reports 0% coverage. There are at least two different explanations:

- Tests ran, a valid report was produced, and zero eligible lines of code were executed. This can be an actual coverage value of 0%.
- Tests did not run or the coverage report was not generated, so the scanner lacked data to compute the percentage. This is a missing-data state, not 0%.

If the gate treats both situations identically, the team cannot tell whether the system is measuring test quality or experiencing a pipeline failure. Similarly, a module with no new code may have no new-code coverage metric in that run. That case can be not applicable under the metric's definition, but only once the scanner confirms the new-code scope is empty and other mandatory steps completed.

A clear data policy helps the gate separate three questions:

1. **Does the value meet the threshold?** This is a quality evaluation based on valid data.
2. **Is there enough data to evaluate?** This is an evaluation of pipeline completeness and reliability.
3. **Does the condition apply to this change?** This is an evaluation of whether the metric fits the scope.

Do not collapse these three questions into a simple numeric comparison.

## Distinguishing Data States

Before configuring gate behavior, the team must agree on the meaning of each state. Status names inside tools may vary, but the domain model should be clear enough to map cleanly.

| State | Meaning | Example | Initial handling |
|---|---|---|---|
| Valid value | Report generated and data is eligible for evaluation | 82% coverage from a test report matching the commit | Compare against gate threshold |
| Zero | Valid measured value is genuinely 0 | Zero lines executed within valid coverage scope | Evaluate against threshold; typically fails if coverage > 0 is required |
| Not applicable (N/A) | Metric is meaningless or outside defined scope | PR edits only documentation, with no source code measured for coverage | Apply approved N/A policy and record rationale |
| Missing | Required data or report is absent | Tests never ran so no coverage XML exists | Rerun or block per mandatory level |
| Invalid | File exists but cannot be trusted or read | Corrupted XML, wrong schema, or malformed report | Treat as lacking evidence; fix producer or ingestion step |
| Partial | Only part of the scope was measured | One module failed to build while others have reports | Surface missing scope and apply risk-based policy |
| Stale | Valid data that does not belong to the current commit or run | Coverage report fetched from a prior commit's artifact | Do not use to decide current commit; produce fresh report |
| Unknown | Tool cannot determine status | Scanner hit internal error or could not resolve scope | Keep unevaluated and investigate |

"No alerts" must also be distinguished from "unable to analyze". If the scanner ran cleanly over the whole scope and found zero issues, that is a valid result of zero issues. If the scanner failed to run or skipped a module, zero issues cannot be interpreted as clean evidence.

## Core Rule: Never Turn Missing Data into a Passing Result

When a mandatory condition lacks data, the gate has no basis to confirm that condition passed. For checks protecting critical risks, the policy should normally fail closed: missing or unknown states keep the gate failed or pending until valid evidence arrives.

Fail closed does not mean every N/A metric must fail the pipeline. It means a mandatory condition must never automatically be treated as passed when unevaluated. A genuinely not-applicable metric can be skipped under explicit policy; a report missing due to a pipeline failure must be handled as missing evidence.

### Fail closed

Fail closed is a handling strategy where the system refuses passage when protective conditions cannot be verified. It suits high-impact checks such as mandatory security analysis, dependency vulnerability checks, verification of critical modules, or quality gates used as merge conditions.

For example, if security analysis failed to run due to a scanner error, the pipeline must not show "passed" merely because an empty result contains zero vulnerabilities. The status must indicate analysis failed or did not complete.

### Controlled fail open

Fail open allows the workflow to proceed when a condition cannot be evaluated. This is occasionally needed for low-risk checks, when a system cannot block releases due to a temporary auxiliary service outage, or when scope is confirmed not applicable.

However, fail open must be tightly bounded: which conditions are eligible, for how long, who approves, what risk is accepted, and what compensating controls apply. Never configure all scanner errors or all missing reports to pass unconditionally.

### Pending or not-evaluated state

Some platforms provide pending, unknown, or error states. These are usually better representations than forcing missing data into pass/fail. CI policy can hold a PR ineligible for merge until mandatory checks complete, or allow a time-bound exception under an approval process.

Teams must distinguish the status displayed by the scanner from the decision enforced by the branch management system. A scanner may report "analysis failed", while branch protection decides whether that status blocks merging.

## Policy by Data Type

Do not apply one blanket rule to all reports. Importance and verification methods differ across coverage, static analysis, dependency scanning, and other metrics.

### Missing coverage report

Coverage usually depends on test execution and report export. If the report is missing, check:

- Was the test task invoked and did it complete?
- Was the coverage tool enabled and configured properly?
- Was the report written to the path expected by the scanner?
- Was the report produced from the exact commit and matching bytecode?
- Were any modules or test sources skipped?
- Do logs show the report failed to import or was rejected?

If coverage is a mandatory condition on new code, a missing report should normally leave the gate failed or unevaluated. The pipeline needs to rerun report generation or fix configuration. Do not default coverage to 0, as that corrupts measurement data; nor mark it N/A just to let the PR through.

If a project lacks tests for a module type or the coverage tool does not support that language, the team must decide whether the metric is truly N/A or the project is missing a needed verification layer. N/A fits only with technical grounds and defined policy; if tests are a quality requirement yet absent, that is a control gap to record.

### Missing static analysis report

If the scanner produced no results, could not reach the analysis server, or failed to detect the module, the gate lacks evidence regarding bugs, code smells, and vulnerabilities in that scope. For mandatory static analysis, this state should usually block merging until a clean run succeeds.

If only one module failed, do not let results from the remaining modules represent the entire repository. Display per-module results alongside an aggregated partial/failed status. If the project has a policy allowing experimental modules to temporarily opt out of the gate, the exception must specify the module, owner, expiration date, and compensating control.

### Missing test report or unrun tests

Test reports record which tests ran, passed, failed, or were skipped. Having no report can happen because tests did not run, the test runner crashed, or artifact saving failed. This differs from a valid report documenting zero tests.

If testing is a mandatory condition, having no test report must be treated as missing evidence. If a module intentionally has no tests by design, document that decision and clarify whether the quality gate requires minimal tests or alternative checks.

### Missing dependency or security report

Dependency scanning, secret scanning, and other security checks protect against risks that source analysis alone does not cover. If a mandatory security report is not produced, you cannot conclude the project is vulnerability-free.

Policies should prescribe fail closed for critical security steps. If an auxiliary tool is temporarily down and the organization allows releasing under an exception, require an authorized risk acceptor, remediation deadline, and compensating check.

### Metrics meaningless for the change type

Some metrics may not apply in certain cases. For example, a PR editing only documentation or configuration files may contain zero new Java lines for coverage calculation. A module containing only generated code may follow a separate policy for duplication.

However, changing file types or module structure does not automatically make a metric N/A. The scanner must confirm the scope truly holds no measurable targets. If source code exists yet the report is missing, the status is missing; if measurable targets exist yet the tool lacks support, that is unsupported/unknown and needs a separate decision.

## N/A Decisions Must Have Explicit Criteria

N/A (not applicable) is a conclusion that a condition does not fit the evaluated scope. It is not another way of saying "unknown", "no data", or "did not run".

A metric should only be marked N/A when defined criteria hold, such as:

1. Scope was accurately identified and processed cleanly by the scanner.
2. No eligible targets exist for that measurement, or the change type falls outside the metric's goal per policy.
3. No build, scanner, report-import, or checkout errors caused data to vanish.
4. Other mandatory checks still completed and their results were recorded.
5. The N/A rationale is traceable, and exceptions have an accountable owner if needed.

For instance, a PR editing only README content without touching source code or tests can be exempted from new-code coverage if the scanner confirms no new in-scope code exists. Conversely, a PR adding Java code whose coverage report fails to appear is not eligible for N/A.

### N/A is not 0

Zero is a meaningful measurement result. If 50 eligible lines exist and tests execute none of them, coverage is 0%. N/A means no valid denominator exists or the measurement falls outside scope. Both cases must be persisted and displayed separately.

### N/A is not an arbitrary exemption

If the team wishes to skip a metric for a module, predefined criteria are required. For example, only documentation-only modules with zero new source code are exempt from source coverage. PR authors must not be allowed to manually pick N/A simply because a metric is failing.

### N/A requires a verification source

Verification sources can be build metadata, changed file lists, scanner outputs, artifact types, or approved scope rules. An empty string in a report is not N/A evidence.

## Recommended Policy Matrix

The table below is a reference model. Teams must adapt it to project risk levels, tooling, and branch protection policies.

| Condition | Data status | Suggested gate behavior | Evidence or next step |
|---|---|---|---|
| Mandatory new-code coverage | Valid value | Compare against threshold | Verify report and scope |
| Mandatory new-code coverage | Missing / invalid / stale | Fail or pending | Regenerate report on exact commit |
| New-code coverage | Grounded N/A | Skip coverage condition per policy | Record rationale and exempt scope |
| New-code coverage | Valid 0 value | Fail if threshold > 0 | Inspect tests and eligible lines |
| Mandatory static analysis | Scanner completed, zero issues | Pass issue condition | Verify all modules were scanned |
| Mandatory static analysis | Scanner error or partial scope | Fail or pending | Fix scanner/build error and rerun |
| Mandatory security scan | Missing or stale report | Fail closed per security policy | Rerun or request approved exception |
| Duplication | Zero eligible code | N/A if scanner confirms empty scope | Persist scope-confirmation result |
| Complexity | Code present but uncomputable | Unknown/invalid; do not auto-skip | Inspect parser, language, and config |
| Optional module | Time-bound exemption | Allow proceeding per exception | Record owner, reason, expiration, and compensating check |

The matrix must specify gate behavior for N/A, missing, invalid, and partial states alike. Defining thresholds only for numeric values leaves the team without a policy when data is absent.

## Building a Data-Handling Flow in CI

The pipeline should check report existence, validity, and synchronization before passing data to gate evaluation. Reference flow:

```mermaid
flowchart TD
    A[Checkout exact commit] --> B[Build and run tests]
    B --> C[Generate sources, bytecode, and reports]
    C --> D[Check report existence]
    D --> E{All required reports present?}
    E -->|No| F[Mark missing or partial]
    F --> G[Rerun or report data error]
    E -->|Yes| H[Check format and source commit]
    H --> I{Report valid and fresh?}
    I -->|No| J[Mark invalid or stale]
    J --> G
    I -->|Yes| K[Evaluate scope and applicability]
    K --> L{Metric applicable?}
    L -->|Yes| M[Compare value with threshold]
    L -->|No| N[Confirm N/A and log rationale]
    M --> O[Aggregate quality gate conditions]
    N --> O
    O --> P{All mandatory conditions handled?}
    P -->|No| Q[Pending or fail per policy]
    P -->|Yes| R[Return gate status and evidence]
```

Exact steps depend on the tool. Some integration plugins check reports and scanner status automatically; some pipelines require scripts to validate artifacts before invoking the analyzer. Either way, preserve the distinction between report-generation failures and failing metric results.

### Verifying report synchronization

A report may exist yet come from an older commit. The pipeline should tag artifacts with commit, build ID, or matching metadata. If origin cannot be verified, do not use that report to evaluate the current PR.

### Checking format and completeness

An XML or JSON file may exist yet be truncated, violate schema, or contain only one module. Checking file existence alone is insufficient. Validate successful parsing, supported format version, and expected module coverage.

### Aggregating status across mandatory conditions

The gate aggregator must know whether each condition is passed, failed, valid N/A, pending, or error. An optional condition might not block merging; a mandatory condition missing data must follow fail-closed policy or an approved exception.

## Distinguishing Pipeline Errors from Failing Code Quality

These two situations require different messages and different owners.

| Situation | Meaning | Typical resolver |
|---|---|---|
| Quality gate failed | Analysis completed, data valid, one or more quality thresholds missed | Developer and module owner fix code issues |
| Build/test failed | Code failed to build or tests failed | Developer and build/test team |
| Missing report | Report generation or saving step did not complete | Pipeline, build, or test-tooling owner |
| Invalid report | Corrupted file, wrong schema, or unreadable | Report producer tool owner and scanner config owner |
| Stale report | Data belongs to a different commit or build | CI owner fixes artifact flow and commit binding |
| Partial analysis | Part of modules or file types were not analyzed | Repository owner and analyzer configuration |
| Valid N/A metric | Measurement does not apply by definition and scope | Gate records exemption per policy |

If every state simply prints "Quality Gate Failed", developers waste time fixing code when the real culprit is the pipeline failing to generate a coverage report. Conversely, if pipeline errors turn into "Skipped" without blocking or logging, teams can overlook a prolonged control blind spot.

## Procedure When Reports Are Missing

When a gate reports missing data, responders should follow this sequence:

1. **Identify the missing condition:** coverage, test execution, static analysis, dependency scan, or other data.
2. **Check the producer step:** was the corresponding task triggered and did it complete?
3. **Inspect the artifact:** does the file exist, parse cleanly, cover all modules, and match format?
4. **Verify source commit:** was the report generated from the exact commit and matching bytecode?
5. **Check import configuration:** is the scanner reading the right path and report version?
6. **Classify state:** missing, invalid, partial, stale, or grounded N/A.
7. **Apply policy:** rerun, fix pipeline, await results, or request an authorized exception.
8. **Save evidence:** logs, build ID, commit, rationale, and post-resolution outcome.

Never edit report numbers directly or create dummy empty files to satisfy the scanner. Doing so merely masks data errors and renders the gate meaningless.

## Controlled Exceptions When Immediate Recovery Is Impossible

Occasionally an analysis service or CI system suffers an outage and cannot produce reports during PR handling. If organizational policy permits proceeding, a clear exception workflow is required.

An exception should include:

- Which condition or report is missing.
- Affected commit, PR, module, and scope.
- Known cause or investigation status.
- Risk of proceeding without results.
- Approver with appropriate authority.
- Compensating controls, such as manual review, running an alternate scan, or testing in another environment.
- Exception expiration and person responsible for rerunning checks.
- Evidence after service recovery and final verification outcome.

Exceptions should not renew automatically. Upon expiration, the system should alert or revert status to failed if mandatory checks remain uncompleted. For critical security checks, exception approval authority should belong to the role accountable for risk management.

## Example: Coverage Report Not Produced in a PR

A PR adds two new Java classes. The quality gate requires at least 80% new-code coverage. The pipeline builds cleanly, yet the test step is marked skipped due to CI profile configuration. The scanner still runs and finds no coverage report.

If the system treats a missing report as 0%, the PR fails as if tests ran and covered zero lines—which misrepresents real data. If the system treats a missing report as N/A, the PR could merge despite two untested new classes. Both distort metric meaning.

Proper policy marks coverage as missing and places the quality gate in pending or failed per rules. The CI owner investigates why tests were skipped, re-enables the test task, generates the coverage report from the exact commit, and reruns the scanner. Once a valid report is ingested, the gate compares actual coverage against the 80% threshold.

If the team decides to grant an emergency exception, the exception must have an approver, rationale, compensating checks, and a deadline to finish tests. Never change the data state to N/A just to bypass the condition.

## Example: Metric Not Applicable to Documentation Changes

A PR modifies only the README and user guides. The scanner confirms the diff contains zero source code or tests within coverage scope. Mandatory steps for checkout, config check, and analysis still complete. Per project policy, new-code coverage can be marked N/A because there are no measurable targets.

The gate skips only the coverage condition while still running other checks applicable to the PR, such as secret scanning on changed files or documentation formatting checks if required. The report explicitly records the N/A rationale as "no eligible source code in diff", along with the commit and checked scope.

If the PR also edits a Java file while the coverage report is missing, the metric cannot be marked N/A simply because most edits were documentation. Applicability must be evaluated across the entire eligible code scope.

## Example: Partial Module Analysis Failure

A repository has three modules: `api`, `billing`, and `reporting`. The first two build and analyze cleanly; `reporting` fails to compile due to a missing dependency. The aggregated report still contains data from two modules.

If the gate checks only "at least one report present", it might mark passed even though the third module went unanalyzed. Policy must require all mandatory modules or list exempt modules under an exception. Aggregated status must remain partial/failed until `reporting` is resolved.

If `reporting` is optional and has an approved exception, the gate can proceed per policy, yet results must show the skipped module, reason, owner, and deadline. Never present partial results as a full repository analysis.

## Designing Messages So Developers Know What to Do

Gate messages should state the condition, data status, and required action. A message like "Coverage failed" is inadequate when the report is actually missing.

Useful messages should include:

- Gate condition name and related metric.
- Measured value or data status: missing, invalid, stale, partial, or N/A.
- Evaluated module, file, or new-code scope.
- Report source and commit/build ID.
- Known cause or step to inspect.
- Accountable owner or team when the issue lies in the pipeline.
- Next action: fix code, rerun tests, restore scanner, or request exception.

Example:

```text
Quality Gate: PENDING
Condition: New Code Coverage
Data status: MISSING
Commit: 4f82a1c
Expected report: coverage/coverage.xml
Reason: Test task was skipped; no report was produced.
Next action: Run the test and coverage tasks, then rerun analysis.
```

This example communicates an unevaluated status due to a missing report. Only when a valid report exists should the message display the actual coverage value alongside the required threshold.

## Monitoring Quality Gate Data Quality

Do not track only gate pass/fail counts. Teams should also measure input data reliability and exception frequency.

| Operational metric | Meaning | How to use |
|---|---|---|
| Mandatory report generation success rate | Stability of artifact creation | Catch test, build, or coverage tooling errors |
| Full-analysis completion rate | Share of runs covering all mandatory modules | Spot scope gaps |
| Invalid or stale report rate | Rate of formatting or commit-sync errors | Improve artifact pipelines and metadata |
| N/A rate by metric/module | Frequency of skipped conditions | Catch overly broad N/A configs or unsupported modules |
| Exception count and age | Usage of controlled fail open | Audit lingering or unowned exceptions |
| Rerun recovery rate | Ability to recover from data errors | Assess CI stability and resolution time |
| Gate pending/error rate | Share of runs unable to reach a verdict | Locate scanner and pipeline bottlenecks |

If the N/A rate spikes after a configuration change, check whether scope narrowed unintentionally. If stale reports rise, review artifact naming, caching, and commit binding. These operational metrics tell whether the gate is trustworthy or merely greening out frequently.

## Configuration Conventions and Responsibilities

To enforce policy consistently, teams should align on:

1. The list of mandatory metrics and their corresponding report sources.
2. Definitions for valid, zero, N/A, missing, invalid, partial, stale, and unknown states.
3. Concrete criteria for marking a metric N/A.
4. Gate behavior per status and per condition risk level.
5. Rerun procedures and owners when reports are missing or wrong.
6. Exception approval authority, deadlines, and compensating controls.
7. How per-module and aggregated statuses are displayed.
8. Review cadence for N/A rates, report errors, and exceptions.

Metric owners must understand calculations and data limitations. Pipeline owners must ensure artifacts are produced and handed off for the exact commit. Quality gate owners must define mandatory conditions and missing-data behavior. In small projects one team may hold multiple roles, yet accountability must stay clear.

## Checklist Before Accepting a Quality Gate Result

- [ ] All mandatory reports were generated from the exact commit.
- [ ] Reports exist, are readable, and match expected schema.
- [ ] Expected module/file scope was fully analyzed.
- [ ] No stale artifacts or artifacts from another build were used.
- [ ] Zero values are distinguished from missing data.
- [ ] N/A has explicit criteria, rationale, and verification evidence.
- [ ] Partial, invalid, and unknown states follow policy rather than auto-passing.
- [ ] Critical security conditions enforce fail-closed behavior or approved exceptions.
- [ ] Gate clearly displays failing conditions and next actions.
- [ ] All exceptions have an owner, approver, compensating control, and expiration.
- [ ] Aggregated results do not conceal skipped modules or missing reports.

## Conclusion

A quality gate must distinguish valid values, zero values, N/A, missing, invalid, partial, stale, and unknown states. Zero is a measured result; N/A is an evidence-backed conclusion that a metric does not apply; missing or invalid means evidence is absent and cannot automatically pass. For mandatory conditions—especially security checks and critical-scope analyses—teams should use fail-closed behavior or pending status until valid data arrives. Fail open should be used only within bounded scope, with an approver, expiration, and compensating controls. When pipelines validate reports, gates display clear statuses, and every exception is traceable, pass/fail decisions truly reflect code quality and verification completeness.
