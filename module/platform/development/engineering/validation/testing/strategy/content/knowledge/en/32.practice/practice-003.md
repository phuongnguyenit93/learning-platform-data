# Defining Scope, Exclusions, and Assumptions to Verify

In a validation testing strategy (**VALIDATION_TESTING_STRATEGY**), test scope defines which parts of a product, behaviors, and risks will be verified in a specific activity. Exclusions clarify what will not be tested within that scope. Assumptions describe what the team temporarily treats as true in order to plan, but still needs to verify before or during execution.

These three elements must be defined together. A scope that only lists features to test without stating exclusions can create a sense of broader coverage than actually exists. A plan built on unverified assumptions can fail when environments, data, or dependencies do not cooperate. An exclusion without rationale, owner, and risk assessment can hide quality gaps.

This lesson guides how to define testing boundaries, select an appropriate level of detail, document what is in and out of scope, distinguish assumptions from confirmed facts, design assumption checks, manage scope changes, and practice on a concrete scenario.

## 1. Understanding Scope, Exclusions, and Assumptions

### 1.1. Test scope

Test scope describes the components, behaviors, conditions, and risks for which the testing activity is responsible for providing evidence. Scope must answer:

- Which product, module, service, or release is being tested?
- Which behaviors and business flows need verification?
- Which roles, states, and data types are covered?
- Which test levels will be used?
- Which environments, platforms, and configurations are in the plan?
- Which objectives or risks require evidence?
- What criteria define when the activity is complete?

Scope is not just a list of screens or endpoints. For example, "testing checkout" must clarify whether it covers price calculation, discount codes, cart ownership, order creation, payment, callbacks, retries, and order status updates.

### 1.2. Exclusions

Exclusions (*out of scope*) explicitly state what is not verified in the current activity. They may arise because:

- Not part of the release changes or goals.
- Acceptable evidence already exists at another level or project.
- Not supported in the product version.
- Required environment or dependency is unavailable.
- Executed under a separate plan.
- Lower risk than current priorities and intentionally accepted.
- Limited by time, permissions, or resources.

An exclusion does not mean the item is unimportant. It only means the current activity does not provide evidence for it. Record the reason, impact, owner, and where or when else it will be handled if verification is still needed.

### 1.3. Assumptions to verify

An assumption is something temporarily treated as true to build scope or plans when full evidence is not yet available.

Examples:

- The API is backward-compatible with supported client versions.
- The payment sandbox allows sending duplicate callbacks.
- Fixture data can be generated in each test run.
- Test users have all roles needed to verify authorization.
- Migrations can run on a representative data copy.
- The browser grid has the committed browser versions.
- Dependent services will be available during the test window.

Assumptions must be written as specific statements with a verifying owner, check method, and deadline. If an assumption is false, the team needs to know which scope, schedule, or decisions will change.

### 1.4. Distinguishing facts, assumptions, constraints, and risks

| Concept | Meaning | Example |
|---|---|---|
| Confirmed fact | Supported by reliable evidence or decision. | Payment sandbox has been provisioned and connection check passed. |
| Assumption | Temporarily treated as true, needs verification. | Sandbox supports delayed and duplicate callbacks. |
| Constraint | Condition limiting how execution happens. | Only synthetic data may be used in staging. |
| Exclusion | Content not tested in the current activity. | High-volume load testing is not run in this sprint. |
| Risk | Uncertain situation that could affect objectives. | Skipping high-volume load tests may miss issues under traffic spikes. |
| Dependency | Input or service needed from another party. | Payments team must issue sandbox accounts. |

Do not turn an assumption into a fact just because it appeared in multiple documents. Do not turn a constraint into an exclusion if a testing approach that respects the constraint is still needed.

## 2. Deriving Scope from Objectives and Changes

### 2.1. Start with testing objectives

Before listing tests, state the outcomes to verify. Objectives should describe behavior or risk, not just technical activity.

Examples:

- Unclear objective: "Test the orders API."
- Clearer objective: "Verify only authorized users can read and update orders within their scope."
- Unclear objective: "Test new payment."
- Clearer objective: "Verify the amount sent to the provider is accurate, callbacks are authenticated, and duplicate requests do not create duplicate transactions."

Objectives help determine what goes into scope and what evidence is sufficient.

### 2.2. Identify changes and affected areas

Read authoritative change information such as requirements, acceptance criteria, change requests, designs, API contracts, and release notes. Identify:

- Components directly modified.
- Shared components affected.
- Dependent consumers or services.
- Related schemas, events, configurations, and feature flags.
- User journeys passing through the change.
- Roles and data potentially impacted.
- Prior defects or incidents in the same area.

Do not check only modified files or modules. A contract change can affect multiple consumers; a schema change can affect background jobs and reports.

### 2.3. Horizontal and vertical impact analysis

Horizontal analysis examines related components:

- Which services call which services?
- Which APIs or events are shared?
- Which stores does data pass through?
- Are there external dependencies?
- Which clients, browsers, or devices consume this behavior?

Vertical analysis follows a flow from user to data and operations:

1. User performs an action.
2. UI or client sends a request.
3. API authenticates and authorizes.
4. Service applies business rules.
5. Data is stored or an event is emitted.
6. Workers or other services process it.
7. Result is reflected to the user.
8. Logs, metrics, and alerts record state.

Both perspectives uncover items needing verification that reading a changed-files list alone might miss.

### 2.4. Define levels and boundaries

Scope can be defined by:

- Product or release.
- Module, service, or API.
- Feature and user journey.
- Requirement or risk.
- Test level.
- Platform, browser, device, or configuration.
- Data, roles, and states.
- Time or operational window.

Record both start and end boundaries. For instance, a checkout API test may start at the HTTP endpoint and end when the order record is saved; it does not verify UI rendering or live provider transactions.

## 3. Choosing the Level of Detail for Scope

### 3.1. Avoid overly broad or vague scope

Descriptions like "test the entire system", "ensure checkout quality", or "test all related features" are insufficient for planning.

Break it down into:

- Success behaviors.
- Rejection and error behaviors.
- States before and after operations.
- Roles and permissions.
- Valid, invalid, and boundary data.
- Integrations and dependencies.
- Observability and recovery.
- Platforms or configurations to support.

Strategy documents do not need every test case listed, but must be specific enough that a test plan can be created without guessing objectives.

### 3.2. Breaking down by business flow

Example for the ordering feature:

| Behavior group | Potential in-scope content |
|---|---|
| Cart | Add, edit, remove items; check inventory and pricing. |
| Pricing | Taxes, fees, discount codes, rounding, and currency. |
| Permissions | Cart owner, other users, locked accounts. |
| Order creation | Initial status, order ID, and stored data. |
| Payment | Requests, callbacks, timeouts, retries, and idempotency. |
| Background processing | Messages, consumers, status updates, and error handling. |
| Notifications | Content and timing of email or push notifications. |
| History | Orders appear accurately for authorized users. |
| Operations | Logs, traces, metrics, and investigability. |

From this list, the team selects what falls within the scope of a specific change and explicitly notes what is not tested.

### 3.3. Breaking down by state and role

A feature can behave differently depending on state or role. Scope should identify important dimensions:

- Unauthenticated vs. authenticated users.
- Owner vs. non-owner.
- Active, locked, or expired accounts.
- New, processing, completed, or canceled records.
- Missing, malformed, duplicate, or out-of-bounds data.
- First request, duplicate request, and concurrent requests.
- Success, rejection, timeout, and dependency failure responses.

Not every combination needs testing if the count is huge. Prioritize combinations by risk and state the chosen matrix clearly.

### 3.4. Choosing appropriate test levels

Scope must specify which level produces the evidence:

| Level | Typical suitable scope |
|---|---|
| Unit/component | Local rules, validation, calculations, and state transitions. |
| Contract/API | Requests, responses, schemas, authentication, and permissions at API boundaries. |
| Integration | Databases, transactions, brokers, and real or sandbox dependencies. |
| System/E2E | Cross-component journeys and user experience. |
| Non-functional | Performance, load, security, resilience, and observability. |
| Manual/exploratory | New behaviors, unclear areas, and scenarios hard to pre-specify. |

If the goal is verifying API permissions, UI tests may supplement experience checks but do not replace server-side verification. If the goal is browser rendering, API tests do not provide that evidence.

## 4. Explicitly Documenting In-Scope Items

### 4.1. Every in-scope item needs a reason

An item should include:

- Component or behavior name.
- Objective or risk being protected.
- Important states, roles, and data.
- Test level or method.
- Environment and dependencies.
- Expected evidence.
- Owner or responsible team.

Example:

| In-scope item | Reason | Verification method |
|---|---|---|
| Valid and invalid-signature payment callbacks | Risk of updating status from forged callbacks. | API and integration tests with sandbox. |
| Duplicate callbacks | Risk of creating duplicate transactions or side effects. | Idempotency integration tests and state re-read. |
| Cross-user order access | Risk of data exposure and unauthorized actions. | API authorization tests with two accounts. |
| Order status on UI | Risk of users seeing wrong results. | Representative E2E test on supported browsers. |

### 4.2. Distinguishing mandatory and supplementary checks

Priorities can be attached:

- **Mandatory:** evidence required before completion or release decisions.
- **Risk-based:** run when changes, signals, or trigger conditions appear.
- **Supplementary:** provides additional insight or coverage but is not a current gate.
- **Scheduled:** run on a schedule or broader cycle.

Each category needs trigger conditions. Never use the "supplementary" label to silently drop a security check or mandatory obligation.

### 4.3. Linking to completion criteria

Each in-scope item should link to a verifiable criterion. For example, "check callback" is not enough; criteria must state that valid callbacks update status, invalid-signature callbacks are rejected, and duplicate callbacks produce no duplicate side effects.

Scope answers what to test; completion criteria answer what result counts as passing.

## 5. Explicitly Documenting Exclusions and Reasons

### 5.1. Exclusions must be specific

Avoid generic statements like "other tests are out of scope." Specify:

- Untested content or behaviors.
- Platforms or configurations not run.
- Test levels not executed.
- Data or dependencies not used.
- Timeframes or environments excluded from the activity.
- Reason and confirming owner.

Example:

| Exclusion | Reason | Risk or limitation |
|---|---|---|
| High-volume load testing on production | Not allowed to generate user-impacting load. | Peak load performance is verified only in a dedicated environment. |
| End-of-support browser versions | No longer in the committed product matrix. | No evidence provided for those legacy versions. |
| Live provider money transactions | Only sandbox is used in testing. | Full production payment flow not yet verified. |
| Historical data migration testing | Current change does not alter schema and has a separate plan. | Must link to the separate migration activity if required. |

### 5.2. Distinguishing out of scope from blocked

These two states differ:

- **Intentional out of scope:** decided not to test within the current activity.
- **Cannot execute yet:** belongs to objectives or plans but is blocked by environment, data, permissions, or dependencies.

For example, testing a secondary browser is required, but the browser grid is down—this is BLOCKED, not OUT OF SCOPE. Changing its status to out of scope to make a report look cleaner hides an evidence gap.

### 5.3. Assessing the risk of exclusions

For each exclusion, ask:

- What could happen if it is not tested?
- Are important users or assets affected?
- Does other evidence mitigate the risk?
- Can it be tested in another release or environment?
- Should rollout be limited or extra monitoring enabled?
- Who has authority to accept the residual risk?
- When must it be reviewed again?

High-risk exclusions require escalation and approval. Test plan authors do not unilaterally grant gate waivers.

### 5.4. Never use exclusions to evade obligations

Legal, contractual, security, privacy, or safety requirements cannot be excluded by routine project-team decisions. If obligations are unclear, consult the specialist owner and keep the status unconfirmed.

