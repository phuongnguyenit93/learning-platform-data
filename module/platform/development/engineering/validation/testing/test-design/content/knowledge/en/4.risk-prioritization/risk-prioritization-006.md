# Determining Target Coverage Based on Risk

A test suite with many test cases does not necessarily protect the most important parts of a product well. If most time is spent on low-impact defects while payment, authorization, or critical data flows are tested superficially, the team can still miss defects causing major damage. Test design must answer two questions: what can go wrong, and what level of testing fits that risk?

**Risk-based testing** uses information about defect likelihood and consequences to determine testing priority, scope, and depth. From the assessment results, the team establishes **target coverage** for each requirement, feature, or risk scenario. This target guides the choice of techniques, data, environments, and evidence to collect.

In test design, the goal is not to produce an attractive percentage across the entire system. The goal is to gather sufficiently strong evidence for significant risks, understand what remains untested, and help accountable stakeholders make decisions on residual risk.

## Learning Objectives

After this lesson, learners can:

- Distinguish product risk from test project risk.
- Identify failure scenarios that can impact users, data, and business operations.
- Estimate likelihood and impact according to agreed criteria.
- Rank risks and determine testing priority order.
- Translate risk levels into verifiable, evidence-backed target coverage.
- Combine equivalence partitioning, boundary values, decision tables, state transitions, and risk-based testing.
- Track actual coverage, residual risk, and impacts when the product changes.

## 1. What Is Risk in Testing?

**Product risk** is the possibility that a condition, defect, or behavior of the product leads to an unwanted consequence. Consequences may include financial loss, incorrect data, information disclosure, service disruption, breached commitments, reduced usability, or loss of user trust.

Examples in an online learning platform:

- Learners are charged twice when the payment gateway resends a notification.
- Two people register for the last seat simultaneously and the system confirms beyond capacity.
- A learner receives a certificate without meeting completion requirements.
- A user can view the progress or study results of another account.
- A minor layout bug slightly shifts the label of an optional field.

These scenarios carry different levels of consequence. Double billing or data exposure causes far greater impact than a minor layout issue. Therefore, testing depth should reflect risk rather than simply feature count.

**Test project risk** is a factor that can hinder planning or executing testing—such as unstable environments, missing data, third-party dependencies, lack of domain experts, or shortened testing schedules. Project risk can increase product risk because certain checks cannot run or evidence becomes unreliable.

Both types of risk must be tracked separately. A feature with high product risk still needs priority, even if testing it is difficult. When project risks exist, the team must document their impact on coverage and the mitigation plan.

## 2. Identifying Product Risks

Risks should be described as concrete scenarios with a cause and a consequence. A useful phrasing:

**Due to [condition or cause], [defect or faulty behavior] may occur, leading to [consequence for users or business].**

Example: Due to the system not handling duplicate payment notifications idempotently, the same payment may be recorded multiple times, leading to learners being charged twice or inaccurate transaction balances.

When looking for risks, examine these sources:

| Review Source | Guiding Question | Risk Example |
|---|---|---|
| Requirements and business rules | Which rules cause major consequences if calculated wrongly? | Miscalculating tuition or refund eligibility |
| Data and state | Which data must remain accurate, consistent, or uncorrupted? | Wrong progress recorded, certificate issued in invalid state |
| Roles and access control | Who is permitted to view, edit, or approve data? | A learner views another person's profile |
| Integrations and messaging | What happens when a service is slow, fails, or sends duplicate messages? | Duplicate payment transactions or unconfirmed enrollments |
| Complex and concurrent flows | Are there many branches, limits, or competing actions? | Two requests reserve the same last seat |
| Recent changes | Which components were recently modified or have defect history? | Progress calculation change breaks certificate criteria |
| Usage levels | Which flows are heavily used or hit during peak load? | Login or enrollment disrupted |
| Non-functional requirements | Are there performance, security, accessibility, or availability thresholds? | Response time exceeds commitment |

Do not look for risks only in new features. A small change in a shared component can impact many existing flows. Combine requirements, architecture, contracts, models, defect history, user feedback, and input from domain experts.

### 2.1. Describing Risks Concretely Enough

A risk entry stating only "payment might fail" does not help test design. Specify further:

- **Scenario:** a user submits a payment request, but the payment gateway response times out.
- **Possible cause:** the system retries or receives a repeat callback without checking the transaction ID.
- **Consequence:** two transactions are created, or payment status shown does not match the amount collected.
- **Scope:** payment API, callback handler, transaction data, and history screen.
- **Required evidence:** transaction IDs, record counts, final status, amounts, and displayed response.

