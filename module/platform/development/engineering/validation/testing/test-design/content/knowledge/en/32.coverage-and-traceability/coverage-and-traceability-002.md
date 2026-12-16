# Linking Requirements, Risks, Test Conditions, and Test Cases

A test case can run and pass without proving which requirement was verified. Conversely, a requirement can be linked to many test cases while all of them exercise the same path, missing boundary conditions or high-risk scenarios. Without clear links among requirements, risks, test conditions, and test cases, the team struggles to know whether test scope is sufficient, which tests are affected by a change, and which defects could impact users.

**Test traceability** is the ability to track relationships between requirements and testing artifacts, from requirement interpretation to conditions, test cases, executions, and evidence. **Test coverage** describes the portion of scope tested relative to a defined scope. The two concepts reinforce each other: traceability shows what a test is checking; coverage measurement shows what has or has not been tested.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this lesson guides linking requirements, risks, test conditions, and test cases to increase meaningful coverage. Content spans decomposing requirements, identifying risks, creating test conditions, building traceability matrices, measuring coverage, performing change impact analysis, and managing evidence and reporting. The goal is to ensure every test case has a reason to exist, a clear expected result, and auditable links.

## 1. Why link requirements to test cases?

Requirements describe what the system must do or constraints it must obey. Test cases describe how to establish conditions, perform actions, and verify outcomes. Between these two endpoints lie critical analysis steps:

1. Understand requirements and business rules.
2. Identify conditions or behaviors to verify.
3. Analyze risks if behavior is wrong.
4. Choose suitable test design techniques.
5. Write test cases and expected results.
6. Link tests to requirements and risks.
7. Execute, collect evidence, and update status.

Skipping intermediate steps can yield test cases that miss the intent of the requirement. For example, the requirement "only the order owner may cancel an order" does not only need one happy-path test of the owner cancelling. It also requires conditions for another user in the same tenant, a user in another tenant, an already delivered order, revoked permissions, and duplicate requests if those scenarios fall within the risk scope.

### 1.1. What questions does traceability help answer?

- Does every requirement have test conditions?
- Does every test condition have concrete test cases?
- Which tests verify severe risks?
- Which test cases need to rerun when a requirement changes?
- Which tests are no longer relevant to current requirements?
- Are there test cases with no justification or clear objective?
- Which requirements lack execution evidence?
- On what scope and criteria is coverage being calculated?

### 1.2. Traceability is more than a Requirement ID column

A requirement ID column in a test case table is a starting point, not enough for managing scope. One test may verify multiple conditions; one requirement may need multiple tests; one risk may affect multiple requirements. Model many-to-many relationships and store enough context to explain why each link exists.

## 2. The traceability chain from requirement to evidence

A traceability chain typically includes these layers:

~~~mermaid
flowchart TD
    A["Business goal / Requirement"] --> B["Rules and acceptance criteria"]
    B --> C["Risk"]
    B --> D["Test condition"]
    C --> D
    D --> E["Test case"]
    E --> F["Test data / fixture"]
    E --> G["Test procedure / automation"]
    F --> H["Test execution"]
    G --> H
    H --> I["Actual result and evidence"]
    I --> J["Defect or conclusion"]
    J --> K["Coverage / release decision"]
~~~

Each link answers a different question:
- Requirement to rule: into what rules is the requirement interpreted?
- Rule to risk: if violated, what is the consequence?
- Rule/risk to condition: what condition needs verification?
- Condition to test case: which test proves the condition?
- Test case to fixture/procedure: what data and steps are needed?
- Execution to evidence: what proves the result?
- Evidence to defect/decision: are there defects or remaining residual risks?

### 2.1. Distinguishing artifacts

| Artifact | Purpose | Example |
|---|---|---|
| Requirement | What the system must satisfy | REQ-ORD-014 |
| Business rule | Detailed rule | Only the order owner in an allowed state may cancel |
| Acceptance criterion | Acceptance condition | Owner can cancel a PENDING order |
| Risk | Consequence if wrong | Another user cancels an order unauthorized |
| Test condition | Aspect to verify | Reject cancellation of another user's order |
| Test case | Scenario with inputs and expected result | TC-ORD-AUTH-008 |
| Test data/fixture | Data needed for execution | User A, Order B |
| Test procedure | How to run | Call DELETE endpoint using User A's token |
| Test execution | A specific run | RUN-2026-041 |
| Evidence | Proof of outcome | Response, DB snapshot, audit trace |
| Defect | Recorded deviation | BUG-482 |
| Coverage item | Unit used for measurement | Requirement, condition, or risk |

Do not merge all these artifacts into one long description inside a test case. Separating layers lets requirements change without rewriting every test and gives coverage reports clear denominators.

## 3. Decomposing requirements into testable parts

Requirements often bundle multiple rules, conditions, and exceptions. Before creating tests, break them into independently observable and verifiable parts.

### 3.1. Finding components in a requirement statement

From the statement "A customer can cancel an unshipped order within 30 minutes of placing it; the system refunds the captured amount and releases inventory", we can extract:

- Actor: customer.
- Action: cancel order.
- Resource: order.
- State condition: unshipped.
- Time condition: within 30 minutes of placement.
- Side effect: refund captured amount.
- Side effect: release reservation.
- Disallowed outcome: shipped orders must not be cancelled via this flow.
- Traceable outputs: order status, refund transaction, inventory, and events.

A sentence containing multiple rules should be split into separate requirements or acceptance criteria if independent verification and change management are needed.

### 3.2. Checking requirement testability