An item lacking a tester or environment does not automatically become a valid exclusion.

## 6. Identifying and Managing Assumptions

### 6.1. Write assumptions as testable statements

A good assumption is specific, falsifiable, and has a verification method.

Poor example: "The environment will be stable."

Better example: "The integration environment will have database schema version X, a running broker, and an accessible payment sandbox before E2E starts."

Poor example: "Test data is ready."

Better example: "The data owner will provide fixtures for three roles and two order states in a dedicated namespace before the test runner starts."

### 6.2. Categorizing assumptions

Assumptions can be grouped by source:

- **Business:** rules or behaviors are understood as stated.
- **Technical:** contracts, architecture, or dependencies work as described.
- **Environment:** versions, configurations, and resources are ready.
- **Data:** fixtures, quality, and access rights meet needs.
- **Resource:** people with skills and time are available.
- **Operational:** monitoring, rollback, and support can be used.
- **External:** providers, sandboxes, or third-party services meet conditions.

Categorization helps assign assumptions to the right owner.

### 6.3. Recording owners and verification deadlines

Each assumption should include:

- Assumption ID.
- Statement.
- Basis or origin.
- Verifying owner.
- Verification method.
- Deadline or milestone for verification.
- Consequence if false.
- Status.
- Next action.

Example:

| ID | Assumption | Verification method | Owner | Deadline |
|---|---|---|---|---|
| A-01 | Sandbox supports duplicate callbacks. | Send two callbacks with the same transaction ID in the test environment. | Payment integration owner | Before integration tests |
| A-02 | Accounts exist for three roles. | Log in and verify permissions for each account. | QA data owner | Before E2E |
| A-03 | Migration is compatible with current data. | Run migration on processed snapshot and reconcile. | Database owner | Before release candidate |
| A-04 | Browser grid has supported versions. | Run capability check and smoke test. | QA automation owner | Before full regression |

### 6.4. Prioritizing assumptions by consequence if false

Not every assumption needs immediate verification. Prioritize by:

- Impact if the assumption is wrong.
- Likelihood that the assumption is wrong.
- When the result is needed.
- Time required to verify.
- Impact on other tasks.
- Availability of workarounds.

Assumptions that could block all testing or impact release must be verified early. Low-impact, easily reversible assumptions can be monitored during execution.

## 7. Designing Assumption Verification

### 7.1. Choosing methods by assumption type

| Assumption type | Usable verification methods |
|---|---|
| Business | Review with product owner, acceptance criteria examples, prototypes, or workshops. |
| Contract/API | Contract tests, schema validation, and trial requests/responses. |
| Dependency | Health/readiness probes, sandbox calls, and integration tests. |
| Environment | Environment smoke, version checks, quota, and network checks. |
| Data | Schema validation, sample review, fixture creation, and reconciliation. |
| Resource | Confirming schedules, skills, owners, and access permissions. |
| Performance | Benchmarks or load tests on a representative environment. |
| Operational | Runbook walkthrough, rollback drill, and alert verification. |

Do not pick a method just because it is easy. Ensure it verifies the exact claim the assumption makes.

### 7.2. Defining confirmation or refutation criteria

Each check needs expected outcomes. For instance, the assumption "sandbox supports duplicate callbacks" can be confirmed when:

- The same transaction ID can be sent multiple times.
- The system recognizes duplicate requests.
- Only one transaction or side effect is recorded.
- Final state is consistent.
- Logs/traces are sufficient to reconcile.

Receiving only HTTP 200 from the endpoint is not enough to prove idempotency behavior.

### 7.3. Handling falsified assumptions

When an assumption is refuted:

1. Record the evidence and timestamp.
2. Assess affected objectives, tests, and schedules.
3. Determine whether a grounded alternative assumption exists.
4. Adjust scope, methods, or resources.
5. Assess new risks and exclusions.
6. Request approval if changes affect gates or commitments.
7. Notify affected teams.
8. Update documents and assumption status.

