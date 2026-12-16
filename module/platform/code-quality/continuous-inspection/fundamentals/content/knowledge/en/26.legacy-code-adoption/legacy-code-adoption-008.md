# Training Teams to Read Findings and Resolve Failed Quality Gates

When a pull request (PR) or build fails a quality gate, the team needs to know exactly which condition failed, what data produced the result, and what action resolves the root cause. Simply seeing a red status and making random edits, disabling rules, or adding suppressions wastes time and can conceal genuine risk.

A quality gate is a configured set of conditions evaluating an analysis run's quality. A gate can inspect issues, coverage, duplication, complexity, or other measures; some projects apply distinct conditions to new code versus the overall codebase. A failed gate means at least one configured condition was not satisfied. That alone does not prove the source code is defective: outcomes can also stem from missing reports, misconfigured baselines, incomplete scanner runs, or unsuitable configurations.

In **Continuous Inspection Fundamentals**, learners must know how to read findings, quality profiles, quality gates, and coverage, duplication, and complexity metrics; separate code quality issues from pipeline/data failures; prioritize by risk; and verify fixes via a fresh analysis tied to the exact commit. The goal is turning gate status into an evidence-based diagnostic and improvement workflow.

## 1. Understanding What a Quality Gate Answers

A quality gate is a set of automatically evaluated conditions over analysis results. Each condition typically specifies:

- **Metric/measure:** the quantity checked, such as new-code coverage or new issues.
- **Scope:** whole project, new code, a branch, or a module scope depending on the tool.
- **Operator:** comparison operator such as greater than, less than, or equal to.
- **Threshold:** configured target limit.
- **Actual value:** value returned by analysis.
- **Status:** condition outcome, such as passed or failed.

Illustrative example:

| Gate Condition | Hypothetical Threshold | Analyzed Value | Result |
|---|---:|---:|---|
| Coverage on new code | At least 80% | 72% | Fail |
| Duplication on new code | At most 3% | 1.8% | Pass |
| New Blocker issues | Equal to 0 | 1 | Fail |

Here, the gate fails because coverage sits below threshold and one new Blocker issue exists. Duplication passes. Thresholds of 80% and 3% are illustrative only; every organization must define thresholds based on policy, tooling, project type, and risk.

### 1.1. A Failed Gate Is Not Always a Single Finding

A gate often aggregates multiple conditions. When a gate fails, open the breakdown to identify all failing conditions. Fixing one finding will not pass the gate if another condition remains unmet.

### 1.2. A Passing Gate Does Not Prove Bug-Free Software

A gate checks only configured metrics and rules within analyzed data scope. A passing gate does not prove all business rules are right, every vulnerability is caught, or tests verify every behavior. Human review and additional testing remain essential.

### 1.3. Distinguishing Gate Failure from Analysis Failure

This is the first check when reading status:

| Status | Meaning | Required Action |
|---|---|---|
| Quality gate failed | Analysis produced valid results, yet one or more conditions failed | Inspect failing conditions and investigate root causes |
| Analysis/scanner failed | Scanner or analysis step erred before yielding valid output | Check logs, config, permissions, connectivity, and inputs |
| Analysis pending | Server is still processing the task | Wait for that task to finish; do not draw gate conclusions yet |
| No analysis/no report | Analysis data or required reports are absent | Check triggers, tasks, artifacts, and report paths |
| Unknown/stale result | Unclear which revision results belong to, or data is outdated | Do not treat as evidence for current commit; re-run on exact revision |

Do not treat a scanner failure by editing code around an old finding, and do not treat a quality gate fail merely by bumping timeouts once analysis has completed and flagged unmet quality criteria.

## 2. Reading a Failed Quality Gate in Detail

When opening the results page or PR decoration, inspect in this order:

1. **Right revision?** Confirm repository/project, branch or PR, commit SHA, run ID, and analysis task.
2. **Analysis finished?** Separate pending, failed, and completed tasks.
3. **Which gate applied?** Check active gate name, profile/rules, and effective configuration.
4. **Which conditions failed?** Note metric, scope, threshold, and actual value.
5. **Which findings relate?** Open the issues or code locations driving the failure.
6. **Are inputs valid?** Verify coverage reports, source scope, baseline, and artifacts.
7. **What is the affected scope?** New code, entire project, module, or multiple projects.
8. **What action fixes the root cause?** Edit code, add tests, perform controlled config updates, or manage exceptions.

