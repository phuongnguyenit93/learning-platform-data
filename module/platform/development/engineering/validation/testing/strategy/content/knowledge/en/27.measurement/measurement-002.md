# Tracking Requirements, Risk, and Critical Journey Coverage

A test suite can execute thousands of tests and achieve a very high pass rate yet still miss an important requirement, a severe risk, or a step in a user journey. Test counts and pass rates only reveal part of testing activity; they do not by themselves prove that what needs protection has been adequately tested.

To evaluate product protection, a team needs to track coverage across three interconnected perspectives: **requirements to satisfy, risks to control, and critical journeys to complete**. Each perspective answers a different question. Requirements coverage shows what has been tested; risk coverage shows how well potentially harmful scenarios have been addressed; journey coverage shows whether users can complete tasks across components.

Tracking all three perspectives together helps the team detect gaps before release, prioritize testing by impact, and clearly explain the scope of evidence when making quality decisions.

## 1. Three coverage perspectives to track

### 1.1. Requirements coverage

Requirements coverage measures the extent to which requirements, acceptance criteria, or business rules are linked to tests with appropriate evidence.

Examples:

- Login with a valid password requirement is tested.
- Account lockout rule after multiple failed login attempts is tested.
- Requirement that users can only view orders belonging to their tenant is tested.
- Shipping fee calculation rule at exact thresholds is tested.

A requirement linked to a test does not guarantee it was successfully tested. Distinguish between having a designed test, an executed test, a passed test, and still-valid evidence.

### 1.2. Risk coverage

Risk coverage indicates whether identified risks have appropriate controls and testing evidence.

Risks can include:

- Unauthorized users accessing sensitive data.
- Transactions being recorded twice when callbacks are sent repeatedly.
- System failing to handle peak load.
- Data loss when a migration fails.
- Payment service disruption leaving orders in an inconsistent state.
- Users being unable to complete critical operations via keyboard or assistive technology.

Not every risk can be covered by a single test case. A risk may require multiple measures: negative testing, security analysis, load testing, operational monitoring, backup/restore, or recovery procedures.

### 1.3. Critical journey coverage

Journey coverage measures the extent to which high-value user or system workflows are tested end-to-end, including critical steps, state transitions, and integration points.

Example purchasing journey:

1. User logs in.
2. Searches and views product.
3. Adds product to cart.
4. Applies promotion.
5. Creates order.
6. Completes payment.
7. Receives confirmation and tracks order status.

An isolated test for the order creation API does not prove the entire purchasing journey works. The journey can fail at login, inventory update, payment callback, or confirmation delivery.

### 1.4. Why combine all three?

| Perspective | Core question | Gaps that can be detected |
|---|---|---|
| Requirements | Have rules and acceptance criteria been tested? | Requirements without tests or with outdated evidence |
| Risk | Have high-consequence scenarios been controlled? | Severe risks lacking controls or sufficiently strong checks |
| Journey | Do users and the system complete critical flows? | Individual steps pass, but end-to-end integration fails |

The three perspectives are related but do not replace one another. One requirement may relate to multiple risks; one risk may affect multiple journeys; one journey may fulfill multiple requirements. Maintain these links to analyze impact when requirements or architecture change.

## 2. Distinguish coverage from other testing metrics

Do not equate requirements coverage with code coverage or test pass rate.

| Metric | What does it measure? | What does it not prove? |
|---|---|---|
| Requirements coverage | Are requirements linked to tests and evidence? | Whether every code branch was executed |
| Risk coverage | Do risks have controls and appropriate evidence? | That the risk has disappeared completely |
| Journey coverage | Are critical journeys and steps verified? | That all user variations work |
| Code/line coverage | Which lines or statements were executed? | Whether business outcomes were properly asserted |
| Branch coverage | Which decision branches were traversed? | That all requirements and risks were tested |
| Test pass rate | Percentage of executed tests passing in a scope and point in time | Whether test scope is sufficient or tests are right |
| Defect escape rate | Defects detected after a checkpoint or in production | That all undetected risks are known |

