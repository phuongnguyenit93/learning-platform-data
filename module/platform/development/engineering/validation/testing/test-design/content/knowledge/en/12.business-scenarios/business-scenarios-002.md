# Main Flow, Alternative Flows, and Exception Scenarios

## Learning Objectives

After this lesson, you will be able to analyze a requirement into a business scenario with clear actors, goal, and outcomes; describe the main flow, alternative flows, and exception scenarios; identify branch points, trigger conditions, outcomes, and how control returns to the main flow; convert each branch into test cases with data and expected results; and maintain traceability from business rules to scenarios, test cases, and execution evidence.

## 1. What Is a Business Scenario?

A **business scenario** describes a situation of using a product to achieve a business goal. A scenario specifies who performs it, under what conditions it starts, how they interact with the system, and what business outcome must be achieved.

For example, for an online purchasing feature, the goal may be "a customer places an order and completes payment successfully". The main flow describes the normal path to complete the goal. An alternative flow describes another valid way to achieve the goal or complete a business variant. An exception scenario describes how the system reacts when a condition is not met, an operation fails, or a dependency does not behave as expected.

Business scenarios help the testing team see the entire journey instead of looking only at individual screens or individual APIs. They show how steps relate to each other, where data is created and modified, and where risks can arise.

A sufficiently clear scenario typically includes:

- **ID and name:** a unique identifier stating the business goal.
- **Actor:** the initiating user, role, or system.
- **Goal:** what the actor wants to accomplish.
- **Preconditions:** state and data that must exist before starting.
- **Trigger:** the event that starts the scenario.
- **Main flow:** the steps of the normal path.
- **Alternative flows:** other valid branches.
- **Exception scenarios:** branches handled when errors occur or conditions are not met.
- **Final outcome:** the business state that must exist afterward.
- **Related rules and requirements:** the basis for determining behavior.
- **Data and evidence:** information to prepare, observe, and retain during testing.

Not every scenario needs many branches. If the business logic is simple, one main flow and a few exception cases may suffice. What matters is that meaningful branches are identified and have confirmed outcomes.

## 2. Distinguishing Main Flow, Alternative Flows, and Exception Scenarios

All three flow types start from a business goal, yet they describe different courses of events.

| Flow type | Meaning | Purchasing example |
|---|---|---|
| **Main flow** | The normal path when expected conditions are all met and the goal completes. | Customer selects items, enters address, chooses shipping, pays successfully, and receives order confirmation. |
| **Alternative flow** | A valid business variant, usually triggered by a different choice or condition; may return to the main flow or end in another valid outcome. | Customer selects cash on delivery instead of online payment. |
| **Exception flow** | Handling branch when a condition is not met, data is invalid, an operation fails, or a dependent service encounters an issue. | Payment gateway declines the transaction or times out. |

### 2.1. Main flow

The main flow describes the basic path leading to the goal. Each step should represent a significant action or event together with the required system response.

The main flow typically assumes:

- The actor has permission to perform the business operation.
- Preconditions are already satisfied.
- Input data is valid.
- Dependent services operate under normal conditions.
- No exception event alters the flow.

The main flow serves as the reference point for identifying branch points. However, it should not be described as though every user or every execution must follow the exact same path. Valid choices and exceptions should be modeled separately.

### 2.2. Alternative flow

An alternative flow is a business variant supported by the system. It can occur because the user selects a different way of proceeding, because the data belongs to another category, or because policy permits multiple ways to accomplish the goal.

Examples:

- Customer pays with an e-wallet instead of a card.
- Customer chooses store pickup instead of home delivery.
- User logs in via federated authentication instead of a password.
- Staff approves via a streamlined workflow when the record meets eligibility criteria.

An alternative flow may:

- Return to a specific step in the main flow.
- Continue from a later step.
- End with the same business outcome achieved via a different execution path.
- End with another valid business outcome, such as an order created in awaiting-payment status.

Not every branch different from the main flow should be called an exception. If the system actively supports a valid option, it is usually an alternative flow.

### 2.3. Exception scenario