A testable requirement needs:
- Clear subject and scope.
- Concretely described action or attribute.
- Defined trigger conditions and exceptions.
- Observable outcome.
- Thresholds or deadlines with units.
- Defined terminology.
- No unresolved contradictions.

Words like "fast", "user-friendly", "secure", "often", or "reasonable" must be turned into evaluable criteria. For instance, "listing page responds fast" needs latency thresholds, load, percentile, environment, and measurement conditions.

### 3.3. Clarifying ambiguities before test design

If "within 30 minutes" does not specify whether minute 30 itself is included, do not pick an expected result on your own. Record a clarification question and decision status. Once approved, update the acceptance criterion and affected test conditions.

Do not create multiple tests based on conflicting interpretations and treat all as valid. Ambiguity in requirements must be handled as an open decision.

## 4. Identifying risks from requirements

Risk describes the likelihood and consequence of erroneous, missing, or uncontrolled behavior. Risk analysis helps prioritize test conditions by importance rather than sheer quantity.

One way to express risk:

**Risk = failure scenario + consequence + impact scope.**

Example:
- Failure scenario: a user in tenant A accesses orders of tenant B.
- Consequence: data leak and privacy violation.
- Scope: all read, export, search, and cache endpoints sharing the resource.

### 4.1. Risk evaluation factors

Consider:
- Impact: severity of consequences.
- Likelihood: probability of occurrence.
- Exposure: number of users, transactions, or systems potentially affected.
- Detectability: ability to detect before causing harm.
- Reversibility: ability to recover.
- Regulatory/contractual impact: legal or contractual obligations.
- Change frequency: how often the component changes.

No single formula fits every project. The team must agree on scales and definitions for each level.

### 4.2. Simple risk scale example

| Level | Impact | Example |
|---|---|---|
| 1 - Low | Minor inconvenience, easy recovery | Wrong secondary label without blocking workflow |
| 2 - Medium | Limited functional disruption | Filter misapplies in a rarely used case |
| 3 - High | Data loss, wrong transaction, or many users affected | Wrong order cancelled or miscalculated amount |
| 4 - Critical | Sensitive data leak, major financial loss, or compliance breach | Cross-tenant access, duplicate payment |

Likelihood and detectability can use separate scales. If multiplying Impact × Likelihood, specify tie-breaking rules and do not treat arithmetic scores as true probabilities.

### 4.3. Risk is not defect

- Risk is the possibility and consequence of something that has not necessarily happened.
- Defect is an observed deviation from a requirement or criterion.
- Incident is an impacting event that occurred in production operations.

A risk may exist with no defect yet. Test design uses risk to decide which conditions to verify before failures occur.

## 5. Linking risks to requirements

One requirement can generate multiple risks; one risk can affect multiple requirements. Document relationships and rationale clearly.

Example:

| Requirement | Risk ID | Failure scenario | Consequence |
|---|---|---|---|
| REQ-ORD-014 | RSK-ORD-01 | Another user cancels order | Unauthorized cancellation |
| REQ-ORD-014 | RSK-ORD-02 | Cancel delivered order | Broken state and operations |
| REQ-PAY-009 | RSK-PAY-03 | Retry after timeout creates duplicate capture | Double charging |
| REQ-INV-006 | RSK-INV-02 | Duplicate reservation release | Inaccurate inventory |
| REQ-API-011 | RSK-API-04 | Error response leaks data | Information disclosure |

### 5.1. Documenting risks by concrete conditions

Avoid vague entries like "security bug possible" or "data might be wrong". Specify actor, action, resource, state, and consequence. The more specific the description, the easier it is to derive test conditions.

### 5.2. Risks beyond functional requirements

Non-functional requirements such as response time, availability, auditing, or security also need risk mapping. For example, overly long timeouts can cause clients to retry and create duplicate transactions; this links performance, resilience, and data integrity.

## 6. From requirements and risks to test conditions

A test condition is an aspect, rule, or situation requiring verification. It is narrower than a requirement and can be checked by one or more test cases.

For example, the requirement "only the order owner may cancel an unshipped order" can generate conditions:
- Owner cancels a PENDING order.
- Another user in the same tenant cancels the order.
- A user in a different tenant cancels the order.
- Owner cancels a shipped order.
- Owner cancels an order already in CANCELLED state.
- Permission revoked before sending request.
- Duplicate cancellation request.
- Two concurrent cancellation requests.

### 6.1. Conditions must express what needs to be proven

A good condition has:
- Stable ID.
- Description of a single rule or aspect.
- Linked requirement/risk.
- Preconditions.
- Expected behavior.
- Test level or type scope if needed.

Examples:
- COND-ORD-021: System rejects order cancellation when caller is not the owner.
- COND-ORD-022: System rejects order cancellation when status is already SHIPPED.
- COND-ORD-023: Duplicate requests do not release inventory twice.

### 6.2. Distinguishing condition and test case

One condition may require multiple test cases to check different data partitions or techniques. For example, the condition "system rejects unauthorized order cancellation" may need:
- Test with another owner.
- Test with another tenant.
- Test with guessable IDs.
- Test on batch endpoint.
- Test on export or background command if the same rule applies there.

Do not create a separate condition for every data value if they are merely variants of the same rule. Conversely, do not merge conditions that have different expected behaviors.

## 7. Selecting test design techniques per condition

Test techniques should match the structure of the condition.

| Requirement structure | Suitable technique | Example |
|---|---|---|
| Value domain | Equivalence partitioning | Valid/invalid age |
| Threshold | Boundary value analysis | Just before, at, and after 30 minutes |
| Multiple boolean conditions | Decision table | Owner, status, deadline |
| State workflow | State transition testing | DRAFT → CONFIRMED |
| Parameter combinations | Pairwise or combinatorial | Locale, role, filter |
| Data-driven behavior | Data-driven testing | Multiple account types |
| Risk and impact | Risk-based testing | Payments, permissions, data |
| Input-output relation | Metamorphic/property-based | Sorting preserves ID set |
| Workflow paths | Scenario testing | Order placement through refund |