### 2.1. Record Evidence Before Fixing

Keep a short investigation note for each occurrence:

| Field | Information to Record |
|---|---|
| Commit/revision | SHA of analyzed source |
| Pipeline/task | Run ID, job ID, and analysis task ID if available |
| Gate | Active gate or policy name |
| Failed conditions | Metric, scope, threshold, and actual value |
| Findings | Rule ID, severity, file/line, or issue ID |
| Inputs | Coverage report, source scope, baseline, and tool version |
| Decision | Fix code, add tests, fix pipeline, config, or exception |
| Verification | New commit and post-fix analysis outcome |

Recording this gives reviewers and developers shared evidence instead of vague messages like "the quality gate is red."

## 3. Verifying Results Belong to the Right Commit

Before investigating findings, confirm the gate result matches the exact source revision under review. A PR may receive new commits while an older pipeline is still running; an older task can finish after a newer one.

Verify:

- Commit SHA of the PR head or merge result per repository policy.
- Commit SHA checked out on the runner.
- Branch/PR ID and target/reference branch.
- Pipeline run, attempt, and scanner job.
- Analysis task ID returned by the server.
- Exact commit and branch that task actually analyzed.
- Coverage/test artifacts tied to the same revision and run.

Never use a prior commit's pass/fail status to judge a new commit. If SHAs mismatch, keep old results as history and trigger analysis for the current revision.

### 3.1. Check Baseline and New Code

New-code gates depend on new-code definition and baseline/reference branch. If the baseline shifts or target branch updates, lines counted as new can change. When metrics jump unexpectedly, check baseline, merge base, branch mapping, and analysis timing before assuming code improved or degraded.

### 3.2. Check Profile and Rule Versions

If source code stayed unchanged yet issue counts or gate results shifted, the profile, rule parameters, scanner/analyzer version, or exclusions may have changed. Record effective configuration for each run to compare fairly.

## 4. Classifying Root Causes of Gate Failure

Not every gate failure demands the same action. Categorize root causes into groups:

| Category | Signals | First Response |
|---|---|---|
| Code issue | New finding with concrete location and rule | Read rule, verify behavior, fix root cause |
| Test/coverage gap | Low coverage or uncovered branches in report | Inspect report, test scope, assertions, and add tests |
| Duplication | New clone blocks or percentage above limit | Inspect clone locations and evaluate business meaning |
| Complexity | Function/class exceeds threshold or tangled structure | Inspect branches, dependencies, testability, and refactor if suitable |
| Configuration/policy | Gate/profile/exclusions scoped incorrectly | Verify config, owner, and recent edits |
| Data/pipeline | Missing, stale, or mismatched-commit reports | Fix pipeline/provenance and re-run analysis |
| Server/integration | Pending/failed tasks, queue issues, or auth errors | Inspect task ID, server logs, permissions, and network |

Multiple causes can fail a gate at once. Resolve in dependency order: if reports are invalid, restore clean data first, then evaluate metrics and findings.

## 5. Reading Findings and Determining Priority

A finding is a concrete detection raised by a rule or analyzer. When opening one, inspect the tool's fields:

- Rule ID and rule name.
- Issue type or rule group.
- System severity/impact.
- File, line, symbol, or clone locations.
- Description and trigger reason.
- Current status/resolution.
- Whether it belongs to new code or legacy code.
- Remediation guidance or references if provided.

Field names and taxonomies vary by platform. Never infer severity solely from colors or icons on a dashboard.

### 5.1. Prioritize by Risk, Not Count Alone

An issue involving authorization or sensitive data outweighs many naming code smells. When prioritizing, assess:

1. Impact severity if triggered.
2. Likelihood or exploitability.
3. Scope of affected users, data, and modules.
4. Whether it lies in new code and blocks merge.
5. Available mitigations or rollback paths.
6. Fix cost and dependencies.

Tool severity is one signal; the team must interpret it within system context.

### 5.2. Distinguish New Issues from Legacy Issues

A gate may inspect only new code or both new and overall code. If a failure stems from historical issues, avoid demanding that a small PR resolve the whole backlog. Verify active policy and check whether separate new-code rules exist.

Conversely, never dismiss a new issue just because overall averages look low. One fresh defect can be critical despite barely moving project-wide numbers.

## 6. Resolving Coverage Gate Failures

Coverage reflects code executed during tests as defined by the tool. Gates may enforce line coverage, branch coverage, or another measure; read the exact metric.

