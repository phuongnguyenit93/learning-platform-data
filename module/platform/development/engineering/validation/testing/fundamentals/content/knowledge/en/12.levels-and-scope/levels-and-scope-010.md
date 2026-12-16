# Combining Levels to Provide Complementary Evidence for the Same Requirement

> **Chapter: Levels and Scope** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> An important requirement often carries multiple risks located across different parts of the system. Unit tests can verify a calculation; integration tests can catch data-exchange defects; system tests can verify cross-application flows; acceptance tests can confirm users accomplish their tasks. No single level proves every aspect on its own. This lesson teaches how to **decompose a requirement into verifiable claims, choose the right level for each risk, and combine results into a coherent picture of evidence**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a single requirement may need evidence from multiple test levels.
2. Distinguish **complementary evidence** from repeating the same test across levels without adding value.
3. Decompose requirements into rules, conditions, interactions, postconditions, and usage goals.
4. Build traceability matrices linking requirements, risks, test levels, test cases, test data, and evidence.
5. Select unit/component, component integration, system integration, system, and acceptance testing based on where risks reside.
6. Design cross-level test examples for a business requirement involving states, data, and dependencies.
7. Summarize pass/fail/blocked outcomes and limitations to support handover decisions.

## 2. Why Does One Requirement Need Evidence at Multiple Levels?

Consider a hypothetical requirement:

> **REQ-STOCK-01:** When a buyer confirms an order, the system must confirm the order only if sufficient item quantity can be reserved. Checking and reserving must ensure two concurrent requests do not collectively claim more than the remaining quantity. If stock is insufficient, the order must not be confirmed and the buyer receives appropriate information.

This requirement contains multiple claims:

- Requested quantity must be validated properly.
- Reservation rules must execute against inventory data.
- Two concurrent requests must not read stale state and over-reserve stock.
- When reservation fails, order state must remain consistent.
- UI and notifications must reflect accurate outcomes.
- Buyers need to understand why the requested quantity could not be ordered.

A unit test for the quantity comparison function proves comparison logic on certain inputs. Yet it does not prove database transactions prevent contention, nor that Order Service reads Inventory Service responses properly or that the UI displays right messages.

Therefore, treat each level as an **evidence source for a slice of the requirement**. Combining sources boosts confidence when they inspect distinct boundaries and risks.

### 2.1. Complementary Evidence Differs from Repetition

Suppose the same "insufficient stock" scenario is tested across four levels:

| Level | Question to Answer | Complementary Evidence |
| --- | --- | --- |
| Unit | Does the decision function reject when requested quantity exceeds available quantity? | Correctness of logic at boundary values |
| Component integration | Does Inventory Service read and update stock accurately and safely when transactions fail? | Data states and transaction outcomes |
| System | Does Order Service handle out-of-stock responses properly, avoid confirming the order, and avoid charging? | Cross-component state across the application |
| Acceptance | Does the buyer understand the outcome and know how to pick another quantity or proceed? | Task completion, messaging, and user feedback |

If all four tests only check the same return value of the same function, they overlap without increasing evidence. If each test targets a risk at a different boundary, they complement one another.

**Principle:** do not choose a level merely because its name appears in a process. Start from **what needs proving**, locate where defects can arise, and pick the observation method capable of detecting them.

## 3. Decomposing Requirements Before Selecting Levels

Before writing tests, split large requirements into smaller, checkable claims. Decomposition is not about producing huge test counts; it helps surface distinct facets of the same behavior.

REQ-STOCK-01 can be decomposed as follows:

| Claim ID | Claim That Must Hold | Verification Question |
| --- | --- | --- |
| C-01 | Requested quantity must be a positive integer within allowed bounds | How are zero, negative, decimal, or out-of-bounds values handled? |
| C-02 | Do not reserve more than sellable quantity | What happens when request is below, equal to, or above available stock? |
| C-03 | Reservation must remain consistent under concurrent access | Can two concurrent requests vying for the remaining stock both succeed? |
| C-04 | Order is confirmed only after reservation succeeds | If reservation fails or times out, what is the order state? |
| C-05 | Repeated actions do not create duplicate reservations/orders outside policy | Does retrying the same request create extra side effects? |
| C-06 | Buyer sees an appropriate outcome | Does the UI display accurate quantities and next steps? |