The more concrete the description, the easier it is to derive test conditions, test cases, and oracles. Avoid listing risks by generic feature names without indicating potential failures and consequences.

## 3. Estimating Risk Levels

Risk level is usually examined through two factors:

- **Likelihood:** the probability or ease with which the failure scenario occurs under expected usage conditions.
- **Impact:** the consequence if the defect occurs, assessed across business, finance, data, security, operations, compliance, and user experience.

A simple scoring approach uses a 1-to-5 scale for each factor and calculates a reference score:

\[
R = P \times I
\]

Where \(P\) is the likelihood score and \(I\) is the impact score. Scores help structure ordering and discussion, not act as statistical probabilities or absolute objective conclusions. The team must agree on level definitions and apply them consistently.

### 3.1. Example Rating Scale

| Score | Likelihood | Impact |
|---:|---|---|
| 1 | Rare; few trigger conditions and no history of recurrence | Minor inconvenience, easy recovery, no critical data affected |
| 2 | Unlikely; requires certain special conditions | Minor impact on a user group or a secondary operation |
| 3 | Possible; flow has complexity or similar defects occurred previously | Disrupts a core function or requires manual handling support |
| 4 | Likely under common usage conditions or change touches sensitive points | Major impact on business, many users, or critical data |
| 5 | Very likely, shows signs of recurrence, or hard to control | Severe damage to finances, data, security, compliance, or operations |

Likelihood scores should rest on evidence such as usage frequency, complexity, defect history, degree of change, and external dependencies. Impact scores must evaluate the largest reasonable consequence within the defined scope, not merely average inconvenience.

If a defect has low likelihood yet severe consequences, do not let a simple product score push it down. The team can establish priority-elevation rules for security, safety, data loss, or compliance risks regardless of the multiplied score. Elevation rules must be documented in the assessment methodology.

### 3.2. Reference Ranking

With the scale above, the team can use these illustrative ranges:

| Score R | Reference Level | Initial Handling |
|---:|---|---|
| 15–25 | Very high | Prioritize test design and execution; require an accountable owner to accept residual risk |
| 8–14 | High | Thoroughly cover key scenarios and test primary error branches |
| 4–7 | Medium | Cover main flows, common exceptions, and representative data |
| 1–3 | Low | Basic coverage or sampling commensurate with impact |

These are example thresholds, not mandatory standards. Projects need to tune thresholds based on product, risk tolerance, legal requirements, internal policies, and testing capacity. When multiple risks share the same score, prioritize risks with more severe consequences, occurring on more frequently used flows, or harder to detect.

### 3.3. Detectability and Additional Factors

Some teams also evaluate **detectability**: whether a defect is easy to notice before causing harm. Defects that are hard to detect, lack logs, or lack reconciliation may require higher priority. This factor can be recorded as a separate column or used as a priority adjustment criterion.

Avoid mixing disparate scales into a single formula without explanation. If a team uses a method like Risk Priority Number in FMEA, clearly define severity, occurrence, and detection scales, the calculation, and how ties are handled. Formulas only support decisions; accountable owners must still examine the nature of each consequence.

## 4. From Risk Level to Target Coverage

**Target coverage** is the scope and depth of testing the team intends to achieve for a requirement, rule, feature, or risk scenario. This target must answer:

1. Which risk scenarios must be tested?
2. How many branches, states, boundary values, or interactions need testing?
3. At which levels must tests run: component, API, integration, UI, or end-to-end?
4. What evidence proves behavior meets requirements?
5. What criteria allow concluding the target is met?

Coverage is not merely percentage of code lines executed. Code coverage shows that code ran, but does not prove boundary data, business rules, access permissions, error states, or user consequences were verified correctly.

Define targets at a level meaningful to the risk. For example, for double-billing risk, target coverage may require testing repeat callbacks, retries after timeout, success and failure transactions, amount reconciliation, and ensuring only one payout outcome occurs. A high line-coverage figure cannot substitute for these checks.

### 4.1. Coverage Dimensions to Consider

| Coverage Dimension | Question to Answer | Typical Evidence |
|---|---|---|
| Requirements and rules | Does every critical rule have linked test cases? | Requirement–test case traceability matrix |
| Risk scenarios | Have possible failure modes been exercised? | Scenario list and outcomes |
| Conditions and decisions | Have accept, reject, and combined condition branches been tested? | Decision tables and rule coverage |
| Data and boundary values | Are valid, invalid, lower-bound, and upper-bound domains represented? | Datasets and validation results |
| States and transitions | Have key states, valid transitions, and forbidden transitions been tested? | State model and test logs |
| Roles and permissions | Are roles restricted to permitted data scopes and actions? | Role–permission matrix and access evidence |
| Integrations and dependency failures | Are timeouts, retries, duplicate messages, and error responses handled right? | Exchange logs, transaction IDs, and final state |
| Non-functional | Are performance, security, availability, or accessibility thresholds measured? | Measurement reports and environment conditions |