An exception scenario describes handling when the system cannot proceed along the expected path or must reject an operation. An exception does not have to be a technical error. A request rejected due to missing permissions or exceeding a limit is also an exception branch from a scenario perspective.

Examples:

- User enters data in an invalid format.
- Account is locked.
- Product goes out of stock before order confirmation.
- Payment is declined by the bank.
- Delivery service is unresponsive.
- A retried request risks duplicate processing.
- Data is modified by a concurrent transaction.

For each exception, clarify the trigger condition, response, data state, retry or recovery capability, and how it terminates. Writing only "display error" is insufficient if the system may have already created an order, reserved inventory, or sent a request to an external service.

## 3. How to Identify Branch Points

A branch point is a step where subsequent behavior depends on a choice, state, or condition outcome.

Read through the main flow and ask at each step:

- Does the user have multiple valid options?
- Can data belong to multiple classes that change behavior?
- Can a business condition pass or fail?
- Can an external service return different outcomes?
- Can a timeout, connection loss, or delayed response occur?
- Can an operation be sent repeatedly or executed concurrently?
- Can the object's state change between check time and update time?

The answers usually lead to alternative flows or exception scenarios.

### 3.1. Classifying branch points by cause

| Cause | Common branch type | Example |
|---|---|---|
| User choice | Alternative flow | Choosing store pickup or home delivery. |
| Different valid data class | Alternative flow | A member-tier customer receives a dedicated discount tier. |
| Business rule not met | Business exception | Order is below the minimum threshold. |
| Invalid data | Input exception | Postal code has invalid format. |
| Dependent service failure | Technical exception | Payment gateway returns error or times out. |
| Concurrent state change | Contention exception | Product just went out of stock due to another order confirmed earlier. |
| Repeated operation | Alternative or exception per contract | User resends order creation request after losing the response. |

The same condition may be classified differently depending on the business goal and how the product defines it. For example, cash on delivery is a supported option; a payment gateway error when a customer chooses card payment is an exception. Base classification on rules and branch meaning, not merely on differing from the main flow.

### 3.2. Breaking a branch into clear steps

Each branch should specify:

1. **Start point:** the step or event in the main flow where the branch triggers.
2. **Condition:** what causes the branch to happen.
3. **Action:** what the user or system does.
4. **Response:** what the system returns or displays.
5. **State:** what state the data and resources are in after the branch.
6. **Continuation point:** which step it returns to, where it ends, or which decision it awaits.
7. **Evidence:** how to verify the branch executed properly.

For example, the "payment declined" branch needs to clarify whether the order is kept in awaiting-payment status or cancelled; whether inventory is held for a window or released immediately; and whether the user can switch payment methods. These outcomes must come from confirmed rules.

## 4. Process for Describing a Business Scenario

### Step 1: Define goal and scope

Write the goal in one sentence expressing business value, for example: "The customer completes placing an order containing in-stock products."

Define the start point and end point of the scenario. Do not expand into out-of-scope activities unless they affect the outcome to be tested.

### Step 2: Identify actors and involved systems

Specify who initiates, who approves, and which systems participate. These may include end users, operations staff, the payment system, inventory service, or notification system.

Distinguish the primary actor from dependent systems. The primary actor pursues the business goal; dependent systems provide part of the capability for the goal to complete.

### Step 3: Record preconditions and trigger

Preconditions describe the state that must exist before starting, such as customer logged in, cart containing at least one item, and valid delivery address.

The trigger is the event that starts the scenario, such as the customer selecting "Place Order". Do not confuse preconditions with the result of the first step.

### Step 4: Write the main flow

Write in chronological order. Each step should have a meaningful action and response.

Avoid over-specifying mouse-level actions such as "click the button in the top-right corner" when the goal is a business description. Specific UI instructions belong to test procedures and can change when UI design changes.

### Step 5: Find alternative options

At each step, identify other valid options. Attach branch IDs, trigger conditions, and return steps if applicable.

For example, at the payment method selection step, the user may choose card, e-wallet, or cash on delivery. Each method may have its own processing steps and different resulting states.

