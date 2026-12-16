# Normal Flows, Alternative Flows, and Invalid/Exception Scenarios

## Learning Objectives

A requirement such as "customers can place an order" typically describes a business goal, yet does not spell out every path users and the system may take. Customers may use a saved address, enter a new address, apply a promo code, select in-store pickup, or pay with another method. They may also submit an empty cart, enter an expired code, encounter out-of-stock items, or lose connection during payment.

If you test only the happiest path, many important behaviors go unverified. If you lump every scenario into a single list of errors without distinguishing intent and outcome, the team struggles to tell a valid business variant from a condition that must be rejected.

After this lesson, learners can:

- Distinguish **normal flows**, **alternative flows**, and **invalid scenarios / exception flows** in a business requirement.
- Read a business flow, identify starting points, branching conditions, return points, final outcomes, and states to preserve.
- Transform requirements and flow branches into traceable scenarios, conditions, data, expected results, and test cases.
- Design tests for success paths, valid variants, rejected inputs, and errors arising during processing.
- Spot ambiguous areas in specifications, especially when the system encounters dependency errors, repeated actions, or indeterminate transaction outcomes.

## 1. Why Describe Multiple Flows?

Consider the short requirement: "Logged-in customers can place an order from their cart." A single test case creating one order with complete data proves only that one path works. It does not answer:

- Can a customer place an order using a saved shipping address?
- If a customer chooses in-store pickup, how do total price and order status change?
- How is a valid promo code applied? How must an expired code be handled?
- If a product runs out of stock right before order confirmation, how does the system respond?
- If the payment gateway does not respond, does the system create duplicate transactions or orders when the customer retries?
- If the user submits the form twice, is the final state consistent?

These questions lead to three flow groups that must be clarified:

1. **Normal flow (main success scenario):** the typical path to achieve the business goal when expected conditions are all met.
2. **Alternative flow:** another path permitted by business rules, usually triggered by a user choice or branching condition; it may rejoin the main flow and still achieve the goal.
3. **Invalid scenario or exception flow:** inputs, states, or incidents preventing a step from continuing normally. The system must reject, notify, recover, cancel, or handle per defined rules.

These three groups are not three severity levels. An alternative flow may be a very common operation, such as in-store pickup. An exception flow can be handled smoothly without breaking the system. The distinction lies in **trigger conditions and expected business outcomes**.

## 2. Understanding Each Flow Type Properly

### 2.1. Normal Flow

The normal flow describes typical steps from when an actor starts a goal until the goal reaches its expected outcome. It is usually written as ordered steps alternating between user actions and system responses.

A good normal flow should specify:

- **Actor:** who or which system initiates the interaction.
- **Preconditions:** state required before the flow begins.
- **Steps:** actions and responses in sequence.
- **Postconditions:** state required when the flow completes.
- **Observable outcomes:** messages, data, states, or events confirming the goal was reached.

Example: customer is logged in, cart has in-stock items, shipping address is valid, payment is accepted; the system creates a confirmed order and displays the order ID.

The normal flow is the starting point for test design, not the entire scope. Testing only this flow causes teams to miss critical conditional branches.

### 2.2. Alternative Flow

An alternative flow describes a different execution path that is still permitted by the business. It typically triggers at a specific step in the normal flow.

Examples:

- At address selection, the customer picks a saved address instead of entering a new one.
- At delivery selection, the customer picks in-store pickup instead of home delivery.
- At price calculation, the customer applies a valid promotional code.
- At payment, the customer chooses another supported payment method.

Alternative flows usually conclude in one of three ways:

1. **Rejoin the main flow:** the branch completes a choice and continues at a later step. For example, applying a promo code then returning to review total price.
2. **Reach a different successful outcome:** the goal is achieved with different postconditions. For example, the order is created for in-store pickup with zero shipping fee.
3. **Stop intentionally by user choice:** e.g., the user cancels placing the order before confirmation. This is a system-supported outcome, not necessarily a bug.

An alternative flow is not inherently an "error flow." It is part of required behavior. Therefore, expected results, data, and post-branch states must be defined just like for the normal flow.

### 2.3. Invalid Scenarios and Exception Flows

Invalid scenarios arise when inputs or states fail to satisfy business rules or data constraints. Examples: empty cart, unsupported address, expired promo code, or order quantity exceeding limits.

Exception flows are broader: they can arise from system or dependency failures even when the user supplied valid data. Examples: inventory service timeout, database unavailable, or payment gateway unresponsive.

