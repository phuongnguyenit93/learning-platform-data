# Distinguishing One Behavior with One or Multiple Assertions

## Objective

When designing a test case, it is necessary to clearly identify which behavior is being tested and what evidence shows that the behavior is correct. A single business behavior may produce multiple related outcomes: an API response, object state, persisted data, and emitted events. Consequently, one test case may need multiple assertions to thoroughly verify that single behavior.

Conversely, if a test case bundles multiple independent behaviors, failures make it hard to tell which rule broke, whether prepared data interfered across parts, and what the test case actually proves. Assertion count is not the sole criterion for deciding whether to split a test case. What matters is cohesion among the objective, action, outcomes, and source requirement.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, this lesson clarifies the differences among behavior, execution steps, and assertions; how to choose one or multiple assertions for a behavior; how to decompose test cases when multiple outcomes exist; and how to name, trace, and report so the test suite remains readable and maintainable.

## 1. Distinguishing Behavior, Execution Steps, and Assertions

These three concepts are related but not synonymous.

- **Behavior:** what the system must do according to an objective or business rule under a specific condition.
- **Execution step (action/step):** an operation or event used to trigger the behavior and bring the system into the situation under test.
- **Assertion:** a specific check condition used to verify whether actual outcomes meet expectations.

For example, the behavior "successfully apply a free-shipping promo code to an eligible order" may be triggered by a single action applying the code. That behavior yields multiple related outcomes: the code is accepted, shipping fee becomes 0, order total is recalculated, and applied code status is saved accurately. Each outcome can be verified by an assertion.

| Component | Example |
|---|---|
| Behavior | Apply free-shipping promo code to an eligible order |
| Preconditions | Order is in scope and meets threshold; code is valid; customer is eligible |
| Action | Submit request to apply code `SHIPFREE` |
| Assertion 1 | Response indicates the code is accepted |
| Assertion 2 | Order shipping fee equals 0 |
| Assertion 3 | Order total is recalculated per confirmed rule |
| Assertion 4 | Order's applied code status is persisted accurately |

An assertion may verify a single value or a relationship. For instance, the assertion "available quantity equals on-hand stock minus reserved quantity" verifies an invariant, even though it spans multiple data fields.

## 2. Behavior Is the Unit of Objective for a Test Case

A test case should have one primary behavioral objective clear enough for readers to answer: "If this action is performed under the stated conditions, what must the system do?"

Behaviors are typically expressed with a business verb and affected object:

- Accept a valid booking request.
- Reject a transaction when the user lacks permission.
- Calculate fees according to the published pricing tier.
- Release reserved quantity when a request is canceled.
- Create a single transaction when receiving a repeated request with the same idempotency key.

Phrases like "check the payment screen" or "run the ordering API" usually describe an area or execution medium, without stating which behavior needs verification.

### 2.1. One Behavior Can Have Multiple Manifestations

A system may express the same behavior across multiple channels. For instance, when rejecting an unauthorized request, the system may:

- Return an appropriate error code via API.
- Display a rejection message to the user.
- Keep object state unchanged.
- Avoid emitting the corresponding business event.
- Record an audit event per policy.

These are manifestations of the same rejection decision if they all serve the rule "unauthorized users cannot perform the operation." Multiple assertions can be used in one test case to verify them, provided they share one objective and common execution conditions.

### 2.2. One Behavior Does Not Necessarily Correspond to One Step

A behavior may require multiple preparation or execution steps. For example, to verify booking cancellation, a tester must create a booking, confirm its active status, and then submit a cancellation request. Those data-creation and state-preparation steps are preconditions for the cancellation behavior.

That does not mean the test case must bundle every preparation behavior into the test objective. If booking creation is purely setup, fixtures, setup APIs, or separate setup steps can be used. The test case remains focused on the cancellation behavior and its outcomes.

### 2.3. A Test Case Should Not Have Multiple Independent Objectives

Consider a test case that sequentially performs login, profile update, password change, order creation, and refund request. These behaviors have distinct objectives, rules, and data. If the test fails at password change, assertions regarding ordering or refunds may never run; if it fails at the end, it is hard to tell which part was affected.

