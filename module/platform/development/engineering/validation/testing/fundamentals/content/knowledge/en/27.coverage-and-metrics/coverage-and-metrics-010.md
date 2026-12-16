# Reporting What Was Verified Alongside What Remains Unknown

> **Coverage and Metrics** — Lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. A useful test report must answer two parallel questions: what evidence of product quality did the team obtain, and which areas remain untested or lack sufficient basis for a conclusion? Good reporting separates observed facts from interpretation, expresses scope and coverage using clear denominators, states evidence limitations, and ties residual risks to next decisions. The goal is not producing attractive charts, but helping readers understand accurately what is known, what is unknown, and how reliable each conclusion is.

## Learning Objectives

After this lesson, you can:

1. Explain the purpose of evidence-based test reporting and the distinct needs of different audiences.
2. Distinguish observed facts, supported conclusions, assumptions, inferences, and unknowns.
3. Define reporting scope by build, environment, configuration, data, version, and time window.
4. Link requirements, risks, test conditions, test cases, executions, evidence, and defects.
5. Distinguish execution coverage, requirement coverage, risk coverage, code coverage, and other coverage dimensions.
6. Calculate pass rate, completion rate, and coverage with clear numerators, denominators, and exclusion rules.
7. Present unrun, blocked, skipped, or under-evidenced tests without distorting conclusions.
8. Evaluate evidence quality by relevance, completeness, provenance, integrity, freshness, and reproducibility.
9. Write executive summaries for decision-makers and detailed reports for technical owners.
10. Describe limitations, residual risks, assumptions, and follow-up verification conditions.
11. Avoid turning a single metric into a blanket claim about overall quality.
12. Issue conditional recommendations grounded in evidence and identified risk levels.

## 1. Opening Scenario: Is 96% Pass Enough to Declare Release Readiness?

A testing team reports 96% passing tests on a new version. A manager asks whether the payment feature is ready to release.

On closer inspection of the report, the team finds:
- Passing tests mainly exercised the successful payment flow with one sandbox card type.
- Payment decline scenarios did not run because the sandbox failed to provision suitable test data.
- Timeout-retry testing ran only partially.
- Cross-tenant access control was not checked.
- One performance test breached the latency threshold under high load.
- One high-severity defect was reproduced and remains unfixed.

The 96% figure may be arithmetically accurate for tests with verdicts, yet it hides which critical areas remain unverified. Presenting only the Pass rate misleads readers into assuming major risks were checked.

A responsible report must show:

- **Verified:** the success flow for that specific sandbox card type works on the recorded build and environment.
- **Unverified:** decline flows, several retry cases, and tenant authorization.
- **Observed/found:** latency exceeding thresholds under specific load conditions and one severe defect.
- **Unknown:** whether the system recovers safely when the gateway captures funds yet the response is lost, because reconciliation checks remain incomplete.
- **Limitations:** sandbox outcomes do not prove full production provider behavior.
- **Decision considerations:** 96% Pass alone cannot justify declaring release readiness.

Good test reports never hide unknowns. They clarify where unknowns come from, their impact, and what evidence is required to reduce uncertainty.

## 2. Purpose and Audience of Test Reports

### 2.1. Reporting to Support Decisions

A test report records checked scope, methods used, observed outcomes, evidence, and remaining limitations. It helps teams:

- Assess how well requirements are met.
- Understand which risks were checked and which were not.
- Prioritize bug fixes or additional tests.
- Track quality trends across builds.
- Trace defects back to tests, data, and requirements.
- Explain why a conclusion was reached.
- Avoid making claims beyond available evidence.

A report is not a raw dump of logs. It organizes evidence into understandable, usable information.

### 2.2. Different Readers Need Different Levels of Detail

| Audience | Core question | Priority information |
| --- | --- | --- |
| Product owner | Have key requirements been verified? | Requirement coverage, unchecked behaviors, user impact |
| Release manager | Is there enough evidence to decide release? | High risks, open defects, limitations, release conditions |
| Engineering lead | Which component has issues? | Build, environment, logs, traces, defects, trends |
| Tester | Which tests ran, with what data, and what happened? | Case IDs, executions, expected/actual, evidence |
| QA lead | What are the scope and quality of testing? | Coverage, test statuses, reliability, gaps |
| Security reviewer | Which security risks were checked? | Threat/risk mapping, permission/data/control evidence |
| Operations | What issues might surface post-deployment? | Failure modes, alerts, rollback, production observability |

A report can feature a concise executive summary alongside detailed sections. Do not force every reader through the same raw logs or dashboard.

### 2.3. Separating Test Results from Absolute Quality Claims

A report can state:
> In build RC-18 on staging, 42/45 tests with completed verdicts met expected results.

It does not automatically prove:
> The product has zero defects.

The first statement carries scope, numbers, and conditions. The second exceeds what any finite test suite can prove.

## 3. Distinguishing Facts, Conclusions, and Unknowns

This is the core principle of trustworthy reporting.

### 3.1. Observed Fact

Facts state what was directly recorded:
- The API returned HTTP 201.
- The test run executed build ID `RC-18`.
- The response contained order ID `ORD-204`.
- Test `PAY-07` passed assertions on amount and currency.
- The sandbox gateway returned `DECLINED`.
- The report job remained in `PROCESSING` state when the deadline expired.