The system may respond in several ways depending on rules:

- Reject the action and explain what condition needs fixing.
- Let the user edit data and continue.
- Preserve current state and allow retrying.
- Roll back partial work and release reserved resources.
- Move the transaction to a pending-verification state if the final result is unknown.
- Log the error for operations investigation without exposing internal details to the user.

Do not infer policy solely from UI error messages. Requirements must specify what happens to the order, inventory, payment, and data when a step fails.

### 2.4. Comparison Table

| Criterion | Normal Flow | Alternative Flow | Invalid Scenario / Exception Flow |
| --- | --- | --- | --- |
| Trigger condition | Typical conditions are all satisfied | Another valid choice or condition | Rule violation, missing condition, or incident |
| Purpose | Achieve goal via primary path | Achieve goal via another permitted path | Reject, stop, recover, or handle safely |
| Outcome | Typically succeeds per main postconditions | May succeed or intentionally cancel | May be rejected, blocked, pending, or recovered |
| Examples | Delivery and successful payment | In-store pickup; valid promo code | Expired code; out of stock; payment timeout |
| Testing focus | Main steps and postconditions | Branch point, return point, and distinct outcomes | Rejection conditions, messages, states, and side effects |

## 3. Running Example: Online Ordering

To illustrate, we use a hypothetical set of business rules. This is a learning example; in real projects, policies for stock reservation, payment windows, refunds, and cancellations must be confirmed from product requirements.

**Goal:** customer purchases items in cart and receives order confirmation.

**Preconditions of the normal flow:**

- Customer is logged in.
- Cart contains at least one product.
- Products and prices are active.
- A valid fulfillment method is available.
- Environment can reach required services.

**Normal flow — delivery and successful payment:**

| Step | Actor / System | Action |
| --- | --- | --- |
| 1 | Customer | Opens cart and selects proceed to checkout. |
| 2 | System | Validates cart, prices, and product availability. |
| 3 | Customer | Selects or enters shipping address. |
| 4 | System | Verifies address is deliverable and calculates shipping fee. |
| 5 | Customer | Selects a supported payment method. |
| 6 | System | Displays final total and fee/discount breakdown. |
| 7 | Customer | Reviews info and confirms order. |
| 8 | System | Re-validates critical conditions, creates order in appropriate status, and reserves stock per policy. |
| 9 | System / payment provider | Executes payment request and receives acceptance result. |
| 10 | System | Records result, updates order per rules, and displays order ID with confirmation. |

**Illustrative postconditions:** exactly one order is created for the confirmation attempt; total price and fulfillment method are stored accurately; order status reflects payment result; inventory and payment transaction are consistent per agreed policy.

Do not write postconditions merely as "displays success message." The message is one output; data state and business effects determine whether the system truly completed properly.

## 4. Constructing Alternative Flows from Branch Points

Each alternative branch should specify **which step it starts from, what triggers it, its own steps, where it returns, or its end result**. Examples below continue the ordering flow.

### A1 — Use a Saved Address

- **Starts at step 3** of the normal flow.
- Customer picks a saved address.
- System loads the address and verifies it remains valid and within service area.
- If valid, system continues at step 4 to compute shipping fee.
- If address is no longer supported, transition to the invalid address handling flow (E2).

This is a valid alternative flow when the address is accepted. No completely separate checkout process is needed; simply describe the difference and the return point.

### A2 — Apply a Valid Promo Code

- **Starts at step 6**, before customer confirms total.
- Customer enters promotional code.
- System checks expiration, eligibility criteria, qualifying products, and usage limits.
- If valid, system recalculates discount and total, showing adjusted amounts.
- Returns to step 6 for customer to review new total, then proceeds to step 7.

What needs verification is that the total is recalculated correctly, the code is applied exactly once, and the customer gets to confirm the new amount. A toast saying "code applied" is insufficient if the payable amount stays wrong.

### A3 — In-Store Pickup

- **Starts at step 3 or step 4**, depending on screen design.
- Customer chooses in-store pickup method.
- System displays available pickup locations.
- Customer chooses a pickup point; system verifies it can fulfill the order.
- Shipping fee is replaced by the corresponding pickup fee policy (e.g., 0 VND per hypothetical rule).
- Continues at step 5 to choose payment method.

This branch is still a success flow, yet order data and postconditions differ: order must store the right pickup location and must not generate a home-delivery request if in-store pickup requires no home shipping.

### A4 — Choose Another Payment Method

