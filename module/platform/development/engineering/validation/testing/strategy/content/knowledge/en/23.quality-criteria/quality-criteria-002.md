# Defining Completion Criteria Tied to Objectives and Risks

In a validation testing strategy (**VALIDATION_TESTING_STRATEGY**), an item should only be considered complete when the team has sufficient evidence showing that objectives have been achieved and critical risks have been addressed or accepted with proper authority. If completion criteria are merely "tests pass", "no bugs left", or "reviewed", the team may overlook crucial factors such as untested scope, severity of open defects, environment reliability, and user impact.

Completion criteria need to connect four elements: **objectives to achieve, risks to control, evidence to collect, and decision conditions**. This approach helps the team clearly determine when a story, change, feature, or release is eligible to move to the next step, while making unverified parts and residual risks transparent.

This lesson explains how to translate objectives and risks into verifiable criteria, define pass thresholds, select evidence, handle exceptions, assign responsibilities, and apply criteria across different levels of work.

## 1. What Are Completion Criteria?

### 1.1. Completion Criteria Describe the Target State

*Completion criteria* are an agreed set of conditions used to determine whether an item or milestone has reached its required state. Each condition needs an appropriate verification method and evidence.

For example, for a change allowing users to update a shipping address, completion criteria might require:

- Users are permitted to update the address of orders they own.
- Users cannot update orders belonging to another account.
- The new address is persisted and read back accurately.
- The system rejects invalid data according to the contract.
- Critical regression tests pass.
- No critical defects remain unresolved or unaccepted by process.
- Affected documentation and operational information have been updated.

These conditions are more concrete than "the feature works well" because implementers and reviewers can identify which evidence proves each condition.

### 1.2. Distinguishing Objectives, Criteria, and Evidence

These three concepts are related but not interchangeable:

| Component | Role | Example |
|---|---|---|
| Objective | Desired outcome or risk to reduce. | Only the order owner may edit the shipping address. |
| Completion criterion | Specific condition to confirm the objective is met. | Requests from another account are rejected and order data remains unchanged. |
| Evidence | Information showing the criterion was tested and met. | API test with two accounts, rejected response, and order state re-read. |

One objective may require multiple criteria. One criterion may require multiple sources of evidence. Having test cases should not be treated as evidence that an objective is met; actual results and execution conditions must be examined.

### 1.3. Distinguishing Completion Criteria from Definition of Done and Acceptance Criteria

These concepts can be used together:

- **Acceptance Criteria:** Describe the specific behaviors or outcomes an item must satisfy from a business perspective.
- **Definition of Done (DoD):** A shared agreement on quality standards applied to items before they are considered done.
- **Completion Criteria:** Conditions to conclude that a specific item or milestone is complete; may combine acceptance criteria, DoD, quality objectives, and risk-based requirements.

For instance, acceptance criteria for a password-change feature describe rules for the new password and feedback when the current password is wrong. DoD requires review, relevant tests, and updated documentation. Release completion criteria may add requirements for security testing, defect rates, monitoring, and a rollback plan.

### 1.4. Criteria Must Match the Decision Level

The same checklist should not be used for every level:

| Level | Question to Answer | Example Conditions |
|---|---|---|
| Task or code change | Has the technical work been implemented and checked? | Code review, unit tests, lint, and static analysis pass. |
| Story or requirement | Have user behaviors and acceptance criteria been met? | Success, error, and access control flows verified. |
| Feature or system | Have component collaboration and cross-system risks been checked? | Integration tests, contract tests, and representative E2E tests pass. |
| Release | Does the release have enough evidence to deploy? | Full regression, security, performance, migration, monitoring, and rollback reviewed. |
| Post-deployment operations | Is the live system operating within acceptable thresholds? | Smoke tests, health, error rate, and business metrics pass. |

Completing at the story level does not automatically mean release readiness. Criteria must explicitly state at which level the decision is being made.

## 2. Starting from the Objectives to Achieve

### 2.1. Describe Objectives Using Meaningful Outcomes

Objectives should describe valuable changes for users, systems, or business operations. Avoid using activities like "write tests", "add endpoint", or "update docs" as final objectives without stating the desired outcome.

Examples:

- Unclear objective: "Add authorization checks."
- Clearer objective: "Users can only read and update resources within their permission scope."
- Unclear objective: "Improve search performance."
- Clearer objective: "Under agreed load and data, the 95th percentile response time of search queries does not exceed the defined threshold."
- Unclear objective: "Increase payment stability."
- Clearer objective: "Duplicate payment requests do not create duplicate transactions and order state can be recovered after timeout."