### Step 6: Find exception scenarios

Examine invalid data, insufficient permissions, unmet business conditions, unresponsive services, timeouts, concurrent conflicts, and repeated operations. For each case, define rejection behavior, data state, and recoverability.

### Step 7: Confirm unclear outcomes and rules

Cross-check each branch against authoritative requirements or decisions. If it is unclear whether the system must retain or cancel an order after payment failure, record a clarification question. Do not pick a behavior on your own as the official expected result.

### Step 8: Convert branches into test cases and trace

Create test cases for meaningful branches, choose representative data, record expected results, and link to requirements, conditions, or rules. Determine which branches need manual, automated, or integration testing.

## 5. End-to-End Example: Online Ordering

Suppose the business owner has confirmed the following illustrative rules:

- An active customer can order in-stock products.
- An order requires a valid shipping address if home delivery is chosen.
- The customer can choose home delivery or store pickup.
- Online payment must be confirmed successful before the order transitions to `PAID`.
- If the customer selects cash on delivery and meets eligibility conditions, the order can be created in `COD_PENDING` status.
- If online payment is declined, the order remains in `PAYMENT_FAILED` status so the customer can choose another method per policy.
- If a payment request times out and the gateway outcome is indeterminate, the system must query the transaction before resending to avoid recording duplicate payments.
- When a product goes out of stock before order confirmation, the system must not create a confirmed order for quantities exceeding available stock.

These are hypothetical rules confirmed for this learning example. When applying to a real product, use the approved statuses, payment policies, inventory rules, and COD conditions.

### 5.1. Scenario information

| Field | Content |
|---|---|
| Scenario ID | BS-ORDER-001 |
| Name | Customer places order and chooses delivery/payment method |
| Primary actor | Active customer |
| Involved systems | Cart, orders, inventory, delivery, payment |
| Goal | Create a valid order with a supported delivery and payment method |
| Preconditions | Customer is logged in; cart has products; products and quantities are recorded; required services are ready |
| Trigger | Customer confirms the place-order action |
| Success outcome | Order is created in the status appropriate for the payment method; order data and quantities are consistent |
| Related requirements | Rules for ordering, inventory, address, pickup/delivery method, and payment |

### 5.2. Main flow: home delivery and successful online payment

1. Customer opens the cart and reviews selected items.
2. System checks products, quantities, and current prices.
3. Customer selects a saved shipping address or enters a valid new address.
4. System determines the delivery zone and available delivery methods.
5. Customer chooses home delivery and an online payment method.
6. System calculates total amount, fees, and promotions per confirmed rules.
7. Customer confirms placing the order.
8. System rechecks inventory and ordering conditions before confirming.
9. System creates the order in awaiting-payment status and initiates the payment request.
10. Payment gateway confirms the transaction succeeded.
11. System records the payment, transitions the order to `PAID`, and updates inventory status per rules.
12. System displays the order ID and sends confirmation via the configured channel.

The final outcome must be verified from both the customer's perspective and business data: the order exists for the right customer, right products, and right quantities; payment status is `PAID`; the amount is recorded exactly once; inventory status is appropriate; confirmation details contain the exact order ID.

### 5.3. Alternative flow A1: store pickup

**Start point:** step 3 of the main flow, when the customer selects the fulfillment method.

**Condition:** the selected store supports the products and can accept orders per rules.

1. Customer selects "Store pickup".
2. System displays eligible stores.
3. Customer selects a store.
4. System checks fulfillment capability at the selected store.
5. System saves pickup location and estimated time if policy requires.
6. Scenario returns to step 5 of the main flow for the customer to choose a payment method.

**Outcome:** the order is linked to the selected pickup store; no home delivery request is created; payment steps proceed per the selected method.

**Points to check:** store does not support the product, store stops accepting orders, or fulfillment capability changes before confirmation. If these cases are supported by selecting another store, that is a subsequent alternative branch; if the system rejects because no option remains, that is an exception.

### 5.4. Alternative flow A2: cash on delivery