### 6.1. Verify the Report Before Writing More Tests

If coverage reads 0% or plunges abruptly, do not rush into writing tests. Check:

- Did the test task actually run and pass?
- Did the JaCoCo agent capture execution data?
- Does the XML report exist, contain data, and parse cleanly?
- Did the scanner import the exact report path?
- Do source/class paths map accurately to modules and revision?
- Does the report match the exact commit/build/run?
- Are test sources and production sources classified properly?

If data is invalid, fix the pipeline and re-run before assessing coverage.

### 6.2. Inspect Uncovered Areas

Once the report is valid, open uncovered files/classes or lines. Determine:

- Which branches did not run?
- Which input conditions trigger those branches?
- Is this critical business logic or an error path?
- Is a pure unit test enough, or is an integration test needed?
- Are mocks/fakes or test fixtures required for dependencies?

Prioritize branches touching permissions, money, state transitions, data integrity, and error handling. Never add tests purely to step over lines without checking outcomes.

### 6.3. Write Meaningful Assertions

Good tests verify expected behavior: return values, persisted state, emitted events, expected exceptions, or verified side effects. Tests invoking methods without assertions boost coverage numbers without protecting behavior.

### 6.4. Coverage Failure Example

Suppose the gate requires at least 80% new-code coverage, yet the PR scores 68%. Valid reports show refund-rejection branches lack tests.

Resolution path:

1. Read the gate condition and confirm the metric is new-code coverage.
2. Confirm exact commit and report validity.
3. Open uncovered branches in `RefundPolicy`.
4. Add tests for unpaid orders, expired requests, and unauthorized users.
5. Assert return outcomes and side effects in each test.
6. Re-run tests to generate fresh reports.
7. Run the scanner on the new commit and confirm gate pass.

Never exclude files from coverage just to clear thresholds if those files hold production logic needing tests.

## 7. Resolving Duplication Gate Failures

Duplication measures structurally similar code segments per analyzer rules. Gates may check duplicated lines or percentages on new code or overall.

### 7.1. Inspect Clone Locations

Open every linked clone site and check:

- Which segment was newly added or edited?
- Which segment pre-dated the PR?
- Do both segments share business meaning?
- Do differences reflect parameters/config or independent policies?
- When rules change, must both spots update together?

### 7.2. Choose Treatment

- Extract shared functions when logic and change lifecycles genuinely coincide.
- Create shared modules/helpers when multiple consumers rely on one stable rule.
- Use configuration or lookup tables when differences are purely parametric.
- Keep separate when two business domains evolve independently or abstraction raises coupling.
- Record a narrow exception when duplication is intentional and formally approved.

Do not refactor solely to lower a percentage. Guard behavior with tests and review post-refactor design.

### 7.3. Duplication Failure Example

The gate caps new-code duplication at 3%, yet a PR hits 6%. The scanner flags two near-identical authorization checks across two endpoints.

The reviewer confirms both endpoints enforce the same access policy. The team extracts a shared `AccessPolicy`, adds tests for roles and resources, and re-runs the scanner. Had the two endpoints belonged to separate domains with diverging rules, the team could keep them separate and document why rather than turning off duplication project-wide.

## 8. Resolving Complexity Gate Failures

Complexity may measure cyclomatic complexity, cognitive complexity, or another metric. Check the specific rule and unit (function, method, class, or file).

### 8.1. Read What Drives Complexity

- Conditional branches and decision trees.
- Loops, exception paths, and deep nesting.
- Compound boolean conditions.
- Hidden state or side effects.
- External dependencies and mixed responsibilities.

### 8.2. Refactor According to Cause

Use guard clauses to flatten nesting, split functions by responsibility, express rules via strategies/tables, or separate pure logic from I/O. Never chop functions artificially just to duck individual caps if overall readability suffers.

### 8.3. Complexity Failure Example

An `evaluateOrder` method breaches cognitive complexity due to interleaved account, inventory, shipping-zone, and payment checks. The team lists business decisions, writes tests covering key paths, and extracts `isCustomerEligible`, `hasAvailableStock`, and `isPaymentAllowed` with clear, single-responsibility names.

After refactoring, re-run tests to verify unchanged behavior, inspect complexity across helpers and modules, and check dependency clarity. Lowering one metric by scattering logic everywhere is not a good outcome.

## 9. Resolving Issue/Rule Finding Gate Failures