For example, 95% line coverage can still miss a tenant authorization requirement. A 100% test pass rate can also merely reflect a small suite that excludes the checkout journey. Therefore, reports must place coverage metrics in the context of goals and scope.

## 3. Build a traceability model

To track coverage, the team needs a model linking requirements, risks, journeys, tests, and evidence.

### 3.1. Entities to manage

| Entity | Content |
|---|---|
| Requirement | Requirement ID, description, version, acceptance criteria, and owner |
| Risk | Risk ID, cause, scenario, impact, likelihood, and priority level |
| Journey | Journey ID, user/actor, goal, and criticality |
| Journey step | Step, pre/post state, components, and transition conditions |
| Test case | Test ID, objective, data, preconditions, and expected results |
| Test run | Run, build, environment, data, timestamp, and result |
| Evidence | Reports, logs, traces, screenshots, metrics, or inspection records |
| Defect | Related defect, severity, status, and regression test |
| Release | Evaluated version and evidence set used for decision-making |

Each entity should have a stable identifier. Do not use display names as unique keys because names can change or collide.

### 3.2. Traceability relationships

A simple model:

~~~mermaid
flowchart TD
    R["Requirement"]
    K["Risk"]
    J["Journey"]
    T["Test case"]
    X["Test run"]
    E["Evidence"]
    D["Defect"]
    L["Release"]
    R --> T
    R --> K
    R --> J
    K --> T
    J --> T
    T --> X --> E
    X --> D
    E --> L
~~~

One test case can link to multiple requirements, risks, or journeys if it genuinely tests those targets. However, do not attach tests to too many targets just to inflate coverage rates. Each link needs a clear rationale and verification criteria.

### 3.3. Bidirectional traceability

- **Forward traceability:** from requirements or risks to tests, runs, and evidence. Used to identify which targets have not yet been tested.
- **Backward traceability:** from tests or evidence back to the protected requirements, risks, or journeys. Used to detect orphan tests, duplicate tests, or ungrounded tests.

Bidirectional traceability is especially useful when requirements change, a test is deleted, or a production defect needs to be linked to a testing gap.

## 4. Define scope and traceability data quality

### 4.1. Identify requirement sources

Requirements can come from:

- Business documents and user stories.
- Feature acceptance criteria.
- API contracts and schemas.
- Non-functional requirements and SLOs.
- Security, privacy, and compliance policies.
- Data, migration, and operational rules.
- Customer or vendor commitments.

The team must agree on which source is authoritative, how versions are managed, and who has permission to make changes. If multiple sources conflict, resolve them before calculating coverage.

### 4.2. Decompose requirements into verifiable units

A requirement that is too broad, such as "the system must be secure," cannot be traced effectively. Decompose into verifiable criteria:

- Unauthorized users cannot read another tenant's resources.
- Expired tokens are rejected.
- Duplicate payment callbacks do not create additional transactions.
- 95% of search requests complete within latency thresholds under a defined workload.
- Users can complete login using a keyboard.

Each unit needs conditions, expected results, and applicability scope. Do not decompose so granularly that every implementation detail becomes a separate requirement without business value.

### 4.3. Identify out-of-scope requirements

Some requirements may not apply to a module or release. Record a Not Applicable (N/A) status, rationale, scope, and confirmer. Do not exclude a requirement from the denominator simply because no test exists yet.

### 4.4. Change management

When a requirement changes:

1. Create or update the requirement identifier and version.
2. Identify affected risks and journeys.
3. Evaluate whether existing tests remain valid.
4. Add, modify, or remove links with rationale.
5. Rerun related checks.
6. Update reports for the release under evaluation.

Do not use evidence from an old version to prove a new version is tested without performing an impact assessment.

## 5. Track requirements coverage

### 5.1. Requirements traceability matrix

A Requirements Traceability Matrix (RTM) shows the relationship between requirements and tests.