Stop using the old assumption in other documents once refuting evidence exists.

### 7.4. Distinguishing confirmed assumptions from monitored conditions

You can use these statuses:

- OPEN: not yet verified.
- VALIDATING: currently verifying.
- CONFIRMED: supported by evidence.
- REJECTED: refuted by evidence.
- SUPERSEDED: replaced by a new assumption or decision.
- ACCEPTED RISK: unverified, but risk is accepted by proper authority with an expiry date.

CONFIRMED does not mean permanently true. When environments, versions, or dependencies change, re-verify if original conditions no longer hold.

## 8. Distinguishing Scope, Constraints, and Dependencies

### 8.1. Constraints

Constraints are conditions that must be obeyed during execution, such as:

- Test only on staging.
- Do not send real emails or real transactions.
- Use synthetic data only.
- Do not run high load during business hours.
- Use only supported browser versions.
- Do not access production data.

Constraints are not an excuse to drop objectives. Find alternative methods that satisfy the objective within those limits or clearly record the gap for decision.

### 8.2. Dependencies

Dependencies are inputs needed from a team, service, tool, or vendor:

- Sandbox accounts.
- Schemas or API contracts.
- Fixtures from data owners.
- Network access rights.
- Browser/device grids.
- Builds of other services.
- Security review schedules.
- Support from operations.

Dependencies need an owner, a needed-by date, and a fallback plan if delayed. Never write "waiting" without an accountable person.

### 8.3. Exclusions vs. unready dependencies

If a dependency is not ready, the item to test may still stay in scope with status BLOCKED. Only convert it to an exclusion when there is an explicit decision, rationale, risk assessment, and accepting authority.

For example, an unprovisioned payment sandbox does not make the integration verification objective vanish. The team can continue unit/contract tests while recording that integration is blocked.

## 9. Linking Scope to Risks and a Traceability Matrix

### 9.1. From objectives to scope

For each objective, record:

- Related risks.
- In-scope testing items.
- Exclusions if any.
- Assumptions to verify.
- Tests or evidence-generating activities.
- Completion criteria.
- Owner and status.

This lets reviewers see which objectives are protected and which still have gaps.

### 9.2. Example matrix

| Objective/risk | In scope | Exclusion | Assumption to verify | Evidence |
|---|---|---|---|---|
| Accurate total calculation | Unit/API for taxes, fees, discounts, and boundaries | Not checking paper invoices | Rounding rules confirmed by product | Unit tests, API results |
| Prevent forged callbacks | Verify signature and status-update authorization | No live callbacks from production | Sandbox uses the same verification algorithm | Contract and integration tests |
| Prevent duplicate transactions | Duplicate callbacks, retries, and idempotency | No peak load testing in this sprint | Sandbox allows replaying callbacks | Integration tests and traces |
| Display order status | E2E on primary browsers | Legacy browsers outside support matrix | Browser grid has standard versions | E2E report and screenshots |
| Resilience | Timeouts and service restarts in test env | No fault injection in production | Test services can be isolated | Recovery tests and logs |

The matrix is a planning tool, not execution evidence. Update statuses after tests run.

### 9.3. Spotting gaps

Look for cases such as:

- Objectives with risks but no tests.
- Tests that do not link to any objective or risk.
- In-scope items lacking environment or data.
- Exclusions without rationale or owners.
- Unverified assumptions already used as the basis for schedules.
- Substitute evidence that does not test the same behavior.
- High risks excluded from scope without a decision.

Gaps must be categorized and assigned to handlers before the relevant decision milestone.

## 10. Managing Scope Changes

### 10.1. Triggers to review scope

Scope should be re-evaluated when:

- Requirements or acceptance criteria change.
- Architecture, APIs, schemas, or dependencies change.
- Severe defects or production escapes occur.
- Environments, data, or tools fail to meet needs.
- Schedules or resources change.
- A critical assumption is falsified.
- New platforms or user groups are added.
- Policies or obligations change.