### 7.1. Do not force every requirement into one technique

One condition may require combining techniques. For instance, the 30-minute cancellation limit needs boundary value analysis for time, a decision table for owner and status, state transition for order state, and risk analysis for payment/inventory side effects.

### 7.2. Recording technique rationale

In test design, noting the technique helps reviewers understand why test cases were chosen and what scope was covered. Term labels are unnecessary for trivial tests, but for complex or high-risk conditions, recording technique rationale is very helpful.

## 8. Writing traceable test cases

A test case must contain enough information for someone else to execute and evaluate it independently.

Common fields:
- Test Case ID.
- Requirement ID.
- Risk ID.
- Test Condition ID.
- Test technique.
- Priority.
- Preconditions.
- Test data/fixture.
- Steps or request.
- Expected result.
- Evidence to collect.
- Automation status.
- Execution status.

### 8.1. Test case example

~~~text
Test Case ID: TC-ORD-AUTH-008
Requirement: REQ-ORD-014
Risk: RSK-ORD-01
Condition: COND-ORD-021
Technique: Authorization / negative test
Priority: High

Preconditions:
  Order O-200 belongs to User B, Tenant B
  User A has a valid token, belongs to Tenant A
  User A lacks cross-tenant admin privileges

Action:
  User A sends DELETE /api/orders/O-200

Expected:
  API rejects per authorization contract
  Response contains no order data
  Order O-200 retains original state
  No inventory release occurs
  No OrderCancelled event is emitted
  Audit logs denial if policy requires

Evidence:
  HTTP response
  Database snapshot
  Inventory reservation lookup
  Event query by correlation ID
  Audit reference
~~~

This test case has one primary objective and related assertions. It links directly to requirement, risk, and condition.

### 8.2. Avoiding test cases without concrete expected results

"Verify API works properly" is not an expected result. State observable status, fields, state, counts, ordering, or invariants. If the expected result depends on an unconfirmed policy, record a blocker or open question instead of guessing.

## 9. Traceability matrix models

A Requirements Traceability Matrix (RTM) represents relationships between requirements and testing artifacts.

A minimal matrix may contain:
- Requirement ID.
- Risk ID.
- Condition ID.
- Test Case ID.
- Test level/type.
- Priority.
- Execution status.
- Evidence/defect reference.

### 9.1. Many-to-many matrix

| Requirement | Risk | Condition | Test case |
|---|---|---|---|
| REQ-ORD-014 | RSK-ORD-01 | COND-ORD-021 | TC-ORD-AUTH-008 |
| REQ-ORD-014 | RSK-ORD-02 | COND-ORD-022 | TC-ORD-STATE-004 |
| REQ-ORD-014 | RSK-ORD-03 | COND-ORD-023 | TC-ORD-IDEM-002 |
| REQ-PAY-009 | RSK-PAY-03 | COND-PAY-011 | TC-PAY-RETRY-006 |
| REQ-INV-006 | RSK-INV-02 | COND-INV-008 | TC-INV-RELEASE-003 |

A test case can link to multiple requirements if it genuinely verifies them. However, avoid linking a test to every indirectly related requirement just to inflate coverage metrics.

### 9.2. Two-dimensional grid matrix

You can place requirements on rows and test cases on columns:

| Requirement / Test | TC-01 | TC-02 | TC-03 | TC-04 |
|---|---:|---:|---:|---:|
| REQ-01 | X | X |  |  |
| REQ-02 |  | X | X |  |
| REQ-03 |  |  | X | X |
| REQ-04 |  |  |  |  |

The `X` symbol only indicates a link exists. This matrix does not prove tests ran or passed. Execution status and evidence must be added.

### 9.3. Condition-level traceability

Requirement-level mapping can hide gaps when one requirement holds multiple conditions. For instance, REQ-ORD-014 has six conditions, yet only one happy-path test is linked. The requirement shows `X`, while most behaviors remain untested.

Therefore, for complex or high-risk requirements, trace down to conditions and risks rather than stopping at Requirement ID.

## 10. Forward and backward traceability

### 10.1. Forward traceability

Tracks from requirements to tests:
- Which requirement produces which conditions?
- Which conditions have test cases?
- Which test cases have executed?
- What evidence confirms the outcome?

Forward tracing helps locate untested requirements.

### 10.2. Backward traceability

Tracks from tests back to requirements:
- What does this test case exist to prove?
- Does it have a valid requirement or risk?
- Does the test still match the current requirement version?
- Can the test be deleted or merged without losing coverage?

Backward tracing helps find unjustified tests, duplicate tests, or obsolete tests.

### 10.3. Orphan artifacts

| Orphan type | Meaning | How to handle |
|---|---|---|
| Requirement without condition | Not yet analyzed into testable parts | Decompose or document reason not to test |
| Condition without test | Uncovered aspect exists | Create test or record approved exception |
| Risk without test | Risk lacks verification control | Add condition/test or mitigation |
| Test without requirement/risk | Unclear objective or standalone technical test | Link properly or explain objective |
| Test without execution | No execution evidence | Plan execution |
| Execution without evidence | Outcome cannot be verified | Collect evidence or mark insufficient data |
| Defect without requirement/condition | Hard to assess impact | Link to violated rule |

Not every technical test must tie to a functional requirement. For example, an infrastructure smoke test can link to an operational requirement or reliability goal. What matters is that objective and scope are documented.

