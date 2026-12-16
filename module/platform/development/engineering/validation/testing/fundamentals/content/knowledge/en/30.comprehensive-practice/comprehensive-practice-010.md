# Reading Reports of Passed, Skipped, and Unverified Cases

## 1. Reading reports accurately before a release decision

A test report records 22 PASS, 3 FAIL, 5 SKIPPED, and 10 remaining cases without outcomes. On the dashboard, the pass rate shows 88%. A hasty reader might assume most functionality is verified and only minor cases remain.

Yet the detailed report reveals:

- Three PASS cases lack mandatory logs or evidence to verify results.
- Four cases are BLOCKED because the payment environment is down.
- Three cases are NOT RUN because time ran out.
- Three cases are INCONCLUSIVE because the oracle could not determine expected results.
- Among the five SKIPPED cases, two test tenant authorization—a high-risk area.

The 88% figure merely describes tool-recorded results within one subset of PASS/FAIL outcomes under a specific formula. It does not mean 88% of scope is verified, let alone that the release is 88% safe.

To read reports accurately, separate three questions:

1. **How much was executed?** This is the execution question.
2. **Of what was executed, how much met criteria?** This is the pass/fail question.
3. **Is evidence sufficient to trust the results, and what risks remain in unexecuted parts?** This is the evidence, coverage, and release-risk question.

A **test report** summarizes scope, run conditions, test statuses, outcomes, evidence, and limitations of a test run or phase. Readers must understand status definitions and denominators before interpreting percentages.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing fundamentals from error, defect, and failure to verification, validation, testing levels, and testing types; learn test case design, data/environment preparation, manual vs. automated testing, defect logging, and risk-based coverage assessment. This lesson in **Comprehensive Practice** focuses on reading reports containing passed, skipped, and unverified cases to make evidence-backed assessments.

After this lesson, you will be able to:

- Distinguish PASS, FAIL, BLOCKED, SKIPPED, NOT RUN, and INCONCLUSIVE.
- Spot missing evidence even when tools show PASS.
- Distinguish pass rate, execution rate, execution completion, and reporting completeness.
- Choose proper numerators, denominators, cohorts, and calculation rules.
- Read retries/reruns without hiding the first failure.
- Evaluate the impact of skipped, unrun, or unverified cases by risk.
- Define release conditions based on results, coverage gaps, and residual risks.
- Communicate clearly what is verified, what is unknown, and who must decide.

## 2. What do test statuses describe?

Test management tools may name statuses slightly differently. Teams must align on internal definitions and state them in reports. A practical classification:

| Status | Meaning | Test executed? | Interpretation |
| --- | --- | --- | --- |
| **PASS** | Test ran and actual met expected per criteria, with complete required evidence | Yes | Passing evidence within test scope |
| **FAIL** | Test ran under valid conditions yet actual missed expected | Yes | Discrepancy needing triage; could be product defect or test/oracle issue |
| **BLOCKED** | Could not start or complete due to missing prerequisites/dependencies | Depends when blocked | No conclusion yet on behavior under test |
| **SKIPPED** | Intentionally omitted by recorded choice or policy | No, in terms of not running test objective | Scope lacks evidence from this run |
| **NOT RUN** | Within planned scope yet not started | No | No execution evidence |
| **INCONCLUSIVE** | Partially or fully executed yet lacks basis to conclude PASS/FAIL | Usually yes | Evidence or oracle lacks confidence |

### 2.1. PASS

A case counts as PASS only when:

- Preconditions and initial data are valid.
- The test executed the proper actions/steps.
- Expected results are justified.
- Actual results meet expected.
- Key assertions were verified.
- Required evidence is saved and traceable.

If a tool checks only HTTP 200 while requirements mandate accurate order persistence, single inventory deduction, and no duplicate payment, HTTP 200 alone cannot confirm the full behavior PASSED.

### 2.2. FAIL

FAIL means a discrepancy between actual and expected under confirmed valid test conditions. FAIL does not automatically prove a product defect. Triage must distinguish:

- Product defect.
- Test script/assertion defect.
- Invalid test data or initial state.
- Wrong or unclear oracle/requirement.
- Environment/dependency issue.

If setup was invalid or the oracle untrustworthy, status may need reclassification to INCONCLUSIVE after investigation.

### 2.3. BLOCKED

BLOCKED typically occurs when required prerequisites are unavailable:

- Environment unreachable.
- Test accounts or permissions not granted.
- Dependency sandbox down.
- Baseline data unprepared.
- Build not deployed.

BLOCKED means neither PASS nor FAIL. Record cause, owner, timestamp, blocked step, and remediation plan.

If a test started and ran partially before a dependency failed, document what ran and what stayed incomplete. By convention, it may stay BLOCKED or INCONCLUSIVE; never discard already-collected evidence.

### 2.4. SKIPPED

SKIPPED is a deliberate decision not to run a case in the current run. Reasons may include:

- Unrelated to changes per reviewed test-selection criteria.
- Scheduled on a separate cadence.
- Quarantined while investigating flakiness.
- Justifiably superseded by another test within specific scope.
- Insufficient time/resources and owner chose to defer.

SKIPPED requires a reason, decision maker, and linked risk. Skipping a case leaves its requirement unverified. If the case covers High/Critical risk, skipping creates a major release gap.

### 2.5. NOT RUN

NOT RUN typically describes cases still in plan/scope that have not started yet. Examples:

- Pipeline has not reached that suite.
- Run timed out.
- Test selection excluded the case from the job.
- Executor has not started.

The boundary between SKIPPED and NOT RUN depends on tool/team convention. Some systems mark both SKIPPED. Reports must define how they distinguish them so readers do not guess.

### 2.6. INCONCLUSIVE

INCONCLUSIVE means testing occurred yet evidence cannot support a conclusion. Examples:

- Oracle undefined due to ambiguous requirement.
- Logs or observation points lost.
- Results flip across runs without classification.
- Environment drift invalidated the run.
- Assertions failed to cover the required outcome.
- Dependency returned data incomparable against the contract.

INCONCLUSIVE is not PASS. Nor is it automatically a product FAIL. Document what was observed, why no conclusion is possible, and which evidence is missing.

## 3. Missing evidence: when results lack proof

A report can display PASS while missing mandatory evidence. This is dangerous because green labels create an illusion of proven conclusions.

**Evidence** is inspectable data proving a test's conditions, actions, and outcomes. Depending on test type, evidence may include:

- Sanitized requests/responses.
- Screenshots, videos, or accessibility trees.
- Logs, traces, correlation IDs.
- Database states or controlled read-only queries.
- Event/message metadata.
- Assertion outputs, test runner reports.
- Environment/build/config snapshots.
- Initial data and seeds for reproduction.

### 3.1. Results and evidence are two separate dimensions

Separate:

1. **Execution status:** what did the test runner report?
2. **Evidence status:** is mandatory evidence complete, properly sourced, and traceable?

Example:

| Execution status | Evidence status | Decision interpretation |
| --- | --- | --- |
| PASS | Complete | Counts as verified PASS if oracle and setup are valid |
| PASS | Missing/incomplete | Nominal PASS, yet lacks basis to count as verified PASS |
| FAIL | Complete | Evidenced discrepancy ready for triage |
| FAIL | Missing/incomplete | Failure signal without sufficient proof of cause/outcome |
| INCONCLUSIVE | Complete | Evidence may exist yet oracle or conditions preclude conclusion |
| BLOCKED | Not applicable/partial | Document the blocker preventing completion |

### 3.2. Handling PASS with missing evidence

Suppose a payment test reports PASS, yet:

- No transaction ID was saved.
- No response body exists.
- Required audit/event records are missing.
- Build/config under test is unknown.

If that evidence is mandatory to prove single transaction recording, do not count the case as verified PASS. Keep the raw tool status as PASS to preserve history, tag evidence status as MISSING, and categorize the case as insufficient evidence/INCONCLUSIVE in the release assessment until evidence is recovered or validly rerun.

Never silently alter raw tool history. Preserve raw outcomes and document the decision interpretation.

### 3.3. Evidence must match the claim

A screenshot of an “Order Placed” page proves the UI rendered a message. It does not by itself prove:

- Order committed durably.
- Payment recorded only once.
- Inventory updated properly.
- Events reached consumers.

Every claim requires a matching observation point. Abundant irrelevant evidence still fails to prove the target behavior.

## 4. Distinguishing pass rate, execution rate, and completion

Rates are frequently confused because they use the same test set with different denominators. Before reading percentages, ask: what is the numerator, what is the denominator, which tests enter the denominator, and how are retries counted?

### 4.1. Pass rate

A common formula is the PASS ratio among cases with conclusive PASS or FAIL results:

\[
\text{Pass Rate} =
\frac{\text{PASS count}}
{\text{PASS count}+\text{FAIL count}}
\times 100\%
\]

This is the **pass rate among conclusive outcomes**. BLOCKED, SKIPPED, NOT RUN, and INCONCLUSIVE sit outside this denominator. Hence a high pass rate can coexist with a low execution rate.

If the report has missing evidence, separate raw PASS from verified PASS. A strict interpretation puts only fully evidenced PASS cases in the numerator, shifting unverified cases to insufficient evidence in the decision view.

### 4.2. Execution rate

A clear definition:

\[
\text{Execution Rate} =
\frac{\text{Unique test cases started}}
{\text{Total test cases in planned scope}}
\times 100\%
\]

The counting unit is unique test cases, not attempt count. One case run three times still counts as one started case in the numerator. If a test was BLOCKED before execution steps started, it is not counted as started. If it started and then hit a blocker, define a convention and report separately.

### 4.3. Execution completion rate

Completion also has multiple usages. To prevent ambiguity, this lesson defines:

\[
\text{Execution Completion Rate} =
\frac{\text{Started cases reaching a terminal status}}
{\text{Started cases}}
\times 100\%
\]

Terminal statuses can be PASS, FAIL, or INCONCLUSIVE. An INCONCLUSIVE run is still an execution that finished running, even without a pass/fail verdict.

This metric answers “how many started cases are no longer still running?” It never implies all cases passed.

### 4.4. Plan disposition completeness

Another useful metric for plan tracking:

\[
\text{Disposition Completeness} =
\frac{\text{In-scope cases with valid status, reason, and owner}}
{\text{Total in-scope cases}}
\times 100\%
\]

SKIPPED, BLOCKED, or NOT RUN cases can have complete dispositions when reason, owner, and next steps are logged. This tracks report/plan accounting completeness, not testing completeness.

Never call this simply “100% test completion” if readers might mistake it for every test having been executed.

### 4.5. Comparison table

| Metric | Numerator | Denominator | Question answered |
| --- | --- | --- | --- |
| Pass rate | Qualifying PASS | Qualifying PASS + FAIL | Among conclusive outcomes, how many passed? |
| Execution rate | Unique started cases | Total in-scope cases | How much scope was executed? |
| Execution completion | Started cases reaching terminal state | Started cases | How many executions finished running? |
| Disposition completeness | Cases with complete disposition | Total in-scope cases | How many cases have accounted statuses? |
| Verified-pass share | Fully evidenced PASS | Total in-scope cases | How much total scope has passing proof? |

These metrics do not substitute for one another. Reports should state metric names and denominators instead of showing a lone percentage.

## 5. Sample report with PASS, SKIPPED, and missing evidence

Suppose a release candidate has 40 test cases in scope. After one run cycle, the raw report states:

| Raw status | Count | Notes |
| --- | ---: | --- |
| PASS | 22 | 3 of which lack mandatory evidence |
| FAIL | 3 | Discrepancies needing triage |
| BLOCKED | 4 | Blocked by dependency/environment before execution |
| SKIPPED | 5 | Deliberately skipped with reasons |
| NOT RUN | 3 | Not started due to time limit |
| INCONCLUSIVE | 3 | Executed yet insufficient basis to conclude |
| **Total** | **40** | Full scope accounted for in raw statuses |

Of the 22 PASS cases:

- 19 have complete evidence and valid oracles.
- 3 lack mandatory logs or observations.

For a release decision, the 3 PASS cases missing evidence do not count as verified PASS. Keep raw tool status as PASS, yet shift their decision interpretation to “insufficient evidence/INCONCLUSIVE” until evidence is recovered or validly rerun.

### 5.1. Decision status table

| Decision bucket | Count | Meaning |
| --- | ---: | --- |
| Verified PASS | 19 | PASS with complete evidence |
| FAIL | 3 | Discrepancies needing triage/fix |
| INCONCLUSIVE | 6 | 3 originally inconclusive + 3 missing evidence |
| BLOCKED | 4 | Cannot execute due to blockers |
| SKIPPED | 5 | Intentionally skipped |
| NOT RUN | 3 | Not started |
| **Total** | **40** | All 40 cases |

### 5.2. Computing the rates

Cases that started execution:

\[
22\text{ raw PASS}+3\text{ FAIL}+3\text{ INCONCLUSIVE}=28
\]

Execution rate:

\[
\frac{28}{40}\times 100\%=70\%
\]