Do not wait until the end of the project if new information invalidates the current plan.

### 10.2. Impact assessment before changing

Before adding or removing scope, examine:

- Which objectives and risks are affected?
- Which tests or evidence must be added, removed, or updated?
- How do schedule and effort change?
- Are new environments, data, or skills required?
- What new exclusions are created?
- What is the residual risk?
- Who has approval authority?

Changes that reduce evidence for high risks require review and approval per policy, not merely updating a document.

### 10.3. Keeping history and baselines

Record:

- Scope version before and after.
- Additions/removals.
- Reason and source of request.
- Proposer, reviewer, and approver.
- Impact on schedule, resources, and risks.
- Effective date.
- Post-change verification results.

Baselines show what the team committed to testing at the time decisions were made.

### 10.4. Never change statuses to polish reports

Statuses must preserve their true meaning:

- PASS: criterion checked and met.
- FAIL: check ran and did not meet criterion.
- BLOCKED: in scope but unable to execute yet.
- NOT RUN: not yet executed.
- OUT OF SCOPE: intentionally excluded.
- WAIVED: risk or criterion exempted with approval.

BLOCKED is not OUT OF SCOPE; WAIVED is not PASS. Reports must show evidence gaps and governance decisions separately.

## 11. Practice: Defining Scope for a Checkout Change

Suppose the product adds a new payment method. The team must verify that users can pay the right amount, callbacks are handled securely, and orders reflect accurate statuses.

### 11.1. Write objectives

- Calculate totals accurately based on price, tax, fees, and discounts.
- Only the order owner can initiate payment.
- Callbacks must be authenticated.
- Duplicate requests or callbacks do not create duplicate transactions.
- Order status is consistent after success, failure, or timeout.
- Users receive feedback matching the transaction state.

### 11.2. Define in-scope items

| Item | Method | Reason |
|---|---|---|
| Pricing rules and boundary values | Unit/API | Verify correctness and data boundaries. |
| Order ownership | API authorization | Protect data and prevent unauthorized actions. |
| Valid and invalid-signature callbacks | Contract/integration | Verify contract and authentication controls. |
| Duplicate callbacks and timeouts | Integration/recovery | Check idempotency and consistent state. |
| Payment journey | E2E on supported browsers | Verify cross-system experience. |
| Transaction logs and traces | Observability check | Support investigation and reconciliation. |

### 11.3. Record exclusions

- Do not create live transactions on the production provider.
- Do not run stress tests on production systems.
- Do not test end-of-support browsers.
- Do not run historical migrations if the current change does not alter schemas.

Each exclusion needs a rationale and risk assessment. For instance, having no production transactions means the team only has sandbox evidence; if release requires verifying real provider behavior, a separate plan or safe production check is needed.

### 11.4. Record assumptions to verify

| ID | Assumption | Verification | Owner | Deadline |
|---|---|---|---|---|
| A-01 | Sandbox supports duplicate callbacks. | Replay callback with the same transaction ID. | Payment owner | Before integration tests |
| A-02 | Order owner and other-user accounts exist. | Verify roles and data for each account. | QA data owner | Before API/E2E |
| A-03 | Browser grid has supported versions. | Capability check and smoke test. | QA automation | Before E2E |
| A-04 | Logs contain transaction ID and correlation ID. | Create trial transaction and query traces. | Service owner | Before recovery tests |

### 11.5. Decisions when an assumption fails

If the sandbox does not support duplicate callbacks, the team can:

1. Confirm whether a test-support API or tool exists to simulate callbacks.
2. Test idempotency in integration tests using a simulated dependency with a clear contract.
3. Record the limitation that callbacks from the real provider have not been verified.
4. Assess residual risk and ask an authorized person to decide.
5. Do not claim full callback integration passed if evidence covers only internal logic.

If the other-user account has not been provisioned yet, ownership tests remain in scope as BLOCKED. The team must resolve the dependency or request an exception decision; never silently move the item to OUT OF SCOPE.

## 12. Template for Scope, Exclusions, and Assumptions