Clear objectives help the team choose the right test types and evaluation thresholds.

### 2.2. Identify Users and Context

An outcome may be correct for one role but wrong for another. Identify:

- Benefiting users or systems.
- Roles, permissions, and account states.
- Initial conditions.
- Relevant data and environments.
- Success and failure behaviors.
- Important limitations or assumptions.

For example, "users can view orders" needs clarification on whether the user is the order owner, support staff, or administrator; what state the order is in; which data is allowed to be displayed; and behavior when the order is outside access permissions.

### 2.3. Decompose Objectives into Observable Outcomes

A large objective often needs to be broken down into smaller verifiable outcomes.

For example, the objective "users pay for orders safely" can be decomposed into:

1. Total amount is calculated according to current rules.
2. Only authorized users can pay for the order.
3. Requests sent to the provider have the exact amount and currency.
4. Callbacks are verified before updating status.
5. Duplicate callbacks do not create duplicate transactions.
6. Order and transaction states are stored consistently.
7. Users see results matching the actual state.
8. Errors or timeouts can be detected and handled.

Each outcome may require separate criteria across different test layers.

## 3. Identifying Risks Tied to Objectives

### 3.1. Risk Is the Likelihood of Missing an Objective and Its Consequences

Risk is not merely the possibility of a bug appearing. Consider the consequences if a defect occurs, detection capability, and scope of impact.

Common dimensions include:

- **User impact:** loss of functionality, incorrect data, disrupted experience.
- **Financial impact:** duplicate transactions, incorrect charges, lost revenue.
- **Security and privacy:** data exposure, unauthorized access, or privilege escalation.
- **Data integrity:** incorrect writes, data loss, or inconsistent state.
- **Operations:** service disruption, hard recovery, or lack of observability.
- **Compliance and contracts:** violation of legal obligations or service commitments.
- **Blast radius:** number of affected users, tenants, services, or processes.

### 3.2. Identify Risk Scenarios

For each objective, ask:

- What could prevent the objective from being achieved?
- Which components or boundaries are prone to defects?
- Are there data values, roles, or states that alter the result?
- What happens if a dependency is slow or unavailable?
- Can defects be masked by retries, caches, or stale state?
- Can defects be detected before users are affected?

For example, the objective "payment callbacks are processed only once" has risk scenarios such as duplicate callbacks, out-of-order arrival, invalid signatures, service restarts mid-transaction, or two workers processing concurrently.

### 3.3. Prioritize by Likelihood and Impact

A qualitative scale can be used:

| Level | Likelihood | Impact |
|---|---|---|
| Low | Unlikely to occur or many effective controls exist. | Minor impact, easy to recover. |
| Medium | Realistic conditions exist for it to occur. | Affects a group of functions or users. |
| High | Common entry point, frequent changes, or weak controls. | May affect data, transactions, or many users. |
| Very High | Clear signs of occurring, easily exploited, or past incidents exist. | May cause data loss, financial damage, information exposure, or widespread disruption. |

A simple orientation is combining likelihood and impact. However, do not rely purely on scores. A low-probability risk with severe consequences may still require a mandatory criterion.

### 3.4. Consider Residual Risk After Controls

Initial risk can decrease after controls are applied, yet rarely disappears completely. For instance, retries and idempotency reduce the risk of duplicate transactions, but risk may remain if the database loses connection during a specific window.

Completion criteria should indicate:

- Which risks have been tested and have evidence.
- Which risks have been reduced by design or controls.
- Which risks remain untested.
- Which risks are conditionally accepted.
- Who has authority to accept and when to review again.

Untested risks must not be treated as controlled risks.

## 4. Translating Objectives and Risks into Verifiable Criteria

### 4.1. Each Criterion Needs Clear Conditions and Outcomes

A good criterion should define:

- Initial conditions or context.
- Action or event to test.
- Expected outcome.
- Pass threshold if it is a quantitative metric.
- Applicable scope.
- Evidence to retain.
- Handling when unmet.

Example:

"With authenticated user A and an order belonging to account B, when A calls the read-order-details API, the system returns a rejection response per contract, returns no order data, and creates no side effects."

This criterion specifies role, data, action, and outcome. It also guards against cross-account access risk.

### 4.2. Use Quantitative Criteria When Objectives Are Measurable