- **Starts at step 5**.
- Customer picks another method from the supported list.
- System verifies the method is available for the current order and region.
- If supported, system continues at step 6 with any method-specific fee or verification rules.

Do not check only that the method appears in the list. Verify it can be used under proper conditions and creates accurate transaction states.

## 5. Identifying Invalid Scenarios and Exception Flows

A good exception flow does not stop at "display error." It describes trigger condition, response, post-processing state, and how to proceed if possible.

### E1 — Empty or Expired Cart

- **Detected at step 2:** cart has no items or cart session expired.
- System does not create an order.
- System informs that cart needs updating and directs user to view items again.
- Expected outcome: no new order, no stock reservation, and no payment transaction.

### E2 — Invalid or Out-of-Area Address

- **Detected at step 4:** address misses required fields, has invalid format, or falls outside delivery zone.
- System highlights fields to fix or notifies that the area is unserved.
- User may enter another address or choose another fulfillment method if business allows.
- Expected outcome: order is not confirmed with an invalid shipping fee.

### E3 — Invalid Promo Code

- **Detected in branch A2:** code does not exist, is expired, exceeded usage limit, or does not apply to items.
- System rejects the code and explains in user-actionable terms.
- Rules must define: preserve cart and pre-discount total; user may edit code, remove code, or continue without code.
- Expected outcome: rejected code neither miscalculates total nor grants an out-of-policy discount.

An invalid code is an input data error that does not necessarily break the entire checkout process. The user can proceed without a code. Thus, this can be a recoverable rejection branch rather than terminating all checkout flows.

### E4 — Product Out of Stock Before Confirmation

- **Detected at step 2 or step 8:** item just went out of stock or remaining quantity is below order quantity.
- System does not confirm quantities exceeding available supply.
- System informs which items/quantities need adjusting and updates cart per rules.
- Expected outcome: no confirmed order created for unavailable quantities; no negative inventory held.

The key is re-checking stock at the right moment. Showing "in stock" earlier does not guarantee stock remains when the customer confirms.

### E5 — Payment Declined

- **Detected at step 9:** provider returns an explicit decline result.
- System does not mark the order as paid.
- System informs that payment method failed and guides selecting another method or retrying per policy.
- System handles reserved inventory per confirmed rules: continue holding within allowed window or release.
- Expected outcome: no "paid" order status when transaction is declined; no successful charge recorded.

### E6 — Payment Gateway Timeout or Indeterminate Response

- **Detected at step 9:** system receives no response in time.
- Cannot assume payment failed: provider may have processed the transaction while the response was lost in transit.
- System must query transaction status using reference ID or idempotency key per design.
- While outcome is unknown, order may sit in pending verification; system must not initiate a fresh charge solely because the user clicked again.
- Expected outcome: final status reflects actual transaction; duplicate actions do not create duplicate charges or orders.

This example shows "technical error" must be specified as a business flow. If requirements only say "on timeout, show error," the team does not know whether the order exists, whether inventory stays held, or whether the customer can safely retry.

### E7 — User Submits Request Multiple Times

- **Detected on duplicate confirmation submits:** user clicks button repeatedly, browser resends request, or network causes client retry.
- System uses suitable deduplication mechanisms, e.g., idempotency key or unique request ID.
- Expected outcome: the same logical operation does not create multiple orders or multiple charges.

Do not assume disabling a UI button is sufficient. Requests can be sent from multiple tabs, different clients, or network-layer retries.

### E8 — Login Session Expires During Checkout

- **Detected before confirmation or on request submit:** session is no longer valid.
- System prompts for re-authentication per policy.
- After re-authenticating, cart data and user details are handled per session-preservation rules.
- Expected outcome: request is not executed under an unauthenticated identity; no unintended order is created.

## 6. Overview Diagram of Branches

The diagram below simplifies the ordering flow and illustrates only several key branch points. Branches labeled A are valid variants; branches labeled E describe rejection conditions or incidents to handle.

```mermaid
flowchart TD
    S([Start]) --> C[Validate cart]
    C -->|In stock and active| A[Choose fulfillment method]
    C -->|Empty / expired cart| E1[Notify, do not create order]
    A -->|Delivery| D[Validate address]
    A -->|In-store pickup - A3| P[Select pickup point]
    D -->|Valid address| F[Calculate fees and total]
    D -->|Out of zone / bad data - E2| E2[Allow editing address]
    P --> F
    F --> V{Promo code?}
    V -->|None| T[Select payment]
    V -->|Valid code - A2| R[Recalculate total]
    R --> T
    V -->|Invalid code - E3| X[Notify, keep valid total]
    X --> T
    T --> Q{Payment result}
    Q -->|Accepted| OK[Order confirmed]
    Q -->|Declined - E5| NO[Do not record as paid]
    Q -->|Timeout - E6| WAIT[Await transaction verification]
    OK --> FIN([End])
    E1 --> FIN
    NO --> FIN
    WAIT --> FIN
```