Assuming all 28 started cases reached a terminal state:

\[
\text{Execution Completion Rate}=\frac{28}{28}\times 100\%=100\%
\]

Nominal pass rate from raw PASS/FAIL:

\[
\frac{22}{22+3}\times 100\%=88\%
\]

Yet the three PASS cases lacking evidence fail verified status. Verified pass rate among evidenced conclusive results:

\[
\frac{19}{19+3}\times 100\%\approx 86.4\%
\]

Verified-pass share across total scope:

\[
\frac{19}{40}\times 100\%=47.5\%
\]

Each rate answers a different question. Never pick 88% and label it “coverage” or “safety level.”

### 5.3. What the report still leaves unsaid

Even the table above is not enough for a release decision. You need to know:

- What are the severity and impact of the 3 FAILs?
- Do the 4 BLOCKED cases involve payments, security, or critical data?
- Were the 5 SKIPPED cases reviewed and accepted by a risk owner?
- Are the 3 NOT RUN cases minor tests or mandatory gates?
- Can the 6 INCONCLUSIVE cases be resolved by recovering evidence or clarifying oracles?
- Were any tests rerun, and what happened on the first attempt?
- Were builds/configs/data valid for the run?

## 6. Counting test cases, executions, and retries

A single test case can execute multiple times. Failing to separate cases from execution attempts inflates metrics.

### 6.1. Three units to separate

- **Test case:** designed condition/behavior to verify.
- **Execution:** one run of a test case on a specific build, data, and environment.
- **Attempt/retry:** one try within a retry sequence of the same execution or test case per runner convention.

For example, TC-PAY-07 fails on attempt 1 due to timeout, passes on retry 2, and passes on retry 3. This remains one executed test case; reports must preserve all three attempts.

### 6.2. Never overwrite the first outcome

| Test case | Attempt 1 | Attempt 2 | Aggregated result should show |
| --- | --- | --- | --- |
| TC-01 | PASS | No retry | PASS, 1 attempt |
| TC-02 | FAIL | PASS | PASS after retry / flaky candidate; keep first failure |
| TC-03 | BLOCKED | No retry | BLOCKED; no behavior evidence |
| TC-04 | INCONCLUSIVE | INCONCLUSIVE | Still inconclusive |
| TC-05 | FAIL | FAIL | FAIL; two attempts |

If a test passes only after retry, never present it as a first-pass PASS. The first failure could indicate a real defect, race condition, or unstable environment.

### 6.3. Formulas must state attempts vs. unique cases

Examples:

- Unique-case execution rate: 28/40 = 70%.
- Attempt count: might be 34 because some cases retried.
- First-pass rate: cases passing on attempt 1 / cases with valid attempt 1.
- Retry recovery rate: cases initially FAIL/ERROR that passed on retry / retried cases.

Retry recovery rate is not total pass rate and does not prove test stability. Track flaky rates and retry causes.

### 6.4. Reruns can mask failures

Never configure pipelines to keep only the final outcome and discard attempt 1. Store:

- Outcome of every attempt.
- Timestamps and environment.
- Build/config/data.
- Retry reason.
- Person or rule triggering retry.
- Final outcome and stability classification.

## 7. Weighing evidence gaps by criticality

Not all missing evidence carries equal consequence. Losing a screenshot of a minor label is far less risky than losing the transaction ID of a duplicate-payment prevention test.

### 7.1. Classifying evidence

| Evidence | Claims it can support | Limitations |
| --- | --- | --- |
| Screenshot | UI displayed content/state at capture time | Does not prove backend persistence or side effects |
| API request/response | Contract and API reply | Does not itself prove durable commit |
| Database state | Record state at observation point | Requires understanding transactions, replica lag, and access scope |
| Event/message record | Event created/received per metadata | Does not confirm consumer processed properly without downstream state |
| Log/trace | Request path and related errors | Sampling or missing correlation can leave evidence incomplete |
| Test runner report | Steps, assertions, and outcomes | Does not confirm requirements/oracles are right |
| Environment manifest | Build, config, dependencies, and run conditions | Does not prove behavior without output evidence |

### 7.2. Severity of missing evidence

- **Critical evidence missing:** impossible to verify a vital control, e.g., idempotency or tenant isolation.
- **Material evidence missing:** substantially impacts conclusions or reproducibility.
- **Minor evidence missing:** auxiliary info absent while primary assertions and proof still satisfy defined criteria.

