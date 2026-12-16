# Functional Testing: Behavior and Business Rules

## Learning Objectives

A feature only has value when it helps a user or system accomplish a goal according to agreed rules. An "Order" button may respond when clicked, an API may return HTTP 200, and a database may insert a record, yet those signals are not enough to conclude the ordering feature is correct. The order might have the wrong price, apply the wrong promotion, allow an unauthorized user to confirm it, or record payment inconsistently.

Functional testing focuses on what the system must do: the behaviors, inputs, outputs, business rules, permissions, states, and interactions needed to satisfy requirements.

After this lesson, learners can:

- Explain functional testing and distinguish it from non-functional testing.
- Identify the test basis, conditions, behaviors, and expected results of a feature.
- Analyze business rules into testable conditions.
- Design positive, negative, boundary value, and key condition-combination test cases.
- Verify behavior through the UI, API, components, or integration flows depending on the objective.
- Prepare data and environments, and choose between manual and automated testing.
- Record failures with evidence and evaluate coverage against requirements, rules, and risks.

## 1. What Is Functional Testing?

**Functional testing** evaluates whether software performs the specified functions and rules correctly. It focuses on behavior observable by users, other systems, or stakeholders from an interface or within a business workflow.

A function is typically described through:

- **Actor:** the user, role, or system initiating the action.
- **Initial condition:** the state required before execution.
- **Input:** data, selections, or events submitted.
- **Processing rules:** conditions, calculations, constraints, and business decisions.
- **Output:** responses, data, or results provided.
- **Effects:** persisted state, modified resources, or emitted events.
- **Expected result:** what is specified in requirements or acceptance criteria.

For example, a coupon application feature must verify that the code exists, is still valid, applies to items in the cart, meets the minimum order value, and has not exceeded its usage limit. If all conditions are valid, the system must calculate the exact discount amount and new total. If invalid, the system must reject the code per the rules and keep the total accurate.

Functional testing is not just checking whether the UI renders properly. Behavior can be verified at multiple points:

- Through the user interface to verify flows and feedback.
- Through the API to verify contracts and processing rules.
- Through components or functions to verify logic.
- Through integration to verify service coordination and data consistency.
- Through stored state or emitted events to verify business effects.

Choose verification points according to objective and risk. If the requirement states the order must be saved with the exact total, seeing an "Order successful" message alone is insufficient evidence.

## 2. Functional Testing vs. Non-Functional Testing

These two testing groups answer different questions, even though they may be executed within the same scenario.

| Aspect | Functional Testing | Non-Functional Testing |
| --- | --- | --- |
| Focus | What the system does and whether it obeys rules | How well the system performs or whether it meets quality attributes |
| Questions | Does it calculate the total right? Does it reject unauthorized users? | Does it respond within the time threshold? Can it withstand load? |
| Criteria | Business rules, requirements, contracts, permissions, states | Performance, reliability, usability, compatibility, security, and quality attributes |
| Example | A valid coupon code is applied accurately | The apply-coupon screen responds within an acceptable time |
| Evidence | Outputs, states, decisions, and business effects | Measurements and evaluation results against quality thresholds and test conditions |

Login example:

- **Functional:** valid credentials create a session; wrong passwords are rejected; locked accounts cannot log in.
- **Non-functional:** login meets latency thresholds; the system handles expected traffic; the interface works on supported browsers.

Some topics like security have both functional and non-functional aspects. Checking that an employee role cannot access an admin API verifies a functional authorization rule. Assessing resistance to attacks, encryption configuration, or load resilience can belong to other security testing types. Identify the right objective and criteria rather than classifying solely by tool name.

## 3. Basis for Functional Testing

Before writing test cases, you need to know where correct behavior is defined. The **test basis** is the body of information used to derive test conditions and expected results.

Common test basis sources:

- Functional requirements and system specifications.
- User stories and acceptance criteria.
- Business rules, policies, and regulations.
- API contracts or integration interface specifications.
- State models, workflow diagrams, and designs.
- Approved user guides or operational procedures.
- Recorded and confirmed product decisions.

### 3.1. Evaluating Requirement Quality

A good functional requirement should be clear enough that two people understand the same behavior and can determine how to test it. Check for:

1. **Completeness:** are the main conditions, alternative branches, and important rejection cases stated?
2. **Consistency:** are there conflicts with other rules or requirements?
3. **Unambiguity:** are terms like "fast", "valid", or "eligible" clearly defined?
4. **Testability:** can outputs or states be observed for evaluation?
5. **Traceability:** is there an ID or source to link to test cases and defects?