**Start point:** step 5 of the main flow.

**Condition:** customer, address, and order meet confirmed COD policy.

1. Customer selects the "Cash on delivery" method.
2. System checks delivery zone, order value, and COD eligibility rules.
3. System displays the amount to collect upon delivery.
4. Customer confirms placing the order.
5. System rechecks inventory and ordering conditions.
6. System creates the order in `COD_PENDING` status.
7. System displays the order ID and pickup/delivery instructions.

**Outcome:** order is created in awaiting-collection-on-delivery status; no successful online payment transaction is recorded.

This flow ends with a valid business state different from `PAID`. Do not use the criterion "order must be PAID" for a COD test case if the rules specify `COD_PENDING` as the expected status.

### 5.5. Exception scenario E1: product goes out of stock before confirmation

**Start point:** step 8 of the main flow.

**Condition:** available inventory changed due to another order or transaction.

1. System rechecks available quantity.
2. System detects insufficient remaining quantity.
3. System does not confirm an order exceeding available stock.
4. System notifies that the product or quantity can no longer be fulfilled.
5. System retains or updates the cart per confirmed rules.
6. Customer can adjust quantities, select other products, or stop the operation.

**Outcome:** no confirmed order exceeds inventory; reservation or stock data is not wrongly deducted.

It must be clarified whether the system creates a draft order, keeps remaining items, or clears the entire cart. If requirements do not specify this yet, record an open question and do not finalize the expected result for that part.

### 5.6. Exception scenario E2: payment is declined

**Start point:** step 10 of the main flow.

**Condition:** payment gateway returns an explicit decline result.

1. System receives the declined payment result.
2. System records failed payment status under the transaction ID.
3. Order transitions to `PAYMENT_FAILED` per example rules.
4. System displays appropriate failure information.
5. Customer can select another method or retry per policy.
6. If the customer selects another method, the scenario returns to step 5; if the customer stops, the scenario ends with the order in the specified status.

**Outcome:** no successful payment is recorded; no double charge occurs; order and inventory remain in states consistent with the hold policy.

Inventory reservation during payment wait and the release timing if the customer does not continue must be tested separately. This is a rule that may require a concrete time limit.

### 5.7. Exception scenario E3: payment request times out

**Start point:** step 10 of the main flow.

**Condition:** system does not receive a response within the timeout window; the outcome at the payment gateway is indeterminate.

1. System records the sent payment request and reference/correlation ID.
2. System marks the payment result as indeterminate or awaiting lookup per the confirmed model.
3. System does not send a new payment request that could create a duplicate transaction.
4. System queries transaction status using the reference ID or awaits confirmation callback mechanisms.
5. If the result is success, the system records the payment exactly once and updates the order.
6. If the result is failure, the system transitions to the specified failure status and allows follow-up handling.
7. If still no result is available, the system keeps pending status and displays appropriate info; reconciliation continues per policy.

**Outcome:** no duplicate payment; order status is not prematurely concluded as success or failure without basis.

Timeout differs from payment decline. Decline is a known outcome; timeout may leave an indeterminate outcome because the external service processed it while the response was lost. Test cases must distinguish these two situations.

### 5.8. Exception scenario E4: COD method is ineligible

**Start point:** step 5 of the main flow, when the customer selects a payment method.

**Condition:** customer selects COD, but the order, address, or zone does not meet confirmed COD policy.

1. Customer selects "Cash on delivery".
2. System checks COD eligibility conditions.
3. System determines at least one condition fails.
4. System rejects the COD method and notifies the reason per confirmed rules.
5. System keeps order data in unconfirmed status; does not create a COD receivable or delivery request if rules disallow it.
6. If another payment method is available, the customer can select it and return to payment selection; if not, the scenario ends in the specified status.

**Outcome:** COD is not selected for an ineligible order; no `COD_PENDING` state or unintended delivery side effect occurs.

If policy has not clarified whether switching to another method is allowed or placing the order must be cancelled, record a clarification question. Do not assume the system always preserves the cart or creates a draft order.