Some objectives require specific thresholds:

- Response time.
- Error rate.
- Success rate.
- Number of concurrent requests.
- CPU, memory, or storage utilization.
- Data reconciliation rate.
- Recovery or restoration time.

For example, "fast API" cannot be verified consistently. It can be defined as: "At a load of 200 requests/second for 15 minutes with a representative dataset, p95 latency does not exceed 400 ms and error rate does not exceed 0.5%." Numbers must come from product requirements, SLOs, or agreed engineering decisions; do not pick arbitrary thresholds.

### 4.3. Use Structured Qualitative Criteria When Hard to Measure Directly

Not every objective can be expressed as a single number. For example, usability, readability of messages, or operability may require evaluation via checklists or standards.

A qualitative criterion still requires:

- Evaluation scope.
- Evaluator or evaluating role.
- Standard or rubric.
- Observed evidence.
- Pass/fail result and rationale.

Example: "Error messages identify the field to fix, use appropriate language, and do not discard user-entered data." This can be evaluated via UI tests, content reviews, and defined error scenarios.

### 4.4. Criteria Must Distinguish Pass, Fail, and Insufficient Evidence

Statuses should be separated:

- **PASS:** evidence satisfies the criterion.
- **FAIL:** evidence shows the criterion is not met.
- **BLOCKED:** unable to test due to environment, permissions, or dependencies.
- **NOT RUN:** not yet executed.
- **NOT APPLICABLE:** does not apply, with rationale and verifier.
- **WAIVED:** exempted with approval and recorded risk.

Do not lump BLOCKED, NOT RUN, or WAIVED into PASS. They represent different levels of evidence and can affect the completion decision.

## 5. Selecting Appropriate Evidence for Each Criterion

### 5.1. No Single Test Layer Covers Every Risk

Choose layers based on where risks arise:

| Objective or Risk Type | Appropriate Evidence |
|---|---|
| Local calculation rules or validation | Unit tests, property-based tests, and logic review. |
| Request/response or event contracts | Contract tests and API tests. |
| Persistence, transactions, and migrations | Integration tests with a compatible database. |
| Inter-service communication | Integration tests with real dependencies or sandboxes. |
| Critical user journeys | Representative UI/E2E tests. |
| Performance and load | Load tests, stress tests, and metrics on representative environments. |
| Security and authorization | Security tests, API authorization tests, SAST/DAST, and reviews. |
| Recoverability | Controlled fault injection, recovery tests, and drills. |
| Operability | Smoke tests, health checks, logs, metrics, alerts, and runbook review. |

If mocks or stubs are used, explicitly record which parts are simulated. A passing mock does not prove a real dependency works.

### 5.2. Define Minimal Sufficient Evidence

Evidence must be strong enough to draw a conclusion without repeating every check at every layer. For example:

- Unit tests cover boundary values of the formula.
- Integration tests verify results are persisted accurately.
- One representative E2E test verifies the user journey.

There is no need to run every boundary value combination through E2E if unit and integration tests already provide appropriate evidence for those respective risks.

### 5.3. Evaluate Evidence Quality

Evidence is only valuable when reliable and traceable. Consider:

- Did the test actually run on the version under evaluation?
- Is the environment representative enough for the risk?
- Are data and roles in the right conditions?
- Do assertions check real behavior rather than implementation details?
- Are results reproducible and diagnosable?
- Are tests flaky or are failures masked by retries?
- Are logs, traces, screenshots, or reports tied to the exact run?
- Is anything skipped or simulated without being recorded?

A green report from the wrong environment version is not sufficient evidence for the current release.

### 5.4. Link Criteria to Requirement Sources

Each criterion should trace back to the corresponding objective, requirement, risk, or policy. IDs can be used for linking:

- Objective ID.
- Risk ID.
- Requirement or acceptance criterion.
- Test case or suite.
- Build, commit, and environment ID.
- Results and evidence.

Traceability helps identify which tests must run when requirements change and which risks lack evidence.

## 6. Defining Quality Thresholds and Blocking Conditions

### 6.1. Distinguish Mandatory Thresholds from Improvement Targets

Not every metric needs to be a blocking gate. They can be categorized as:

- **Hard gate:** mandatory condition; if unmet, transition is blocked unless an authorized exception exists.
- **Soft threshold:** signal to examine that may require action depending on context.
- **Target:** improvement goal over time, not necessarily blocking each release.
- **Observation:** metric tracked to detect trends.