For example, "sufficiently large orders get free shipping" does not specify a threshold. The team needs to ask for the minimum value, currency, order value calculation method, regional conditions, and handling when the value equals the threshold exactly. Never guess an expected result and treat it as a requirement.

### 3.2. Turning Requirements into Test Conditions

A **test condition** is a verifiable aspect of a requirement or risk. One requirement can yield multiple conditions.

Requirement: "Users can cancel an order before it is handed over to the shipping carrier."

Possible conditions include:

- The user has permission to cancel their own order.
- The order is in a cancellable state.
- An order already handed over to shipping cannot be cancelled via the standard flow.
- Upon successful cancellation, the order status is updated.
- Inventory is released or updated according to policy.
- If already paid, the refund workflow is triggered per rules.
- Repeated cancellation requests do not create duplicate refunds.

Breaking requirements down this way prevents testing just one button or message while missing underlying rules.

## 4. Scope and Levels of Functional Testing

Functional testing can occur at multiple levels. The functional objective remains behavior and rules, while the subject and testing boundary differ.

| Level | Typical Subject | Functional Testing Example |
| --- | --- | --- |
| Component | Function, class, module, or service | Discount calculation function returns the exact amount |
| Component integration | Two or more interacting components | Order Service receives stock reservation result and updates status properly |
| System | Application or system as a product | User completes the ordering flow from the UI |
| System integration | Product interacting with external systems | Order sends payment request and handles response properly |
| Acceptance | Product from business/user perspective | Purchasing workflow meets acceptance criteria |

One requirement can be verified at multiple levels. Unit tests verify discount calculation logic; integration tests verify pricing and order services exchange data properly; system tests verify the customer sees the correct total during checkout. Do not infer that because one level passed, all other levels will pass as well.

## 5. Running Example: Ordering Workflow

Suppose a store has the following business rules. These are illustrative data; real projects must obtain Product-confirmed policies.

1. Only logged-in customers may place orders.
2. The cart must contain at least one in-stock item.
3. Each item has a valid price and quantity; merchandise subtotal equals the sum of line-item prices.
4. A coupon code applies only if it exists, is unexpired, matches eligible product categories, and meets the minimum order value.
5. Orders with merchandise value of 500,000 VND or more receive free shipping in the standard zone; below the threshold, shipping fee is 30,000 VND.
6. Users must review the final total before confirming.
7. An order is only marked paid upon receiving a verified payment result.
8. Resubmitting the same confirmation request must not create duplicate orders or transactions.

### 5.1. Normal Flow

| Step | Actor / System | Action and Result to Observe |
| --- | --- | --- |
| 1 | Customer | Logs in with valid account |
| 2 | Customer | Opens cart with in-stock items |
| 3 | System | Calculates merchandise subtotal from prices and quantities |
| 4 | Customer | Selects valid shipping address |
| 5 | System | Calculates shipping fee by threshold and zone |
| 6 | Customer | Reviews final total and confirms |
| 7 | System | Re-validates prices, stock, and order conditions |
| 8 | System | Creates order and runs payment workflow |
| 9 | System | Updates status per verified result |
| 10 | System | Displays order code and confirmation details |

### 5.2. Alternative Flows and Invalid Scenarios

| Branch | Condition | Expected Result |
| --- | --- | --- |
| Select saved address | Address exists and is within service area | Address is used and fee is calculated for the right zone |
| Use valid coupon | Code is unexpired and order meets conditions | Discount and total are calculated accurately |
| In-store pickup | Pickup point is available | Correct pickup point is saved and corresponding fee policy applies |
| Empty cart | No items present | No order created; guide user to add items |
| Out-of-stock item | Insufficient inventory at confirmation time | Does not confirm quantity exceeding available supply |
| Expired coupon | Code is no longer valid | Rejects code; total is not wrongly discounted |
| Payment declined | Provider returns declined result | Order is not marked paid |
| Payment timeout | Unknown whether provider processed payment | Query status; do not double-charge on retry |

These branches form the basis for building functional test cases. For timeout scenarios, the expected result must clarify intermediate states, reconciliation methods, and retry behavior. Timeout cannot always be assumed to mean payment failure.

## 6. Functional Test Design Techniques

Design techniques help select inputs and paths likely to uncover discrepancies. You do not need to test every possible value; select representative and high-risk cases.

