# Guards, Actions, and Results of a Transition

State transition testing verifies that a system responds properly when an event occurs in a given state. Each transition must clarify its source state, triggering event, guard condition, action performed, and resulting state or post-processing outcome.

The three components—guard, action, and result—are closely related but cannot substitute for one another:

- **Guard** determines whether the transition is allowed to occur under current conditions.
- **Action** describes the work the system performs when the transition is accepted.
- **Result** is the new state and the observable responses, data, or effects after processing.

A test case that checks only the final state may miss the system executing the wrong action. Conversely, checking only a success message does not prove the state was updated properly. Therefore, tests must be designed to verify the enabling conditions, the actions, and the result of the transition.

## 1. Structure of a State Transition

A transition is typically described by the relation:

\[
T = (S_{source}, E, G, A, S_{target}, R)
\]

Where:

- \(S_{source}\): the current state before processing.
- \(E\): the triggering event or command.
- \(G\): the guard, i.e., the condition that must be satisfied to allow the transition.
- \(A\): the action performed when the transition is accepted.
- \(S_{target}\): the target state after successful processing.
- \(R\): the observable result, including responses, data, and related effects.

For example, an order is in the Pending Payment state. When the system receives a Payment Confirmed event, the transition is only allowed if the transaction has been verified and the amount received is sufficient. If the guard passes, the system records the payment and moves the order to Paid. If the guard fails, the order stays in its current state and returns a rejection or pending-processing result according to the rules.

### 1.1. Source State and Event

The source state defines the context in which an event is processed. The same event may be valid in one state and invalid in another.

Examples:

- The Payment Confirmed event is valid when the order is Pending Payment.
- The Payment Confirmed event may be rejected when the order is Cancelled.
- The Start Shipping event is only valid when the order has been prepared and handed over to the carrier.

When designing tests, clearly specify the initial state and how to establish that state. Do not merely write "valid order" because that information does not indicate what state the system is in before receiving the event.

### 1.2. A Guard Is the Condition Protecting the Transition

A guard is a conditional expression evaluated at the time the event is processed. A guard answers the question: "Given the current state and data, is this transition permitted?"

A guard may check:

- Whether the current state matches the source state.
- Whether the actor has the required permissions.
- Whether the data is complete or valid.
- Whether the transaction has been verified.
- Whether deadlines or business thresholds are met.
- Whether sufficient resources remain, such as seats, stock, or credit limits.
- Whether required prior steps have completed.

Example guard for payment confirmation:

\[
G = \text{paymentVerified} \land
(\text{paidAmount} \geq \text{orderAmount})
\]

This expression is just an example. Real rules need to define how to handle overpayments, underpayments, fees, currencies, refunds, and rounding discrepancies.

Guards should be evaluated based on authoritative data and at the appropriate time. If the system checks the guard too early and updates the state later, data may change between those two points and cause an invalid transition.

### 1.3. An Action Is the Work Performed When the Guard Passes

An action is the system's effect after the transition conditions are satisfied. Examples:

- Updating the order status.
- Recording the payment timestamp.
- Deducting inventory quantities.
- Creating a shipment record.
- Sending a confirmation notification.
- Emitting an event to another service.

Internal actions must be distinguished from external effects. Updating state in the database is an internal action; sending an email or calling a payment service is an external effect. These effects may have different success, failure, and retry mechanisms.

The test case must state which actions must occur, which actions must not occur, and which actions are performed only under additional conditions. If a guard fails, actions intended solely for successful transitions generally must not execute.

### 1.4. The Result Is the Post-Processing State and Response

A result is not just a message on the UI. Depending on requirements, a result may include:

- The object's target state.
- Created or updated data values.
- API responses or user notifications.
- History records or business logs.
- Emitted events or impacts on related systems.
- Preserved state when the transition is rejected.

A good expected result must be observable and evaluable. For instance, "payment succeeded" should be made concrete via order state, transaction ID, recorded amount, and the corresponding response per the contract.

## 2. Example of an Order State Transition Model

Suppose an order management system has the main flow:

~~~text
Draft
  |
  | Submit order [valid information]
  v
Pending payment
  |
  | Confirm payment [valid transaction, sufficient amount]
  v
Paid
  |
  | Start preparation [sufficient stock reserved]
  v