For example, having no unresolved critical security defects can be a hard gate. Reducing test suite execution time by 10% can be a target. Flaky rate can be a soft threshold accompanied by an investigation requirement when exceeded.

### 6.2. Base Thresholds on Requirements and Data

Thresholds should be derived from:

- SLO/SLA or commitments to users.
- Accepted risk level.
- Operational data and performance history.
- Regulations or internal standards.
- Technical capabilities and environment limits.
- Cost of meeting or failing to meet the threshold.

Do not pick thresholds merely because of tool defaults or easily achievable numbers. If data is lacking, temporary thresholds can be set with documented assumptions and a review date.

### 6.3. Avoid Easily Gamed Metrics

Some metrics can incentivize undesirable behavior if used alone:

- High test pass rate can be achieved by skipping failing tests.
- High code coverage does not prove assertions are meaningful.
- Low bug counts may result from insufficient exploration.
- Low pipeline duration may come from removing important tests.
- No production defects over a short period does not prove low risk.

Combine multiple signals and inspect how metrics are calculated. Clearly record the denominator, scope, time period, and excluded tests.

### 6.4. Define Blocking Criteria by Severity

A policy can be defined as:

- Critical or high defects affecting data, money, access permissions, or safety must block until fixed or an authorized decision is made.
- Medium defects require evaluation of impact, scope, and mitigation measures.
- Low defects can be logged and scheduled for resolution if they do not violate mandatory standards.
- Unrun mandatory tests or unreliable environments must be treated as evidence gaps, not passes.

Severity classification must be based on organizational policy and real consequences. Do not use severity to downgrade defects just to meet release conditions.

## 7. Process for Tying Completion Criteria to Risk

The following process can be used for a story, feature, or release.

### Step 1: Identify Objectives and Decision Level

Explicitly record the target outcomes and whether completion is being decided at the task, story, feature, or release level.

### Step 2: List Relevant Risks

Identify scenarios that could prevent the objective from being achieved, consequences, likelihood, and scope of impact.

### Step 3: Select Risks to Control Before Completion

Prioritize risks with high impact, likelihood, low detectability, or mandatory obligations. Explicitly document which risks are out of scope and why.

### Step 4: Translate Each Objective and Risk into Criteria

Write observable conditions, thresholds if needed, applicable scope, and status when unmet.

### Step 5: Choose Methods and Evidence

Determine test layers, reviews, operational checks, or other evidence sources. Record environment, data, roles, and version.

### Step 6: Define Gates and Decision Makers

Classify mandatory conditions, targets, and warnings. State who verifies results and who has authority to grant exceptions.

### Step 7: Execute and Evaluate Evidence

Run checks, inspect results, classify failures, and verify whether tests are sufficiently reliable. Do not conclude pass based solely on pipeline status if required evidence is missing.

### Step 8: Record Residual Risk and Decision

If gaps exist, record impact, mitigation measures, owner, deadline, and approver. The completion decision must accurately reflect available evidence.

### Step 9: Update When Objectives or Risks Change

If requirements, architecture, data, or environments change, review criteria and related tests. Do not continue using old criteria if they no longer protect current objectives.

## 8. Example: Completion Criteria for a Payment Change

Suppose a team develops a new payment feature. The objective is to allow users to pay the correct amount, prevent duplicate transactions, and accurately reflect order status.

### 8.1. Objectives and Risks

| Objective | Risk if Unmet |
|---|---|
| Calculate exact amount payable. | Incorrect charge, undercharge, or wrong fees. |
| Only the order owner may pay. | Other users perform unauthorized actions. |
| Callbacks are verified. | Forged callbacks alter state. |
| Duplicate requests do not create duplicate transactions. | Users are charged multiple times. |
| Order and transaction states are consistent. | Order reports paid while transaction failed, or vice versa. |
| Users receive accurate feedback. | UI displays success or failure contrary to reality. |

### 8.2. Criteria and Evidence