Facts should tie to sources and timestamps. Never phrase speculation as an observation.

### 3.2. Supported Conclusion

A conclusion interprets facts against defined criteria.

Example:
- Fact: API returned 201 and the order resource is in `CREATED` state.
- Expected result: valid order-creation requests must create an order in `CREATED` state.
- Conclusion: the order-creation test passes within the executed data and environment scope.

Conclusions must state scope. Testing one product category does not prove every product category works.

### 3.3. Inference

An inference is a plausible explanation drawn from evidence without direct confirmation.

Example:
- Observation: API responses were slower than usual, and traces show most latency occurred in the inventory service.
- Inference: the inventory service may be causing the added latency.
- Next step: inspect dependency metrics and logs against baseline.

Use phrases like “likely,” “evidence suggests,” or “needs further verification” when proof is incomplete.

### 3.4. Assumption

An assumption is accepted provisionally to run or interpret tests without full confirmation.

Examples:
- Sandbox runs the same contract version as production.
- Seed data accurately reflects business states.
- Feature flags did not change during the test run.

Critical assumptions must be listed, verified, or stated as limitations. Never turn an assumption into a fact by repeating it across reports.

### 3.5. Unknown

An unknown is a question current evidence cannot yet answer.

Examples:
- Unknown whether the system handles duplicate callbacks properly.
- Unknown what latency looks like at twice the tested load.
- Unknown whether one tenant can guess another tenant's resource IDs because authorization tests were Blocked.
- Unknown whether the gateway processed the transaction after a timeout.

A well-documented unknown specifies what is unknown, why, its impact, and how to reduce the uncertainty.

### 3.6. Phrasing Comparison Table

| Information type | Appropriate phrasing | Misleading phrasing |
| --- | --- | --- |
| Fact | “API returned 202 at 10:15 UTC” | “The system completed processing” |
| Conclusion | “Test passes against expected status 202” | “The feature is completely stable” |
| Inference | “Traces suggest wait time came primarily from the provider” | “The provider definitely caused the failure” |
| Assumption | “Assumes sandbox uses contract v3; unverified” | “Sandbox matches production” |
| Unknown | “Unverified whether transaction completed after timeout” | “Transaction failed” |
| Limitation | “Not executed on Safari browser” | “Cross-browser tested” |

## 4. Defining Report Scope

No test outcome stands outside context. Readers must know which version, environment, and conditions the results cover.

### 4.1. Product and Version Scope

Record:
- Module or feature.
- Build/version.
- Commit or artifact ID where relevant.
- API/schema version.
- Feature flags.
- Changes included in the release.
- Integrated components.

If frontend and backend use different builds, the report must display the actual version matrix.

### 4.2. Environment Scope

Record:
- Environment name and profile.
- Key configurations.
- Database/schema version.
- Dependencies and sandboxes.
- Region or zone if relevant.
- Devices, operating systems, browsers.
- Known resource limits and quotas.

Never expose secrets or sensitive settings. Use secure references so authorized readers can look them up.

### 4.3. Data Scope

Record:
- Dataset/fixture version.
- Data categories used.
- Tested boundary partitions or states.
- Tenant/role profiles.
- Synthetic versus anonymized data.
- Unrepresented data classes.

Never put passwords, tokens, card details, or real personal data in reports. Use test IDs or sanitized references.

### 4.4. Time and Run Scope

Record:
- Run ID.
- Attempt ID if retried.
- Start/end timestamps with timezone.
- Pipeline/job ID.
- Executing person or runner.
- Evidence capture time.
- Environment changes occurring during the run.

If a report aggregates multiple runs, specify which runs belong to which builds and whether configurations changed between them.

### 4.5. Out-of-Scope Boundaries

List excluded items:
- Unsupported platforms.
- Undeployed regions.
- Integrations lacking sandboxes.
- Data classes absent from datasets.
- Unexecuted performance tests.
- Unexecuted deep security tests.
- Unrehearsed recovery scenarios.

“Out of scope” does not mean “passed.” It is a boundary decision-makers must understand.

## 5. Test Evidence and Evidence Quality

### 5.1. What Is Evidence?

Test evidence consists of data or artifacts supporting what a test executed and what actual results occurred.

Examples:
- Sanitized requests/responses.
- Screenshots or videos.
- Logs with correlation IDs.
- Trace spans.
- Authorized database observations.
- Event or message references.
- Test reports and assertion outputs.
- Exported files and metadata.
- Time-series metrics or charts.
- Build/deployment metadata.

A note saying “tester saw it looked right” is a remark, usually insufficient for re-verification without data, timestamps, or observation details.

### 5.2. Six Criteria for Evaluating Evidence

| Criterion | Review question | Example |
| --- | --- | --- |
| Relevance | Does the evidence directly back the claim? | Response from the exact request |
| Completeness | Is there enough data to judge expected results? | Status, body, and resource state |
| Provenance | Do we know which run/build produced the artifact? | Run ID and build ID |
| Integrity | Was it preserved intact with context? | Pipeline-archived artifact |
| Freshness | Does evidence belong to the evaluated version? | Timestamp and commit |
| Reproducibility | Can conditions be re-run or re-queried? | Fixture ID, steps, and config |