### 6.1. Positive and Negative Testing

**Positive testing** tests the system with valid data and conditions to verify the feature works correctly.

Examples:

- A valid account logs in successfully.
- An unexpired coupon meeting all conditions is applied.
- An order with sufficient inventory is created successfully.

**Negative testing** checks how the system handles disallowed data, states, or actions.

Examples:

- Wrong passwords are rejected.
- An unauthorized user cannot view someone else's order.
- An expired coupon does not reduce the total.
- Ordering more than available stock is not confirmed.

Negative testing does not just check for an error message. You must verify that the system rejects properly, creates no invalid side effects, and maintains consistent state.

### 6.2. Equivalence Partitioning

Divide inputs into groups expected to be processed by the system under the same rule, then pick representatives from each group.

Example for product quantity field:

| Partition | Example Values | Expectation |
| --- | --- | --- |
| Invalid: less than 1 | 0, -2 | Rejected |
| Valid: within limits | 1, 3, 5 | Accepted if in stock |
| Invalid: exceeds order limit | 101 when limit is 100 | Rejected or prompts adjustment |
| Invalid data type | Alphabetic string or unconvertible value | Rejected per contract |

One representative value does not prove the entire partition is completely bug-free, but it reduces case count while still exercising different processing groups.

### 6.3. Boundary Value Analysis

Defects often appear at the transition point between two rules. For the 500,000 VND free-shipping threshold:

| Value | Position | Expected Fee |
| ---: | --- | ---: |
| 499,999 | Just below threshold | 30,000 |
| 500,000 | At threshold | 0 |
| 500,001 | Just above threshold | 0 |

Identify the smallest meaningful unit, rounding rules, and when the total is computed. If the system uses decimals, check precision and currency representation to avoid rounding discrepancies.

### 6.4. Decision Tables

When outcomes depend on multiple conditions, a decision table makes combinations and corresponding actions visible.

Example for coupon application rules:

| Condition / Rule | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Code exists | Yes | Yes | No | Yes |
| Code unexpired | Yes | No | — | Yes |
| Order meets minimum value | Yes | — | — | No |
| Code applies to product | Yes | — | — | Yes |
| Apply discount | Yes | No | No | No |
| Total reduced | Yes | No | No | No |
| Rejection reason | — | Expired | Does not exist | Conditions not met |

The "—" symbol means the condition need not be evaluated to decide in that column. In real projects, the table may also need usage limits, customer eligibility, stackability, and excluded categories.

### 6.5. State Transition Testing

Many functions depend on current state. The same action may be valid in one state and rejected in another.

Order example:

| Current State | Event | Expected State |
| --- | --- | --- |
| Newly created | Payment verified successfully | Paid or confirmed per design |
| Pending payment | Payment declined | Stay pending or transition to failed per policy |
| Pending payment | Timeout, result unknown | Awaiting reconciliation or undetermined state |
| Handed to shipping | User requests cancellation | Rejected per rule or moved to return workflow |
| Cancelled | Resubmit cancellation request | No extra effects or duplicate refund created |

Both valid transitions and forbidden actions should be tested. Verify final state, event history, and related effects, not just UI labels.

### 6.6. Use Case and Business Flow Testing

A use case describes an actor's goal and interactions with the system. Cases can be created for:

- Main success flow.
- Business-permitted alternative flows.
- Rejection or exception flows.
- Cancelling or navigating back mid-flow.
- Repeated, concurrent, or retry actions.

Flow testing helps catch issues when individual functions interact. For instance, the discount function may be correct while the confirmation screen still uses the old total after applying a code.

### 6.7. Combining Techniques

No single technique fits every requirement. For discount rules, you can use a decision table for conditions, equivalence partitioning for code types, and boundary values for order thresholds. For orders, use state transitions to test payment, cancellation, and retries. Choose techniques based on rule structure and failure consequences.

## 7. Test Oracles and Expected Results

A **test oracle** is the basis for determining whether an actual result is correct or acceptable. Without a reliable oracle, a test may run, yet the conclusion is meaningless.

Oracle sources can include:

- Confirmed requirements or acceptance criteria.
- Independent formulas or business rules.
- API contracts and schemas.
- State tables or permission policies.
- A verified reference system.
- Invariants—properties that must always hold.

Example ordering invariants:

- Order total equals the sum of monetary components per defined rules.
- Inventory quantity is non-negative.
- One idempotency request key creates at most one logical transaction.
- An order whose payment was declined is never recorded as paid.
- Users can only read data within their authorized scope.

Avoid using the program's own output as the expected result. For instance, calling a total-calculation function and saving its output as the baseline for future runs without checking against an independent formula can institutionalize a defect as the standard.

If a requirement is unclear, record questions or assumptions and request confirmation from the authorized owner. Do not invent rules and mark a test FAIL when the product does not follow personal assumptions.

## 8. Designing a Functional Test Case

A good test case can be executed and evaluated by someone else. Basic template:

    Test ID:
    Case name:
    Related requirement / rule:
    Objective and risk:
    Preconditions:
    Environment / version:
    Test data:
    Execution steps:
    Expected result:
    Postconditions / data effects:
    Evidence to collect:
    Priority:

### 8.1. Test Case Example: Valid Coupon

    Test ID: ORDER-DISCOUNT-01
    Name: Apply valid coupon to eligible order
    Requirement: Code SALE10 discounts 10% on eligible product group
    Preconditions:
    - Customer is logged in
    - Code is unexpired and under usage limit
    - Cart contains items in eligible group
    Data:
    - Eligible product value: 600,000 VND
    - Code: SALE10
    Steps:
    1. Open cart.
    2. Enter code SALE10.
    3. Click Apply.
    4. Observe discount breakdown and total.
    Expected:
    - Code is accepted.
    - Discount amount is 60,000 VND if the rule applies 10% to the entire eligible value.
    - Total is updated accurately.
    - Code is not applied repeatedly on page reload.
    Evidence:
    - Screenshot of result with personal data masked.
    - Calculated values and test cart ID.

The 60,000 VND discount in the example is only accurate under the assumption that all 600,000 VND is eligible and there is no maximum discount cap. If policy includes a cap, product exclusions, or specific tax/fee ordering, the expected result must reflect that policy.

### 8.2. Negative Test Case Example: Expired Coupon

    Test ID: ORDER-DISCOUNT-02
    Name: Reject expired coupon code
    Preconditions:
    - Cart is valid and has eligible products
    - Code EXPIRED is expired per system time
    Steps:
    1. Open cart.
    2. Enter code EXPIRED.
    3. Click Apply.
    Expected:
    - System rejects the code.
    - Displays an appropriate reason.
    - Total is not reduced.
    - Cart can still proceed to checkout if the user removes the code.

### 8.3. Split Test Cases by Objective

Do not cram too many rules into a single case if a failure will make root-cause identification difficult. For example, a single case checking coupons, shipping fees, inventory, payment, and email sending may show the flow failed, yet make it hard to tell which step caused it. You can keep an end-to-end case for integration goals while having focused cases for each critical rule.

## 9. Preparing Data and Environments

Functional testing depends heavily on data state. A case may yield different results if the account has exhausted promotional uses, an item is out of stock, or the order was already processed earlier.

### 9.1. Data to Control

Before running, identify:

- Accounts and roles.
- Initial state of carts, orders, or transactions.
- Valid, invalid, and boundary data.
- Permissions and accessible data scopes.
- Deadlines, time zones, and system clocks if time rules apply.
- Usage limits, quotas, or execution counts.
- Records or resources requiring post-test cleanup.

Prefer dedicated data per case or repeatable data-creation mechanisms. Avoid letting one case depend on leftover output from a previous case.

### 9.2. Environment

Record the application version, endpoints, configuration, feature flags, dependency statuses, browser/device, and environment data. For payments or notifications, use a sandbox or test service capable of simulating outcomes.

Do not perform real-money transactions, send bulk real notifications, or alter production data to test a routine functional case. If verification in production is required, follow authorized procedures, limit impact, and have a recovery plan.

### 9.3. Cleanup and Reproducibility

After testing, clean up test data or restore state as specified. Save data generation scripts, seeds, or fixtures so others can reproduce runs. If tests depend on time, use simulated clocks or controlled timestamps when supported by the architecture.

## 10. Manual and Automated Functional Testing

Both approaches can produce functional evidence when objectives, oracles, and results are clearly defined.

| Criterion | Manual | Automated |
| --- | --- | --- |
| Execution | Tester operates and observes | Script or framework executes and asserts |
| Suitable for | Exploration, experience evaluation, new flows, flexible observation | Repeated regression, large datasets, stable pipeline checks |
| Strengths | Flexible, spots unexpected UX issues easily | Repeat speed, consistency, and fast feedback |
| Limitations | Time-consuming, easy to miss steps without clear checklists | Build/maintenance cost; may automate the wrong oracle |
| Evidence | Notes, screenshots, video, states, and observations | Logs, assertions, reports, traces, and run artifacts |