## 6. Modeling Relationships Between Flows

A scenario can be described using a referenced step list or a flow diagram. The goal is to clarify where a branch starts, where it ends, and whether it returns to the main flow.

General example:

    Start
      |
      v
    Check cart and inventory
      |
      +-- Insufficient stock -> E1: Notify insufficient stock
      |                           |
      |                           +--> Adjust cart / End
      |
      v
    Choose fulfillment method
      |
      +-- Store pickup -------> A1: Choose store -------+
      |                                                 |
      +-- Home delivery --------------------------------+
                                                        |
                                                        v
                                              Choose payment method
                                                        |
                             +--------------------------+----------------------+
                             |                          |                      |
                             v                          v                      v
                       Online payment               Valid COD              Invalid COD
                             |                          |                      |
                             v                          v                      v
                       Send request               A2: Create COD_PENDING   E4: Reject COD
                             |
                 +-----------+------------+
                 |                        |
                 v                        v
              Success                 Declined / Timeout
                 |                        |
                 v                 +------+------+
               PAID                |             |
                                   v             v
                            PAYMENT_FAILED   E3: Query outcome

The diagram illustrates only the main branches of the example. When implementing, add exact endpoints, return conditions, and states according to system rules.

### 6.1. Using reference codes for branches

Assigning codes to each branch helps link documentation and test cases:

- **A1, A2:** alternative flows.
- **E1, E2, E3, E4:** exception scenarios.
- **BS-ORDER-001:** overarching business scenario.
- **TC-ORDER-...:** test cases derived from branches.

Code naming can follow team standards. What matters is that codes are unique, stable, and traceable.

### 6.2. Specifying return points explicitly

If a branch returns to the main flow, explicitly state the return step. Do not write "continue the process" because readers may interpret it differently.

Examples:

- A1 returns to step 5 to select a payment method.
- E2 allows trying another method and returns to step 5.
- E1 requires adjusting the cart, then returns to step 2 to check products and quantities.
- E3 can continue processing once the lookup outcome is clear; if still indeterminate, it ends in pending state and transitions to reconciliation.

## 7. Converting Flows into Test Cases

One business scenario typically generates multiple test cases. You should not create only one case for the main flow and treat the entire scenario as tested.

### 7.1. Building a flow coverage matrix

From the ordering example, an initial matrix can be built:

| Branch ID | Trigger condition | Illustrative test case | Outcome to verify |
|---|---|---|---|
| Main | Sufficient stock; home delivery; online payment succeeds | TC-ORDER-001 | Order `PAID`, payment recorded once, order data correct. |
| A1 | Customer selects store pickup | TC-ORDER-002 | Order linked to right store, no home delivery generated. |
| A2 | COD is permitted | TC-ORDER-003 | Order `COD_PENDING`, no online payment recorded. |
| E1 | Insufficient inventory at confirmation step | TC-ORDER-004 | No confirmed order exceeding inventory. |
| E2 | Payment gateway declines | TC-ORDER-005 | `PAYMENT_FAILED`, no successful payment recorded. |
| E3 | Payment times out, outcome indeterminate | TC-ORDER-006 | Lookup before retry; no duplicate payment created. |
| E4 | COD fails policy eligibility | TC-ORDER-007 | COD rejected with outcome per confirmed rules. |

This matrix is a scope map. Each test case must be detailed with data, preconditions, actions, and expected results.

### 7.2. Example test case specification for the main flow

| Field | Content |
|---|---|
| Test case ID | TC-ORDER-001 |
| Scenario / Branch | BS-ORDER-001 / Main |
| Objective | Verify successful ordering and online payment. |
| Preconditions | Customer `ACTIVE`; product has sufficient quantity; valid shipping address; simulated payment gateway ready. |
| Data | One product, quantity 2; prices and fees per fixture; accepted test payment card. |
| Main steps | Confirm cart, select address, select home delivery, select online payment, confirm order. |
| Expected result | Order ID returned; gateway returns success; order in `PAID` status. |
| Postconditions | Order references correct customer and product; payment recorded exactly once; inventory updated per rules. |
| Evidence | Order ID, payment reference, API responses, order and inventory statuses. |