Preparing
  |
  | Hand over to shipping [waybill created]
  v
Shipping
  |
  | Confirm delivery [delivery proof present]
  v
Completed
~~~

Several other transitions may be defined, such as cancelling the order before preparation or handling payment failures. They must be based on actual business rules.

### 2.1. Transition Table

| Source State | Event | Guard | Action | Target State |
|---|---|---|---|---|
| Draft | Submit order | Shipping info and items are valid | Generate order ID, save order | Pending payment |
| Pending payment | Confirm payment | Valid transaction and sufficient amount | Record payment | Paid |
| Paid | Start preparation | Sufficient stock reserved | Create picking request | Preparing |
| Preparing | Hand over to shipping | Valid waybill exists | Record shipping carrier | Shipping |
| Shipping | Confirm delivery | Valid proof of delivery exists | Record delivery timestamp | Completed |

This table is an assumed model. A real system may include Pending Verification, Partially Paid, Refunding, or Delivery Failed states. Do not add extra states to tests just because they commonly appear in other systems.

### 2.2. Describing a Transition with All Components

Consider the transition Pending Payment → Paid:

| Component | Illustrative Definition |
|---|---|
| Source state | Pending payment |
| Event | Confirm payment |
| Guard | Transaction belongs to the right order, is verified, and the amount satisfies payment rules |
| Action | Record transaction, payment timestamp, and reference information |
| Target state | Paid |
| Result | Order status is Paid; confirmation response returned; transaction history recorded |

Separating components helps clarify test objectives. If the transaction is unverified, the guard fails. If the guard passes but the transaction record is not saved, the defect lies in the action. If data is saved but the order state does not change, the transition result is wrong.

## 3. Designing Tests for Passing and Failing Guards

For each guard, test at least two directions: condition met and condition not met. If a guard consists of multiple independent conditions, consider testing each condition and combinations that affect behavior.

### 3.1. Single-Condition Guard

Suppose the transition to start preparation is only permitted when the warehouse has reserved sufficient stock.

| Test Case | Source State | Stock Reserved? | Event | Expected Result |
|---|---|---|---|---|
| TC-GUARD-01 | Paid | Yes | Start preparation | Accept transition |
| TC-GUARD-02 | Paid | No | Start preparation | Reject; keep state unchanged |

For the failing guard case, verify:

- The state remains Paid.
- No preparation task is created if the action is strictly for successful transitions.
- Reserved stock quantities are not deducted further.
- The response states the right reason or error code per the specification.

### 3.2. Multi-Condition Guard

Suppose payment confirmation must satisfy:

1. Transaction has been verified.
2. Transaction belongs to the right order.
3. Paid amount is equal to or greater than the amount due per rules.
4. Transaction has not been recorded previously.

A table can be built to test each condition:

| Test Case | Verified? | Right Order? | Sufficient Amount? | Not Yet Recorded? | Result |
|---|---|---|---|---|---|
| TC-GUARD-03 | Yes | Yes | Yes | Yes | Accept |
| TC-GUARD-04 | No | Yes | Yes | Yes | Reject |
| TC-GUARD-05 | Yes | No | Yes | Yes | Reject |
| TC-GUARD-06 | Yes | Yes | No | Yes | Reject or await additional payment per requirement |
| TC-GUARD-07 | Yes | Yes | Yes | No | Handle duplicate per idempotency rules |

This table shows that a single guard can require multiple test cases. When one condition fails, the remaining conditions should be kept valid if the goal is to isolate the cause. If you need to test error precedence or cases where multiple conditions fail simultaneously, create separate tests.

### 3.3. Guards with Boundary Values

If a guard depends on a threshold, combine with boundary value analysis. For example, a transaction is only confirmed when the received amount is at least equal to the amount due.

Suppose the amount due is 500,000 VND:

| Test Case | Received Amount | Sufficient Amount Guard? | Expected Result |
|---|---:|---|---|
| TC-GUARD-08 | 499,999 VND | No | Do not transition to Paid |
| TC-GUARD-09 | 500,000 VND | Yes | Transition to Paid if other guards pass |
| TC-GUARD-10 | 500,001 VND | Yes | Handle according to confirmed overpayment rules |

Do not assume overpayments are always accepted or automatically refunded. Rules may permit, reject, or route to a pending-processing state.