Consider automating when:

- Cases run frequently and have stable expected results.
- Data and environments can be prepared repeatably.
- Results can be verified via reliable assertions.
- Script maintenance cost is reasonable compared to benefit.
- Critical cases need fast feedback in CI.

Manual testing is useful when:

- Features are new or requirements are still changing.
- Experience, content, or discoverability needs observation.
- Investigating hard-to-reproduce failures.
- Run frequency is low or automation cost outweighs benefit.

There is no need to automate every case. A small, stable suite focused on core rules is usually more valuable than a large suite that is flaky and hard to maintain.

## 11. Execution, Result Recording, and Defect Reporting

When running tests, record actual results and compare against expected results. You can use these statuses:

| Status | Meaning |
| --- | --- |
| PASS | Observed behavior matches criteria under the executed conditions |
| FAIL | Clear discrepancy from criteria |
| BLOCKED | Unable to evaluate due to environment, data, or dependencies |
| NOT RUN | Not yet executed |

A FAIL test needs a complete defect report:

- Test ID and related requirement.
- Version, environment, configuration, and data.
- Initial conditions and reproduction steps.
- Expected result and actual result.
- Frequency and impact scope if known.
- Relevant logs, responses, screenshots, or data states.
- Business impact and severity/risk level.

### 11.1. Defect Report Example

    Title: Order at exact 500,000 VND threshold is still charged shipping fee
    Test ID: ORDER-SHIPPING-BOUNDARY-02
    Environment: staging, build 2.4.0
    Preconditions: valid order, standard shipping zone, no coupon
    Input: merchandise value 500,000 VND
    Expected: shipping fee 0 VND
    Actual: shipping fee 30,000 VND
    Reproduction:
    1. Create a cart with exact value 500,000 VND.
    2. Select an address in the standard shipping zone.
    3. View order total.
    Evidence: test cart ID and fee-calculation response with sensitive data removed.
    Impact: customers are overcharged shipping at the free-shipping threshold.

The report describes the phenomenon and conditions. Do not guess the cause as a wrong comparison operator before investigating the source code. If a later review confirms the root cause, link the finding or commit to the ticket.

## 12. Evaluating Functional Test Coverage

You cannot simply count test cases to conclude a feature is well covered. Examine which requirements, rules, branches, and risks have evidence.

### 12.1. Requirement Coverage

Link each requirement or acceptance criterion to test conditions and test cases. A requirement without corresponding cases is an area lacking clear evidence. A case not linked to a requirement can still be useful for exploration, but record the objective or risk it tests.

### 12.2. Business Rule Coverage

For each rule, verify coverage of:

- Conditions where the rule applies.
- Conditions where the rule does not apply.
- Boundary values and exception cases.
- Calculation outputs or decisions.
- State and effects after execution.

### 12.3. Branch and State Coverage

Count or mark key executed branches: success, rejection, alternative, timeout, retry, and state transitions. For multi-state workflows, verify both valid transitions and disallowed actions.

### 12.4. Risk-Based Coverage

Prioritize features with severe impact if wrong: payments, authorization, personal data, billing, transactions, cancellations, and duplicate handling. A rarely used feature that could cause data loss can still carry high risk.

### 12.5. Example Traceability Matrix

| Requirement / Rule | Test Cases | Result | Remaining Risk |
| --- | --- | --- | --- |
| Only logged-in users order | ORDER-AUTH-01 | PASS | Session expiry not yet tested |
| Cart must not be empty | ORDER-CART-02 | PASS | Concurrent cart updates not yet tested |
| Eligible coupon applied | ORDER-DISCOUNT-01, 02 | PASS / PASS | Need to test usage limits |
| Shipping fee at threshold | ORDER-SHIPPING-01 to 03 | PASS / PASS / PASS | Other shipping zones not yet covered |
| No duplicate payments created | ORDER-PAYMENT-RETRY-01 | BLOCKED | Sandbox does not support timeout simulation yet |

This matrix shows test status and untested areas. Do not mark an entire requirement as "passed" when a critical case remains BLOCKED. The report must clearly present scope and reasons.

## 13. Risk-Based Prioritization for Functional Testing