### 7.3. Example test case specification for the timeout exception

| Field | Content |
|---|---|
| Test case ID | TC-ORDER-006 |
| Scenario / Branch | BS-ORDER-001 / E3 |
| Objective | Verify the system handles timeout without creating duplicate payments. |
| Preconditions | Order in awaiting-payment status; simulated payment gateway received the request but the initial response was delayed. |
| Data | One unique payment reference; subsequent lookup outcome configured as success. |
| Main steps | Send payment request; simulate timeout; trigger transaction lookup; return success on lookup. |
| Expected result | System records successful transaction once; order transitions to `PAID`; no second payment transaction created. |
| Evidence | Correlation ID, payment reference, request send count, recorded transaction count, and order status. |

The successful lookup result in the example is one specific variant of timeout. Additional cases should be added when lookup returns failure or still has no outcome, as those branches have different states and subsequent behaviors.

## 8. Testing Coverage Across Flows

Scenario coverage is not just the number of executed steps. Clearly define what the team aims to prove.

### 8.1. Main flow coverage

Verify the normal path completes the goal, data, and final state accurately. The main flow usually serves as the baseline for alternative and exception cases.

### 8.2. Alternative flow coverage

Each important business option needs at least one representative case. If a payment method has different handling, statuses, or impacts, test it separately.

### 8.3. Exception scenario coverage

Verify exception trigger conditions, responses, data states, and continuation or recovery capabilities. For integration errors, check both the primary system side and the state in dependent services if the environment allows.

### 8.4. Return point and endpoint coverage

A branch may return to the main flow. Verify both that the branch is handled properly and that the flow resumes from the right step. Terminating branches must verify final state, retained or released resources, and information received by the user.

### 8.5. High-risk branch combination coverage

It is not necessary to test every combinatorial product if combinations are meaningless or impossible. However, consider combinations that can alter outcomes, such as payment timeout simultaneously with inventory reservation expiration, or a user resending a request while order status is indeterminate.

Choose combinations based on business rules and risk assessment. If two independent branches affect the same data, examine their impact when occurring concurrently.

## 9. Considerations When Designing Exceptions

### 9.1. Distinguish business rejections from technical errors

A business rejection is an intentional outcome per rules, such as COD not being supported in that area. A technical error is when the system or dependent service cannot process as expected, such as a dropped connection.

The two cases may display similar messages, yet they have different operational meanings and recovery paths. Test cases must distinguish origin and final state.

### 9.2. Distinguish timeouts from explicit failures

When receiving an explicit decline, the system knows the transaction did not succeed per that response. On a timeout, the system may not yet know whether the service processed it.

Therefore, do not assume timeout equals failure by default. Identify lookup mechanisms, callbacks, reconciliation, or idempotency keys to avoid creating duplicate transactions.

### 9.3. Check cross-system consistency

A business operation may update multiple systems: orders, payments, inventory, shipping, and notifications. When a step fails, verify:

- Which systems already recorded changes?
- Are there compensating or undo operations?
- Are any resources being held temporarily?
- Are final states consistent across systems?
- If processed asynchronously, which events or jobs must finish before evaluation?

Do not assume all multi-system operations run inside one atomic transaction. Base expectations on architecture and confirmed rules.

### 9.4. Check retries and repeated operations

Users may click submit multiple times, browsers may resend requests, or the system may retry automatically. Determine:

- Does the request have a deduplication identifier?
- Does resending the same request create a new record or return the previous result?
- Is the action safe when executed multiple times?
- If the first attempt timed out but was processed, what outcome must the next attempt receive?
- Are there retry limits or backoff intervals?

These are critical conditions for payments, order creation, bookings, and operations with financial or resource-reservation impact.

### 9.5. Define recovery paths and final states

For each exception, record one of the possibilities:

- User corrects data and continues.
- User chooses another option.
- System automatically retries per policy.
- System awaits outcome or reconciliation.
- Transaction is cancelled and resources are released.
- Request is escalated for staff handling.
- Scenario ends in a defined failure state.

Do not let a branch end at "display error" if data or resources were modified beforehand.

## 10. Managing Scenarios and Traceability

Each scenario and branch should have a stable code. The following management table can be used:

| Field | Content |
|---|---|
| Scenario ID | Unique code of the scenario. |
| Business objective | Business goal. |
| Actor | Primary actor and related roles. |
| Preconditions | Initial state and data. |
| Trigger | Starting event. |
| Main flow | Steps of the main flow. |
| Alternative branches | Branch IDs, conditions, steps, and return points. |
| Exception branches | Exception IDs, causes, responses, and final states. |
| Postconditions | Business state after completion. |
| Requirement references | Source requirements, rules, and decisions. |
| Test case references | Cases covering each branch. |
| Execution evidence | Actual results, logs, and evidence. |

The traceability chain can be:

**Requirement → Business rule → Business scenario → Main/Alternative/Exception branch → Test condition → Test case → Execution result / Defect**

For example, the payment timeout rule links to branch E3 of BS-ORDER-001, then to TC-ORDER-006. When a duplicate payment defect is found, the team can trace backward from the defect to the case, branch, idempotency rule, and source requirement.

When requirements change, identify which branches are affected, which test cases need updates, and which regression cases must rerun. If a branch is retired, record the decision and replacement status so obsolete cases do not continue running against expired rules.

## 11. Common Mistakes When Describing Scenarios

- **Describing only the main flow:** valid options and exceptions are missed. Review branch points at each key step.
- **Calling every branch an exception:** valid business options are treated as errors. Distinguish supported choices from situations where the system must handle failure.
- **Writing a branch without a trigger condition:** executors do not know when to run the branch. Explicitly state the starting condition or event.
- **Not specifying return points:** alternative flows become ambiguous and prone to out-of-order execution. State the continuation step or end point.
- **Checking only messages:** order, payment, inventory, or resource states may be wrong even if the message is right. Verify both business outcomes and related data.
- **Treating timeout as failure:** the system may have processed the request while the response was lost. Query status before retrying.
- **Not testing repeated operations:** user or system retries may create duplicate transactions. Define idempotent behavior and test per contract.
- **Ignoring dependent systems:** end-to-end scenarios may check only screens without verifying state in related services. Choose evidence matching system boundaries.
- **Creating too many low-value combinations:** case counts grow without adding meaningful coverage. Select based on rules, interaction conditions, and risk.
- **Guessing exception outcomes:** expected results lack basis. Record clarification questions and keep the branch unconfirmed.

## 12. Checklist Before Handover

Before handing over scenarios and test cases, check:

- Goal, actors, scope, and end points are clearly described.
- Preconditions and trigger events are verifiable.
- Main flow shows the normal path and business outcome.
- Valid options are modeled as alternative flows.
- Invalid data, business rejections, and technical errors are modeled as exception scenarios.
- Each branch has an ID, trigger condition, actions, and outcome.
- Return points or end points of branches are explicitly stated.
- Data and resource states after exceptions are defined.
- Timeouts are distinguished from explicit failures.
- Retries, repeated operations, and concurrency are considered per risk.
- Dependent systems and cross-system impacts are examined.
- Each important branch has test cases and observable expected results.
- Links exist from requirements to branches, test cases, and evidence.
- Unconfirmed assumptions and open questions are marked separately.
- Regression scope after changes is identified.

## 13. Practical Principles

Start from the business goal and write a main flow clear enough to serve as a baseline path. At each step, look for valid options and conditions that could cause the flow to fail. Describe each branch with its trigger condition, actions, responses, state, and continuation or end point. Then select meaningful, risky branches to convert into test cases with concrete data and expected results.

A good scenario shows how the system works under normal conditions, which business options it supports, and how it handles exceptions. When branches are traced to test cases and evidence, the team can evaluate coverage by actual behavior, investigate end-to-end defects, and update tests when business rules change.