Not every artifact needs digital signatures or immutable storage. Controls must fit project risk and policy.

### 5.3. One Artifact Does Not Prove Everything

Examples:
- A “Payment successful” screenshot does not prove the gateway captured the charge.
- HTTP 200 does not prove side effects committed.
- A “message published” log does not prove the consumer processed it.
- 90% code coverage does not prove 90% of requirements were tested.
- Passing sandbox tests does not prove the production provider has no bugs.

State clearly what an artifact proves and what it does not.

### 5.4. Linking Evidence to Claims

Each important conclusion should link:
- Requirement/risk.
- Test case.
- Test execution.
- Expected result.
- Actual result.
- Evidence reference.
- Defect if any.

Use a traceability matrix or test management tool. Never leave evidence in generic folders without knowing which test produced it.

### 5.5. Protecting Evidence

- Mask secrets and personal data.
- Restrict artifact access permissions.
- Apply retention policies.
- Avoid storing unnecessary sensitive payloads.
- Store references rather than duplicating sensitive data.
- Log artifact access or edits when audits require it.

## 6. Traceability Model from Requirement to Conclusion

An auditable report needs a clear traceability chain.

~~~mermaid
flowchart LR
    A["Requirement"] --> B["Risk / Test condition"]
    B --> C["Test case"]
    C --> D["Execution / Attempt"]
    D --> E["Evidence"]
    E --> F["Verdict / Finding"]
    F --> G["Defect or residual risk"]
    G --> H["Decision / Next action"]
~~~

### 6.1. Requirements and Risks

Requirements define what the system must do. Risks describe consequences if behavior goes wrong.

Example:
- Requirement: only the owner may view a profile.
- Risk: cross-tenant users can read sensitive data.
- Test condition: user A accesses user B's resource.
- Test case: call the API using A's token with B's resource ID.

### 6.2. Test Case and Execution

A test case is the test design. An execution is one concrete run with:
- Build.
- Environment.
- Data.
- Configuration.
- Attempt.
- Actual result.

One test case can have multiple executions. Never take a Pass from an older build to claim the new build Passes without valid equivalence grounds.

### 6.3. Evidence and Verdict

Evidence is the artifact; verdict is the oracle-based conclusion. Related, yet not identical.

Example:
- Evidence: 403 response.
- Expected: unauthorized users get 403 and no leaked data.
- Verdict: Pass if body omits sensitive data and mandatory checks succeed.
- Checking only status without inspecting body leakage may substantiate only half the claim.

### 6.4. Findings, Defects, and Residual Risk

- **Finding:** a discovery or observation requiring assessment.
- **Defect:** a confirmed deviation of the product from requirements/contracts.
- **Residual risk:** risk remaining after controls and verification activities.

Not every finding is a defect. A Blocked test is an executability finding; corrupted data is likely a defect; an unrun scenario represents residual risk.

## 7. Coverage Dimensions to Distinguish

The word “coverage” serves many purposes. Reports must specify which dimension is measured.

### 7.1. Test Execution Coverage

Measures the share of planned tests executed or given verdicts per convention.

Example:
- Planned: 100 tests.
- Completed verdicts: 80 tests.
- Execution completion: 80%.

This reflects plan execution progress, not directly how much of the product works.

### 7.2. Requirement Coverage

Measures how many requirements have suitable tests and execution evidence under defined rules.

Distinguish:
- Requirements mapped to tests.
- Tests executed.
- Tests with verdicts.
- Requirements with sufficient evidence across all mandatory conditions.

A requirement with an unrun test case must not be reported as verified.

### 7.3. Risk Coverage

Measures how thoroughly identified risks were checked by plan or weight.

High risks should have:
- Concrete test conditions.
- Clear expected results.
- Complete evidence.
- Execution statuses.
- Logged defects or residual risks.

Risk coverage prevents situations where many small tests Pass while major risks go untested.

### 7.4. Code Coverage

Code coverage measures code executed by tests:
- Statement/line coverage.
- Branch coverage.
- Condition coverage.
- Function coverage.
- Path coverage in relevant scope.

Code coverage helps find unexecuted code, yet does not prove assertions have value or requirements are met. A test can execute lines without checking meaningful outcomes.

### 7.5. Data Coverage

Measures data diversity or partitions tested:
- Boundary values.
- Equivalence partitions.
- Data types.
- Null/empty values.
- Sizes.
- Locales/timezones.
- Data states.
- Data combinations.

State how target datasets were chosen. Never say “all data tested” if the input domain is infinite or undefined.

### 7.6. Platform/Configuration Coverage

Measures environment combinations checked:
- Browser and version.
- Operating system.
- Device class.
- API version.
- Region.
- Feature flags.
- Roles/permissions.
- Deployment profiles.

If only desktop Chrome was tested, do not write “cross-browser tested.”

### 7.7. Workflow/State Coverage

Measures business flows or state transitions checked:
- Success.
- Rejection.
- Timeout.
- Retry.
- Cancellation.
- Refund.
- Recovery.
- Invalid state transitions.

A single order-creation success test does not cover an order's entire workflow.

### 7.8. Comparison Table