These claims represent a requirements analysis approach for planning. If the source requirement has not yet defined quantity bounds, retry policy, or timeout handling, clarify those before locking official expected results.

### 3.1. Identifying Risks per Claim

One claim can involve multiple defect types:

- **Logic:** wrong comparison operator, confusing requested quantity with available quantity.
- **Data:** reading stock from stale cache or updating the wrong warehouse/variant.
- **Integration:** Order Service misinterpreting response codes from Inventory Service.
- **State:** order transitioning to CONFIRMED before reservation finishes.
- **Concurrency:** two requests simultaneously reserving the same stock.
- **Retries and timeouts:** resent requests creating duplicate orders or duplicate holds.
- **Experience:** messages failing to explain why items cannot be ordered.

Not every risk needs a test at every level. For instance, a message display bug may need system/UI and acceptance tests, without unit tests for every wording string if copy is config-driven. Conversely, a calculation bug can be caught quickly in unit tests and verified further at the API to ensure accurate data passing.

## 4. Choosing Levels Based on Where Risks May Arise

### 4.1. Unit / Component Testing

**Target:** small logic or a component isolated within a chosen boundary.

**Use when needing evidence of:**

- Calculation rules, conditions, branching, and boundary values.
- Handling malformed data or invalid states.
- State transition functions and local invariants.
- Component-scoped retry/idempotency logic if isolatable.

**Example with REQ-STOCK-01:** the reservation eligibility function is tested with requested quantities below, equal to, and above available quantity.

Unit tests should be fast with deterministic data and clear oracles. They do not prove real transactions, database locks, caches, queues, or multi-instance behavior if those parts are absent from the test.

### 4.2. Component Integration Testing

**Target:** interactions between components/services inside the application or system under test.

**Use when needing evidence of:**

- Contracts, data types, and mapping between components.
- Transactions, commits/rollbacks, and data updates.
- Returned states when dependent components succeed or fail.
- Error handling, timeouts, retries, and internal events.

**Example:** Order Service sends a stock reservation request to Inventory Service. Tests check accurate product/variant ID, quantity, and return value; when reservation fails, no confirmed order state is created.

If Inventory Service is completely mocked, the test only proves Order Service handles simulated responses properly. To verify actual stock reservation mechanics, test against the real component and data store in a controlled environment.

### 4.3. System Integration Testing

**Target:** communication between the system under test and external systems/services or an independent system.

**Use when needing evidence of:**

- API or event contracts with partner systems.
- Authentication, certificates, permissions, rate limits, and versions.
- Callbacks, webhooks, duplicate or out-of-order messages.
- Timeouts, retries, network disruptions, and communication recovery.

**Example:** the retail system sends reservation requests to a warehouse service operated by another unit, or receives stock updates from a warehouse management system. Verify contracts and behavior when the external service is slow or unavailable.

### 4.4. System Testing

**Target:** the complete system or a defined subsystem, from public entry points to observable outcomes.

**Use when needing evidence of:**

- Business flows spanning multiple components.
- Consistency across UI, API, and persisted data.
- Final states, side effects, and error handling.
- In-scope non-functional requirements such as performance, security, or resilience.

**Example:** a buyer adds items, confirms order, system reserves stock, creates order, and shows status. Tests verify that when stock is insufficient, the order is not confirmed and no unauthorized payment occurs.

### 4.5. Acceptance Testing

**Target:** the solution in its intended usage context, checked against needs and acceptance criteria.

**Use when needing evidence of:**

- Can users complete real tasks?
- Do outcomes match business goals and policies?
- Are messages, workarounds, and limits clear?
- Do users/business accept the delivered scope?

**Example:** sales staff or representative buyers perform an ordering task with quantity exceeding available stock. They must receive accurate results and know how to adjust quantity or pick alternatives.

Acceptance testing can use manual or automated scenarios depending on goals; UAT is not just a demo. Users do not need to inspect internal transactions or database locks, yet need to confirm tasks and outcomes make sense to them.

## 5. Evidence Matrix for One Requirement

A matrix avoids two extremes: having only one low-level test for an entire requirement, or repeating the exact same test at every level without adding new evidence.