Classify by claim and risk, not file type. A screenshot may be primary evidence for a visual requirement yet secondary for transaction integrity.

### 7.3. Recover evidence or rerun?

Evidence can be recovered if:

- Logs/traces are still stored and link unambiguously to the exact run.
- Artifacts carry timestamps, builds, test IDs, and correlation IDs.
- Evidence source is trustworthy and unaltered.

Rerun instead if:

- You cannot tie evidence to the run.
- Initial state or build/config is unclear.
- Mandatory evidence was never captured.
- Behavior can be safely re-verified.

Never fabricate retroactive evidence by running a different test and attaching it to an old run.

## 8. Assessing SKIPPED, BLOCKED, and NOT RUN by risk

Skipping a test can be reasonable if risk is low and rationale is accepted. Yet if the case guards a release gate or High/Critical risk, skipping leaves the release under-evidenced.

### 8.1. Assessment table

| Status | Questions to ask | Action |
| --- | --- | --- |
| SKIPPED | Who decided to skip? Is there an equivalent substitute? Which risk lacks proof? | Record rationale, owner, and residual risk |
| BLOCKED | What condition blocks it? Can it be fixed or tested in an alternative env? | Restore dependency, reschedule, or log blocker |
| NOT RUN | Why unstarted? Is it a mandatory gate? | Prioritize running, formally descope with approval, or accept risk |
| INCONCLUSIVE | Missing oracle, evidence, or valid conditions? | Gather basis, rerun, or clarify requirements |
| PASS missing evidence | Which claim lacks proof? | Recover evidence or rerun with proper observation |

### 8.2. Not all skips are equal

Examples:

- Skipping a test on a browser past end-of-support per policy can be valid if policy is confirmed.
- Skipping a duplicate-callback test because the sandbox lacks support is an integration gap; needs an alternative test or risk control.
- Skipping tenant isolation because “it was tested last month” is unjustified if authorization code recently changed.

Rationale must tie to change impact and current risk.

### 8.3. BLOCKED does not mean “no defects”

If the payment sandbox is down, callback tests are inconclusive. Seeing no failure merely means the test never exercised the behavior. Never turn BLOCKED into PASS or cite it as evidence that payments work.

## 9. Reading pass rate and execution rate together

Two metrics together tell vastly different stories.

| Pass rate | Execution rate | Initial interpretation |
| --- | --- | --- |
| High | High | Many tests ran and conclusive results show high PASS ratio; still inspect risks, evidence, and severity |
| High | Low | Small executed slice passed, yet most scope remains untested |
| Low | High | Many tests ran and uncovered many discrepancies; triage rather than shrinking scope |
| Low | Low | Limited evidence and frequent failures in what ran; high uncertainty |

### 9.1. Two-release example

| Metric | Release A | Release B |
| --- | ---: | ---: |
| Planned cases | 100 | 100 |
| Started unique cases | 95 | 40 |
| Fully evidenced PASS | 90 | 40 |
| FAIL | 5 | 0 |
| Pass rate in PASS + FAIL | 94.7% | 100% |
| Execution rate | 95% | 40% |

Release B boasts a 100% pass rate yet executed only 40% of scope. If the 60 unrun cases cover payments, security, and migrations, you cannot conclude B has higher quality than A.

### 9.2. High rates say nothing about severity

One color-label FAIL may have low impact. One tenant-isolation FAIL can be catastrophic. Reports must display:

- FAIL count.
- Severity/impact.
- Linked risk IDs and requirements.
- Remediation status.
- Available workarounds/controls.

## 10. Worked example: release decision from a report with evidence gaps

Suppose the team is preparing to release checkout and payment changes. The test plan has 40 cases. The raw report and decision view from Section 5 show:

- 19 verified PASS.
- 3 FAIL.
- 6 INCONCLUSIVE (3 originally inconclusive/lacking oracle + 3 missing evidence).
- 4 BLOCKED.
- 5 SKIPPED.
- 3 NOT RUN.

### 10.1. Risk breakdown

| Risk | Test/status | Evidence | Impact level |
| --- | --- | --- | --- |
| Fee at threshold | PASS | Complete calculation breakdown and policy version | High risk evidenced for tested boundaries |
| Duplicate payment callback | BLOCKED | Sandbox unable to emit duplicate callbacks | High risk unverified |
| Tenant isolation | SKIPPED | No negative access test in run | Critical/High depending on data and policy |
| Order persistence | Nominal PASS | Missing DB state evidence | Insufficient to prove proper commit |
| Voucher retry | FAIL | Trace shows usage count incremented twice | High risk, defect needing triage |
| Legacy browser | NOT RUN | No execution | Likely lower, depends on support policy |