Split into separate test cases for each independent behavior, keeping only necessary setup steps. A high-level end-to-end scenario can be used to verify a cross-cutting journey when that journey itself is the primary product objective; in that case, clearly state the overall objective and relevant checkpoints.

## 3. What Is an Assertion and What Must It Verify?

An assertion is a predicate evaluable against actual results. A good assertion has a clear expected value or condition, a grounded source, and an appropriate observation point.

An assertion typically answers four questions:

1. **What target is checked?** A response, data field, state, event, or relationship between values?
2. **What is the expected condition?** Equal, not equal, in set, within range, exists, does not exist, or satisfies an invariant?
3. **Which source specifies that condition?** Acceptance criteria, business rule, contract, or confirmed invariant?
4. **Where does the evidence come from?** API response, UI, queried state, event, or valid log?

Concrete assertion examples:

| Assertion | Expected Condition |
|---|---|
| `A1: response.status` | Equals `200` per API contract for successful operation |
| `A2: response.body.applied` | Equals `true` |
| `A3: order.shippingFee` | Equals 0 VND |
| `A4: order.total` | Equals total calculated per test rules and data |
| `A5: appliedPromotion.code` | Equals `SHIPFREE` in persisted order state |

These assertions are examples. If a contract specifies a different HTTP code or field name, the expected result must follow the active contract.

### 3.1. Positive and Negative Assertions

Positive assertions verify what must happen. Negative assertions verify what must not happen or must remain unchanged.

Example when a user lacks permission to cancel an order:

- Positive: rejection response per contract.
- Positive: appropriate message displayed if specified by requirements.
- Negative: order status does not transition to `CANCELLED`.
- Negative: no order-canceled event is created.
- Negative: no refund is generated.

Negative assertions are especially useful for rejections, failed transactions, retries, or operations with side effects. Scope and observation timing must be defined. For example, "no event created" must be checked within the timeframe or completion condition specified by the contract; you cannot conclude absence merely because an event has not appeared instantaneously in an asynchronous system.

### 3.2. Value Assertions and Relational Assertions

A value assertion checks whether a field equals an expected value, e.g., order status equals `PAID`.

A relational assertion checks whether multiple values satisfy a rule, e.g.:

\[
Q_{\text{available}} = Q_{\text{on hand}} - Q_{\text{reserved}}
\]

Relationships can be stronger than checking individual fields in isolation because they verify consistency across data. When needed, a single test case may contain both value and relational assertions.

### 3.3. Assertions on State and Side Effects

After a business action, identify which states must change and which must remain unchanged. Do not default to asserting every field in an object.

Include in the test case only side effects relevant to the rule under verification—such as creating a transaction, emitting an event, or sending a notification request. Asserting every unrelated technical field makes the test case brittle when internal implementation changes even though business behavior remains correct.

## 4. When Does One Behavior Require Multiple Assertions?

Multiple assertions are appropriate when they jointly verify facets of a single business outcome and must be evaluated under the same conditions.

### 4.1. One Business Decision Has Multiple Mandatory Outcomes

For example, the behavior "successfully pay for an order" may require:

1. Payment response indicates success.
2. Transaction is created with an identifier.
3. Order status transitions to paid.
4. Transaction amount matches amount payable.
5. Confirmation event is emitted per contract.

If these outcomes are all part of the acceptance criteria for the payment behavior, multiple assertions in the same test case help verify transactional integrity.

### 4.2. Verifying Both Outcome and Invariant

A request to reserve 2 units may return success, yet the test case must also verify that reserved quantity increases by 2 and available quantity decreases accordingly. These assertions are tied together by the same reservation behavior.

### 4.3. Verifying Multiple Manifestation Channels of One Decision

When the system rejects a request, the API response, UI message, and data state may all require verification. They represent multiple observation points of the same business decision, provided they are specified within the same scope.

### 4.4. Assertions Must Share an Explainable Relationship

Before adding an assertion, ask: "If this assertion fails, what does it tell me about the behavior under test?" If the answer does not relate to the primary objective, the assertion likely belongs in another test case.

For example, when testing free-shipping code application, assertions on shipping fee and total are relevant. An assertion verifying that the customer's profile avatar still displays properly belongs in a different UI test case.