| Requirement ID | Criterion | Linked test | Evidence status | Notes |
|---|---|---|---|---|
| REQ-LOGIN-01 | Login with valid credentials | TC-LOGIN-01 | Passed | Build and run recorded |
| REQ-LOGIN-02 | Reject wrong password | TC-LOGIN-02 | Passed | Message checked |
| REQ-AUTH-03 | No cross-tenant access | TC-AUTH-08, TC-AUTH-09 | Not Run | Negative tests not yet run |
| REQ-ORDER-04 | No duplicate orders on retry | TC-ORDER-12 | Failed | Needs idempotency investigation |

This is an illustrative example. A real matrix should link to the requirements management system, test management, CI, and evidence repository instead of manually copying across multiple places.

### 5.2. Coverage statuses

Separate design status and execution status:

| Status | Meaning |
|---|---|
| Unmapped | No linked test yet |
| Planned | Verification approach identified, test not yet completed |
| Implemented | Test built and reviewed |
| Executed | Test ran, result not yet evaluated |
| Passed | Test passed on specified version and environment |
| Failed | Test ran and detected a discrepancy |
| Blocked | Cannot run due to environment, data, or dependencies |
| Not Applicable | Confirmed rationale for non-applicability |
| Deprecated | Requirement or test superseded, no longer used for current scope |

The "Implemented" status does not equal "Passed." A written test that has not run is not execution evidence. A test passing on a previous build does not automatically prove the current build passes.

### 5.3. Requirements coverage formulas

Calculate the percentage of requirements with at least one linked test:

\[
\text{Mapped Requirement Coverage} =
\frac{\text{Number of in-scope requirements with valid tests}}
{\text{Total applicable requirements in scope}}
\times 100\%
\]

This metric measures traceability design, not whether tests have run or passed.

Another metric measures the percentage of requirements with passing execution evidence:

\[
\text{Passed Requirement Coverage} =
\frac{\text{Number of requirements with valid passing test evidence}}
{\text{Total applicable requirements in scope}}
\times 100\%
\]

When a requirement needs multiple tests to check different conditions, define completion rules. For example, an authorization requirement may need tests for allowed roles, denied roles, other tenants, and resource states. A single passing test is not necessarily sufficient.

### 5.4. Avoid double counting

One test can link to multiple requirements, but do not sum link counts to calculate covered requirements. The denominator unit must be unique requirement IDs in the baseline. If a requirement is checked by multiple tests, count it only once when agreed evidence rules are met.

## 6. Track risk coverage

### 6.1. Create a risk register for testing

Each risk should have:

- Risk ID and scenario description.
- Affected asset, user, or process.
- Causes and trigger conditions.
- Likelihood and impact level.
- Priority or risk classification.
- Preventive, detective, and recovery controls.
- Tests or verification activities.
- Owner, status, and residual risk.

Example:

| Risk ID | Scenario | Priority | Controls | Evidence |
|---|---|---|---|---|
| R-AUTH-01 | User reads another tenant's data | Critical | Authorization tests, negative tests, audit | TC-AUTH-08/09 |
| R-PAY-02 | Duplicate callback creates duplicate transaction | High | Idempotency test, reconciliation | TC-PAY-12, report |
| R-PERF-03 | Search too slow during peak hours | High | Load test and SLO monitoring | PERF-SEARCH-01 |
| R-DATA-04 | Migration loses order history | High | Migration rehearsal, backup/restore | MIG-ORDER-03 |

### 6.2. Assess risk coverage depth

Do not just ask whether a risk has a test. Evaluate:

- Are preventive controls in place?
- Are there tests triggering failure scenarios?
- Are key outcomes and invariants verified?
- Are detection and alerting checked?
- Are recovery or impact-mitigation plans in place?
- Is the evidence fresh and applicable to the right version?

Statuses that can be used:

- **Covered:** controls and evidence exist appropriate to the risk level.
- **Partially covered:** partial controls exist, but scenarios or evidence are missing.
- **Uncovered:** no sufficiently grounded controls or checks exist yet.
- **Accepted:** residual risk is accepted by an authorized person per process.
- **Not applicable:** confirmed that the risk does not apply in the specific scope.

Accepted status should not be counted as Covered. It reflects a risk governance decision, not evidence that controls are working.