### 10.2. What can we conclude?

We can conclude:

- Fee calculations at executed boundaries PASSED with full evidence.
- A voucher retry failure needs investigation.
- Duplicate callbacks are BLOCKED and thus unverified.
- Tenant isolation was SKIPPED and unverified in this run.
- Order persistence has a raw PASS yet lacks mandatory evidence.

We cannot conclude:

- All checkout/payment logic is verified.
- Duplicate callbacks are handled safely.
- Zero tenant authorization defects exist.
- Orders persist durably based solely on response PASS.
- Release is safe merely because nominal pass rate is high.

### 10.3. Illustrative release decision

Given these facts, a prudent recommendation is **hold full rollout** until:

1. Voucher retry failure is triaged and fixed, or explicitly risk-accepted.
2. Tenant isolation is evidenced or exposure is restricted with authorized approval.
3. Duplicate callbacks are tested via a reliable substitute env/scenario or logged as an accepted residual risk with controls.
4. Order persistence evidence is recovered from valid sources or retested.

If considering a limited rollout, enforce feature flags, monitoring, rollback/disable triggers, on-call owners, and explicit risk acceptance. Those controls do not turn BLOCKED/SKIPPED into PASS; they only manage exposure while gaps persist.

### 10.4. Sample release message

> **Testing status:** 40 cases in scope; 28 started execution (70% execution rate). Decision view shows 19 verified PASS, 3 FAIL, and 6 INCONCLUSIVE. Four cases are BLOCKED, five SKIPPED, and three NOT RUN.
>
> **Evidence:** Three raw PASS cases lacked mandatory evidence and are excluded from verified PASS. Order persistence evidence must be recovered or retested.
>
> **Remaining risks:** Duplicate callbacks and tenant isolation remain unverified; voucher retry has an active failure needing triage. These affect transactions and access control.
>
> **Proposed decision:** Hold full rollout. Consider limited rollout only once controls, monitoring, rollback triggers, and residual-risk owners are defined. Authorized decision makers must record approval and rationale.

This is a learning example. Real release decisions must follow your system's policy, severity, governance, and evidence.

## 11. Denominators: matching the denominator to the question

One of the commonest errors is changing the denominator silently.

### 11.1. Common test sets

- **Planned scope:** all test cases defined in scope.
- **Selected scope:** subset selected for the run.
- **Eligible cases:** cases meeting criteria to start per agreed rules.
- **Started cases:** cases that began execution at least once.
- **Conclusive outcomes:** cases reaching qualifying PASS or FAIL.
- **Verified outcomes:** outcomes backed by reliable evidence and oracles.
- **Attempts:** total execution tries, including retries per counting convention.

Never swap these sets without renaming the metric.

### 11.2. Example showing how changing denominators alters rates

With 40 cases in scope:

- 28 started.
- 22 raw PASS, 3 FAIL, 3 INCONCLUSIVE.
- 4 BLOCKED, 5 SKIPPED, 3 NOT RUN.
- Out of 22 raw PASS, 3 lack evidence.

Calculations:

| Metric | Formula | Result |
| --- | --- | ---: |
| Raw tool pass rate | 22 / (22 + 3) | 88.0% |
| Verified pass rate | 19 / (19 + 3) | 86.4% |
| Execution rate | 28 / 40 | 70.0% |
| Verified-pass share of scope | 19 / 40 | 47.5% |
| Execution completion | 28 / 28 if all 28 terminated | 100% |
| Disposition completeness | 40 / 40 if all have valid status/reason/owner | 100% |

None of these calculations is wrong when defined cleanly. The mistake is calling any of them “completion” or “coverage” without stating the denominator.

### 11.3. Handling out-of-scope cases

If a test is formally removed from release scope:

- Document rationale and approver.
- Note linked risks/requirements.
- Remove from denominator if metric measures selected scope.
- Retain visibility in planned scope/history when tracking gaps.

Never quietly drop tests from denominators to inflate pass or execution rates.

## 12. Retries, reruns, and final status

A retry is a rerun following an earlier outcome, triggered by automation, operators, or pipeline policies.

### 12.1. Distinguishing retry sequences