## 5. When Should Test Cases Be Split?

Split test cases when behaviors can execute, fail, or change independently; have different preconditions; belong to different rules or source requirements; or require separate diagnosis.

### 5.1. Different Behaviors

"Apply promo code" and "remove promo code" are two distinct behaviors. They may operate on the same order object yet have distinct triggers, conditions, and outcomes. Separate test cases should verify each behavior.

### 5.2. Independent Decision Branches

A test case for "accept valid code" and one for "reject expired code" should be separated. Both involve promo codes, but they verify different decision branches, different input data, and different expected results.

### 5.3. Different Preconditions or Environments

If one assertion requires an admin account and another requires an unauthenticated user, the two cases have different preconditions and permissions. Merging them complicates setup and obscures outcomes.

### 5.4. Assertions Can Run Independently Under Distinct Objectives

If two assertions check two unrelated rules, split them into separate test cases. This enables independent execution, reporting, root-cause analysis, and accurate risk prioritization.

### 5.5. Splitting by Test Level When Objectives Differ

An API test case can verify responses and business data; a UI test case can verify how messages are presented and accessibility. Two test cases may link to the same acceptance criterion while verifying different aspects across different layers.

## 6. End-to-End Example: Applying a Free-Shipping Promo Code

Suppose the following rules are confirmed:

- Code `SHIPFREE` applies to domestic shipping addresses.
- Eligible merchandise value after item-level discounts must be at least 300,000 VND.
- The code is within its validity period and the customer belongs to an allowed group.
- When accepted, shipping fee becomes 0 and order total is recalculated.
- When rejected, shipping fee and the order's applied code status remain unchanged.

### 6.1. One Behavior with Multiple Assertions

<text weight="semibold">TC-SHIP-001 — Accept free-shipping promo code for an eligible order</text>

**Behavioral objective:** Successfully apply code `SHIPFREE` to an order meeting all conditions.

**Preconditions and data:**

- Domestic shipping address.
- Eligible merchandise value is 350,000 VND.
- Code `SHIPFREE` is within its validity period.
- Customer belongs to an allowed group.
- Initial shipping fee is 25,000 VND.
- Total before applying code is 375,000 VND, assuming no other charges apply in this example.

**Action:** Submit request to apply code `SHIPFREE` to the order.

**Assertions:**

| ID | Observation Point | Expected Result | Role |
|---|---|---|---|
| A1 | Code application result | Accepted | Verify business decision |
| A2 | Shipping fee | 0 VND | Verify direct effect |
| A3 | Order total | 350,000 VND | Verify total calculation under example assumptions |
| A4 | Applied code on saved order | `SHIPFREE` | Verify persisted state |
| A5 | Original shipping fee and line items | Line items unchanged; only shipping fee changes per rule | Verify impact scope |

These five assertions all serve one behavior: applying the free-shipping promo code. They share the same preconditions, the same triggering action, and the same rule source. If A1 passes while A2 or A3 fails, the system decided to accept the code but calculated the effect incorrectly.

### 6.2. A Rejection Behavior with Multiple Negative Assertions

<text weight="semibold">TC-SHIP-002 — Reject code when merchandise value is below threshold</text>

**Behavioral objective:** Reject the code when eligible merchandise value is below 300,000 VND.

**Preconditions and data:** Domestic address; eligible merchandise value 299,999 VND; valid code; eligible customer; current shipping fee 25,000 VND.

**Action:** Submit request to apply code `SHIPFREE`.

**Assertions:**

- A1: Code is rejected per the threshold rule.
- A2: Response or message states the below-threshold reason per confirmed wording.
- A3: Shipping fee remains 25,000 VND.
- A4: Order does not record `SHIPFREE` as an applied code.
- A5: Order total is not altered by the failed code application attempt.

This is a rejection behavior, and the assertions verify both the response and the absence of unintended side effects.

### 6.3. Splitting a Test Case for the Code Removal Behavior

Once a code is applied, the user removes it. This is a different behavior from applying a code and should have its own test case:

**TC-SHIP-003 — Remove applied code from order**

- **Preconditions:** Order currently has code `SHIPFREE`; shipping fee is 0; line items have defined values.
- **Action:** Submit request to remove the code.
- **Assertions:** Code is no longer in applied state; shipping fee is recalculated per original rule; order total is recalculated; line item data remains unchanged.