| Coverage dimension | Counting unit | Question answered | Does NOT prove |
| --- | --- | --- | --- |
| Execution | Test/run | How many tests have results? | Requirements are right |
| Requirement | Requirement | How many requirements have evidence? | All bugs were found |
| Risk | Risk/weight | Which critical risks were checked? | Risk is zero |
| Code | Statement/branch | Which code executed? | Assertions are right |
| Data | Partition/value | Which data was tried? | Entire data domain |
| Platform | Environment/config | Which combinations ran? | All devices are compatible |
| Workflow | Flow/state transition | Which business branches were verified? | Every possible state |

Do not collapse all into one vague “overall coverage” without explaining method and weights.

## 8. Calculating Metrics and Specifying Denominators

### 8.1. Pass Rate

A common formula:

\[
\text{Pass rate} =
\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}
\times 100\%
\]

This measures the Pass proportion among tests with a Pass or Fail verdict. It excludes inconclusive tests. Therefore, report Blocked, Skipped, Aborted, and Not run counts alongside it per convention.

### 8.2. Completion Rate

A common formula:

\[
\text{Completion rate} =
\frac{\text{Tests with completed verdicts}}{\text{Planned tests}}
\times 100\%
\]

Projects must specify which statuses count as “completed verdicts.” Usually Pass and Fail; remaining statuses should not automatically count as completed.

### 8.3. Execution Start Rate

When measuring started tests:

\[
\text{Start rate} =
\frac{\text{Started tests}}{\text{Planned tests}}
\times 100\%
\]

Align on how tests that started and then aborted or blocked mid-run are handled.

### 8.4. Requirement Verification Coverage

A simple formula:

\[
\text{Requirement verification coverage} =
\frac{\text{Requirements with passing verification evidence}}{\text{Requirements in scope}}
\times 100\%
\]

One requirement may require multiple conditions or tests. Define when a requirement has sufficient evidence instead of relying on a single passing test.

### 8.5. Risk-Weighted Coverage

Weights can be assigned per agreed priority:

\[
\text{Risk-weighted coverage} =
\frac{\sum \text{weights of adequately checked risks}}
{\sum \text{weights of risks in scope}}
\times 100\%
\]

Illustrative example:
- Duplicate payment risk: weight 5, adequately checked.
- Cross-tenant data leak risk: weight 5, not run yet.
- UI label glitch risk: weight 1, adequately checked.
- Report format error risk: weight 2, partially checked.

Never tweak weights after seeing results to polish metrics. Risk scoring and “adequately checked” criteria must be agreed upfront.

### 8.6. Calculation Example

A release has 50 tests:
- 36 PASS.
- 4 FAIL.
- 3 BLOCKED.
- 2 SKIPPED.
- 3 NOT RUN.
- 2 ABORTED.

Defining completed verdicts as PASS + FAIL:

\[
\text{Pass rate} = \frac{36}{36+4}\times100\%=90\%
\]

\[
\text{Completion rate} = \frac{36+4}{50}\times100\%=80\%
\]

10 tests lack completed verdicts. Reports must state reasons and affected requirements/risks. Never publish 90% Pass while hiding the 20% incomplete tests.

## 9. Reporting Inconclusive Statuses

### 9.1. Pass, Fail, and Incomplete Statuses

Follow project conventions, typically distinguishing:

- **PASS:** mandatory steps and oracle executed; actual matched expected.
- **FAIL:** evidence shows actual deviated from oracle.
- **BLOCKED:** an impediment prevented executing or reliably continuing the test.
- **SKIPPED:** test intentionally omitted per decision/condition.
- **ABORTED:** test started yet terminated before completion.
- **NOT RUN:** test has not been started.
- **INCONCLUSIVE:** observations exist, yet evidence is insufficient to conclude.

Status names vary by tool. What matters is preserving meaning and never counting inconclusive statuses as Pass.

### 9.2. Inconclusive Statuses Require Reasons

Do not write just `BLOCKED`. Record:
- Which condition was unmet.
- Last completed step.
- Evidence already collected.
- Affected requirements/risks.
- Accountable owner.
- Unblock condition.
- When it will re-run.

### 9.3. Distinguishing “Untested” and “Not Applicable”

- **Untested:** test is in scope yet lacks execution evidence.
- **Not applicable:** confirmed not belonging to the configuration or scope under review.
- **Out of scope:** scope-exclusion decision made; does not imply behavior works.
- **Untestable:** missing permissions, data, environment, or tools.
- **Insufficient evidence:** partially executed yet unable to conclude.

These groups carry different decision impacts. For example, omitting iOS is reasonable if iOS is unsupported; if iOS is on the support matrix yet lacks a device, that is a reportable gap.

### 9.4. Unknown Register

Maintain a dedicated table for unanswered questions:

| ID | Unknown | Why unknown | Risk | Way to reduce uncertainty | Owner |
| --- | --- | --- | --- | --- | --- |
| U-01 | Does timeout retry create duplicates? | Sandbox gives no post-timeout state | High | Reconcile via idempotency key | Payment team |
| U-02 | Does Safari render the form properly? | No browser runner/device available | Medium | Add browser run | UI QA |
| U-03 | Do replicas converge within SLA? | Insufficient latency samples gathered | Medium | Measure in timestamped test runs | Platform team |

An unknown register is not a bug list. It is an uncertainty-management list.

## 10. Assessing Residual Risk

### 10.1. What Is Residual Risk?