## 4. Testing Transition Actions

When guards pass, the system must execute the specified actions properly. Moving to the target state does not prove all actions have completed.

For example, when transitioning an order from Pending Payment to Paid, it may be necessary to:

- Save transaction details.
- Record received amount.
- Update order status.
- Write change history.
- Emit a payment success event.

Identify which actions belong to the same business transaction and which actions are processed asynchronously.

### 4.1. Verifying Actions That Must Occur

For each action, identify an appropriate source of evidence:

| Action | Available Evidence |
|---|---|
| Update state | Order record or state read response |
| Record transaction | Transaction ID and corresponding record |
| Write history | History event with correct source state, target state, and timestamp |
| Send notification | Delivery record or output from the notification service |
| Deduct inventory | Stock count after the operation and inventory movement record |

Not every system allows direct database inspection. You can use APIs, admin UIs, logs, or observable events according to the testing team's access permissions.

### 4.2. Verifying Actions That Must Not Occur

For failing guards or invalid events, verify prohibited effects:

- Do not change state.
- Do not create successful business records.
- Do not deduct money or inventory.
- Do not emit success notifications.
- Do not create tasks for the next step.

These are negative assertions. If you only verify an error response without inspecting data, the system might still return an error while having executed part of the wrong action.

### 4.3. Actions Can Fail

A transition may have a passing guard yet a failing action. For example, the transaction is verified, but the order storage service is temporarily unavailable.

Handling rules need to be defined:

- Is the entire transition rolled back?
- Is the source state preserved?
- Is there an intermediate state such as Processing?
- Does the system retry automatically?
- Can the user resend the event?
- How does it prevent executing the action twice?

Do not assume every action is atomic. For external effects such as sending emails or calling shipping services, full rollback may be infeasible. Test cases must be based on designed compensation, retry, or processing-state mechanisms.

## 5. Testing Transition Results

Transition results should be checked across multiple layers:

1. **State:** did the object move to the right target state?
2. **Data:** were related fields updated accurately?
3. **Response:** did the UI or API return the right result?
4. **History:** did the system record the correct event and transition details?
5. **Related effects:** were notifications, inventory, transactions, or integrated systems processed properly?

For example, after an order moves to Shipping:

- The order state must be Shipping.
- The waybill ID must be linked to the right order.
- The shipping carrier must be recorded.
- History must contain the transition from Preparing to Shipping.
- Customer notifications are sent only under specified conditions.

### 5.1. Success and Rejection Results

A transition typically has at least two result groups:

| Scenario | Post-Processing State | Action | Response |
|---|---|---|---|
| Guard passes and action succeeds | Target state | Full actions executed | Success |
| Guard fails | Keep source state | Success actions not executed | Rejected or pending per rules |
| Event invalid in current state | Keep source state | Transition actions not executed | Reject state transition |
| Action fails | Per designed error mechanism | Rollback, retry, or compensation | Error or processing |

Specific outcomes must be specified. For example, on underpayment, the system might keep Pending Payment or transition to Partially Paid. Test cases must use confirmed outcomes.

## 6. Testing Invalid Transitions

An event may be syntactically valid yet disallowed in the current state. For example, requesting order completion while the order is still Pending Payment.

Test the following categories:

- Event not allowed in the source state.
- Valid event but guard fails.
- Event arriving out of order.
- Event arriving after the object has reached a terminal state.
- Duplicate event sent.
- Event arriving late or after state has already changed.

Examples:

| Current State | Event | Valid Transition? | Expected Result |
|---|---|---|---|
| Draft | Confirm delivery | No | Reject, keep Draft |
| Pending payment | Start shipping | No | Reject, keep Pending payment |
| Shipping | Confirm delivery | Yes if proof is sufficient | Transition to Completed |
| Completed | Start preparation | No | Reject, keep Completed |
| Cancelled | Confirm payment | Per refund/reconciliation rules | Handle per defined state and policy |

The last case requires particular clarity: if payment arrives after an order was cancelled, the system may need to record the transaction and refund instead of ignoring it. Do not use a default result when business logic defines separate reconciliation rules.

## 7. Repeatability and Duplicate Event Handling

In distributed systems, the same event may be sent multiple times due to timeouts, retries, or replayed messages. The system must have clear rules for handling duplicates.