When a gate fails over new issues, read both the rule and code context before editing. Do not rely on rule titles alone; understand trigger conditions and data flow.

Workflow:

1. Open the finding and read the rule description.
2. Inspect surrounding code, callers/callees, and reachable inputs.
3. Verify whether it is a real bug, false positive, or accepted risk.
4. If real, fix the root cause rather than silencing the alert.
5. Add tests covering the fixed behavior and edge cases.
6. If false positive, document evidence and use the proper status/suppression workflow.
7. If accepted risk, secure owner, approval, mitigations, and review date per policy.
8. Re-run the scanner and confirm proper resolution.

### 9.1. Do Not Fix Warnings by Hiding Them

Disabling rules, excluding directories, or suppressing without rationale turns gates green without removing risk. Use exceptions only with clear justification and minimal scope.

### 9.2. Severity and Gate Conditions Are Not Identical

A gate can fail on aggregate metrics despite zero high-severity issues, or fail on one specific finding. Always inspect actual gate conditions rather than inferring gate results from red issue counts.

## 10. When Gates Fail Due to Data or Pipeline Issues

Before editing source code, check whether the scanner received valid inputs. Common causes include:

- Missing or empty coverage reports.
- Unbuilt bytecode or wrong paths.
- Source and binaries from mismatched commits.
- Scanner running prior to report generation tasks.
- Artifacts pulled from stale pipeline runs.
- Shallow clones stripping baseline/SCM metadata.
- Wrong project key, branch, or PR metadata.
- CI reading the gate before server analysis completes.
- Incompatible scanner/server versions or missing permissions.

### 10.1. Check Task Ordering

In Gradle, report tasks must run before the scanner. Consumers must declare `dependsOn` on producers when reports are mandatory inputs. `mustRunAfter` only orders tasks already in the graph; it does not schedule missing report tasks automatically.

### 10.2. Check Artifact Provenance

Verify commit SHA, build/run ID, module, toolchain, report digest, and file paths. Never consume `latest` reports or leftover workspace artifacts without provenance checks.

### 10.3. Re-Run on the Exact Revision

After fixing pipeline logic, regenerate reports and run a fresh scanner analysis on the right commit. Wait for that exact task to complete before reading the gate. Never use an old task's status to declare a pipeline fix successful.

## 11. Addressing Multiple Failing Conditions in Order

When multiple conditions fail, group them by root cause and dependency order.

Example:

| Failing Condition | Cause to Verify | Suggested Fix Order |
|---|---|---:|
| Coverage = 0% | Report missing or not imported | 1: fix pipeline/report ingestion first |
| Coverage below threshold | Tests miss branches | 2: add tests once report is valid |
| New issues = 2 | New findings present | 3: triage and fix by risk |
| Duplication above threshold | New clone blocks | 4: review clones and refactor properly |

If coverage reads 0% because the report failed to import, do not write stacks of tests before fixing the report path. Once data is accurate, metrics stabilize and real remaining work becomes clear.

### 11.1. Build an Action List with Owners

For each failing condition, record:

- Verified root cause or hypothesis to test.
- Concrete action.
- Accountable owner.
- Required verification evidence post-fix.
- Dependencies and residual risk.

Avoid lumping distinct root causes into one vague "fix quality gate" task.

## 12. Example: Investigating a PR Failing the Quality Gate

A PR modifies `OrderService`. Analysis outputs:

| Condition | Illustrative Threshold | Value | Status |
|---|---:|---:|---|
| New-code coverage | ≥ 80% | 74% | Fail |
| New-code duplication | ≤ 3% | 4.5% | Fail |
| New blocker issues | = 0 | 0 | Pass |
| New critical issues | = 0 | 1 | Fail |

### Step 1: Verify Revision and Reports

The reviewer confirms the gate matches the PR head SHA. The JaCoCo report exists, matches the build ID, and imported cleanly. Thus low coverage is a genuine signal, not a report failure.

### Step 2: Classify Findings

The critical issue flags user input reaching a query without proper safeguards. The team reads the rule, traces the data path, and confirms a real defect. This takes top priority.

### Step 3: Inspect Uncovered Code

The report shows rejected order-state branches lack tests. The team adds tests for invalid states and asserts both return results and side effects.

### Step 4: Review Clone Blocks

Duplication stems from two data-normalization blocks. The team checks whether they share business rules and change lifecycles; if so, they extract a shared helper guarded by tests.