Residual risk is risk remaining after controls and verification activities are performed. Testing reduces uncertainty yet cannot prove zero defects exist.

Residual risk can stem from:
- Unexecuted tests.
- Narrow data scope.
- Non-production-like environments.
- External dependencies that cannot be fully simulated.
- Missing or stale evidence.
- Unfixed defects.
- Untested rare combinations.
- Measurement tool limitations.

### 10.2. Describing Risk by Impact and Condition

Instead of writing “payment risk remains,” write:
- Scenario: gateway response is lost after a transaction was accepted.
- Impact: retries could create duplicate charges or wrong states.
- Current evidence: standard retry tests Pass.
- Unknown: gateway-commit-with-lost-response scenario remains unverified.
- Severity: high per project risk model.
- Action: test idempotency and reconciliation in sandbox.
- Owner: payments team.
- Acceptance criteria: evidence of zero duplicate side effects or approved operational controls.

### 10.3. Do Not Hide Risk Behind Average Scores

A high overall score can mask a severe risk. For high risks, report explicitly:
- Impact level.
- Likelihood if grounded.
- Current coverage.
- Related defects.
- Mitigations.
- Risk acceptor.

### 10.4. Risk Acceptance Requires Authority

Testers can describe risks and propose actions. Accepting release risk belongs to authorized owners or governance processes. Reports must record:
- Who accepted.
- Scope of acceptance.
- Rationale.
- Expiration or review trigger.
- Monitoring/rollback safeguards if any.

Never turn an unknown into “accepted” simply because testing time ran out.

## 11. Writing Scoped Claims and Conclusion Boundaries

### 11.1. Scoped Claims

A solid claim answers:
- What was tested?
- On which version?
- In which environment?
- With which data/conditions?
- Which evidence backs it?
- Which limitations remain?

Good example:
> In build RC-18 on staging, tests PAY-01 through PAY-06 verified transaction creation using sandbox cards across listed boundary values. All six tests hold Pass verdicts. Duplicate callbacks and timeouts post-gateway-commit remain unverified.

Poor example:
> Payments were thoroughly tested and work stably.

### 11.2. Match Verbs to Evidence Strength

| Evidence level | Phrasing |
| --- | --- |
| Directly observed | “Recorded,” “response returned,” “test executed” |
| Assertion passed | “Test verified ... met expected result” |
| Indicative but unconfirmed | “Data suggests,” “likely,” “needs verification” |
| Not run | “Not tested in this run” |
| Insufficient evidence | “Cannot conclude yet” |
| Out of scope | “Outside agreed scope” |

Avoid absolutes like “completely,” “defect-free,” or “100% guaranteed” when methods cannot substantiate them.

### 11.3. Do Not Generalize from One Sample

Testing one account does not prove all roles work. Testing one browser does not prove all browsers work. Testing one load level does not prove all load levels work.

Document the sample and selection method. When using equivalence partitioning, note which partitions were represented and why.

### 11.4. State Tool Limitations

Examples:
- Coverage tool measures only statement coverage.
- Test management tool does not record partial execution.
- Sandbox does not simulate all production errors.
- Log sampling may drop some requests.
- Test data excludes special Unicode characters.
- Browser automation did not verify accessibility with real assistive devices.

Tool limitations constrain evidence; they are not necessarily product defects.

## 12. Usable Test Report Structure

### 12.1. Summary Section

Answer briefly:
- Which version was tested?
- Which scope was tested?
- What are the main results?
- Which key risks/defects exist?
- What remains unknown?
- Which decisions or actions are needed?

### 12.2. Scope and Method

Record:
- In-scope requirements and risks.
- Test levels/types.
- Build, environment, configuration.
- Dataset.
- Tools and versions.
- Pass/Fail criteria.
- Limitations and assumptions.

### 12.3. Quantitative Results

Report:
- Planned tests.
- Pass, Fail, Blocked, Skipped, Aborted, Not run, Inconclusive.
- Pass rate and denominator.
- Completion rate.
- Requirement/risk coverage.
- Defects by severity/priority.
- Relevant supplementary metrics.

### 12.4. Qualitative Results

Describe:
- Key behaviors verified.
- Notable deviations.
- Unknowns.
- Residual risks.
- Influencing environments or dependencies.
- Limitations and assumptions.

### 12.5. Next Actions

Each action should include:
- Concrete description.
- Priority.
- Owner.
- Done criteria.
- Deadline if any.
- Link to risk/defect/test.

### 12.6. Artifacts and Appendices

Provide references to:
- Test runs.
- Execution reports.
- Logs/traces.
- Screenshots/videos.
- Datasets.
- Coverage exports.
- Defects.
- Requirements.
- Approvals or risk acceptances.

Do not paste raw logs into summaries. Use links/references with proper access controls.

## 13. Report Example: Payment Feature

### 13.1. Hypothetical Context

- Build: RC-18.
- Environment: staging.
- Payment provider: sandbox contract v3.
- Scope: transaction creation, success confirmation, decline, and basic retry.
- Planned tests: 30.
- Results: 20 PASS, 3 FAIL, 2 BLOCKED, 2 SKIPPED, 1 ABORTED, 2 NOT RUN.

### 13.2. Metrics Summary