## 11. Measuring coverage with clear denominators

Coverage is the ratio of units in scope meeting a specific criterion. Before computing, define:
- Is the unit a requirement, condition, risk, test case, decision, state transition, or code element?
- Which set is in scope?
- What counts as covered?
- Which state counts: linked, designed, executed, or passed?
- Which exclusions are approved?

### 11.1. Requirement coverage

\[
Requirement\ Coverage =
\frac{\text{Requirements with at least one linked test}}
{\text{Total requirements in scope}}
\times 100\%
\]

This metric indicates whether requirements have linked tests. It does not prove all conditions were tested or that tests passed.

### 11.2. Test condition coverage

\[
Condition\ Coverage =
\frac{\text{Conditions with at least one test case}}
{\text{Total conditions in scope}}
\times 100\%
\]

Condition coverage is finer-grained than requirement coverage when a requirement contains multiple rules.

### 11.3. Risk coverage

You can compute the ratio of risks with designed tests:

\[
Risk\ Coverage =
\frac{\text{Risks with linked test cases}}
{\text{Total risks in scope}}
\times 100\%
\]

Report separately by risk level. A high aggregate percentage can mask critical risks that remain untested.

### 11.4. Execution coverage and pass coverage

Distinguish:
- Designed: test case exists.
- Executed: test has been run.
- Passed: test ran and met expected results.
- Failed: test ran and detected a deviation.
- Blocked: inconclusive due to environment or dependency.
- Not run: not yet executed.

Examples:

\[
Execution\ Coverage =
\frac{\text{Executed test cases}}
{\text{Planned test cases in scope}}
\times 100\%
\]

\[
Pass\ Rate =
\frac{\text{PASS test cases}}
{\text{Executed test cases with PASS or FAIL result}}
\times 100\%
\]

Do not include BLOCKED or NOT RUN in the pass rate denominator if reports define them separately. State calculation rules clearly so teams do not compare numbers with differing definitions.

## 12. Coverage is not synonymous with quality

A 100% figure can mislead if:
- Requirements are too vague.
- Conditions have not been decomposed.
- Tests only check the happy path.
- Expected results are weak.
- Tests do not run or are skipped.
- Disabled tests are still counted as linked.
- Severe risks lack tests.
- Fixtures cannot trigger the fault.
- Assertions ignore side effects.

Coverage is an indicator of scope, not sole proof of quality. Combine it with risk, test design quality, execution outcomes, defect history, and reviews.

### 12.1. Distinguishing coverage types

| Coverage | Measured unit | Question |
|---|---|---|
| Requirement coverage | Requirement | Are there tests for each requirement? |
| Condition coverage | Test condition | Do rules have tests? |
| Risk coverage | Risk | Have risks been verified? |
| Decision/branch coverage | Logical condition | Were decision branches exercised? |
| State transition coverage | Transition | Were necessary state transitions checked? |
| Data coverage | Data class/value | Were domains and boundaries exercised? |
| Code coverage | Statement/branch/path | Which code was executed? |
| API/contract coverage | Endpoint/operation/response | Which contracts were verified? |

Do not replace requirement coverage with code coverage. Code can execute every line while still failing to check the right business rules.

### 12.2. Weighted coverage

Metrics can be weighted by risk, provided formulas and purpose are clearly stated.

Example:
- Critical: weight 5.
- High: weight 3.
- Medium: weight 2.
- Low: weight 1.

\[
Weighted\ Coverage =
\frac{\sum \text{weight of covered risks}}
{\sum \text{weight of risks in scope}}
\times 100\%
\]

This metric helps view coverage by impact. It can still mask an untested critical risk, so always list missing critical risks separately.

## 13. Defining "covered" criteria

An existing link alone may not suffice to count as covered. Teams must define criteria per coverage type.

For example, a condition is considered covered only when:
- At least one test case has a matching objective.
- The test case has preconditions, inputs, and expected results.
- The test can run in a defined environment.
- The test is neither obsolete nor disabled.
- Evidence exists if reporting execution coverage.

Distinct statuses can be used:
- Not analyzed.
- Analyzed.
- Test designed.
- Ready for execution.
- Executed.
- Passed.
- Failed.
- Blocked.
- Waived/Accepted.
- Obsolete.

### 13.1. Linked does not mean passed

A matrix may show a requirement has a linked test while that test is failing. Reports must separate:
- Requirements with designed tests.
- Requirements executed.
- Requirements passing.
- Requirements with open defects.
- Requirements with approved waivers.

Do not use a single `Covered` column if it mixes multiple states.

### 13.2. Waivers and exclusions

A condition might not be tested in a release because:
- The feature is not enabled yet.
- A dependency is not ready.
- The risk is addressed by another control.
- The release scope excludes it.
- An explicit risk acceptance decision exists.

Record rationale, approver, effective date, scope, expiration, and review criteria. Never silently remove a condition from the denominator to inflate coverage.

## 14. Prioritizing coverage by risk

Not every requirement needs the same testing depth. When time is limited, prioritize based on consequence, likelihood, detectability, and exposure.

### 14.1. Priority matrix example

| Risk | Impact | Likelihood | Suggested priority | Testing focus |
|---|---|---|---|---|
| Cross-tenant access | Critical | Medium | Critical | Negative authorization, API, export, cache |
| Duplicate payment after retry | High | Medium | High | Idempotency, timeout, concurrency |
| Wrong sort on rarely used field | Medium | Low | Medium | Data fixture, sort boundary |
| Wrong secondary label display | Low | Medium | Low | UI assertion |

Final priority must follow team-approved risk assessments. The example above does not substitute for actual evaluation.