Not every risk needs every coverage dimension. Choose dimensions relevant to the risk's causes and consequences, and document reasons when a dimension is deemed not applicable.

### 4.2. Target Coverage by Risk Level

The table below suggests a starting point for team discussion. Specific targets should be tuned for complexity, scope, data, environment, and product quality requirements.

| Risk Level | Design Target | Typical Checks Needed |
|---|---|---|
| Very high | Cover all identified risk scenarios; thoroughly test critical rules, boundaries, error paths, state transitions, and side effects | Positive/negative cases, boundaries, integration failures, retries, concurrency or recovery if relevant; pre-release regression |
| High | Cover main scenarios and key exceptions; do not skip conditions capable of major consequences | Main equivalence classes, boundaries, decision branches, relevant states, and permissions |
| Medium | Cover main flows and likely defects; use representative data for lower-risk groups | Equivalence partitioning, selected boundary values, and representative condition combinations |
| Low | Verify basic behavior and avoid obvious regressions; sample by usage | Smoke tests, main flows, or representative data; extra checks when modified |

Do not interpret this table as fixed test case ratios per level. A very high risk may involve only a few scenarios needing deep verification each; a low-risk feature may have varied inputs needing only representative sampling. Targets must state clearly what is covered, rather than merely writing "test 100%."

## 5. End-to-End Example: Setting Target Coverage for an Online Learning Platform

Suppose an online learning platform is preparing a release touching payments, enrollment, learning progress, and certificate issuance. The team identifies five risks below. Scores merely illustrate applying the 1–5 scale described earlier.

| Risk ID | Failure Scenario and Consequence | P | I | R | Level |
|---|---|---:|---:|---:|---|
| RISK-01 | Duplicate payment callbacks create multiple transactions or double billing | 3 | 5 | 15 | Very high |
| RISK-02 | Two people reserve the last seat at once, causing over-capacity enrollment | 3 | 5 | 15 | Very high |
| RISK-03 | System issues certificate even though learner has not met completion criteria | 3 | 4 | 12 | High |
| RISK-04 | Learner can view progress or results of another account | 2 | 5 | 10 | High |
| RISK-05 | Label of an optional info field renders misaligned | 3 | 1 | 3 | Low |

RISK-01 and RISK-02 share the same score yet require different test scenarios. RISK-01 focuses on idempotency and transaction reconciliation; RISK-02 focuses on consistency under concurrent requests and capacity limits. Do not merge two risks merely because they have the same score.

### 5.1. Defining Targets for Each Risk

| Risk ID | Target Coverage | Example Test Cases or Checks |
|---|---|---|
| RISK-01 | Cover initial callback, duplicate callback, retry after timeout, success/fail outcomes, and reconciliation of status, amount, and transaction count | Send callback multiple times with same transaction ID; timeout after gateway processes then resend; verify only one payout result recorded |
| RISK-02 | Cover remaining capacity of 0, 1, and multiple seats; single and concurrent requests; persistence errors; ensure total enrollments do not exceed limit | Two accounts register for the last seat simultaneously; one is confirmed, the other receives appropriate outcome; verify final capacity |
| RISK-03 | Cover all certificate eligibility criteria, progress/assessment score boundaries, course status, and valid/forbidden transitions | Completion below threshold, at threshold, missing required quiz; verify only eligible state grants certificate |
| RISK-04 | Cover roles, data owners, authorized access, and cross-account access across relevant entry points | Learner A reads A's data successfully; A accessing B's ID is denied; test API and UI |
| RISK-05 | Verify optional field display and basic interaction across supported screen sizes or browsers | Open page, check label and input capability; confirm no disruption to main actions |

Targets for RISK-01 and RISK-02 include both normal and error paths due to severe consequences. For RISK-04, testing only the UI is insufficient; server-side or API permissions must be tested per contract. For RISK-05, representative checks can be reasonable if the change only affects a display field without altering core functionality.

### 5.2. Turning Targets into Pass Criteria

A good target needs completion criteria. Examples:

- **RISK-01:** every in-scope duplicate callback and retry scenario has test cases; results confirm a single transaction for the same transaction ID, final amount and status match the contract; no duplicate payout transactions exist.
- **RISK-02:** all last-seat contention scenarios have executed in an environment supporting concurrency testing; total enrollments do not exceed capacity; statuses and responses across requests are consistent.
- **RISK-03:** every certificate eligibility rule has pass and fail test cases; thresholds and required states are checked; no certificate is issued when any mandatory condition is missing.
- **RISK-04:** key role–resource pairs have been tested; owners can access their own data and cannot access out-of-scope data.
- **RISK-05:** main flow remains usable and the optional field displays in selected UI configurations.

These criteria are illustrative. When applying, replace contents with specific error codes, states, thresholds, counts, or conditions from the product contract. Never claim "passed" without corresponding execution evidence.

## 6. Combining Design Techniques to Meet Targets

Risk assessment reveals what needs testing and how deeply. Design techniques generate the appropriate set of test cases.

| Technique | When to Use | Risk-Based Example |
|---|---|---|
| Equivalence partitioning | Inputs have groups with similar behavior | Permitted and unpermitted roles for viewing data |
| Boundary value analysis | Thresholds or limits exist | Capacity at 0, 1, or equal to requested seats; progress just below, at, and above certificate threshold |
| Decision tables | Outcomes depend on multiple conditions | Sufficient progress, passing assessment, active course, and certificate rules |
| State transitions | Objects have a lifecycle | Payment Pending, Confirmed, Failed; enrollment Pending, Enrolled, Canceled |
| Risk-based testing | Need to prioritize resources and depth | Focus deeply on duplicate transactions, last-seat contention, and cross-account access |

For instance, RISK-03 should use decision tables to enumerate certificate conditions and a state model to check when transitioning to Issued is allowed. RISK-02 needs boundary values for capacity and concurrency testing to verify behavior under competing requests. A single technique rarely suffices to cover a complex risk completely.

### 6.1. Choosing Depth Based on Cause and Consequence

There is no need to test everything at every layer. Choose the test level that produces reliable evidence:

- Component testing verifies calculation rules, data validation, and local error handling.
- API testing verifies contracts, authentication, authorization, error codes, and data consistency.
- Integration testing verifies interactions among services, callbacks, retries, timeouts, and transactions.
- End-to-end testing verifies user journeys and visible outcomes.
- Non-functional testing measures performance, load, security, availability, or accessibility against defined criteria.

An end-to-end test can verify a journey, yet makes root cause isolation hard upon failure. A component test runs fast and tests many values, yet does not prove services integrate properly. Risk level and needed evidence determine how layers should be combined.

## 7. Tracking Actual Coverage

After design and execution, compare targets against actual outcomes. You can use this matrix:

| Risk ID | Risk Level | Scenarios to Cover | Linked Test Cases | Executed | Result | Evidence / Gaps |
|---|---|---|---|---|---|---|
| RISK-01 | Very high | Duplicate callback, retry, timeout, transaction reconciliation | TC-PAY-01 to TC-PAY-06 | 5/6 | 4 pass, 1 fail, 1 not run | Linked transaction logs; need defect fix and rerun |
| RISK-02 | Very high | Last seat, concurrent requests, post-run capacity | TC-ENR-01 to TC-ENR-05 | 3/5 | 3 pass | Lacks environment to simulate two concurrent requests |
| RISK-03 | High | Certificate conditions and boundaries | TC-CERT-01 to TC-CERT-08 | 8/8 | 8 pass | Test reports and certificate records |
| RISK-04 | High | Authorized access and cross-account access | TC-AUTH-01 to TC-AUTH-06 | 6/6 | 6 pass | API evidence and access responses |
| RISK-05 | Low | Optional field display | TC-UI-01 to TC-UI-02 | 2/2 | 2 pass | Screenshots and interaction results |

The table above is a reporting example. RISK-01 ran 5 of 6 scenarios, yet cannot be declared as meeting target because one test has not run and one failed. RISK-02 has not met its target due to missing environment support for concurrency scenarios. RISK-03 and RISK-04 show complete execution in the example, yet still require checking data quality and evidence before acceptance.

### 7.1. Distinguishing Coverage Statuses

Separate these statuses:

- **Designed:** test cases exist linked to the risk.
- **Ready:** data, environment, and prerequisites exist to run.
- **Executed:** test case has been run and produced a result.
- **Passed:** actual result matches the oracle.
- **Failed:** discrepancy from expected result occurred.
- **Blocked:** cannot run due to dependency or environment.
- **Waived with approval:** documented decision stating reason not to execute.

Do not count a designed-only test case as executed. Do not treat a blocked test as passed. If a test case is waived, record the approver, reason, impact scope, and residual risk.