| Claim | Risk | Priority Levels | Example Test IDs | Oracle / Evidence |
| --- | --- | --- | --- | --- |
| C-01: valid quantity | Negative, 0, mistyped, or over limit | Unit/API | UT-STOCK-01, API-STOCK-01 | Validation result and error code per contract |
| C-02: never exceed stock | Wrong comparison or computed quantity | Unit + component integration | UT-STOCK-02, IT-STOCK-02 | Decision function and post-transaction stock data |
| C-03: safe under concurrency | Race condition | Component integration/system | IT-STOCK-03, SYS-STOCK-03 | Total reserved never exceeds available; successful request count |
| C-04: confirm only after hold | Wrong state sequence | Component integration + system | IT-ORDER-04, SYS-ORDER-04 | Order status, hold status, and payment transaction |
| C-05: retry causes no duplicates | Wrong idempotency | Unit + system integration | UT-IDEM-05, SIT-STOCK-05 | Single logical transaction, consistent state after retry/callback |
| C-06: buyer understands outcome | Wrong message or missing guidance | System + acceptance | SYS-UI-06, AT-ORDER-06 | Displayed content and task completion ability |

Test IDs are illustrative. Real projects must use active ID conventions and traceability tools.

### 5.1. One Claim Can Have Multiple Tests at the Same Level

For instance, C-02 needs unit tests for three cases:

- Requested less than available.
- Requested equal to available.
- Requested greater than available.

Then an integration test can verify available stock updates accurately after a reservation. These are multiple tests at one level checking different data/aspects.

### 5.2. One Test Can Support Multiple Claims

A system test placing an order with duplicate callbacks can simultaneously supply evidence for:

- No duplicate order created.
- No duplicate payment confirmed.
- UI ultimately shows one order with appropriate status.

However, when reporting coverage, do not attach that test to multiple claims if it observes only part of the outcome. Document explicitly **which assertion** supports **which claim** and what remains unproven.

## 6. Cross-Level Example: Reserving Stock Before Order Confirmation

Suppose sellable inventory of product P is 5 units. Two buyers simultaneously order 4 units each. The requirement mandates total confirmed quantity must not exceed 5.

### 6.1. Scenario and Agreed Outcomes

| Element | Hypothetical Value |
| --- | --- |
| Product ID | P-100 |
| Initial sellable stock | 5 |
| Request A | Reserve 4 |
| Request B | Reserve 4 |
| Total requested quantity | 8 |
| Business invariant | Total reserved/committed quantity never exceeds 5 |

If both requests run sequentially, the first reserves 4; the second sees only 1 left and is rejected. If they run concurrently and both read stock 5 before writing, an unsafe implementation might let both succeed. That outcome violates the invariant.

### 6.2. Evidence at Unit Level

Unit tests verify the simple rule of the decision function:

```python
# stock_rules.py
def can_reserve(available: int, requested: int) -> bool:
    if available < 0 or requested <= 0:
        raise ValueError("Invalid quantity")
    return requested <= available
```

```python
# test_stock_rules.py
import pytest
from stock_rules import can_reserve


@pytest.mark.parametrize(
    ("available", "requested", "expected"),
    [
        (5, 4, True),
        (5, 5, True),
        (5, 6, False),
        (0, 1, False),
    ],
)
def test_reservation_quantity_boundary(available, requested, expected):
    assert can_reserve(available, requested) is expected


def test_zero_requested_quantity_is_rejected():
    with pytest.raises(ValueError):
        can_reserve(5, 0)
```

**Evidence obtained:** the function returns accurate results for tested values under assumed rules.

**Not yet proven:** real stock data updates safely; two concurrent requests cannot over-reserve; orders confirm only after reservation succeeds. Unit tests do not exercise transactions or concurrent requests.

### 6.3. Evidence at Component Integration Level

Testing Inventory Service together with its data store in an integration environment:

1. Seed available stock of P-100 as 5.
2. Send request to reserve 4.
3. Read back reservation state and available quantity via allowed interface/contract.
4. Confirm reserved increased by 4 and available decreased per rules.
5. Send request to reserve 2 more.
6. Confirm second request is rejected and data has no partial update state.

**Evidence obtained:** component coordinates properly with persistence and transactions in the executed scenario.

**Not yet proven:** concurrent contention across multiple workers/instances, or behavior of the full ordering system.

### 6.4. Evidence at System Integration Level

Suppose Inventory Service belongs to a separate warehouse system accessed over API:

- Verify requests carry accurate product ID, warehouse ID, and quantity.
- Verify authentication/authorization and contract version.
- Verify responses on in-stock, out-of-stock, timeouts, and rate limits.
- Verify retried requests carry idempotency keys per contract.
- Verify status-update events or callbacks can be received repeatedly.

**Evidence obtained:** both systems communicate per contract under tested conditions.

**Not yet proven:** full UI and purchasing business flow, or unsimulated production scenarios.

### 6.5. Evidence at System Level

Running the full purchasing flow:

1. Buyers A and B open the product page while the system displays 5 units left.
2. Both create orders requesting 4 units.
3. Both confirmation requests are sent nearly simultaneously.
4. Inspect order status, remaining stock, reserved quantity, payment transactions, and notifications.

Expected result per hypothetical requirement:

- At most one request is confirmed when only 5 units exist and both ask for 4.
- Total reserved/committed quantity never exceeds 5.
- Failed request leaves no CONFIRMED order or policy-violating payment impact.
- Buyer's UI receives appropriate status and next-step guidance.

**Evidence obtained:** cross-system behavior under defined environment, data, and execution schedule.

### 6.6. Evidence at Acceptance Level

Representative users execute the task:

> "You want to buy 4 units of product P-100. While confirming, another buyer also orders. Complete the purchase if stock suffices; otherwise, follow the on-screen instructions."

Observe:

- Does the user understand why quantity is no longer available?
- Can they reduce quantity or choose an alternative?
- Are they misled into thinking the order confirmed when it actually failed?
- Is payment/order status information clear?

Acceptance tests add evidence regarding workflow and information suitability. They do not replace technical concurrency tests; one user executing one task cannot prove invariants under simultaneous requests.

## 7. Do Not Just Increase Volume: Choose Distinct Assertions per Level

For levels to complement each other, pose **distinct questions and oracles**:

| Level | Typical Assertion | Must Not Conclude |
| --- | --- | --- |
| Unit | Function rejects `requested` greater than `available` | Database is free of race conditions |
| Component integration | Post-transaction, stock and reservation data remain consistent | External API and UI work properly |
| System integration | Contract with warehouse service and retries/callbacks work | Users understand business outcome |
| System | Order, stock, payment, and UI stay consistent across full flow | Every user accepts the workflow |
| Acceptance | Users complete tasks and understand status | Internal locking/transactions are definitely bug-free |

If the exact same assertion "API returns 409" is copied into unit, integration, and system tests without checking further postconditions, tests create an illusion of high coverage while missing defects. Each test should have its own rationale and target risk.

## 8. Combining Levels in a Test Strategy

### 8.1. From Risk to Test Level

A practical selection approach:

1. Identify risks and consequences if they materialize.
2. Locate where defects can arise: logic, contracts, data, config, concurrency, user workflows.
3. Choose the level that yields the most direct evidence.
4. Check whether any boundary remains untested.
5. Add another level when it checks a new risk or postcondition.
6. Document limitations of test doubles, sandboxes, and environments.

Examples:

| Risk | Primary Level | Additional Level | Rationale |
| --- | --- | --- | --- |
| Wrong inventory comparison operator | Unit | API/service | Unit catches logic bug; API checks input/output data |
| Inventory Service updates stock wrongly | Component integration | System | Needs real persistence; system verifies impact on orders |
| Warehouse service times out | System integration | System | Tests error contract and purchasing flow reaction |
| Two requests reserve simultaneously | Component integration/system | Unit for helper logic | Needs real concurrency or controlled simulation |
| Buyer misreads status | System/acceptance | — | Needs content and user task evaluation |

### 8.2. Not Every Requirement Must Have Tests at Every Level

A pure message-display requirement may need only system/UI and acceptance tests if risk fits. A tax calculation function may need many unit tests plus integration tests verifying tax data passing, without needing an E2E test for every value.

Choose levels based on:

- Defect severity and likelihood.
- Complexity and count of involved boundaries.
- Reproducibility and observability of faults at lower levels.
- Data, environment, and maintenance costs.
- Confidence needed prior to release.

Do not apply rules like "every requirement must have exactly five tests" or "every test must appear at all levels." Volume is not an independent goal.

## 9. Traceability Matrix and Evidence Synthesis

A useful matrix connects:

**Requirement → Claim → Risk → Test level → Test case → Test run → Evidence → Defect/decision.**

Example:

| Requirement | Claim / Risk | Test | Level | Run/Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-STOCK-01 | C-02: never over-reserve | UT-STOCK-02 | Unit | Run U-104, parameterized output | Pass |
| REQ-STOCK-01 | C-02: stock data consistent | IT-STOCK-02 | Component integration | Run I-031, before/after records | Pass |
| REQ-STOCK-01 | C-03: no race condition | IT-STOCK-03 | Component integration | Run I-032, two concurrent requests | Fail |
| REQ-STOCK-01 | C-04: order unconfirmed on failed hold | SYS-ORDER-04 | System | Not run due to blocking flow defect | Blocked |
| REQ-STOCK-01 | C-06: clear message | AT-ORDER-06 | Acceptance | Pilot not yet scheduled | Not run |

Statuses in the table are illustrative examples, not real test results. They demonstrate why everything must not be collapsed into a single "requirement pass" label. Even with passing unit tests, a failing integration test on concurrency risk leaves the requirement with insufficient evidence.

### 9.1. Reading the Matrix to Decide Next Steps

- **Unit passes, integration fails:** isolated logic may be right, yet contracts, transactions, or persistence have issues. Investigate component boundaries first.
- **Integration passes, system fails:** individual components coordinate in isolation, yet whole-system flow may fail due to configs, ordering, UI, data, or state transitions.
- **System passes, acceptance fails:** product may satisfy technical specs yet mismatch how users do their work; review workflows, messaging, or requirements.
- **Acceptance passes, security test fails:** users completing tasks cannot offset a security breach; handle via specialist gate.
- **Test blocked:** insufficient evidence to conclude; state cause, owner, and impact.

### 9.2. Avoiding Misleading Coverage Reports

Do not claim "REQ-STOCK-01 is 100% tested" if:

- Only unit tests exist for the quantity checker.
- Transactions or concurrent requests are untested.
- The Order–Inventory flow is untested.
- Order and payment states upon reservation failure are unverified.
- Acceptance evidence is missing when usage goals are in scope.

Instead, report by claim and evidence type: "Quantity logic has unit tests at boundaries; persistence was tested in component integration; concurrency test is failing; system and acceptance are incomplete." This phrasing helps decision-makers see exactly what is proven.

## 10. Coordinating Data, Environments, and Observability Across Levels

A cross-level suite needs consistent data without necessarily using the exact same fixture at every level:

| Level | Typical Data/Environment | What to Control |
| --- | --- | --- |
| Unit | Direct values, mock objects, fixed clocks | Small, deterministic, independent data |
| Component integration | Real DB/containers/services or isolated test env | Seed/reset, transactions, schemas, permissions |
| System integration | Sandboxes or external service test endpoints | Credentials, contracts, rate limits, callbacks, partner data |
| System | Integrated environment with near-real configs | Builds, feature flags, data flow, logs, final states |
| Acceptance | Environment and data representing user tasks | Permissions, clarity, safe data, participants |

### 10.1. Use the Same Logical Data, Prepared Appropriately per Level

For example, "initial stock is 5, two requests order 4" can be expressed differently:

- Unit: pass `available=5`, `requested=4` into the function.
- Component integration: seed product P-100 with stock 5 in test DB.
- System integration: set stock 5 in sandbox warehouse system and send contract requests.
- System: prepare two accounts and two shopping sessions ordering 4 simultaneously.
- Acceptance: users execute purchasing tasks in a stock-contention scenario.

Do not share one single test DB across parallel suites if data resets can corrupt other tests. Use namespaces, dedicated fixtures, transaction rollbacks, or run-scoped data.

### 10.2. Observing Postconditions

To prove no over-reservation, checking only an "out of stock" banner is insufficient. Define reliable observation points:

- Reservation records.
- Available/committed quantities per inventory rules.
- Order status.
- Payment transaction status.
- Emitted events or callbacks.
- Information displayed to buyers.

Logs and traces need correlation IDs or equivalent identifiers to link requests across services. Never record unnecessary secrets or sensitive data in evidence.

## 11. Regression: Re-Selecting Levels After Changes

When fixing a defect in Inventory Service, rerunning the entire product suite is not always needed. Yet running only a new unit test may also fall short.

Impact analysis workflow:

1. Identify changed components, APIs, schemas, states, and requirements.
2. Locate the test that caught the defect and tests protecting the same claim.
3. Run low-level tests to verify fix logic.
4. Run integration tests for affected boundaries.
5. Run system/acceptance tests for key flows if the change impacts user outcomes.
6. Add root-cause tests so the defect does not recur.
7. Document unrun levels and residual risks.

For example, fixing transactions to prevent duplicate reservations:

- Unit: verify reservation-outcome classification logic.
- Component integration: run two concurrent requests against test DB.
- System: verify orders do not exceed stock and UI/API states stay consistent.
- Acceptance: verify buyers get clear guidance when out of stock.

Regression scope depends on impact. No need to repeat unrelated tests, yet never skip a level capable of catching new side effects.

## 12. Organizing Execution in Pipelines

A pipeline can group tests by speed and dependencies:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Static checks + Unit tests"]
    B --> C{"Pass?"}
    C -->|"No"| X["Fast feedback to developer"]
    C -->|"Yes"| D["Component / API integration"]
    D --> E{"Pass?"}
    E -->|"No"| Y["Investigate contracts, data, transactions"]
    E -->|"Yes"| F["System / System integration"]
    F --> G{"Pass?"}
    G -->|"No"| Z["Investigate cross-system flow"]
    G -->|"Yes"| H["Acceptance / UAT / Operational checks"]
    H --> I["Compile evidence and risks"]
    I --> J["Handover decision per authority"]