Diagrams do not replace detailed specifications. When writing test cases, still specify which step re-validates data, which branches return to the main flow, and which states must be preserved or rolled back.

## 7. From Flow Descriptions to Test Scenarios

A practical approach is tabulating flows first, then converting each flow into one or more scenarios. Each scenario needs trigger condition, data, action, and expected result.

| Scenario ID | Flow / Condition | Main Expected Result |
| --- | --- | --- |
| SC-01 | Normal flow: delivery, payment succeeds | One order confirmed; total and status accurate |
| SC-02 | A1: select valid saved address | Correct address used; proceeds to fee calculation and order |
| SC-03 | A2: valid promo code | Discount and total accurately computed; user confirms new amount |
| SC-04 | A3: in-store pickup | Accurate pickup point stored; pickup fee policy applied |
| SC-05 | A4: another payment method | Method accepted under appropriate conditions |
| SC-06 | E1: empty cart | No order created, no stock held, no payment |
| SC-07 | E2: address outside delivery area | Delivery not confirmed; allows editing or picking another method if available |
| SC-08 | E3: expired promo code | Code rejected; total not wrongly discounted |
| SC-09 | E4: out of stock before confirmation | Does not confirm unavailable quantity; no negative stock held |
| SC-10 | E5: payment declined | Not marked paid; stock hold handled per policy |
| SC-11 | E6: payment timeout | No duplicate charge; pending status handled and reconciled |
| SC-12 | E7: duplicate confirmation submit | One logical operation creates at most one order/transaction |
| SC-13 | E8: session expired | Unauthenticated request rejected; data preserved per rules |

Each branch does not always correspond 1-to-1 with a single test case. One branch may need multiple cases for boundary values or roles. Conversely, one case can test multiple steps along a single path if objectives and outcomes stay clear.

### 7.1. Marking Start Points and Return Points

When an alternative flow starts mid-way in the main flow, reference it explicitly, e.g., "A2 starts at step 6; after applying a valid code, returns to step 6 to confirm total." This prevents test authors from accidentally skipping steps before or after the branch.

If a branch ends early, document its postconditions. For instance, with an empty cart, verify not only the error message but also that no new order or payment transaction occurred.

### 7.2. Distinguishing Invalid Data from System Errors

An expired promo code is input failing a business rule. A payment gateway timeout is a communication failure. Both can stop the main path from proceeding, yet testing differs:

- For invalid data, verify validation rules, messages, ability to correct input, and absence of unauthorized side effects.
- For system failures, verify timeouts, retries, indeterminate states, logging, recovery, and transaction consistency.

Lumping both into a single "order failed" case loses vital information about cause and required system reaction.

## 8. Useful Test Design Techniques for Branches

### 8.1. Equivalence Partitioning

Group data processed under the same rule, then select representatives per group. Example for promo codes:

| Data Partition | Example | Expectation |
| --- | --- | --- |
| Existing, active, eligible code | `SALE10` valid for items in cart | Applied with accurate discount |
| Non-existent code | `UNKNOWN` | Rejected; total unchanged |
| Expired code | Code with expiry date before current date | Rejected |
| Not-yet-effective code | Code valid starting tomorrow | Rejected or displays not-yet-active per requirement |
| Valid code but items ineligible | Code valid only for another product group | Rejected for those items |

These partitions are examples. Real rules may let not-yet-active codes be saved or show different reasons; expected results must come from agreed requirements.

### 8.2. Boundary Values

Flows often have threshold conditions: minimum quantity, minimum order value for free shipping, promo usage limits, or expiration timestamps. Test just below, right at, and just above thresholds.

For example, a promo code requires an order of at least 500,000 VND:

| Order Value | Expectation If Condition Is "500,000 VND and Above" |
| ---: | --- |
| 499,999 VND | Ineligible |
| 500,000 VND | Eligible |
| 500,001 VND | Eligible |

For time, test immediately before, at, and immediately after expiration in the defined time zone and time rule. Do not implicitly rely on the tester machine's clock if the system uses a different time zone.