### 14.2. Test depth by risk

High risk may demand:
- Positive and negative tests.
- Boundary and decision tables.
- State transitions.
- Concurrency.
- Failure injection.
- Security testing.
- Integration or end-to-end evidence.
- Regression automation.

For low risk, a single test at the right level may suffice. Do not multiply test cases merely to raise counts.

### 14.3. Residual risk

After designing and running tests, uneliminated risk may still remain:
- Production-like environment could not be tested.
- Dependency sandbox does not fully reflect the provider.
- Certain concurrency cases are hard to reproduce.
- Tests are blocked.
- Data or load scope is insufficiently representative.

Record residual risk and acceptance/mitigation decisions. Passing tests do not equal zero risk.

## 15. End-to-end example: 30-minute order cancellation

Illustrative requirement:

**REQ-ORD-014:** A customer can cancel an order in PENDING or CONFIRMED state within 30 minutes of placement; the system releases the reservation and refunds captured amounts per payment policy.

Rules to confirm in the contract:
- Is the time window measured from `createdAt` or confirmation time?
- Is cancellation permitted at exactly 30 minutes?
- Which timezone and precision are used?
- Does CONFIRMED always have an associated payment?
- Is refund synchronous or asynchronous?
- If inventory release or refund times out, what state is retained?
- Are duplicate requests idempotent?

Do not lock down expected results for these points until the requirement owner confirms them.

### 15.1. Decomposing requirements

| ID | Rule/acceptance criterion |
|---|---|
| REQ-ORD-014-A | Only the owner may request cancellation |
| REQ-ORD-014-B | Only PENDING/CONFIRMED states can be cancelled |
| REQ-ORD-014-C | Cancellation within 30-minute window per confirmed time rule |
| REQ-ORD-014-D | Reservation is released exactly once |
| REQ-ORD-014-E | Captured funds are refunded per payment policy |
| REQ-ORD-014-F | Duplicate requests do not trigger duplicate compensation |

### 15.2. Identifying risks

| Risk ID | Failure scenario | Consequence |
|---|---|---|
| RSK-ORD-01 | Another user cancels order | Unauthorized cancellation |
| RSK-ORD-02 | Cancel shipped order | Broken operations and state |
| RSK-ORD-03 | Time boundary error | Wrongly allows or rejects |
| RSK-ORD-04 | Duplicate reservation release | Inaccurate inventory |
| RSK-ORD-05 | Duplicate refund | Multiple refunds issued |
| RSK-ORD-06 | Timeout after side effect | Unclear outcome, retry causes duplication |

### 15.3. Creating test conditions

| Condition ID | Content |
|---|---|
| COND-ORD-01 | Owner cancels eligible order |
| COND-ORD-02 | Non-owner is rejected |
| COND-ORD-03 | Order in disallowed state is rejected |
| COND-ORD-04 | Timestamp just before limit |
| COND-ORD-05 | Timestamp right at limit |
| COND-ORD-06 | Timestamp just after limit |
| COND-ORD-07 | Reservation released only once |
| COND-ORD-08 | Refund matches remaining refundable amount |
| COND-ORD-09 | Retry after timeout creates no duplicate refund |
| COND-ORD-10 | Final state reconciled after dependency failure |

### 15.4. Example traceability matrix

| Requirement | Risk | Condition | Test case |
|---|---|---|---|
| REQ-ORD-014-A | RSK-ORD-01 | COND-ORD-02 | TC-ORD-AUTH-008 |
| REQ-ORD-014-B | RSK-ORD-02 | COND-ORD-03 | TC-ORD-STATE-004 |
| REQ-ORD-014-C | RSK-ORD-03 | COND-ORD-04/05/06 | TC-ORD-TIME-011/012/013 |
| REQ-ORD-014-D | RSK-ORD-04 | COND-ORD-07 | TC-INV-RELEASE-003 |
| REQ-ORD-014-E | RSK-ORD-05 | COND-ORD-08 | TC-PAY-REFUND-006 |
| REQ-ORD-014-F | RSK-ORD-06 | COND-ORD-09/10 | TC-ORD-RETRY-014/015 |

### 15.5. Sample test case at time boundary

~~~text
Test Case ID: TC-ORD-TIME-012
Requirement: REQ-ORD-014-C
Risk: RSK-ORD-03
Condition: COND-ORD-05
Technique: Boundary Value Analysis

Preconditions:
  order belongs to caller
  status = PENDING
  createdAt fixed via test clock
  current time = createdAt + 30 minutes

Action:
  caller sends order cancellation request

Expected:
  allow/deny outcome matches approved boundary rule
  order state matches contract
  reservation and refund match allowed side effects
  response has proper status and error/success schema

Evidence:
  request/trace ID
  before/after order snapshot
  inventory reservation
  payment reference
  test clock value
~~~

This test case does not independently decide whether the 30-minute mark is inclusive. That must be confirmed in the acceptance criterion.

## 16. Managing many-to-many links

In practice:
- One requirement can have many conditions.
- One condition can be checked by many tests.
- One test can verify many conditions.
- One risk can relate to many requirements.
- One test execution can run many test cases in a suite.

Represent these relationships using IDs or queryable links rather than relying on text search in descriptions.

### 16.1. When should one test link to multiple requirements?

Only link multiple requirements when the test contains explicit assertions for each requirement. For instance, an end-to-end order placement test may verify order creation, inventory reservation, and event emission. However, if the test only asserts the order response, do not link it to inventory and event requirements.

### 16.2. When should test cases be split?