TC-SHIP-001 and TC-SHIP-003 may use the same business object, yet their objectives, actions, and state transitions differ. Keeping them separate keeps results clear and reusable.

## 7. Test Case Structure and Assertion Presentation

A practical structure for a test case includes:

| Field | Purpose |
|---|---|
| Test Case ID | Unique and stable identifier |
| Test case name | States behavior and key condition |
| Requirement / Rule ID | Links to source requirement or rule |
| Behavioral objective | Primary behavior to verify |
| Preconditions | State, role, and configuration prior to execution |
| Test data | Concrete values and related data |
| Execution steps | Required sequential actions |
| Expected result | Overall outcome of the behavior |
| Assertion list | Specific check conditions |
| Evidence | Where actual results are collected for evaluation |
| Priority | Importance level based on risk |

Usable assertion template:

| Assertion ID | Observation Point | Operator / Condition | Expected Value | Source |
|---|---|---|---|---|
| A1 | `order.status` | `equals` | `CONFIRMED` | AC-ORDER-01 |
| A2 | `order.total` | `equals` | 350,000 VND | BR-PRICE-02 |
| A3 | `order.items` | `unchanged` | Equal to pre-action data | INV-ORDER-01 |

This template helps readers understand which data the assertion checks, how it compares, and where it is grounded. For complex assertions, state the formula or condition explicitly rather than giving an unexplained expected value.

## 8. Grouping Assertions and Managing Verification Order

When a test case has multiple assertions, group them by observation point or business meaning for readability. For example:

1. **Response:** result code, structure, and returned payload.
2. **Business state:** status of order, transaction, or object.
3. **Calculations:** derived amounts, quantities, or values.
4. **Side effects:** events, notifications, or dependency calls.
5. **Invariants and unchanged data:** data relationships and things that must not occur.

There is no universal mandatory order for all assertions. Typically, checking basic responses first catches failures early, followed by verifying persisted state and side effects. However, if a subsequent assertion requires data produced by the action, wait until completion conditions per contract are met.

### 8.1. Independent and Dependent Assertions

Independent assertions can be evaluated from the same state or evidence without needing results from other assertions. Dependent assertions require prior established results or data.

Examples:

- Checking that the response contains an order ID and checking the saved order status can be two evaluation-independent assertions, though belonging to the same behavior.
- Checking the final total may depend on confirming the order update has completed.

If a foundational assertion fails, do not continue querying in ways that produce cascading errors or misleading conclusions. The framework should clearly report which assertions were skipped because prior conditions failed.

### 8.2. Avoiding Brittle Assertions

Assertions should verify contracts and required behaviors rather than coupling to unstable internal details. For instance, if requirements only state that the order is confirmed and the total is accurate, do not assert internal variable names, private function call order, or specific storage table layouts.

Internal details should only be asserted when they are part of a contract, data invariant, or approved technical requirement observable at the appropriate test layer.

## 9. Assertions in Asynchronous Systems

With asynchronous processing, the initial response may only acknowledge receipt of the request. In such cases, assertions must distinguish acceptance status from the final business outcome.

For example, after creating an order:

- A1: API returns request ID and `ACCEPTED` status per contract.
- A2: once processing completes, order transitions to `CONFIRMED` if business conditions hold.
- A3: confirmation event is emitted with the correct order ID.
- A4: no duplicate order is created when the request is resent with the specified idempotency key.

Do not assert "event appeared immediately" if the contract allows delayed event emission. Define wait conditions, timeouts, and how results are queried. If the timeout expires without evidence, distinguish a test timeout from a failed business outcome.

## 10. Naming, Traceability, and Result Reporting

### 10.1. Behavior-Based Naming

Test case names should state the behavior and key condition, for example:

- `TC-SHIP-001 — Accept code when order meets threshold and all conditions are valid`.
- `TC-SHIP-002 — Reject code when merchandise value is below threshold`.
- `TC-SHIP-003 — Remove applied code and recalculate shipping fee`.

Assertion names should state the target and condition:

- `A1 — Code application result is ACCEPTED`.
- `A2 — Shipping fee equals 0 VND`.
- `A3 — Order total matches confirmed formula`.

Avoid names like `Test1`, `Check UI`, `Verify response` because they do not state what behavior or outcome is being verified.

### 10.2. Bidirectional Traceability

One behavior may link to multiple requirements and multiple assertions. Conversely, one requirement may need multiple test cases for different branches.

| Requirement | Behavior | Test Case | Assertions |
|---|---|---|---|
| AC-SHIP-01 | Apply code when eligible | TC-SHIP-001 | A1–A5 |
| AC-SHIP-02 | Reject code when below threshold | TC-SHIP-002 | A1–A5 |
| AC-SHIP-03 | Remove currently applied code | TC-SHIP-003 | A1–A4 |

These IDs are illustrative. In real projects, use approved source requirement and rule IDs. Traceability helps the team identify which assertions are affected when a rule changes and spot requirements lacking test cases.

### 10.3. Assertion-Level Failure Reporting

When a test case fails, reports should show which assertion failed and what the actual value was. Example:

| Assertion | Expected | Actual | Result |
|---|---|---|---|
| A1 — Code accepted | `ACCEPTED` | `ACCEPTED` | PASS |
| A2 — Shipping fee | 0 VND | 25,000 VND | FAIL |
| A3 — Order total | 350,000 VND | 375,000 VND | FAIL |
| A4 — Code saved | `SHIPFREE` | `SHIPFREE` | PASS |

In this example, the behavior was accepted by the system and the code was saved, but the free-shipping effect did not occur. Detailed reporting helps pinpoint the faulty area faster than a generic "test case failed" verdict.

If the first assertion fails and subsequent assertions cannot be validly evaluated, record them as `SKIPPED` or equivalent status with a reason. Never mark them as PASS simply because they did not run.

## 11. Common Mistakes When Organizing Assertions

| Mistake | Consequence | How to Fix |
|---|---|---|
| Assuming one test case may only have one assertion | Misses state, data, or side effects of the same behavior | Use multiple assertions when they share an objective and rule source |
| Bundling multiple independent behaviors into one test case | Hard to diagnose failures and reuse setup | Split by behavioral objective and decision branch |
| Overly generic assertions like "success" | Impossible to determine precisely what passed or failed | Specify field, value, state, and oracle source |
| Assertions checking unrelated internal details | Tests break easily during refactoring | Check only contracts and guaranteed properties |
| Checking only response without checking state | Misses data persistence bugs or side effects | Add state assertions when requirements demand them |
| Failing to verify what must remain unchanged | Misses unintended side effects on rejection | Add negative assertions with clear scope and timing |
| Running asynchronous assertions too early | Flaky results or wrong conclusions | Wait for completion condition per contract |
| Not distinguishing FAIL and SKIPPED | Reports misrepresent coverage | Record status and reason for each assertion |
| Assertions lacking a source | Unclear why a condition is considered correct | Attach requirement ID, rule ID, or invariant ID |

## 12. Checklist Before Finalizing a Test Case

- [ ] Test case has one clearly articulated primary behavioral objective.
- [ ] Preconditions and data are sufficient to reproduce the scenario.
- [ ] Actions trigger the exact behavior under verification.
- [ ] Each assertion has a target, expected condition, and grounded source.
- [ ] Multiple assertions within the same test case relate to one behavioral objective.
- [ ] Both positive outcomes and critical invariance conditions have been considered.
- [ ] Independent behaviors or branches with separate objectives have been split appropriately.
- [ ] Assertions verify behavior and contracts rather than unnecessary internal details.
- [ ] Asynchronous assertions have appropriate completion conditions and wait timeouts.
- [ ] Actual results can be collected from valid evidence sources.
- [ ] Reporting has distinct statuses for PASS, FAIL, and SKIPPED if needed.
- [ ] Test cases and assertions maintain traceability links to source requirements or rules.

A good test case focuses on one meaningful behavior. The number of assertions is chosen based on the outcomes needed to prove that behavior. When multiple assertions clarify one business decision, keeping them in the same test case demonstrates outcome integrity; when objectives or rules diverge, splitting into separate test cases simplifies execution, diagnosis, and traceability.