| Outcome sequence | Appropriate recording |
| --- | --- |
| PASS → no retry | First-pass PASS |
| FAIL → PASS | PASS after retry; retain initial failure and investigate flaky/product/env cause |
| BLOCKED → PASS after dependency recovers | First BLOCKED, later PASS; never merge into an unannotated PASS |
| INCONCLUSIVE → PASS after adding evidence | Record rationale for new evidence and which run supplied verdict |
| FAIL → FAIL | Persistent failure; triage defect/test |
| PASS → FAIL | Unstable; investigate data, state, concurrency, and environment |

### 12.2. Count each test case once in execution rate

If TC-12 runs four attempts, the numerator of unique started cases still rises by one. Attempts have their own metric. Counting four tries as four test cases pushes execution rates past 100% or creates fake coverage.

### 12.3. First-pass vs. final status

Record all of:

- First attempt status.
- Attempt count.
- Final status per aggregation rule.
- Flaky flag or stability classification.
- Reason for retry.
- Evidence per attempt.

Never erase the initial failure when a retry passes.

## 13. When is a PASS still insufficient to verify a requirement?

Even with complete evidence, a test can fall short if:

- Requirements are ambiguous or stale.
- Expected results came from the implementation under test.
- Test data failed to exercise the right partition.
- Assertions checked only HTTP status codes.
- Important states or side effects went unchecked.
- The environment diverged from target in meaningful ways.
- Scope missed high-risk actors, tenants, roles, or states.

Thus, a verified PASS requires three pillars:

1. **Execution validity:** the test ran under valid conditions.
2. **Oracle validity:** expected/criteria are justified.
3. **Evidence sufficiency:** matching proof exists to inspect the verdict.

If any pillar is absent, downgrade confidence or classify as INCONCLUSIVE per convention.

## 14. Common mistakes when reading reports

| Mistake | Why it is wrong | Proper reading |
| --- | --- | --- |
| 90% pass rate means 90% of scope ran | Pass rate may count only PASS + FAIL | Check execution rate and denominator |
| Tool PASS always equals verified PASS | May lack evidence or have a bad oracle | Check evidence and test basis |
| SKIPPED means zero risk | Skipping is just a decision not to run | Inspect reason, risk, and approver |
| BLOCKED counted as PASS because no FAIL | Test never proved the behavior | Keep BLOCKED and track dependency |
| NOT RUN treated like PASS for having no errors | Zero execution occurred | Report gap and reason |
| INCONCLUSIVE folded into PASS | Lacks basis to conclude | Separate from conclusive pass/fail |
| Retry PASS erases initial FAIL | Masks flakiness or real bugs | Keep attempt history |
| 100% completion means all tests ran | May only measure disposition completeness | State exact metric name and denominator |
| More evidence is always better | Evidence may miss the target claim | Collect evidence matching assertions |
| Every FAIL is a product defect | Might be test/oracle/data/env issue | Triage before assigning blame |
| High overall coverage means safe release | Can still miss High/Critical risks | Inspect risk gaps and residual risks |

## 15. Workflow for reading reports and forming conclusions

1. **Confirm scope:** total test cases, levels/types, requirements, and risks included.
2. **Confirm run conditions:** build, environment, configuration, data, and timing.
3. **Check status definitions:** PASS, FAIL, BLOCKED, SKIPPED, NOT RUN, INCONCLUSIVE.
4. **Inspect evidence:** do PASS cases hold mandatory evidence linked to the right run?
5. **Inspect retries:** first attempts, attempt counts, and final statuses.
6. **Compute metrics:** pass rate, execution rate, execution completion, and disposition completeness with explicit denominators.
7. **Break down by risk:** severity, requirement, component, role, state, and dependency.
8. **List coverage gaps:** record unrun, blocked, skipped, or inconclusive cases.
9. **Evaluate residual risk:** consequences, exposure, controls, and rollback feasibility.
10. **Deliver release communication:** state clearly what is verified, what is unknown, and decision conditions.

### 15.1. Report review checklist template

~~~text
Release/build:
Environment/configuration:
Test window:
Planned scope:

Status counts:
  PASS:
  FAIL:
  BLOCKED:
  SKIPPED:
  NOT RUN:
  INCONCLUSIVE:

Evidence:
  PASS with complete evidence:
  PASS with evidence missing:
  Required evidence sources:

Execution:
  Unique started cases:
  Total attempts:
  First-pass results:
  Retry outcomes:

Metrics:
  Pass rate + denominator:
  Execution rate + denominator:
  Execution completion + denominator:
  Disposition completeness + denominator:

Risk gaps:
  High/Critical:
  Medium/Low:
  Owner and due date:

Residual risk / controls:
Release decision / approver / rationale:
~~~

## 16. Practice exercises

### Exercise 1 — Reading statuses and calculating execution rate

A suite has 25 cases:

- 12 PASS.
- 2 FAIL.
- 3 BLOCKED before testing started.
- 4 SKIPPED.
- 2 NOT RUN.
- 2 INCONCLUSIVE after executing.

**Question:** How many cases started? What is the execution rate? Why are cases BLOCKED before starting excluded from started cases?

**Hint:** Started = 12 + 2 + 2 = 16. Execution rate = 16/25 = 64%. The three BLOCKED cases never began testing behavior; track separately as blocked.

### Exercise 2 — Calculating pass rate with the right denominator

Among the 16 started cases in Exercise 1, there are 12 PASS, 2 FAIL, and 2 INCONCLUSIVE.

**Question:** What is the pass rate among conclusive outcomes? Can we say 75% of the entire scope passed?

**Hint:** Pass rate = 12/(12+2) ≈ 85.7%. Cannot claim 75% of scope passed; 12/25 = 48% is the verified-pass share of total scope if all 12 PASS have full evidence.

### Exercise 3 — Handling PASS with missing evidence

A test reports PASS yet failed to save response body and transaction ID, while requirements demand proof that a transaction is created only once.

**Question:** How should you retain status and interpret it?

**Hint:** Preserve raw tool result PASS and tag evidence status MISSING; in the decision view, exclude from verified PASS and classify as INCONCLUSIVE/insufficient evidence until valid evidence is recovered or rerun.

### Exercise 4 — Reading retries

TC-09 shows FAIL → PASS → PASS. The dashboard displays only PASS.

**Question:** What info was lost? What metrics or evidence should be added?

**Hint:** First-run failure, retry count, timing, and stability signal were lost. Store attempt history, first-pass rate, rerun/flaky rate, and triage of the first failure.

### Exercise 5 — Assessing skipped risks

Two SKIPPED cases:

- Font check on a browser past end-of-support policy.
- Test preventing tenant A user from reading tenant B orders skipped due to time crunch.

**Question:** Do both decisions carry equal risk? What must be recorded?

**Hint:** No. The browser test may be excluded if support policy and approver confirm. Tenant isolation is a security risk; needs an alternative test, exposure control, or authorized risk acceptance. Record rationale, owner, and residual risk.

### Exercise 6 — Making a release recommendation

A release has a 90% pass rate in PASS + FAIL, 55% execution rate, three High-risk cases BLOCKED, and one PASS missing evidence. Write a brief summary for the release owner.

**Hint:** State clearly that 90% applies only to conclusive results; 55% of scope started; three High risks lack evidence due to BLOCKED; one PASS lacking evidence is not a verified PASS. Propose actions or pre-release conditions rather than claiming safety from pass rate.

## 17. Final checklist when reading reports

- [ ] Total scope and test selection defined.
- [ ] Status definitions align with team conventions.
- [ ] PASS has valid expected values and mandatory evidence.
- [ ] FAIL is triaged rather than assuming every FAIL is a product defect.
- [ ] BLOCKED, SKIPPED, NOT RUN, and INCONCLUSIVE are kept separate.
- [ ] Missing evidence is flagged and excluded from verified PASS.
- [ ] Pass rates explicitly state numerators/denominators.
- [ ] Execution rates count unique started test cases.
- [ ] Completion is defined concretely without vague phrasing.
- [ ] Retry/attempt history is preserved.
- [ ] Coverage gaps are broken down by risk and severity.
- [ ] Residual risks, owners, and controls are recorded.
- [ ] Release communication never extrapolates beyond evidence.

## 18. Key Takeaways

**A good test report tells you not only how many cases passed, but how many ran, how many were skipped or blocked, and how many lack sufficient evidence.** Pass rate, execution rate, execution completion, and disposition completeness have distinct denominators; state formulas clearly. Retries never erase first failures, and a PASS lacking evidence is not a verified PASS.

When reading reports, inspect scope, statuses, evidence, retries, denominators, and risk gaps before concluding. Release decisions must state what is verified, what remains unknown, residual risks, controls, and authorized owners. **A trustworthy conclusion is not a pretty green percentage, but an honest account of what was proven and what still requires attention.**