| Completion Criterion | Evidence | Gate Type |
|---|---|---|
| Total matches price, tax, fees, and discounts per rules. | Unit tests for partitions and boundary values; API tests for combined requests. | Mandatory. |
| Other users cannot pay for orders they do not own. | API authorization test with two accounts; verify no side effects. | Mandatory. |
| Callbacks accepted only when signature is valid. | Signature unit tests and integration tests with sandbox callbacks. | Mandatory. |
| Duplicate callbacks do not create duplicate transactions or events. | Integration test sending duplicates and re-reading state; idempotency check. | Mandatory. |
| Order and transaction states consistent after success or failure. | Integration tests for transactions, timeouts, and recovery. | Mandatory. |
| Users see matching results. | Representative E2E tests for success and pending/failure states. | Mandatory for core journeys. |
| Logs and audits contain no unnecessary tokens or sensitive data. | Log inspection, secret scanning, and configuration review. | Mandatory. |
| Monitoring and alerts exist for callback errors. | Metric, alert, and runbook checks. | Release/operations condition. |

### 8.3. Decisions When a Criterion Is Unmet

If the callback integration test fails because the sandbox is unavailable, the status is BLOCKED or insufficient evidence. PASS must not be recorded. The team must restore the sandbox or use limited substitute evidence and explicitly document what remains unverified.

If a test confirms forged callbacks are accepted, this is a security defect directly affecting transaction integrity. The mandatory criterion is unmet and must block the completion decision until fixed or handled through a valid risk acceptance process per policy.

If a secondary dashboard metric fails to meet a target without affecting agreed gates, the team can create an improvement action with an owner and deadline while documenting why it is non-blocking.

## 9. Applying Criteria Across Development Phases

### 9.1. Refinement and Planning

Before starting, the team should:

- Clarify objectives and users.
- Define acceptance criteria.
- Identify key risks.
- Determine what types of evidence may be needed.
- Check feasibility of preparing data and environments.
- Clarify unagreed thresholds or conditions.

If a criterion cannot be verified due to missing definitions, resolve the question beforehand or document assumptions clearly.

### 9.2. During Development

During implementation:

- Write tests for logic and edge cases.
- Conduct reviews against criteria.
- Run automated checks in CI.
- Update documentation, schemas, and configurations.
- Record newly emerging risks.
- Add tests when assumptions prove incorrect.

Criteria can be refined as the team better understands the solution, but changes must be communicated and agreed upon with the objective owner.

### 9.3. During Integration

When components collaborate:

- Verify contracts and compatibility.
- Run integration tests with appropriate dependencies.
- Check migrations and data.
- Verify authorization across real boundaries.
- Evaluate error behavior, retries, and asynchronous processing.
- Check logs, traces, and diagnosability.

### 9.4. Pre-Release

At the release level, examine:

- Full regression and committed platform scope.
- Security testing and open critical defects.
- Performance, load, and resource limits.
- Migrations, backups, and rollbacks.
- Feature flags and configuration.
- Health, metrics, alerts, and runbooks.
- Residual risks and acceptance decisions.

### 9.5. Post-Deployment

Some criteria can only be confirmed in the live environment:

- Safe smoke tests pass.
- Error rate and latency are within thresholds.
- No signs of data corruption or abnormal transactions.
- Alerts and dashboards are operational.
- Rollout or rollback follows the proper procedure.

If post-deployment conditions fail, trigger defined actions such as halting rollout, disabling feature flags, or rolling back.

## 10. Managing Exceptions and Risk Acceptance

### 10.1. Distinguishing a Waiver from Skipping Checks

A waiver is an intentional decision allowing continuation even though a criterion is unmet or cannot be verified. It must be justified and properly authorized.

A waiver should record:

- Criterion not met or lacking evidence.
- Rationale and root cause.
- Affected assets, users, and versions.
- Severity and scope of risk.
- Temporary mitigation measures.
- Owner responsible for resolution.
- Authorized approver.
- Expiration date and re-evaluation conditions.

Do not use waivers to change a failed test status into a pass. Test results must remain intact; waivers only affect the risk management decision.

### 10.2. Do Not Arbitrarily Waive Mandatory Requirements

Some conditions may be bound by laws, contracts, security policies, or safety requirements. Test executors do not unilaterally hold authority to waive them. If a criterion is mandatory, escalate to the authorized body or role per organizational process.

### 10.3. Track Active Exceptions

Exceptions can become quality debt if untracked. Maintain a centralized list, alerts when nearing expiration, and a revocation process. When risks or contexts change, re-evaluate even if the waiver has not expired.

## 11. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Product owner / business representative | Define objectives, user value, and business criteria. |
| QA / test engineer | Translate objectives and risks into verifiable conditions, assess evidence quality, and highlight gaps. |
| Developer | Create appropriate tests, provide technical evidence, and fix defects. |
| Tech lead / architect | Assess technical risks, system boundaries, and architectural standards. |
| Security / privacy | Define security, privacy, and related risk requirements. |
| Operations / SRE | Define operational, monitoring, recovery, and readiness criteria. |
| Release manager / authorized decision maker | Aggregate evidence, review gates, and decide phase transitions within delegated authority. |
| Whole team | Agree on criteria, update when changes occur, and never conceal evidence gaps. |