### 7.2. Measuring Ratios Without Obscuring Risk

Coverage ratios can be computed over a defined scope:

\[
\text{Scenario coverage rate} =
\frac{\text{Executed scenarios}}{\text{Total in-scope scenarios}}
\times 100\%
\]

This rate reflects scenarios executed, not scenarios passed. Report pass rate separately:

\[
\text{Pass rate} =
\frac{\text{Executed and passed scenarios}}{\text{Executed scenarios}}
\times 100\%
\]

If a risk-weighted coverage metric is needed, the team can assign weights per risk using an agreed method. For example:

\[
\text{Weighted coverage} =
\frac{\sum \text{weight of risks meeting target}}
{\sum \text{weight of in-scope risks}}
\times 100\%
\]

Weighted metrics help summarize, but can obscure an untested very-high risk if several low risks passed. Therefore, always report unpassed, blocked, or waived very-high/high risks separately. Never use one aggregate percentage to declare the entire product safe.

## 8. Prioritizing When Time and Resources Are Limited

When not all test cases can execute, the team must make justified decisions. Priority order may rest on:

1. Risks with severe consequences, especially involving money, data, access permissions, safety, or compliance.
2. Risks with high likelihood due to major changes, complexity, defect history, or external dependencies.
3. Frequently used flows or prerequisites for other features to operate.
4. Scenarios hard to detect, hard to recover from, or causing widespread impact.
5. Test cases able to detect defects early at reasonable cost, such as component or API tests before end-to-end tests.

If scope must shrink, shrink deliberately. Retain checks on severe risks, key boundaries, and high-consequence failure behaviors. Document deferred test cases, reasons, residual risk, acceptor, and review timing.

Do not drop a high-risk scenario simply because it is hard to automate. Manual testing, a dedicated environment, controlled mocking, or supplemental operational monitoring may be required. If reliable evidence cannot be produced yet, explicitly state that limitation.

## 9. Residual Risk and Release Decisions

After testing, risk does not vanish automatically. Some tests uncover defects that get fixed; some scenarios cannot be executed; some consequences remain possible even when tests pass.

**Residual risk** is the risk remaining after controls and testing. When assessing residual risk, examine:

- Which scenarios executed and passed?
- Which scenarios failed, did not run, or were blocked?
- Are there limitations in data, environment, tooling, or scope?
- Do other mitigations exist, such as reconciliation, transaction caps, monitoring, or support procedures?
- Who has authority to accept the risk and under what conditions?

Risk acceptance must be recorded by an authorized person per project process. Test designers provide evidence and explain gaps; never treat a severe risk as acceptable merely because the release date is near.

A release decision may require all very-high risks to meet target, all severe defects resolved, and remaining risks accepted by an accountable owner. Exact criteria must be defined in the project's quality plan or release process.

## 10. Updating Targets When the Product Changes

Risk levels and target coverage do not stay static throughout a project. Revisit them when:

- Requirements, business rules, or thresholds change.
- Integrated components, vendors, or protocols change.
- New defects appear or old defects recur.
- User volume, traffic, or data types change.
- Access permission scopes or security policies change.
- Test environments or deployment configurations change.
- Production incidents, user feedback, or new compliance rules arise.

When updating, re-evaluate likelihood and impact, identify affected test cases, add new scenarios, and adjust targets. A change in callback handling can affect payment, enrollment, and revenue reporting simultaneously. Thus, risk traceability must pair with cross-component impact analysis.

## 11. Review Checklist Before Finalizing Target Coverage

- [ ] Risks are described as concrete scenarios, causes, and consequences.
- [ ] Product risk and test project risk are distinguished.
- [ ] Scoring criteria for likelihood and impact are agreed upon.
- [ ] Severe risks have priority-elevation rules when needed.
- [ ] Each critical risk has target coverage and linked test cases.
- [ ] Targets specify scenarios, branches, boundaries, states, permissions, or integrations to test.
- [ ] Oracles and passing evidence are defined.
- [ ] Design coverage is distinguished from execution and pass results.
- [ ] Blocked, failed, or waived tests have documented reasons and owners.
- [ ] Residual risks and acceptance decisions are recorded by proper authority.
- [ ] Targets are reviewed when requirements, data, or environments change.

## Conclusion

Determining target coverage based on risk helps teams allocate testing effort toward behaviors that can cause the largest consequences. By describing risks concretely, assessing likelihood and impact, choosing suitable coverage dimensions, and setting verifiable pass criteria, teams establish an evidence-based test plan. Tracking designed, executed, passed, failed, and blocked tests separately gives decision-makers an accurate view of what was tested and what risks remain.