Split when:
- Expected results differ.
- Risk or priority differs significantly.
- Failures require independent diagnosis.
- Test setup becomes overly complex.
- One test failure obscures information about multiple rules.
- Conditions can run at different test levels.

You can keep an overarching scenario for an end-to-end flow while maintaining small focused tests per condition.

### 16.3. Avoiding links solely to inflate coverage

Links must reflect actual assertions. Do not link every test in a suite to every requirement in a module. Reviewers must be able to open a test and point to concrete evidence for each link.

## 17. Traceability with test suites and test automation

Test cases may be organized in suites, test files, or pipelines. Maintain stable mappings between Test Case IDs and implementations.

### 17.1. One test case can have multiple implementations

For example, an authorization condition can be tested at:
- Unit test for the policy function.
- API integration test for the endpoint.
- End-to-end test for the user flow.

These tests have different objectives. Record the test level so multiple implementations are not counted as multiple independent conditions.

### 17.2. IDs in code and test management

IDs can be attached via:
- Annotations/tags.
- Test names or metadata.
- Test management links.
- File mappings.
- CI report properties.

Example:
~~~java
@Tag("TC-ORD-AUTH-008")
@Tag("REQ-ORD-014-A")
@Test
void nonOwnerCannotCancelOrder() {
    // Arrange, Act, Assert
}
~~~

Do not rely solely on method names if names can change or collide. Keep stable IDs in metadata or test management systems.

### 17.3. Tracking skipped or disabled tests

Skipped tests still have links but lack execution evidence. Reports should display:
- Disabled/Skipped status.
- Reason.
- Decision maker.
- Review deadline.
- Remaining risk.
- Replacement test if any.

Never count disabled tests as executed or passed.

## 18. Managing execution and evidence

Traceability does not end when a test case is written. Each execution needs its own record.

### 18.1. Test execution record

A record can include:
- Run ID.
- Build/version.
- Environment.
- Test Case ID.
- Fixture/data version.
- Start/end time.
- Status.
- Actual result.
- Evidence reference.
- Defect ID if failed.
- Executing person or pipeline.

### 18.2. Sufficient evidence for re-verification

Evidence must suffice for others to verify the conclusion:
- Response or UI outcome.
- State snapshot.
- Event/queue record.
- Log/trace ID.
- Screenshot when UI is the object under test.
- Metric or performance measurement.
- Test data/fixture ID.

There is no need to store full logs or payloads if sensitive data is present. Store references and minimal data per retention policies.

### 18.3. Distinguishing FAIL and BLOCKED

- FAIL: test executed and actual differed from expected.
- BLOCKED: could not execute or conclude due to unavailable dependency, permission, environment, or data.
- NOT RUN: not yet executed.
- PASS: actual met expected.
- SKIPPED: deliberate decision not to run in this cycle.

Do not change BLOCKED to PASS merely because no defect was observed. Coverage reports must keep these statuses separate.

## 19. Impact analysis when requirements change

When requirements change, traceability helps identify tests, fixtures, automation, and evidence requiring review.

### 19.1. Requirement content changes

For example, the cancellation deadline changes from 30 to 45 minutes. Trace:
- Time acceptance criterion.
- Boundary error risk.
- Test conditions before/at/after 30 minutes.
- Test data and fake clock.
- Test automation.
- API documentation or UI messages.
- Open defects or waivers.

Do not merely replace literal 30 with 45 in tests. Examine related rules and expected side effects.

### 19.2. Risk changes

If impact severity rises, you may need to:
- Add negative tests.
- Add concurrency/failure tests.
- Raise priority.
- Re-run tests in integration or staging.
- Add evidence or reviews.

If risk decreases, record rationale and approver; do not delete important tests simply because the current release had no incidents.

### 19.3. Implementation changes

A refactor may not change requirements yet alter:
- Module or service owning the logic.
- API route.
- Database schema.
- Event contract.
- Cache key.
- Appropriate test level.

Use component/dependency mapping to supplement impact analysis alongside requirement traceability.

### 19.4. Baselines and versions

Maintain versions or baselines for:
- Requirements.
- Risk assessments.
- Test conditions.
- Test cases.
- Test suites.
- Builds and environments.

When reporting coverage, specify which baseline the coverage reflects. If requirements changed between runs, do not merge results without noting versions.

## 20. Coverage for non-functional requirements

Non-functional requirements also need conditions, risks, and test cases.

| Category | Sample requirement | Suggested condition/test |
|---|---|---|
| Performance | P95 response time below threshold | Representative load, percentile, warm/cold cache |
| Security | Only owner accesses resource | Allow/deny, tenant, object-level |
| Reliability | Job recovers after restart | Failure injection, checkpoint, retry |
| Availability | Service meets SLA | Health, failover, recovery window |
| Usability | Form completable via keyboard | Keyboard navigation, focus, validation |
| Accessibility | Content usable with screen reader | Semantic structure, labels, announcements |
| Compatibility | Supports specified browsers | Browser/OS/version matrix |
| Data integrity | No lost or duplicate transactions | Constraints, retry, reconciliation |
| Privacy | No data leaked in logs | Redaction, trace, audit review |

### 20.1. Performance test coverage

Specify workload, data, concurrency, duration, percentile, error rate, resource limits, and environment. A generic "load test" does not automatically cover every performance requirement.

### 20.2. Security test coverage

Link policy, threat/risk, attack surface, test condition, and evidence. Do not attach a single generic penetration test to every security requirement.

### 20.3. Reliability test coverage

Link failure mode, recovery behavior, invariant, and expected final state. Restart or retry tests must pinpoint the failure point and side effects already executed.

## 21. Coverage by decision, state, and data domain

Requirement traceability should reflect the test design technique used, especially when a requirement involves multiple logical conditions or data domains.