| Status | Count | Meaning |
| --- | ---: | --- |
| PASS | 20 | Passing verdict |
| FAIL | 3 | Deviation requiring action |
| BLOCKED | 2 | Dependency or precondition prevented run |
| SKIPPED | 2 | Omitted per decision/condition |
| ABORTED | 1 | Started yet incomplete |
| NOT RUN | 2 | Not started |
| Planned | 30 | Total planned tests |

\[
\text{Pass rate} = \frac{20}{20+3}\times100\% \approx 87.0\%
\]

\[
\text{Completion rate} = \frac{20+3}{30}\times100\% \approx 76.7\%
\]

State both metrics together. The 87% Pass rate covers only the 23 tests with completed verdicts; the remaining 7 tests lack final conclusions.

### 13.3. Supportable Claims

**Verified**
- Sandbox transaction creation passes with listed datasets.
- Responses contain a transaction reference.
- Decline flow for one specific decline code returns the right error code.

**Found**
- Three tests Failed; two involve state handling on duplicate callbacks.
- One test recorded an order state mismatch after one retry.

**Unverified**
- Two tests Blocked because the sandbox lacks the needed merchant profile.
- Two tests Skipped due to missing browser environment on the runner.
- One test Aborted before verifying final state.
- Two tests Not run because the pipeline stopped.

**Unknown**
- Whether the system prevents duplicate charges when the gateway commits yet the response is lost.
- Whether production provider behavior matches sandbox on rare network errors.

### 13.4. Next Actions

| Priority | Action | Done criteria |
| --- | --- | --- |
| High | Investigate and fix duplicate-callback mismatch | Reproducing and regression tests pass |
| High | Add post-commit timeout test | Idempotency/reconciliation evidence exists |
| Medium | Provision sandbox merchant profile | Two Blocked tests can execute |
| Medium | Add browser runner | Two Skipped tests execute |
| Medium | Re-run Aborted and Not run tests | Fresh verdicts tied to new attempts |

This is an illustrative example, not results from a real system. Replace figures and test IDs with actual project data.

## 14. Reporting Across Multiple Test Levels

### 14.1. Unit Tests

Report:
- Test counts and statuses.
- In-scope modules/logic.
- Branch/statement coverage if collected.
- Input partitions and boundaries.
- Fake/mocked dependencies.
- Untested logic.

Never use unit-test coverage to claim integrations or user journeys pass.

### 14.2. API and Contract Tests

Report:
- Endpoints and API versions.
- Request/response schemas.
- Authentication/authorization profiles.
- Status/error codes.
- Contract compatibility.
- Rate limits, timeouts, and idempotency if in scope.
- Unchecked providers/consumers.

### 14.3. Integration Tests

Record:
- Real services involved.
- Dependency versions.
- Network/configurations.
- Data setup.
- Transaction/event/queue evidence.
- Dependencies replaced by fakes.
- Sandbox limitations.

### 14.4. UI and End-to-End Tests

Record:
- Browser/device/OS.
- Viewport/locale.
- User roles.
- Journeys and initial states.
- Screenshots/videos and network evidence where relevant.
- Whether accessibility/performance checks ran.
- Browsers/devices lacking runners.

### 14.5. Performance and Resilience Tests

Record:
- Load profiles.
- Concurrency.
- Duration.
- Dataset size.
- Environment capacity.
- Latency percentiles, throughput, and error rates.
- Fault injection.
- Warm-up and cooldown.
- Limits on extrapolating to production.

Never report “system handles 10,000 users” if the test only simulated 10,000 virtual users under a different workload without explaining the load model.

## 15. Presenting Trends and Comparing Runs

### 15.1. Comparisons Require Matching Conditions

When comparing build A and build B, verify:
- Same test scope.
- Same dataset or documented changes.
- Same environment or noted differences.
- Same configurations and dependencies.
- Same metric formulas.
- Same retry/skip handling.

If conditions differ, trends may reflect environment shifts rather than product quality.

### 15.2. Trends Mean More Than Single Data Points

Track:
- Pass rate per build.
- Open defects by severity.
- Requirement coverage by risk.
- Suite duration.
- Flaky rate.
- Blocked test counts.
- Share of tests lacking verdicts.
- Async flow latencies.

Any metric increase or decrease must be interpreted alongside scope, data, and measurement changes.

### 15.3. Avoid Misleading Charts

- Always display denominators or absolute counts beside percentages.
- Never truncate axes to make minor swings look huge.
- Never merge unrun statuses into Pass.
- Never change metric definitions across builds without annotating.
- Never compare different test sets as if equivalent.
- Flag missing data and uncollected time gaps.

## 16. Selecting Appropriate Metrics and Avoiding Meaningless Numbers

### 16.1. Metrics Must Tie to Questions

| Question | Appropriate metric or evidence |
| --- | --- |
| How far has the test plan executed? | Completion rate and per-test statuses |
| Do key requirements have evidence? | Requirement/risk coverage |
| Are severe bugs still unresolved? | Open defects by severity and risk |
| Is the test suite stable? | Flaky rate, retry count, failure history |
| Is feedback time reasonable? | Suite duration and dependency wait times |
| Are logic branches checked thoroughly? | Branch/condition coverage with assertion review |
| Were supported platforms checked? | Platform/configuration matrix |
| Can outcomes be audited/investigated? | Evidence completeness and traceability |