Common patterns include:

- **Idempotent:** processing the same request multiple times has the same business effect as once.
- **Reject duplicate:** reject an already processed event and return a duplicate error or result.
- **Return prior result:** return the previously recorded result without re-executing actions.
- **Compensating action:** perform a compensating action if a duplicate event caused an irreversible effect.

For example, a Payment Confirmed event is sent twice. Test cases need to check:

- The order transitions state only once.
- Payment is not recorded twice.
- Two success notifications are not emitted if business rules require only one.
- The resend receives the correct response per contract.
- History can identify the duplicate event without corrupting data.

Do not assume all systems must return the same response code on duplicate events. What needs to be verified is the specified behavior and that no unintended business effects are created.

## 8. Testing Concurrent Transitions

Two events may arrive nearly simultaneously and both attempt to modify an object. For example, two staff members confirm cancelling an order at the same time, or a shipping event arrives while the order is being updated.

Identify which mechanism the system uses: locking, version control, conditional updates, sequential queues, or another mechanism.

Scenarios to consider:

- Two identical events arriving concurrently.
- Two different events originating from the same state.
- A valid event and an invalid event arriving concurrently.
- An event arriving right as a guard changes due to another operation.
- An action succeeds but the response times out, causing the caller to resend.

For example, an order is Pending Payment. Two requests both confirm payment with the same transaction ID. The system must ensure only one transaction recording and one valid state transition take effect.

When testing concurrency, specify the number of requests, how send timing is synchronized, the initial state, and verification criteria after all requests finish. Simply sending two requests close together manually may not reliably reproduce a repeatable concurrency condition.

## 9. Writing a Test Case for a Transition

A state transition test case should include:

| Component | Content |
|---|---|
| Test case ID | Unique identifier |
| Requirement ID | Source requirement or rule |
| Transition ID | Transition identifier |
| Source state | State before sending the event |
| Event | Triggering command or event |
| Guard | Condition to satisfy or intentionally fail |
| Preconditions | Initial data, permissions, and state |
| Actions to verify | Effects that must occur or must not occur |
| Target state | Post-processing state |
| Expected result | Response, data, history, and related effects |
| Evidence | Observable API, UI, logs, events, or data |

### 9.1. Example of a Success Test Case

**TC-TRANS-01 — Valid Payment Confirmation**

- **Related requirement:** Order transitions to Paid when the transaction is verified and the received amount is sufficient.
- **Transition ID:** ORDER-PAY-01.
- **Source state:** Pending payment.
- **Event:** Confirm payment.
- **Guard:** Valid transaction, belongs to the right order, sufficient amount, and not yet recorded.
- **Preconditions:** Order is Pending payment; transaction ID unused; payment account or service can verify the transaction.
- **Data:** Amount due 500,000 VND; amount received 500,000 VND; unique transaction ID.
- **Execution step:** Send payment confirmation event for the order.
- **Expected result:** Order transitions to Paid; transaction recorded exactly once; received amount is 500,000 VND; history records transition from Pending payment to Paid; success response returned.

### 9.2. Example of a Failing-Guard Test Case

**TC-TRANS-02 — Reject Confirmation on Underpayment**

- **Related requirement:** Only confirm payment when received amount meets amount due.
- **Transition ID:** ORDER-PAY-01.
- **Source state:** Pending payment.
- **Event:** Confirm payment.
- **Guard:** Fails because received amount is lower than amount due.
- **Preconditions:** Order is Pending payment; transaction is verified and belongs to the right order.
- **Data:** Amount due 500,000 VND; amount received 499,999 VND.
- **Execution step:** Send payment confirmation event.
- **Expected result:** System does not transition the order to Paid; state stays Pending payment or transitions to a partially paid state if that is the confirmed rule; full amount not recorded; response indicates the right result per contract.

These two test cases test the same Transition ID but take two different guard branches. If the business supports partial payments, separate test cases are needed for the corresponding states and actions.

## 10. Transition Coverage Matrix

To know whether the test suite adequately covers the model, build a matrix linking transitions to test cases.