### 21.1. Decision coverage

If a decision depends on owner, state, and deadline, construct a combination table to ensure important branches are tested. Attach each row/rule to conditions and test case IDs.

### 21.2. State transition coverage

For state machines, trace:
- Initial state.
- Event/command.
- Guard.
- Valid transitions.
- Forbidden transitions.
- Target state.
- Side effects.

Do not simply link a test to "order can be cancelled". Specify transitions `PENDING → CANCELLED`, `CONFIRMED → CANCELLED`, and invalid transitions.

### 21.3. Data domain coverage

For fields with value domains, record:
- Equivalence partitions.
- Boundaries.
- Null/missing/empty.
- Formats.
- Combinations.
- Test data IDs.

A requirement may be linked yet tested with only one typical value. Condition-level tracing reveals untested domains.

## 22. Controlling link changes and RTM integrity

The traceability matrix itself is data requiring management. Wrong links, duplicate IDs, or stale mappings can make coverage reports untrustworthy.

Checks needed:
- Requirement ID exists and matches version.
- Risk ID exists.
- Condition ID has a valid parent.
- Test Case ID is unique.
- Links do not point to obsolete artifacts unless superseded.
- Test execution belongs to the right test version.
- Defects link to violated conditions or requirements.
- Exclusions have approval and expiration.
- No unaccepted orphans exist outside approved lists.

### 22.1. ID changes

If IDs change, maintain aliases or migration mappings so execution and defect histories do not lose links. Never reuse an old ID for a different requirement.

### 22.2. Versioning test cases

When making meaningful changes to inputs, expected results, or preconditions, manage versions or revisions. Past executions must point to the revision run, not automatically serve as evidence for a new revision.

### 22.3. Automated consistency checks

Scripts or data-management tests can detect:
- Duplicate IDs.
- Missing links.
- Tests without requirements/risks.
- Requirements without conditions.
- Conditions without tests.
- Disabled tests still counted in coverage.
- Missing evidence for completed executions.

RTM data checks do not replace link content reviews. Scripts can confirm an ID exists, not whether the test truly proves the requirement.

## 23. Coverage reporting for release decisions

Reports should display scope, link quality, execution status, and remaining risks.

### 23.1. Metrics to report separately

- Requirement coverage.
- Condition coverage.
- Risk coverage by severity.
- Test execution coverage.
- Pass/fail/blocked/not-run counts.
- Defects by severity and requirement.
- Untested critical conditions.
- Active waivers/exclusions.
- Coverage by component, release, or test level.

### 23.2. Report example

Suppose a release has:
- 40 requirements in scope.
- 36 requirements with linked tests.
- 52 conditions in scope.
- 45 conditions with test cases.
- 20 risks, of which 5 are critical/high.
- 18 risks with test cases.
- 80 planned test cases.
- 72 executed: 65 pass, 5 fail, 2 blocked.

You can report:

| Metric | Result | Interpretation |
|---|---:|---|
| Requirement coverage | 90% | 36/40 have linked tests |
| Condition coverage | 86.5% | 45/52 have tests |
| Risk coverage | 90% | 18/20 have tests |
| Execution coverage | 90% | 72/80 executed |
| Pass rate | 92.9% | 65/70 pass/fail results |
| Blocked | 2 | Needs handling before final decision |

Here Pass rate uses the 70 tests with PASS or FAIL outcomes; the 2 BLOCKED tests are excluded from the denominator. The report must publish this calculation rule.

A release cannot be declared safe from percentages alone. Inspect the 4 untested requirements, 7 uncovered conditions, missing risks, 5 failed tests, and 2 blocked tests.

### 23.3. Presenting gaps by risk

A gap table is more useful than an aggregate number:

| Gap | Risk | Level | Status | Decision needed |
|---|---|---|---|---|
| COND-SEC-014 lacks test | Cross-tenant access | Critical | Open | Add test before release |
| COND-PAY-008 blocked | Refund timeout | High | Blocked | Restore sandbox/provider |
| COND-UI-021 untested | Wrong secondary label | Low | Open | Assess deferral |
| REQ-OPS-004 waived | Metric dashboard | Medium | Approved until date X | Review before next release |

### 23.4. Exit criteria

Release criteria may specify:
- All critical requirements have passing tests.
- No unresolved blocker/critical defects remain.
- Remaining high risks have approved acceptance decisions.
- Blocked tests have alternatives or explicit acceptance.
- Evidence and baselines are archived.
- Coverage meets agreed thresholds.

Thresholds and approval authority must be set by the organization rather than applying a universal ratio to every project.

## 24. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Linking Test Case ID only to Requirement ID | Misses conditions and risks | Trace down to condition/risk |
| Linking one test to all requirements | Inflated coverage | Link only when specific assertions exist |
| Treating linked as passed | Misreported status | Separate designed, executed, passed |
| Computing coverage without stating denominator | Uncomparable numbers | Publish scope and denominator |
| Measuring only requirement coverage | Misses inner conditions | Also measure condition/risk coverage |
| Using code coverage as requirement coverage | Fails to prove business logic | Report each type separately |
| Lacking backward traceability | Obsolete tests linger | Check for orphan tests |
| Not updating when requirements change | Tests check outdated rules | Change impact analysis |
| Not storing versions | Old runs misattributed to new tests | Version artifacts |
| Dropping blocked tests from reports | Hides gaps | Display blocked separately |
| Removing requirements from scope unapproved | Artificial coverage boost | Record waivers/exclusions |
| Testing only the happy path | Misses major risks | Risk-based negative/boundary/state tests |
| Not keeping evidence | Results unverifiable | Save execution records and references |
| Using manual matrices only | Links quickly go stale | Periodic consistency checks |
| Counting multiple implementations as multiple conditions | Misunderstood coverage | Distinguish conditions from test levels |