When time is limited, select cases based on likelihood and failure consequence, rather than menu order.

Factors commonly considered:

- Severity of impact if behavior is wrong.
- Number of users or transactions affected.
- Likelihood and trigger conditions.
- Rule complexity or number of integrations.
- Defect history and recent changes.
- Detectability or recoverability when failure occurs.
- Security, financial, legal, or contractual obligations.

For instance, testing access controls on revenue data and payment amount accuracy usually takes higher priority than checking a minor label. However, a UI label can become critical if it causes users to confirm the wrong transaction. Always assess impact in the context of use.

A practical approach is to list risks, evaluate likelihood and impact on the team's scale, and execute high-risk cases first. Avoid inventing pseudo-precise numbers when data is lacking; scales only support discussion and prioritization.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Only checking whether a button responds | Misses rules and data effects | Verify outputs, states, and postconditions |
| Only testing the happy path | Misses bad data handling or rejection scenarios | Add negative, alternative, and exception branches |
| Basing expected results on current output | May legitimize defects | Derive from requirements or independent oracles |
| Using uncontrolled data | Non-reproducible results or prior-case dependency | Create isolated fixtures and dedicated data |
| Packing too many objectives into one case | Hard to isolate root cause on FAIL | Split cases by rule while keeping E2E for integration |
| Only checking HTTP 200 | Misses wrong data or state in response | Check schema, payload, permissions, and effects |
| Automating everything | Increases maintenance cost and flaky tests | Pick repeatable, stable, high-value cases |
| Measuring coverage by test count | Unclear which requirements/risks are missing | Trace requirements, rules, branches, and risks |
| Merging BLOCKED with PASS | Misleading quality reporting | Use clear statuses and explain blocked items |

## 15. Checklist Before Concluding a Feature Is Tested

1. **Requirements:** Are behaviors and rules clear with a confirmed source?
2. **Scope:** Are actors, interfaces, components, and postconditions defined?
3. **Conditions:** Are valid, invalid, boundary data, and relevant states included?
4. **Oracle:** Is the expected result independent and reliable?
5. **Branches:** Have key success, alternative, and rejection flows been tested?
6. **Effects:** Have persisted data, state, and required side effects been verified?
7. **Environment:** Are version, configuration, and dependencies recorded?
8. **Execution:** Did the tests actually run? Are results PASS, FAIL, BLOCKED, or NOT RUN?
9. **Evidence:** Can someone else understand or reproduce the results?
10. **Risks:** Which rules or branches were not tested and why?
11. **Regression:** After fixes, were confirmation and risk-related regression tests rerun?

## 16. Self-Check Exercise

A store applies the following hypothetical rules:

- Orders of 500,000 VND or more receive free shipping.
- Coupon codes are only valid until the end of the date recorded in the system.
- Only the order owner may cancel an order before handover to shipping.
- When payment is declined, the order is not marked paid.

Identify the suitable test technique and expected results for each scenario:

**Scenario A.** Orders valued at 499,999, 500,000, and 500,001 VND.

**Scenario B.** Valid, expired, and non-existent coupon codes.

**Scenario C.** The order owner and another user both send cancellation requests.

**Scenario D.** Payment is declined, then the user retries with the same request.

**Scenario E.** The UI displays "Order placed successfully", but the order record lacks an accurate total or payment status.

<details>
<summary>Suggested Answers</summary>

- **A — Boundary value analysis.** Expectations are shipping fees of 30,000 VND, 0 VND, and 0 VND respectively per the stated rule.
- **B — Equivalence partitioning and decision table.** Valid code is applied; expired or non-existent codes are rejected and do not alter the total outside rules.
- **C — Authorization testing and state transition.** Owner is allowed to cancel if state permits; the other user is rejected without modifying the order.
- **D — State and retry testing.** Order is not marked paid when declined; resending the same operation must not create duplicate transactions or orders.
- **E — Functional test failed.** UI notification is insufficient; persisted data and state must be verified. Once confirmed, log the failure with evidence.

</details>

## Takeaways

Functional testing verifies whether a system performs its defined behaviors and business rules correctly. Start from requirements and test oracles, decompose into test conditions, choose suitable data and techniques, and observe both responses and business effects. Combine positive, negative, boundary, decision table, state transition, and end-to-end flow cases according to risk. A trustworthy conclusion clearly states which requirements were tested, what evidence was collected, what remains blocked, and the limits of the executed scope.