| Transition ID | Source State | Event | Guard Passes | Guard Fails | Test Cases |
|---|---|---|---|---|---|
| ORDER-SUBMIT-01 | Draft | Submit order | Yes | Yes | TC-TRANS-10, 11 |
| ORDER-PAY-01 | Pending payment | Confirm payment | Yes | Yes | TC-TRANS-01, 02 |
| ORDER-PREP-01 | Paid | Start preparation | Yes | Yes | TC-TRANS-12, 13 |
| ORDER-SHIP-01 | Preparing | Hand over to shipping | Yes | Yes | TC-TRANS-14, 15 |
| ORDER-DONE-01 | Shipping | Confirm delivery | Yes | Yes | TC-TRANS-16, 17 |

This table is an example of organizing traceability. In an actual project, each row must link to test cases that genuinely exist. Do not write "Yes" in a coverage column if no test case exercises the corresponding branch yet.

Multiple coverage levels can be tracked:

- **State coverage:** states in scope have been included in at least one test.
- **Transition coverage:** valid transitions have been executed at least once.
- **Guard outcome coverage:** each important guard has been tested both passing and failing.
- **Transition outcome coverage:** success, rejected, and failed-action results have been tested when in scope.
- **Transition pair coverage:** consecutive pairs of transitions have been tested, useful when a transition depends on prior history.

State coverage does not equal transition coverage. A test might pass through all states while skipping certain valid transition paths or guard branches. Choose coverage levels suited to risk and test objectives.

## 11. Process for Designing Tests for Guards, Actions, and Results

Follow this process:

1. **Select transition:** identify ID and source requirement.
2. **Define source state and event:** describe how to create the initial state and triggering command.
3. **Analyze guard:** break down component conditions, identify data, and determine evaluation timing.
4. **Select guard branches:** create cases for passing guards, each failing condition, and critical combinations.
5. **List actions:** specify effects that must occur, must not occur, and execution conditions.
6. **Define results:** state target state, response, data, history, and related effects.
7. **Consider failures and duplicates:** evaluate failed actions, retries, duplicate events, and concurrent operations.
8. **Write test cases:** record preconditions, data, execution steps, and measurable results.
9. **Establish traceability:** link test cases to Transition ID, guards, actions, and requirements.
10. **Review coverage:** find states, transitions, or guard branches lacking tests.

### Review Checklist

- Is the source state created accurately and reproducibly?
- Is the triggering event the right type and targeting the right object?
- Does each important guard have both passing and failing cases?
- Have guard boundary values been considered?
- Are success actions fully verified?
- Do failing guards prevent unauthorized actions?
- Are the target state and post-processing data accurate?
- Have failed actions, duplicates, or concurrency been tested where needed?
- Are test cases linked to requirements and Transition IDs?
- Does the coverage matrix reflect actual designed or executed test cases?

## 12. Common Mistakes

**Checking only the target state:** The order might transition to Paid while the transaction is not properly recorded. Verify both actions and related data.

**Combining guards into a single condition:** When tests only include an all-pass case and an all-fail case, the team struggles to tell which component guard misbehaved. Separate independent conditions and test intentionally.

**Not testing failing guards:** A happy path does not prove the system properly rejects when permissions, data, or state are wrong. Verify that state remains unchanged and no side effects occur.

**Confusing guards with actions:** Guards decide whether a transition is permitted; actions perform effects once permitted. Mixing the two makes it hard for test cases to pinpoint defect causes.

**Ignoring source state:** A valid event can be mishandled if the object is in a different state. Always verify state before sending the event.

**Not testing failed actions:** Passing guards do not guarantee saving data, calling services, or sending notifications will succeed. Test error handling and post-failure states per design.

**Ignoring duplicate and concurrent events:** Retries or multiple requests can execute an action twice. Add tests when idempotency and resource contention pose risks.

**Overly generic expected results:** "Success" does not tell which state, data, or effects must be right. Describe expectations with observable criteria.

**Confusing state coverage with transition coverage:** Visiting all states does not mean all transition paths were tested. Track states, transitions, and guard outcomes separately.

## Conclusion

A state transition needs to be tested across source state, event, guard, action, and result. Guards must be tested on both passing and failing branches; actions must verify both effects that must occur and effects that are prohibited; results must accurately reflect state, data, and responses. When each test case links to a Transition ID and source requirement, the team can clearly assess which transition paths have been checked, which conditional branches are missing, and what risks remain around error handling, retries, or concurrent events.