## 25. Process for building a traceability matrix

1. Define requirement baseline and release scope.
2. Check that requirements are clear and testable.
3. Decompose requirements into rules and acceptance criteria.
4. Assess risks per rule or rule group.
5. Create test conditions from requirements and risks.
6. Select suitable test design techniques.
7. Write test cases with inputs, preconditions, steps, and expected results.
8. Attach Requirement ID, Risk ID, and Condition ID.
9. Link fixtures, automation, and test levels.
10. Review forward and backward traces.
11. Define coverage scope, denominator, and covered criteria.
12. Execute, save evidence, and update status.
13. Analyze gaps, defects, and residual risks.
14. Update mappings when requirements, risks, or tests change.

### 25.1. Reviewing links

For each link, reviewers should ask:
- Does the test genuinely verify the requirement?
- Which assertion proves it?
- Are important conditions still lacking tests?
- Does the test have a corresponding risk?
- Can it execute and capture evidence?
- Are expected results based on approved requirements?

### 25.2. Maintaining the matrix across the lifecycle

Update mappings when:
- Requirements are added, modified, or removed.
- Risk severity changes.
- Test cases are added, split, merged, or retired.
- Test automation changes ID or structure.
- Defects reveal missing conditions.
- Release scope or acceptance criteria change.

Do not wait until the end of the project to reconstruct an RTM from memory. Traceability should be updated alongside artifact changes.

## 26. Sample traceability data structure

Mappings can live in a test management tool, spreadsheet, or requirement system. Minimal structure:

~~~text
Requirement:
  id: REQ-ORD-014
  version: 3
  statement: Customer may cancel eligible order within approved time window

Risk:
  id: RSK-ORD-03
  impact: HIGH
  likelihood: MEDIUM
  description: Incorrect time boundary permits or rejects cancellation

Condition:
  id: COND-ORD-05
  requirementIds:
    - REQ-ORD-014
  riskIds:
    - RSK-ORD-03
  technique: BOUNDARY_VALUE_ANALYSIS

TestCase:
  id: TC-ORD-TIME-012
  conditionIds:
    - COND-ORD-05
  priority: HIGH
  testLevel: API
  automation: AUTOMATED
  expected: Decision follows approved boundary rule

Execution:
  runId: RUN-2026-041
  testCaseId: TC-ORD-TIME-012
  testRevision: 2
  build: BUILD-245
  status: PASS
  evidence:
    - response-reference
    - state-snapshot-reference
~~~

This example illustrates the relationships. Actual field names depend on project tooling and schemas. Do not store secrets or sensitive payloads in mappings.

## 27. Roles in traceability management

Responsibilities can be divided as follows:

| Role | Responsibility |
|---|---|
| Product/business owner | Clarifies requirements and approves rules |
| Business analyst | Decomposes rules, acceptance criteria, and IDs |
| Risk owner | Assesses impact, likelihood, and residual risk |
| Test analyst | Creates conditions, techniques, and test cases |
| Developer | Clarifies implementation behavior and unit-level evidence |
| Automation engineer | Links test cases to implementations/pipelines |
| Test lead | Reviews coverage, gaps, and reports |
| Release owner | Decides based on exit criteria and approved risks |

One person may fill multiple roles in small teams. What matters is clear accountability for approving risks and accepting waivers.

## 28. Coverage and traceability review checklist

**Requirement**
- Does the requirement have a stable ID and version?
- Is the content testable?
- Have rules, acceptance criteria, and exceptions been separated?
- Have ambiguities been confirmed?

**Risk**
- Does the risk describe the scenario and consequence?
- Do impact/likelihood and priority have rationale?
- Do critical/high risks have conditions and tests?
- Does residual risk have an owner and decision?

**Condition and test case**
- Does every condition have expected behavior?
- Does the test technique match condition structure?
- Does the test clearly state preconditions, inputs, steps, and expected results?
- Do assertions prove the requirement link?
- Does the test check negative paths, boundaries, and side effects where needed?

**Traceability**
- Are forward and backward traces available?
- Do requirement/risk/condition/test IDs link to the right versions?
- Have orphan artifacts been reviewed?
- Are disabled, blocked, and waived tests distinguished?
- Do requirement changes trigger impact analysis?

**Coverage and execution**
- Are coverage scope and denominator published?
- Are requirement, condition, and risk coverage separated?
- Are designed, executed, passed, failed, blocked, and not run distinguished?
- Is evidence tied to run, build, and test revision?
- Are critical gaps displayed separately?
- Do exit criteria have owners and approvals?

**Maintenance**
- Are mappings updated alongside changes?
- Are IDs protected from reuse?
- Are checks in place for broken or duplicate links?
- Do evidence and sensitive data comply with retention policies?

## 29. Conclusion

Linking requirements, risks, test conditions, and test cases helps the team know what each test exists to prove, what has been verified, and which gaps remain. Traceability should flow from requirement through rule, risk, and condition to test case, fixture, execution, and evidence, while supporting backward tracing from tests to requirements to detect unjustified tests.

Coverage is meaningful only when measured units, scope, denominators, and covered criteria are clearly defined. Separate requirement coverage, condition coverage, risk coverage, execution coverage, and pass rate; never use an aggregate percentage to conceal severe risks or blocked tests. When the matrix is version-maintained, links rest on concrete assertions, and evidence is stored per run, the team can assess testing scope, analyze change impact, and make release decisions grounded in verifiable data.