### Step 5: Re-Verify

The author pushes a new commit. CI builds, runs tests, generates coverage, and runs the scanner for the new revision; the server finishes the task; the gate reads from that exact task. The reviewer verifies the diff, tests, and findings before approving.

This illustrates resolving each cause with evidence rather than masking metrics by excluding files or suppressing genuine defects.

## 13. When Are Exceptions Allowed?

Occasionally findings are false positives, generated code, or deliberately accepted risks. Exceptions must follow governance rather than serving as default shortcuts.

Before suppressing or excluding, verify:

- Is the finding accurate?
- Is it a false positive, accepted risk, won't fix, or duplicate?
- Does the exception affect a finding, symbol, file, module, or entire project?
- Does a narrower code fix or config adjustment exist?
- How will metrics, denominators, new-code scope, and gates shift?
- Who is the owner/approver and when is re-review due?

Pick the narrowest suitable scope, record rationale/evidence, owner, and expiry/review date as required. Re-run the scanner afterward to confirm only the intended finding/scope changed.

## 14. Communicating Failed Quality Gates Clearly

Saying "gate failed" gives developers little to act on. Helpful feedback states:

1. Commit SHA and related PR/run.
2. Failing gate conditions and actual vs. threshold values.
3. Specific findings or reports.
4. Priority and impact.
5. Checked evidence and remaining unknowns.
6. Recommended action, owner, and verification steps.

Example:

> Gate on commit `c82d440` failed on new-code coverage: 74% vs. 80% threshold. The JaCoCo report matches the build and imported cleanly. Two order-rejection branches lack tests. Please add tests verifying outputs and post-operation order state; then re-run tests, regenerate the report, and analyze the new commit. The gate also flagged one critical issue that must be resolved before merge.

This message states what failed, confirms data validity, and specifies next steps. Avoid blaming developers or dropping unannotated dashboard screenshots lacking revision or metric details.

## 15. Checklist for Resolving Failed Quality Gates

- [ ] Gate result matches current commit/PR/analysis task.
- [ ] Gate fail distinguished from scanner/build/analysis failure.
- [ ] Active gate, profile, rules, and baseline verified.
- [ ] All failing conditions, thresholds, and actual values listed.
- [ ] Conditions identified as new code vs. overall code.
- [ ] Coverage/test reports verified for path, revision, and contents.
- [ ] Bytecode, source, and reports not mixed across builds.
- [ ] Findings read alongside rule details, location, and code context.
- [ ] Severity weighed against business impact and likelihood.
- [ ] Duplication reviewed across all clone locations.
- [ ] Complexity inspected alongside branches, dependencies, and testability.
- [ ] Root causes fixed before considering suppression/exclusion.
- [ ] Exceptions carry rationale, evidence, scope, owner, and proper approval.
- [ ] Every action has an accountable owner and completion evidence.
- [ ] CI re-runs on the new commit and produces valid fresh reports.
- [ ] Gate read from the exact analysis task after server completion.
- [ ] Reviewer evaluates diff, tests, and risk before approving.

## 16. Key Terms to Remember

| Term | Meaning |
|---|---|
| Quality gate | Automated set of conditions evaluating quality results |
| Gate condition | A metric/issue rule with defined scope and threshold |
| Actual value | Measured value returned by an analysis run |
| Threshold | Target bound determining whether a condition passes or fails |
| Finding | Specific detection surfaced by a rule or analyzer |
| New code | New code portion per the tool's baseline/reference definition |
| Overall code | Entire configured source scope of the project |
| Coverage | Proportion of executed code per tool reports and definitions |
| Duplication | Level of repeated code per detection algorithm and scope |
| Complexity | Metric reflecting control-flow structure per tool rules |
| Analysis task | Server-side job processing scanner outputs |
| Stale result | Outdated result no longer reflecting current revision |
| False positive | Finding verified as inaccurate or inapplicable |
| Accepted risk | Genuine risk intentionally and accountably accepted |

Reading and resolving failed quality gates begins by confirming revision match and data validity, then pinpointing each failing condition, scope, and linked finding. Separate code defects from report/pipeline faults; prioritize by risk; fix root causes via code, tests, or controlled configuration; and grant exceptions only with solid evidence and approval. Finally, re-run analysis on the fresh commit, wait for the exact task, and confirm both the gate and human review. This workflow turns red statuses into actionable feedback, helping teams improve legacy code while safeguarding new changes.