QA can coordinate evaluation but is not solely responsible for quality. Objective and risk owners must participate in decisions.

## 12. Template for Completion Criteria Tied to Objectives and Risks

~~~text
Item / Feature / Release Name:
Decision Level:
Version / Environment:
Objective Owner:

Objective to Achieve:
Users / Stakeholders:
Initial Conditions:

Related Risks:
- Scenario:
- Impact:
- Likelihood:
- Priority Level:
- Existing Controls:

Completion Criteria:
1. Condition:
   - Expected Outcome:
   - Threshold / Scope:
   - Evidence:
   - Status:
2. Condition:
   - Expected Outcome:
   - Threshold / Scope:
   - Evidence:
   - Status:

Mandatory Gates:
Improvement Targets / Soft Thresholds:
Not Run or Blocked Tests:
Not Applicable Parts and Rationale:

Residual Risks:
Mitigation Measures:
Waiver / Approver / Expiration:
Decision:
Verifier:
Review Date:
~~~

### 12.1. Criteria Review Checklist

- [ ] Objectives describe meaningful outcomes.
- [ ] Decision level is defined.
- [ ] Users and context are clarified.
- [ ] Risks have concrete scenarios and consequences.
- [ ] Criteria have observable conditions, outcomes, and scope.
- [ ] Quantitative thresholds have sources and rationale.
- [ ] Evidence matches the risk and test layer.
- [ ] Pass, fail, blocked, not run, and waived are separated.
- [ ] Mandatory gates are separated from improvement targets.
- [ ] Verifier and decision maker are assigned.
- [ ] Exceptions have an owner, deadline, and acceptance rationale.
- [ ] Residual risks are recorded.
- [ ] Criteria trace back to requirements, tests, and builds.

## 13. Common Mistakes

- **Using "tests pass" as the sole criterion:** fails to show which objectives and risks were checked.
- **Using vague criteria:** team members may interpret "good enough" differently.
- **Measuring only counts:** number of tests or code coverage does not prove behavioral quality.
- **Setting unjustified thresholds:** arbitrary numbers may be too easy or unrealistic.
- **Not specifying the level:** story completion gets confused with release readiness.
- **Ignoring risk:** critical defects may be treated on par with minor bugs.
- **Treating blocked or skipped as pass:** creates a false sense of coverage.
- **Using waivers to erase failed results:** undermines evidence integrity.
- **Not designating a decision maker:** exceptions and residual risks lack an owner.
- **Failing to update when requirements change:** criteria no longer protect current objectives.
- **QA solely owning criteria:** business, architectural, and operational decisions become disconnected.
- **Failing to retain evidence:** completion conclusions cannot be reviewed or re-verified.

## 14. Pre-Completion Review Checklist

- [ ] Objectives to achieve are clearly described and tied to needs.
- [ ] Risks are identified by likelihood, impact, and scope of influence.
- [ ] Each major risk has corresponding controls and evidence.
- [ ] Completion criteria are observable and verifiable.
- [ ] Thresholds are derived from requirements, SLOs, or agreed bases.
- [ ] Test layers and evidence sources are appropriate.
- [ ] Version, environment, data, and roles are recorded.
- [ ] Mandatory tests ran or have clear blocked/waived statuses.
- [ ] Open defects are evaluated by severity and impact.
- [ ] No mandatory failures are hidden by retries or skips.
- [ ] Residual risks have owners and mitigation measures.
- [ ] Exceptions are properly authorized and time-bound.
- [ ] Completion decision is at the right level: task, story, feature, or release.
- [ ] Evidence traces back to requirements, commit/build, and test run.
- [ ] A plan exists to re-evaluate when objectives, risks, or environments change.

## Conclusion

Completion criteria are valuable when they translate objectives and risks into observable conditions, tie them to sufficiently reliable evidence, and clearly establish decision thresholds. The team must distinguish objectives, criteria, and evidence; choose test layers based on where risks arise; separate mandatory gates from improvement targets; and document unrun, blocked, or waived items. When objective owners, developers, QA, security, and operations align on criteria, completion decisions become transparent and accurately reflect the level of residual risk.