### 8.3. Decision Tables

When outcomes depend on multiple conditions, decision tables prevent missing combinations. Abbreviated example for applying codes:

| Condition / Rule | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Code exists | Yes | Yes | No | Yes |
| Code active | Yes | No | — | Yes |
| Order eligible | Yes | — | — | No |
| Apply discount | Yes | No | No | No |
| Total discounted | Yes | No | No | No |
| Display rejection reason | — | Expired | Not found | Ineligible |

Symbol `—` means the condition need not be evaluated to decide that rule. In real tables, include usage limits, user eligibility, excluded items, and stacking rules if business rules specify them.

### 8.4. State Transition Testing

Business branches often change state. Identify prior state, trigger event, and expected next state.

| Current State | Event / Condition | Expected Next State |
| --- | --- | --- |
| Active cart | Customer confirms valid order | Order created in pending/awaiting-payment state per design |
| Order awaiting payment | Provider confirms payment | Order transitions to paid/confirmed per rules |
| Order awaiting payment | Provider declines | Order remains pending or transitions to failed/cancelled per policy |
| Order awaiting payment | No response received | Order moves to pending-verification or specified state |
| Paid order | Client resends same request | No new transaction or order created |

Do not invent state names for a real product. This table illustrates logic needing confirmation. Notably, `timeout` is not necessarily equivalent to `declined`; the system might not yet know whether the provider processed it.

### 8.5. Branch and Path Coverage

One way to assess coverage is checking whether required branches have test cases. For example, if checkout has branches for delivery, in-store pickup, valid code, invalid code, payment accepted, declined, and timeout, there must be ways to prove each major branch executed or was explicitly logged as unrunnable.

Branch coverage does not mean testing every possible combination. With 5 independent conditions, combinations grow fast. Prioritize combinations by risk, business rules, and condition interactions. Document excluded combinations and rationale.

## 9. Writing a Test Case from a Flow

A test case can follow this structure:

```text
Test ID:
Test case name:
Related requirement / criterion:
Flow: Main / Alternative A# / Exception E#
Preconditions:
Test data:
Execution steps:
Expected result at each key step:
Postconditions / data state:
Evidence to collect:
```

Example:

```text
Test ID: ORDER-E6-01
Name: Do not create duplicate charge when payment response times out
Requirement: After timeout, system must verify transaction status before attempting another charge.
Flow: Exception E6 at step 9
Preconditions:
- Customer is logged in with a valid cart.
- Test payment provider can simulate receiving the request while response times out.
Data:
- Unique cart ID and request ID.
- Defined payment amount.
Execution steps:
1. Confirm checkout and submit payment request.
2. Simulate timeout after provider recorded the request.
3. Resend the same request or refresh page as a user might.
4. Inspect transaction status and order status.
Expected results:
- System does not submit a new charge transaction for the same logical action.
- Order stays in pending-verification until a reliable result arrives.
- After reconciliation, order status accurately reflects provider outcome.
Postconditions:
- At most one charge transaction for the same request ID.
Evidence:
- Order ID, transaction ID, correlation logs, and request submission count.
```

This example requires a mock/sandbox environment where response-loss timing can be controlled. Do not attempt real-money transactions merely to simulate timeouts. Data and evidence must be generated in authorized test environments.

## 10. Acceptance Criteria for Flows

Acceptance criteria describe observable conditions determining whether a requirement is met. Criteria should cover the main flow and key branches rather than a vague statement like "order succeeds."

Examples in Given–When–Then structure:

**Normal flow**

```text
Given customer is logged in, cart has in-stock items
And shipping address is within service area
And payment method is supported
When customer confirms order and payment is accepted
Then system creates exactly one order
And total amount, address, and payment method are stored accurately
And order has status reflecting successful payment
And customer receives order ID
```

**Alternative flow — in-store pickup**

```text
Given customer has a valid cart
And at least one pickup location is available
When customer selects in-store pickup and confirms order
Then order stores the selected pickup location
And system applies pickup fee policy
And creates no home-delivery request
```

**Invalid scenario — expired promo code**

```text
Given customer has a valid cart
And promo code is expired
When customer applies code
Then system rejects code and displays appropriate info
And total amount is not reduced
And customer can proceed without code if policy allows
```

**Exception — payment timeout**

```text
Given order is awaiting payment
And provider received request but response did not arrive on time
When system handles timeout and customer retries same operation
Then system queries transaction status by reference ID
And creates no duplicate charge transaction
And order stays pending until result is verified
```