```

This is an organizational example, not a mandate that all tests wait strictly in sequence. Some integration tests can run parallel to unit tests; acceptance tests can be prepared during development; operational checks can run in separate pipelines. Balance feedback speed against risk and environment stability.

### 12.1. Where Do Smoke Tests and Regression Tests Fit?

**Smoke testing** quickly checks core functions/paths to verify whether a build or environment is fit for deeper testing. It can run at system or integration level depending on content.

**Regression testing** re-tests to detect unintended side effects from changes. It is not a separate test level; regression tests exist across unit, integration, system, and acceptance.

Examples:

- Unit regression: keep tests for stock threshold calculation bugs.
- Integration regression: keep tests for rollback bugs when reservation persistence fails.
- System regression: keep tests for ordering flows after delayed callbacks.
- Acceptance regression: confirm key purchasing tasks still complete after changes.

### 12.2. Entry/Exit Criteria and Blocked Status

Before running a level, define:

**Entry criteria**

- Correct versions of build, components, and dependencies.
- Environment, data, and permissions ready.
- Test basis and oracles agreed upon.
- Blocking defects from earlier levels resolved or decided.

**Exit criteria**

- In-scope tests executed or have documented reasons if unrun.
- Results, defects, logs, and evidence recorded.
- Residual risks described by claim.
- Authorized owner decides next step.

If system tests are blocked because the Inventory Service sandbox is unavailable, do not mark pass. Mark **blocked** and continue independent tests that retain valid oracles.

## 13. Common Mistakes When Combining Levels

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Having only unit tests for cross-service requirements | Fails to verify contracts, transactions, and overall flow | Add integration/system tests per risk |
| Repeating identical assertions at every level | Large suite adding zero new evidence | Define distinct questions and oracles per level |
| Pushing every bug up to E2E | Hard to diagnose, slow, environment-dependent | Catch logic at unit/component, integration at boundaries |
| Mocking in tests then claiming external systems are verified | Evidence over-interpreted | State simulated dependencies and add system integration when needed |
| Linking one passing test to an entire requirement | Inflated coverage | Link tests to specific claims/assertions |
| Missing data postconditions | API returns success while corrupted data escapes | Verify states and required side effects |
| Skipping concurrency tests on shared resources | Race conditions slip through | Design concurrency tests at levels with real transactions |
| Acceptance reduced to developer-driven demo | No evidence users complete tasks independently | Assign tasks to representative users and observe |
| Failing to update matrices after changes | Old tests no longer prove current requirements | Trace versions and assess regression |
| Reporting "100% tests pass" without scope | Decision-makers misread confidence | Report level, claim, scope, build, limits, and risks |

## 14. Practice Exercises and Reference Answers

### Exercise 1 — Decomposing a Requirement

Requirement: "When a user pays successfully, the order must be updated and a notification sent."

**Question:** State at least four verifiable claims and suitable levels.

**Suggested answer:**

- Mapping between transaction ID and order is accurate: unit/component integration.
- Valid callback is verified: system integration/security.
- Order status transitions only after payment outcome per policy: component integration/system.
- Duplicate callbacks create no duplicate logical transactions: unit + system integration.
- Buyer receives status-accurate notification: system/acceptance.

### Exercise 2 — Detecting Insufficient Evidence

A team reports "REQ-STOCK-01 passed" because unit tests for `can_reserve` all passed.

**Question:** What remains unproven?

**Suggested answer:** Unproven are transactions and stock persistence, concurrent contention, Order–Inventory contract, order state on reservation failure, retries/idempotency, and buyer experience. Decompose claims and select additional levels.

### Exercise 3 — Distinguishing Redundant vs. Complementary Tests

Three tests at unit, integration, and system levels all assert only "response code equals 409" when out of stock.

**Question:** How can each test provide complementary evidence?

**Suggested answer:** Unit verifies logic from available/requested; integration verifies transactions and stock data do not corrupt; system verifies order is not CONFIRMED, no unauthorized payment occurs, and UI shows guidance. Code 409 is only one partial assertion, insufficient for all postconditions.

### Exercise 4 — Choosing Levels for a Race Condition

Two requests both reserve 4 units when stock is 5. Unit tests pass yet both live requests succeed.

**Question:** Which level should be prioritized to reproduce? What should be checked?

**Suggested answer:** Component integration testing with real transactions/DB in a test environment, potentially adding system tests across Order–Inventory. Verify total reservations do not exceed 5, at most one request succeeds in the scenario, no invalid orders or payments exist, and final state is consistent.

### Exercise 5 — Defining Scope

A test cycle uses only a payment sandbox without connecting to real banks.

**Question:** Can the team report that system integration with the real payment gateway was tested?

**Suggested answer:** No. They can report testing integration contracts/flows with the sandbox, noting environment and configuration. Lack of real gateway connection is a limitation/risk to state; do not over-interpret evidence.

### Exercise 6 — Synthesizing Statuses

One requirement has four claims:

- C-01 unit pass.
- C-02 integration pass.
- C-03 concurrency fail.
- C-04 acceptance not run.

**Question:** Can the requirement be reported as passed? How should it be reported?

**Suggested answer:** Cannot report the whole requirement passed. State each claim, level, and status clearly; C-03 is a failure needing investigation, C-04 lacks evidence. Handover depends on defect impact and risk-acceptance authority.

### Exercise 7 — Impact-Based Regression

A developer fixes Order Service so it does not confirm orders when reservation fails.

**Question:** Which tests should rerun?

**Suggested answer:** Unit tests for state transition logic; Order–Inventory integration and rollback tests; system tests for success/failure flows, retries, and payment status; related acceptance tests if messaging or buyer workflows changed. Select via impact analysis rather than randomly or running only one unit test.

## 15. Cross-Level Evidence Checklist

- [ ] Requirement decomposed into verifiable claims or behaviors.
- [ ] Each critical claim has identified risks and consequences.
- [ ] Levels chosen based on where defects may arise and evidence required.
- [ ] Tests at each level have distinct questions, oracles, and assertions; no repetition solely for counts.
- [ ] Logic, contracts, transactions, external integrations, system flows, and user tasks considered where relevant.
- [ ] Test doubles/mocks/sandboxes explicitly noted; no over-interpretation beyond scope.
- [ ] Data, build, environment, roles, and dependencies reproducible.
- [ ] Postconditions checked at authoritative observation points.
- [ ] Traceability matrix connects requirements, claims, risks, tests, runs, and evidence.
- [ ] Pass/fail/blocked outcomes reported per claim and level.
- [ ] Regression selected according to change impact.
- [ ] Risks lacking evidence explicitly stated prior to handover.

---

## Key Takeaways

A single requirement often contains multiple facets needing proof. **Unit/component testing** checks small logic; **integration testing** checks interactions and data across boundaries; **system testing** checks cross-system behavior; **acceptance testing** confirms the solution serves needs and acceptance criteria. Decompose requirements into claims, link each claim to risks, and choose the level offering the most direct evidence. Levels must **complement** each other with distinct oracles and postconditions rather than repeating identical assertions. Traceability matrices clarify what is proven, what fails or is blocked, and environment limits. Only by synthesizing that evidence against risk can teams build a reliable basis for evaluating requirements and making handover decisions.