### 6.3. Prioritize by risk level

Severe risks need more evidence than low risks. Priority scores based on likelihood and impact can be used:

\[
\text{Risk Priority} = \text{Likelihood} \times \text{Impact}
\]

If the organization has a formal scale, use that scale. Scores aid prioritization; they do not replace expert judgment, compliance obligations, or blocking criteria.

### 6.4. Risk-weighted coverage

A composite metric can reflect the varying importance of individual risks:

\[
\text{Risk-weighted Coverage} =
\frac{\sum_i w_i c_i}{\sum_i w_i}
\times 100\%
\]

Where:

- \(w_i\) is the weight of risk \(i\), determined by priority level.
- \(c_i\) is the coverage level of the risk, which can be 1 when covered, a conventional value for partially covered, and 0 when uncovered.

If using fractional values for partially covered, define clear criteria to avoid subjective scoring. Uncontrolled Critical risks must still be surfaced separately, even if the overall score is high.

## 7. Track critical journey coverage

### 7.1. Identify which journeys are critical

Journeys can be prioritized by:

- Value to users or the business.
- Usage frequency and number of people affected.
- Impact of failure.
- Complexity and number of integration points.
- Sensitivity of data or transactions.
- Contractual or compliance obligations.
- Defect and incident history.

Examples: login, registration, search, purchase, payment, refund, permission management, data export, or account recovery.

### 7.2. Decompose journeys

For each journey, record:

- Journey ID, goal, and persona/actor.
- Start and end conditions.
- Steps and intermediate states.
- Participating components or services.
- Required data and permissions.
- Happy paths, error paths, and edge cases.
- Integration points and external dependencies.
- Completion criteria and expected results.

Do not describe only the happy path. Critical journeys often need checks for timeouts, retries, session expiration, invalid data, denied permissions, and recovery after disruption.

### 7.3. Step and state-transition coverage

A journey may have sufficient tests for individual steps yet still fail when steps are chained together. Therefore, track:

- Steps with tests.
- Verified state transitions.
- Integration between consecutive steps.
- Error paths and recovery mechanisms.
- Data consistency across the journey.
- End-to-end execution of the journey on the current version.

For example, testing "create order succeeds" and "send email succeeds" separately does not prove that once payment is confirmed, the order transitions to the right state and the email is sent only once.

### 7.4. Journey coverage formulas

A simple calculation:

\[
\text{Journey Coverage} =
\frac{\text{Number of critical journeys with passing E2E evidence}}
{\text{Total applicable critical journeys}}
\times 100\%
\]

For deeper analysis, calculate step coverage:

\[
\text{Step Coverage} =
\frac{\text{Number of critical steps with valid tests and evidence}}
{\text{Total applicable critical steps}}
\times 100\%
\]

These two metrics do not replace each other. A journey is only considered E2E covered when the end-to-end path and completion criteria are verified per rules. High step coverage can still hide state-transition or integration defects.

## 8. Combine all three perspectives in one matrix

A combined matrix shows which requirements, risks, and journeys a test protects.

Example for an online store:

| Requirement | Risk | Journey | Test/evidence | Status |
|---|---|---|---|---|
| REQ-AUTH-01: only account owner views cart | R-AUTH-01: cross-tenant data leak | J-CART-01: view and update cart | TC-CART-08, run 245 | Passed |
| REQ-ORDER-02: no duplicate orders | R-PAY-02: duplicate callbacks | J-CHECKOUT-01: checkout | TC-PAY-12, run 246 | Failed |
| REQ-SEARCH-03: search within threshold | R-PERF-03: peak-hour latency | J-SEARCH-01: find products | PERF-SEARCH-01, run 220 | Passed |
| REQ-DATA-04: preserve order history after migration | R-DATA-04: data loss | J-ORDER-HISTORY-01 | MIG-ORDER-03 | Blocked |

From this matrix, the team can see:

- Which requirements, risks, and journeys are simultaneously impacted by a failed test.
- How an untested risk may relate to multiple requirements.
- Which steps or integration points in a critical journey lack evidence.
- Which tests and journeys must be rerun when a requirement changes.