Examples above assume specific policies for illustration. If the product has different policies, update criteria before writing test cases. Given–When–Then is a way to express criteria; the format itself does not ensure requirements are clear enough.

## 11. Common Mistakes When Describing Flows

| Description Mistake | Why It Hurts Testing | Improvement |
| --- | --- | --- |
| Describing only the normal flow | Misses valid variants and key failures | List branch points, conditions, and exceptions |
| Calling every non-main branch an error | May wrongly reject a valid business option | Determine whether branch is permitted by business or must be rejected |
| Writing "system shows error" | Unclear which message, state, or whether recoverable | Describe response, state, side effects, and next steps |
| Not numbering or referencing steps | Unclear where branches start and return | State source step, re-entry point, and termination |
| Not writing postconditions | Checks only UI, missing data and transactions | Define state after every outcome |
| Failing to distinguish payment decline from timeout | Can mis-mark orders or double charge | Describe explicit vs. indeterminate outcomes separately |
| Failing to check repeated operations | Can create duplicate orders or transactions | Test idempotency, retries, and final state |
| Using "works properly" as criterion | Cannot determine PASS/FAIL | Write observable and measurable conditions |
| Hiding assumptions inside test data | Others cannot reproduce results | Record preconditions, data, and related policies |

## 12. Review Checklist Before Creating Test Cases

For each business requirement, review:

1. **Goal:** Which user or system goal does the flow serve?
2. **Main flow:** Is the typical path described from preconditions to postconditions?
3. **Branch points:** Does every key choice or condition have its own branch?
4. **Validity:** Which branches are permitted by business; which inputs must be rejected?
5. **Exceptions:** Are dependency errors, timeouts, disconnects, session expiry, and repeated actions considered?
6. **Step references:** Does every branch have clear start, return, or end points?
7. **Outcomes:** Are expected messages, states, data, and side effects defined?
8. **Recoverability:** Can users fix data, retry, cancel, or proceed another way?
9. **Consistency:** Can order, inventory, payment, and notifications be verified independently?
10. **Traceability:** Is each scenario linked to its corresponding requirement or acceptance criterion?
11. **Prioritization:** Which high-risk or high-impact branches need testing first?

It is unnecessary to describe every rare combination as a separate flow. Select branches based on business rules, risk, usage frequency, and deviation impact. If a rule is unconfirmed, mark it as a question needing clarification rather than turning an assumption into an expected result.

## 13. Self-Check Exercise

An online store has a requirement: customers can buy in-stock items, choose delivery or in-store pickup, and pay via a supported method. Promo codes apply only when active and the order meets eligibility conditions. If payment is declined, the order must not be marked paid.

Classify the following situations into **normal flow**, **alternative flow**, **invalid scenario**, or **exception flow**. Then state one expected result to verify.

**Situation A.** Customer uses a saved home address, valid cart, and payment succeeds.

**Situation B.** Customer chooses in-store pickup instead of home delivery; pickup point is available.

**Situation C.** Customer enters an expired promo code; system rejects the code and still allows ordering at original price.

**Situation D.** Product goes out of stock after customer opens cart but before order confirmation.

**Situation E.** Payment provider received transaction but response timed out.

**Situation F.** Customer clicks confirm twice because the page responds slowly.

<details>
<summary>Suggested Answers</summary>

- **A — Normal flow** if this is the specified primary path. Outcome: one order confirmed with saved address and accurate payment data.
- **B — Alternative flow.** This is a valid business choice. Outcome: order saves the right pickup point and applies corresponding fee policy.
- **C — Recoverable invalid scenario.** Code is rejected yet purchase flow can continue. Outcome: total is not discounted and user is notified appropriately.
- **D — Invalid scenario due to business state change.** Outcome: do not confirm out-of-stock quantities and do not hold negative inventory.
- **E — Technical exception flow with indeterminate outcome.** Outcome: system verifies transaction, avoids duplicate charges, and maintains appropriate pending state.
- **F — Exception flow / race condition to verify.** Outcome: same logical operation does not create two orders or two transactions.

</details>

## Takeaways

Normal flows describe the typical path to achieve a goal. Alternative flows describe other ways still permitted by the business. Invalid scenarios and exception flows describe rejection conditions or incidents the system must handle safely under control. When writing requirements, explicitly specify **trigger conditions, start step, return or end point, expected outcome, and post-processing state**. When turning flows into test cases, verify both visible behavior and underlying data and business impacts so conclusions rest on solid ground.