~~~text
Product / module / release name:
Test objective:
Version / commit:
Owner:
Date created:
Revision:

IN SCOPE
1. Component / behavior:
   - Objective or Risk ID:
   - Roles / states / data:
   - Test level / method:
   - Environment / configuration:
   - Expected evidence:
   - Owner:
2. ...

EXCLUSIONS
1. Content:
   - Reason:
   - Impact / residual risk:
   - Alternative plan or schedule:
   - Confirming person / approver:
   - Re-review timing:
2. ...

ASSUMPTIONS TO VERIFY
1. Assumption ID:
   - Statement:
   - Basis:
   - Verification method:
   - Owner:
   - Deadline:
   - Consequence if false:
   - Status:
2. ...

CONSTRAINTS
- Environment:
- Data:
- Security / permissions:
- Time:
- Tools / licenses:
- Other regulations:

DEPENDENCIES
- Dependency:
- Owner:
- Needed by:
- Fallback if delayed:

COMPLETION CRITERIA:
RESIDUAL RISKS:
APPROVED CHANGES:
CONFIRMING OWNER:
NEXT REVIEW DATE:
~~~

### 12.1. Pre-execution review checklist

- [ ] Test objectives describe outcomes and risks to verify.
- [ ] Components, behaviors, roles, states, and data are identified.
- [ ] Start/end boundaries of each flow are described.
- [ ] Test levels and evidence fit the objectives.
- [ ] Exclusions have clear content, reasons, and impacts.
- [ ] BLOCKED is distinguished from OUT OF SCOPE.
- [ ] Assumptions are verifiable with owners and deadlines.
- [ ] Constraints and dependencies are recorded.
- [ ] High-risk assumptions are verified before needed milestones.
- [ ] Objectives and risks trace to tests and completion criteria.
- [ ] Scope reductions have proper review and authorized approval.
- [ ] A process exists to update when changes occur or assumptions fail.

## 13. Common Mistakes

- **Writing scope too broadly:** executors must guess behaviors and conditions.
- **Listing only modules:** missing states, roles, data, and dependencies.
- **Not documenting exclusions:** readers assume everything was tested.
- **Using OUT OF SCOPE for BLOCKED items:** hides evidence gaps.
- **Assumptions without owners:** nobody verifies underlying conditions.
- **Using assumptions as facts:** plans rely on unproven claims.
- **Not assessing exclusion risks:** skipping checks without understanding consequences.
- **Using mocks while claiming real integration passed:** evidence does not match objective.
- **Not updating scope on changes:** documentation no longer reflects the product.
- **Not keeping a baseline:** unable to tell what prior decisions committed to.
- **Folding waivers into PASS:** reports hide residual risks.
- **Not linking scope to resources:** commitments lack people, time, or environments to execute.

## 14. Assessing Scope Quality Before Approval

A good scope should answer these questions:

1. Are objectives and risks clearly described?
2. Can readers identify exactly which behaviors are tested?
3. Are roles, states, data, and environments defined?
4. Do exclusions have reasons and accountable people?
5. Do critical assumptions have verification methods and deadlines?
6. Do constraints have corresponding execution methods?
7. Do dependencies have owners and delay fallbacks?
8. Is expected evidence strong enough for decisions?
9. Are resources and schedule available for execution?
10. Are residual risks recorded and accepted by proper authority?

If answers are missing on an important item, the scope lacks sufficient basis for approval. Conditional approval can be granted when conditions, owners, and completion milestones are explicitly recorded; do not use a blanket approval status to hide unresolved items.

## Conclusion

Defining test scope requires clarifying what is tested, what is excluded, and what assumptions are being used to plan. Scope must derive from objectives and risks, decomposed by behavior, role, state, data, and test level. Exclusions need reasons, impacts, and authority; assumptions need verification methods, owners, and deadlines. When these elements are linked to completion criteria, resources, and evidence, teams can build realistic plans, spot gaps early, and make transparent quality decisions.