The matrix should be generated from structured data or links between systems, avoiding repeated manual entries that cause discrepancies.

## 9. Assess evidence quality

Not every test link constitutes strong enough evidence. When calculating coverage, evaluate evidence quality and currency.

### 9.1. Evidence attributes

- **Relevant:** tests the exact requirement, risk, or journey.
- **Qualified:** appropriate data, environment, and configuration.
- **Conclusive:** clear pass/fail/blocked status.
- **Traceable:** linked to test ID, run ID, build, and release.
- **Reproducible:** preserves necessary data, execution steps, and configuration.
- **Valid/Fresh:** applies to the requirement version and system under evaluation.
- **Trustworthy:** free from noise caused by flaky tests, environment errors, or uncontrolled manual steps.

### 9.2. Evidence freshness

Evidence can become outdated when:

- Requirements or acceptance criteria change.
- Source code or configuration changes.
- APIs or dependencies are upgraded.
- Datasets change significantly.
- The test environment is no longer representative.
- A production defect reveals current tests do not verify the right scenario.

Define rerun conditions by change type. Not every commit requires rerunning all tests, but old evidence must not be assumed valid by default when the tested subject changes significantly.

### 9.3. Manual and automated evidence

Manual evidence can fit usability studies, design reviews, device checks, or expert evaluations. Record the executor, date, version, conditions, scenario, observations, and conclusion.

Automated evidence should store configurations, test runs, logs, and artifacts. Automation does not make evidence reliable by itself if tests lack proper assertions, use unrepresentative data, or run in wrong environments.

## 10. Build a coverage dashboard

Dashboards should help decision-makers see gaps and required actions, not just display an aggregate percentage.

### 10.1. Recommended metrics

| Group | Metric | Usage |
|---|---|---|
| Requirements | Mapped requirement coverage | Find requirements without tests |
| Requirements | Passed requirement coverage | Identify requirements with passing evidence |
| Risk | Risk-weighted coverage | Prioritize high-impact gaps |
| Risk | Uncovered Critical/High count | Highlight release-blocking risks |
| Journey | Critical journey E2E coverage | Identify journeys not yet verified end-to-end |
| Journey | Step/transition coverage | Find missed steps or state transitions |
| Evidence | Evidence freshness | Find outdated results |
| Execution | Passed/failed/blocked tests per build | Assess current run status |
| Governance | Exceptions count and age | Track accepted risks |
| Quality | Defect escape by requirement/risk/journey | Find weaknesses in strategy |

### 10.2. Essential filters

- Release, build, branch, or version.
- Module, service, and component.
- Priority or risk level.
- User group or journey.
- Test type and environment.
- Owner and evidence status.
- Execution time and freshness.

Viewers must be able to drill down from aggregate numbers to specific lists of requirements, risks, journeys, tests, and evidence.

### 10.3. Presentation example

<table>
  <table-row>
    <table-cell width="34%">
      **Passed requirement coverage**
      <title size="2xl" color="success" tabularNums>86%</title>
      <text color="secondary" size="xs">Illustrative example</text>
    </table-cell>
    <table-cell width="33%">
      **Uncovered Critical risks**
      <title size="2xl" color="danger" tabularNums>2</title>
      <text color="secondary" size="xs">Must address before release</text>
    </table-cell>
    <table-cell width="33%">
      **Critical journeys E2E passed**
      <title size="2xl" tabularNums>4/5</title>
      <text color="secondary" size="xs">One journey still missing</text>
    </table-cell>
  </table-row>
</table>

These illustrative figures show that a relatively high aggregate percentage can still coexist with critical gaps. Dashboards must highlight uncovered Critical risks and unverified critical journeys instead of emphasizing only average percentages.

## 11. Analyze gaps and prioritize actions

When gaps appear, do not immediately write more tests. First understand the root cause:

- Requirement is unclear or lacks acceptance criteria.
- Risk is unidentified or lacks an owner.
- Journey is incompletely described.
- Test is not yet designed or implemented.
- Test exists but has not run due to environment or data.
- Test runs but fails.
- Old evidence is no longer suitable.
- Test is linked to the wrong target or lacks needed assertions.
- Risk is accepted without compensating measures.

### 11.1. Prioritize by impact

You can prioritize in this order:

1. Critical/High risks lacking controls or evidence.
2. Unverified journeys with direct impact on critical transactions or data.
3. Mandatory or compliance requirements lacking evidence.
4. Failed or blocked tests within the release scope.
5. Evidence outdated after changes.
6. Lower-impact gaps or items that can be addressed in the next cycle.

Exact order must be based on the organization's risk policy and release decisions. A mandatory legal or security requirement may be a blocking condition regardless of overall priority score.

### 11.2. Choose appropriate actions

| Cause | Action |
|---|---|
| Ambiguous requirement | Clarify with product/business and update criteria |
| Uncontrolled risk | Conduct threat/risk review, design controls and tests |
| Missing journey steps | Update journey model and state-transition tests |
| Missing test | Design tests based on risk and acceptance criteria |
| Blocked test | Fix environment, data, or dependencies |
| Failed test | File defect, investigate root cause, and verify fix |
| Outdated evidence | Rerun tests or perform change impact assessment |
| Wrong linkage | Fix traceability and review test objective |
| Accepted risk | Verify expiration, approver, mitigation, and closure criteria |

## 12. Comprehensive example: online store

Suppose a release changes the checkout process, inventory updates, and payment provider integration. The team identifies three critical journeys:

- J-01: search and view products.
- J-02: create order and pay.
- J-03: view order status and history.

Key requirements include order access control, accurate pricing, no duplicate transactions, inventory updates, and accurate status display. Key risks include tenant data exposure, duplicate callbacks, overselling, provider timeouts, and data loss during migration.

### 12.1. Linking requirements, risks, and journeys

| Requirement | Risk | Journey | Required evidence |
|---|---|---|---|
| REQ-01: only order owner views order | R-01: data exposure | J-03 | Negative authorization test and audit |
| REQ-02: accurate total amount | R-02: wrong pricing/discount | J-02 | Boundary tests and API/E2E |
| REQ-03: callback processed once | R-03: duplicate transaction | J-02 | Retry/idempotency test |
| REQ-04: non-negative inventory | R-04: overselling | J-02 | Concurrent purchase test |
| REQ-05: history preserved after migration | R-05: data loss | J-03 | Migration rehearsal and reconciliation |
| REQ-06: search meets SLO | R-06: peak latency | J-01 | Load test with representative dataset |

### 12.2. Interpreting results

Suppose:

- All requirements have linked tests.
- A duplicate callback test fails.
- The concurrent purchase test has not run because the environment lacks inventory data.
- Two journeys, J-01 and J-03, have passing E2E; J-02 has not passed.
- A Critical tenant data risk has a test, but its evidence belongs to a previous build.

Mapped requirement coverage may be 100%, but that does not mean the release is ready. Passed requirement coverage is lower because the callback test failed and some evidence is no longer valid. Risk coverage still has gaps in concurrent inventory testing and stale authorization evidence. Journey coverage is also incomplete because checkout has not passed E2E.

The team must prioritize fixing idempotency, preparing data and running the concurrent purchase test, and re-verifying authorization on the current build. The dashboard must display these statuses clearly so decision-makers do not mistake mapped rate for passed quality rate.

## 13. Governance and responsibilities

Coverage tracking requires coordination across multiple roles:

| Role | Responsibility |
|---|---|
| Product owner | Confirm requirements, acceptance criteria, and journey criticality |
| Risk/security owner | Identify, assess, and monitor risks |
| QA/test lead | Build coverage model, audit links, and report gaps |
| Developer/engineering | Maintain tests, verify technically, and link with code changes |
| Performance/SRE | Provide SLOs, workloads, metrics, and operational evidence |
| UX/accessibility | Define user groups, journeys, and experience criteria |
| Release manager | Review evidence, exceptions, and readiness |
| Tool/process owner | Maintain traceability system, dashboards, and data quality |