### 16.2. Easily Abused Metrics

- Total test case count does not prove quality.
- Pass rate hides unrun tests.
- High code coverage does not prove good assertions.
- Low defect counts can stem from sparse testing or poor reporting.
- Rising defect counts can mean better detection, not necessarily worse quality.
- Short test duration does not mean efficiency if key tests were dropped.
- High risk coverage is untrustworthy if weights were arbitrarily tweaked.

### 16.3. Never Optimize Metrics Over Quality Goals

When teams are judged solely by Pass rate, behaviors emerge:
- Dropping hard tests.
- Shrinking scope.
- Altering expected results so tests Pass.
- Retrying until green.
- Failing to log hard-to-reproduce defects.
- Removing high risks from the denominator.

Use metrics as signals to ask questions and investigate, not sole targets to optimize.

## 17. Usable Short Report Template

~~~text
TEST REPORT

1. Summary
- Product / feature:
- Build / commit:
- Environment:
- Test run ID:
- Execution window:
- Overall observation:

2. Scope
- Requirements and risks included:
- Test levels and types:
- Platforms/configurations:
- Data profile:
- Out of scope:

3. Method and assumptions
- Test strategy:
- Tools and versions:
- Assumptions:
- Limitations:

4. Results
- Planned:
- PASS:
- FAIL:
- BLOCKED:
- SKIPPED:
- ABORTED:
- NOT RUN:
- INCONCLUSIVE:
- Pass rate (formula and denominator):
- Completion rate (formula and denominator):

5. Verified claims
- Claim:
- Supporting tests:
- Evidence references:
- Scope of claim:

6. Findings and defects
- Finding / defect ID:
- Actual vs expected:
- Severity / priority:
- Owner / status:

7. Unknowns and residual risks
- Unknown:
- Why unknown:
- Impact:
- Next verification:
- Owner:

8. Coverage
- Requirement coverage:
- Risk coverage:
- Data/platform/workflow gaps:
- Code coverage (if relevant):

9. Decision support
- Conditions met:
- Open blockers:
- Risk acceptance needed:
- Recommended next action:

10. Evidence index
- Test run:
- Logs/traces:
- Screenshots/files:
- Dataset/config:
~~~

This is a reference framework. Inapplicable fields may be omitted, but never drop essential details needed to understand scope and conclusion limits.

## 18. Pre-Release Report Review Checklist

### Scope and Provenance
- [ ] Build, commit, and environment are explicitly recorded.
- [ ] Run ID and timestamps are traceable.
- [ ] Dataset/configuration is identified.
- [ ] Scope and out-of-scope are separated.
- [ ] Key assumptions are listed.

### Results and Evidence
- [ ] Every key claim has test/evidence references.
- [ ] Expected and actual results are separated.
- [ ] Artifacts belong to the exact build/run.
- [ ] Evidence suffices to substantiate claims.
- [ ] Sensitive data has been sanitized.

### Coverage and Metrics
- [ ] Each coverage metric states its dimension.
- [ ] Numerators and denominators are recorded.
- [ ] Pass rate excludes tests lacking verdicts.
- [ ] Unrun, blocked, skipped, and aborted tests are shown.
- [ ] Critical requirements/risks lacking evidence are highlighted.

### Unknowns and Risks
- [ ] Unknowns have concrete descriptions.
- [ ] Reasons why they are unknown are recorded.
- [ ] Impact and priority are stated.
- [ ] Owners and next verification steps are assigned.
- [ ] Risk acceptances have authorized owners.

### Presentation and Decisions
- [ ] Summary answers the reader's questions.
- [ ] Claims do not generalize beyond test scope.
- [ ] Quality is not concluded from a single standalone metric.
- [ ] Next actions are actionable and traceable.
- [ ] Tool/environment limits are stated when they affect conclusions.

## 19. Practical Exercise: Reporting What Is Known and What Remains Unknown

### Context

A team tests a refund feature in build `RC-31` on staging. There are 40 planned tests:

- 24 PASS.
- 4 FAIL.
- 3 BLOCKED because the refund sandbox lacks a suitable merchant profile.
- 2 SKIPPED because iOS devices are unavailable.
- 2 ABORTED due to runner disconnection.
- 5 NOT RUN because the pipeline stopped before the final suite.

Additional information:
- The four failing tests consist of two refund-status display bugs and two refund-amount mismatch bugs.
- Partial-refund flow tests Passed for one order type.
- Duplicate callbacks were not tested.
- Timeout after provider processed refund yet response was lost was not tested.
- Cross-tenant user authorization test Passed.
- Sandbox runs API contract v2; production plans to switch to v3.
- One log report lacks a correlation ID and cannot yet be linked to a refund reference.

### Tasks

1. Calculate pass rate among tests with completed verdicts.
2. Calculate completion rate.
3. State how many tests lack completed verdicts.
4. Write three evidence-supported claims.
5. List at least four unknowns or limitations.
6. Identify risks requiring priority.
7. Propose next actions and appropriate owners.
8. Write a summary paragraph for the release manager without exceeding evidence scope.

### Suggested Analysis

**1. Pass rate**

\[
\frac{24}{24+4}\times100\% \approx 85.7\%
\]

**2. Completion rate**