Every critical requirement, risk, and journey needs an owner. QA can coordinate measurement, but it cannot unilaterally sign off on behalf of product, security, performance, or UX for decisions within their domains.

## 14. Coverage review cadence

Do not update the matrix only at the end of a project. Cadences can include:

- **During refinement:** check that new requirements have criteria, risks, and related journeys.
- **During development:** update test links and implementation status.
- **At PR:** verify related tests and traceability impact.
- **Post-integration:** update execution evidence on the integrated build.
- **Pre-release:** review requirement, risk, and journey gaps.
- **Post-production incident:** update risk register, tests, and coverage model.
- **Periodically:** remove outdated links, duplicate tests, and obsolete requirements.

Frequency must match the rate of change. Systems with multiple releases per day need automated updates per build; systems releasing on long cycles can hold formal pre-release reviews.

## 15. Common mistakes

- **Measuring only test count:** fails to show which requirements or risks tests protect.
- **Treating linkage as coverage:** a test attached to a requirement that has not run or lacks proper assertions.
- **Equating pass rate with coverage:** the suite may pass, yet its scope is very narrow.
- **Ignoring Critical risks:** a high aggregate coverage score masks a severe gap.
- **Testing only individual journey steps:** misses integration, state-transition, and consistency bugs.
- **Counting duplicate tests multiple times:** artificially inflates coverage percentages.
- **Failing to version requirements:** using old evidence for changed criteria.
- **Treating Accepted as Covered:** confusing a risk acceptance decision with control evidence.
- **Failing to distinguish Blocked from Failed:** unable to tell whether the product or environment needs fixing.
- **Maintaining matrices manually only:** data quickly becomes stale and out of sync with CI.
- **Optimizing dashboards by percentage:** pushes the team to add links instead of reducing real risk.
- **Failing to feed production defects back into traceability:** misses opportunities to improve testing strategy.

## 16. Coverage tracking checklist

- [ ] A requirement baseline and stable identifiers exist.
- [ ] Requirements are decomposed into verifiable criteria.
- [ ] Risks have descriptions, priorities, owners, and controls.
- [ ] Critical journeys have goals, steps, states, and error paths.
- [ ] Tests are linked to requirements, risks, or journeys with clear rationale.
- [ ] Bidirectional traceability exists from targets to tests and from tests back to targets.
- [ ] Mapped, implemented, executed, passed, failed, and blocked statuses are distinguished.
- [ ] Coverage formulas and denominators are clearly defined.
- [ ] N/A and Accepted statuses have rationale, owners, and appropriate approval.
- [ ] Evidence is tied to builds, environments, data, and versions.
- [ ] Outdated evidence is flagged after changes.
- [ ] Uncovered Critical/High risks are displayed separately.
- [ ] Journeys have step, state-transition, and E2E checks.
- [ ] Dashboards allow drill-down to tests and evidence.
- [ ] Gaps have owners, actions, and deadlines.
- [ ] Production defects are fed back into the risk register and test suite.

## 17. Process for maintaining the coverage model

~~~mermaid
flowchart TD
    A["Establish requirement baseline"]
    B["Identify and prioritize risks"]
    C["Define critical journeys"]
    D["Link requirements, risks, journeys, and tests"]
    E["Execute tests and collect evidence"]
    F["Update status and freshness"]
    G["Aggregate dashboard and find gaps"]
    H{"Any critical gaps?"}
    I["Prioritize actions by impact"]
    J["Fix, add tests, or re-verify"]
    K["Assess readiness and save release results"]
    L["Production feedback and requirement changes"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I --> J --> E
    H -->|No| K --> L
    L -. "Update baseline" .-> A
~~~

Tracking requirements, risk, and critical journey coverage helps the team see clearly which parts of the product have evidence and which parts remain uncertain. When bidirectional traceability is maintained, execution statuses are clearly separated, evidence is tied to versions, and gaps are prioritized by impact, coverage metrics will support practical quality decisions instead of merely producing pretty percentages on a dashboard.