\[
\frac{24+4}{40}\times100\%=70\%
\]

**3. Tests lacking completed verdicts**

12 tests: 3 Blocked + 2 Skipped + 2 Aborted + 5 Not run.

**4. Supported claims**

- 24 tests have Pass verdicts in build `RC-31` on staging.
- Partial-refund flow and cross-tenant authorization checks pass under the tested conditions.
- Cross-tenant permission checks pass within the run's conditions and data.

**5. Unknowns/limitations**

- Duplicate callbacks remain untested.
- Post-commit provider timeouts remain untested.
- Three tests Blocked due to sandbox merchant profile.
- Two iOS tests have not run.
- Five tests were not scheduled.
- Sandbox contract v2 differs from expected production v3.
- One artifact lacks a correlation ID, preventing reliable linkage to a refund reference.

**6. Priority risks**

Refund-amount mismatches and callback/timeout handling directly impact finances. Prioritize verifying idempotency, reconciliation, and terminal states before concluding.

**7. Next actions**

- Payments team: investigate both amount mismatches and test callbacks/timeouts.
- Sandbox owner: provision the required merchant profile.
- UI team: run backlogged iOS checks.
- CI team: restore runners and execute remaining tests.
- Integration team: verify v2/v3 contract differences.
- Observability team: add correlation IDs and check artifact linking.

**8. Sample summary**

> In build RC-31 on staging, 28/40 tests reached completed verdicts: 24 Pass and 4 Fail, giving an 85.7% pass rate and 70% completion rate. Partial-refund flow and cross-tenant access checks passed under tested conditions. Four defects remain open, with two refund-amount errors requiring priority attention. Twelve tests lack completed verdicts. Duplicate callbacks, post-commit timeouts, and v3 contract compatibility remain unverified. Current evidence is insufficient to confirm readiness across the entire refund flow; resolve financial discrepancies and complete high-risk checks before making a release decision.

The summary gives figures, scope, verified facts, and limitations without making decisions for authorized owners.

## 20. Knowledge Self-Check

**Question 1.** Why must reports distinguish facts from conclusions?  
**Answer:** Facts are direct observations; conclusions interpret them using expected results and evidence. Separating them prevents turning speculation into fact.

**Question 2.** Does a 95% pass rate prove 95% of requirements are verified?  
**Answer:** No. Pass rate measures passing tests within a specific denominator; requirement coverage is a separate dimension needing mapping and evidence criteria.

**Question 3.** What does 90% code coverage prove?  
**Answer:** It shows code execution extent under the tool's coverage type. It does not prove assertions are right, requirements are met, or no defects remain.

**Question 4.** Does a written-but-unrun test case contribute Pass evidence?  
**Answer:** No. Test design shows a testing plan; only execution with matching outcomes and evidence generates run proof.

**Question 5.** How does an unknown differ from a defect?  
**Answer:** An unknown is a question lacking sufficient evidence for a conclusion. A defect is a confirmed deviation from requirements/contracts. Unknowns may uncover defects, but are not automatically defects.

**Question 6.** Why must build and environment be stated?  
**Answer:** Because results apply only to the tested version, configuration, and conditions. Without context, readers struggle to reproduce and risk overgeneralizing.

**Question 7.** Can risk-weighted coverage replace checking unverified high risks?  
**Answer:** No. Aggregate scores can mask critical risks. High risks lacking evidence and their acceptance criteria must be called out separately.

**Question 8.** If logs lack correlation IDs, what should the report do?  
**Answer:** State the evidence-linkage limitation, avoid asserting the artifact belongs to a specific request unverified, and add observations or correlation IDs in subsequent runs.

**Question 9.** Who holds authority to accept release residual risk?  
**Answer:** The person or governance body authorized by project policy. Testers supply evidence, assessments, and recommendations, without assuming approval authority.

**Question 10.** What makes a good claim?  
**Answer:** Behavior checked, scope/build/environment, data and conditions, supporting evidence, plus relevant limitations or unknowns.

## 21. Summary

Test reports must help readers grasp both what was verified and what remains unknown:

- Observed facts, conclusions, inferences, assumptions, and unknowns are distinct types of information; match phrasing to evidence strength.
- Anchor every claim to specific build, environment, configuration, data, time window, and test runs.
- Evidence must be relevant, complete, traced to provenance, intact, fresh, and traceable.
- Link requirements, risks, test conditions, test cases, executions, evidence, findings, and decisions.
- Execution, requirement, risk, code, data, platform, and workflow coverage measure distinct dimensions; never combine them into one vague number.
- Pass rate needs a clear denominator and must be read alongside completion rate, inconclusive statuses, and key gaps.
- An unknown register turns uncertainty into trackable questions, owners, and actions.
- Residual risk should state impact, current evidence, unknowns, and mitigations.
- Metrics are signals supporting investigation and decisions, never targets to optimize by shrinking scope or hiding unrun tests.
- Executive summaries must state what passed, what failed, high risks, and next conditions.
- Risk acceptance belongs to authorized owners; reports must preserve limitations and evidence history.

**Practical rule:** write every conclusion as a scoped, evidenced claim, list unanswered questions clearly, and tie each unknown to its impact and next verification step. A trustworthy report is not one with zero unknowns; it is one that hides no unknowns and equips the team for what to do next.
