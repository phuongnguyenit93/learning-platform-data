# Identifying Observable States and Triggering Events

A feature can return different results depending on the current state of an object and the event that just occurred. For example, a refund request is only processed when an order has been paid; a course enrollment is only confirmed after receiving valid payment; a locked account cannot log in even if the user enters the correct password. To design tests for these behaviors, you must first identify **what state the object is in, where that state can be observed, which event triggers processing, and what conditions allow transitioning to the next state**.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, state transition modeling helps turn business rules into test cases with preconditions, events, expected results, and traceability evidence. This lesson focuses on how to identify observable states and triggering events, and then use them to derive valid transitions, rejected transitions, and risky scenarios such as duplicate events, late arrivals, or asynchronous processing.

## 1. What Is a State and Why Must It Be Observable?

A **state** describes the condition of an object at a point in time, with respect to the behavior and rules under test. State determines which actions the system allows, which events it expects, and how it must respond.

For example, an order can be in the following states:

- `DRAFT`: the order is being drafted.
- `PENDING_PAYMENT`: the order is awaiting payment.
- `PAID`: payment has been confirmed.
- `SHIPPED`: the items have been handed over for shipping.
- `DELIVERED`: the items have been delivered.
- `CANCELLED`: the order has been cancelled.
- `REFUNDED`: the funds have been refunded according to the workflow.

A state is not merely a display label or a value in a `status` column. A state has business meaning because it defines the set of allowed actions and the invariants that must hold true. For example, when an order is in `CANCELLED`, the system may disallow packing or shipping; if inventory was reserved, the resources need to be released according to policy.

A well-designed state should be identifiable through observable indicators. Depending on the system, those indicators may be:

- The status returned via an API or UI.
- Persisted business data.
- An emitted or recorded domain event.
- An action being allowed or rejected.
- A side effect such as reserving slots, releasing inventory, or recording payment.

Do not conclude a state from a single label if related data contradicts it. The UI might display `PAID` while the payment record has not been confirmed, or a success message might appear before the transaction is persisted. You need to identify the authoritative data source and the additional conditions required to confirm the state.

## 2. Distinguishing State, Data, and Action

These three concepts are related but not identical:

- **State:** the business condition of the object, for example `PENDING_PAYMENT`.
- **Attribute data:** values describing the object, for example total amount, shipping address, creation timestamp, or attempt count.
- **Action:** what an actor requests the system to perform, for example cancelling an order, paying, or confirming delivery.

A change to an attribute does not necessarily create a state transition. For example, the shipping address is edited while the order remains in `DRAFT`; the state stays unchanged. Conversely, moving from `PENDING_PAYMENT` to `PAID` is a state change because the order's permissions and subsequent behavior change.

A state may be represented by a single field, but sometimes it is the result of multiple attributes. For example, access permissions may depend on `account_status`, `verification_status`, and `subscription_status`. If independent fields jointly affect behavior, do not merge them into an unclear composite label without a clear source. Identify the business state under test and the attributes that constitute it.

### A Single `status` Field May Not Fully Describe the State

Suppose the system returns `status = ACTIVE`. That value might not be enough to conclude the user is allowed to act if the account is still restricted due to incomplete verification or an expired subscription plan. The test case needs to state the scope of the state clearly:

- Is the account status active?
- Has the identity been verified?
- Are the permissions or subscription plan valid?
- Is the specific action under test allowed?

Do not call a set of attributes a "state" until you have defined how they combine to determine behavior. When there are multiple independent dimensions, you can combine a decision table with the state model of each dimension.

## 3. Identifying Observable States

An observable state is a state that the tester can verify through the UI, API, stored data, or another observable contract. Choosing the right observation point is important because each layer may reflect a different part of the behavior.

| Observation Point | What Can Be Confirmed? | Things to Note |
|---|---|---|
| User interface | Status label, enabled/disabled buttons, messages, and actions the user can perform | May update slowly or display cached data |
| Object read API | Status and attributes per the service contract | Need to identify which API is the authoritative source and when data becomes consistent |
| Database | Persisted state, transition history, data relationships | Direct queries must fit the test layer and must not completely replace public contracts |
| Events or audit log | Emitted event, timestamp, target object, and source that caused the change | An emitted event does not necessarily mean all consumers have finished processing |
| Subsequent behavior | The system allows or rejects a state-dependent action | Must choose an action that truly distinguishes between states |
| Business side effects | Slots reserved, inventory released, transaction recorded | Need to check quantities, uniqueness, and duplicate effects |

A state may require multiple observation points. For example, to confirm an order has been cancelled, you might need to verify the API returns `CANCELLED`, no new shipping task was created, and the reserved inventory was released exactly once.

### Choosing the Source of Truth

The source of truth is the authoritative place that determines the business state. Depending on the architecture, it may be the order service, the account service, or the payment management system. A summary screen or read replica may update with a delay.

Before writing expectations, clearly specify:

- Which object and identifier are being inspected.
- Which component owns the business state.
- Which API, data table, or event is the confirmation source.
- Whether the state is updated synchronously or asynchronously.
- The maximum allowed time for the new state to appear at the observation point.

If two sources can diverge for a period of time, the test case must distinguish between the primary state having updated and a read replica converging. Do not treat a slowly updating replica as a defect if the contract allows latency; nor should you accept unbounded waiting without a convergence limit.

### Internal State vs. Business State

A component may have internal states such as `RETRYING`, `LOCK_HELD`, or `MESSAGE_BUFFERED`. These states are useful for technical testing, but they are not always business states that users need to know about.

Include internal states in a test case only when they are part of the technical contract or serve as necessary evidence for the test objective. For business behavior testing, prioritize verifying observable outcomes via the UI, API, or business side effects. This keeps tests resilient when internal implementation details change.

## 4. What Is a Triggering Event?

An **event** is something that has happened and can trigger the system to evaluate or change state. Events can originate from a user, an external system, time, or an internal process.

Examples:

- A buyer confirms placing an order.
- A payment gateway sends a payment success notification.
- A carrier confirms delivery.
- A scheduler fires a reservation expiration signal.
- An administrator approves a request.
- The system detects that failed login attempts have reached the threshold.

An event needs to be described specifically enough to determine when it occurs, which object it affects, and what data accompanies it. "Payment succeeded" may require a transaction ID, amount, currency, order ID, and message identifier for the system to verify.

### Distinguishing Commands and Events

In event-driven design, two concepts are commonly distinguished:

- **Command:** a request for a component to do something, for example `CancelOrder` or `SubmitPayment`.
- **Event:** information that something has happened, for example `OrderCancelled` or `PaymentSucceeded`.

A command can be rejected due to the current state or unmet conditions. An event describes something that already happened somewhere; the receiving component must still verify whether it is valid and compatible with the current state.

For example, a buyer sends a `CancelOrder` command. If the order has already been delivered and policy does not allow cancellation in that state, the system rejects the command and does not emit an `OrderCancelled` event. Once the cancellation is accepted and recorded, the service may emit `OrderCancelled` for other components to process.

Not every system uses this exact terminology or architecture. When designing tests, describe actual actions according to the system's contract and clearly distinguish between a submitted request and a confirmed event.

## 5. Classifying Trigger Sources

Triggering events can come from many sources. The origin determines how the test is prepared and what type of evidence needs to be collected.

| Trigger Source | Examples | What to Verify |
|---|---|---|
| User | Clicking confirm, submitting a form, cancelling an order | Permissions, input data, response, and post-action state |
| External service | Payment succeeded, shipping confirmation | Signature/authentication, identifiers, event data, and invalid event handling |
| Scheduler or time | Expiration, renewal date reached, reminder time reached | Timestamps, time zones, latency, and repeated execution handling |
| Internal process | Threshold reached, processing completed, condition detected | Trigger conditions and duplication or race potential |
| Administrator or operations system | Locking an account, reopening a service, manual approval | Authorization, audit trail, and impact on active sessions |
| Message from queue | `PaymentSucceeded`, `InventoryReleased` | At-least-once delivery, duplicates, ordering, and retry capability |

A test case should identify the trigger source in enough detail to be reproducible. If the event comes from a mock payment gateway, specify the payload, transaction ID, and authentication method. If the event is expiration, use a controllable clock instead of waiting in real time.

## 6. Describing State Transitions with State, Event, and Condition

A **state transition** describes an object moving from a current state to a next state when an event occurs and required conditions are satisfied.

A transition can be represented by:

\[
(S_{current}, E, G) \rightarrow (S_{next}, A)
\]

Where:

- (S_{current}): the state before processing.
- (E): the triggering event or action.
- (G): the **guard** condition that must hold true.
- (S_{next}): the state after processing.
- (A): accompanying actions or effects, if any.

Example:

```text
Current state: PENDING_PAYMENT
Event: PaymentSucceeded
Guard:
  - Order ID matches.
  - Transaction has been authenticated.
  - Amount and currency match the order.
Result:
  - Next state: PAID
  - Record paid transaction.
  - Emit OrderPaid event.
```

If the event arrives while the order is `CANCELLED`, the transition may be rejected or handled through a separate reconciliation workflow. Do not assume that every payment success notification is allowed to move an order to `PAID`.

### Guards Differ from Events

An event answers "what just happened?". A guard answers "what condition must be true to allow the state transition?".

For example, `PaymentSucceeded` is the event. "Paid amount equals amount due" is a guard. A message may carry a success event name yet still fail to qualify to confirm the order if the amount is wrong or the transaction is invalid.

### Accompanying Effects of a Transition

A transition can produce multiple effects:

- Updating the state and transition timestamp.
- Creating or updating related records.
- Reserving or releasing resources.
- Emitting events to other components.
- Writing audit logs or sending notifications.

The test case needs to state clearly which effects belong to the contract. Checking only `status = PAID` can miss bugs such as recording payment twice or sending wrong notifications. Conversely, avoid checking internal details unrelated to the requirement under verification.

## 7. Building an Observable State Model

A state model typically consists of a set of states, events, conditions, transitions, and an initial state. A simple example for an order:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: SubmitOrder [valid order]
    PENDING_PAYMENT --> PAID: PaymentSucceeded [valid transaction]
    PENDING_PAYMENT --> CANCELLED: PaymentFailed or Expired
    PAID --> PACKING: StartFulfillment
    PACKING --> SHIPPED: HandoverToCarrier
    SHIPPED --> DELIVERED: DeliveryConfirmed
    PAID --> REFUNDED: RefundApproved
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
```

This is an illustrative model; a real system might allow cancellation in multiple states, include a delivery-failed state, or have a separate return workflow. States and transitions must be derived from confirmed business rules.

When building the model, clearly document:

1. Initial state and how to create an object in that state.
2. List of business-meaningful states.
3. Events or actions that can trigger each transition.
4. Guards and rejection conditions.
5. Allowed next states.
6. Side effects and data that must change.
7. Observation source and maximum time for the new state to appear.
8. Terminal states or states that no longer permit further operations.

### Terminal States and Reversibility

A **terminal state** usually does not allow returning to the normal flow, such as `CANCELLED` or `COMPLETED`. However, some systems allow reopening a request or creating a replacement object. You must distinguish "cannot return on the same object" from "the business operation cannot be performed again via a new object".

If a state is considered final, test cases need to try events arriving afterward and confirm the behavior: reject, record for reconciliation, or route to a specified adjustment workflow. Do not assume all events arriving at a terminal state are ignored.

## 8. Deriving Test Cases from States and Events

Each important transition should produce one or more test conditions. A baseline test suite should consider:

- Correct current state and valid event.
- Correct current state but guard fails.
- Event not allowed in the current state.
- Valid event sent repeatedly.
- Event arriving late or out of order.
- Non-existent object or event referencing the wrong object.
- Whether side effects are executed correctly and exactly once.

### Example: Order Payment

Suppose the confirmed rules are:

- An order in `PENDING_PAYMENT` can transition to `PAID` upon receiving an authenticated payment event with matching order and amount.
- When payment fails or expires, the order transitions to `CANCELLED` and releases reserved inventory.
- An order in `CANCELLED` does not automatically transition to `PAID` upon receiving a late success event; the transaction must be routed to a reconciliation workflow.
- Duplicate payment events do not create duplicate logical transactions or business side effects.

| ID | Prior State | Event / Data | Expected Result |
|---|---|---|---|
| ORD-ST-01 | `PENDING_PAYMENT` | `PaymentSucceeded`, matching order, authenticated transaction, matching currency and amount | Transition to `PAID`; record one payment transaction; emit confirmation event per contract |
| ORD-ST-02 | `PENDING_PAYMENT` | `PaymentSucceeded` but amount is lower than amount due | Do not transition to `PAID`; handle rejection or reconciliation per contract; do not record as paid in full |
| ORD-ST-03 | `PENDING_PAYMENT` | Valid `PaymentFailed` | Transition to `CANCELLED` if policy specifies; release reserved inventory exactly once |
| ORD-ST-04 | `CANCELLED` | Late `PaymentSucceeded` | Keep state per policy; create reconciliation item or alert if specified; do not auto-confirm order |
| ORD-ST-05 | `PAID` | Resend same `PaymentSucceeded` with same transaction ID | State remains `PAID`; do not create duplicate transaction or side effects |
| ORD-ST-06 | `SHIPPED` | Receive `PaymentSucceeded` for an already processed transaction | Do not change shipping state; handle duplicate message per contract |

Each specific outcome such as error codes, reconciliation status, or notification types must come from the actual contract. The table above illustrates how to separate test objectives and does not replace business decisions.

### Checking Allowed Actions by State

In addition to testing transitions, you can define an allowed-actions table:

| State | Allowed Actions (Examples) | Actions That Must Be Rejected (Examples) |
|---|---|---|
| `DRAFT` | Edit contents, submit order | Ship order |
| `PENDING_PAYMENT` | Pay, cancel per policy | Confirm delivery |
| `PAID` | Start order fulfillment, request refund per policy | Pay a second time for the same obligation |
| `SHIPPED` | Track shipment, confirm delivery | Edit address if already handed over and policy disallows |
| `DELIVERED` | Review, request return per policy | Pack or hand over for shipping again |
| `CANCELLED` | View history, reconcile if applicable | Continue normal shipping flow |

This table can be combined with a decision table if actions also depend on user permissions, time, or other conditions. State is not the sole condition in every decision.

## 9. Verifying State Before, During, and After an Operation

For a state transition test to be meaningful, verify at least three logical points in time:

1. **Before the operation:** the object is genuinely in the precondition state.
2. **After sending the event:** the system has received and processed the event synchronously, or has acknowledged receipt.
3. **After processing completes:** the state and side effects meet expectations within the time allowed by the contract.

For example, an API returning `202 Accepted` may only confirm that the message was accepted, not that the order has moved to `PAID`. The test case must wait for the completion condition per contract or verify intermediate processing states if that is published behavior.

Do not check only the final state while skipping the prior state. If precondition data is wrong, the test may pass or fail for a reason unrelated to its objective. Nor should you check only the command response if the transition is processed asynchronously.

### Choosing Observation Points for Each Expectation

| Expectation | Appropriate Observation Point |
|---|---|
| Object transitioned state | Source-of-truth read API or approved state record |
| No transition when guard fails | Before/after state and response per contract |
| Event emitted | Event log, message broker test probe, or integration contract |
| No duplicate event emitted | Count events by aggregate and event ID/correlation ID |
| Resources released | Inventory count, held slots, or reservation records |
| Audit trail exists | Audit record with actor, timestamp, action, and object |

An emitted event may be consumed later. If checking effects across multiple services, define convergence conditions and wait timeouts. Do not assume all components update simultaneously.

## 10. Asynchronous Processing and Intermediate States

In systems using queues or multiple services, an event may be accepted before processing finishes. The object may pass through intermediate states such as `PAYMENT_RECEIVED`, `PROCESSING`, or `RECONCILIATION_REQUIRED` before reaching a final state.

The test case needs to distinguish:

- Message received.
- Message authenticated.
- Transition rules evaluated.
- State persisted.
- Side effects completed.
- Read component or UI sees the new state.

These milestones may occur at different times. Expected results should specify allowed intermediate states and maximum time to reach the final state.

### Wait on Conditions, Not Arbitrary Durations

For asynchronous processing, use a bounded wait mechanism checking a specific condition—for example, state becomes `PAID` within a maximum of 5 seconds per the test SLA. If the timeout expires without reaching the condition, the test fails and records the last observed state, event ID, and relevant logs.

Avoid using `sleep(5)` and assuming processing has finished. Machines can run faster or slower, causing flaky tests or masking defects. A condition waiter polling at an appropriate interval with a clear timeout is usually more reliable.

### Retries and At-Least-Once Delivery

Some message brokers can deliver the same message multiple times. The system must define how duplicates are handled, typically via event ID, transaction ID, or idempotency key. Test cases need to verify that the same event does not cause multiple transitions or business side effects.

If two different events arrive nearly simultaneously, define the processing order or locking/atomic update mechanism. For example, `PaymentSucceeded` and `Expired` may race when an order is about to expire. Rules must state which event is authoritative or how reconciliation works when both arrive.

## 11. Special State Transition Scenarios

### Duplicate Events

Send the same event twice to verify idempotency. Expectations typically include: state is not erroneously altered, logical transaction count does not increase, resources are not reserved or released twice, and no duplicate side effects are emitted.

### Out-of-Order Events

For example, the system receives `DeliveryConfirmed` before `ShipmentCreated`, or receives `PaymentFailed` after `PaymentSucceeded`. Determine whether the event is rejected, queued to wait, logged for reconciliation, or processed by timestamp/sequence number.

### Late Events

An event may be valid when emitted but no longer valid when processed. For example, a payment success notification arrives after the order expired and was cancelled. Tests need to verify the late-event handling policy, including reconciliation and refunds if applicable.

### Unauthenticated Events or Wrong Target Object

Messages with an invalid signature, non-existent order ID, transaction belonging to another order, or mismatched amount must be handled according to security and business contracts. State must not be updated just because a payload carries the name `PaymentSucceeded`.

### Invalid Transitions

Try sending an action not allowed in the current state, such as `ShipOrder` when the order is still `PENDING_PAYMENT`. Verify the rejection response, unchanged state, and absence of side effects.

### Concurrent Updates

Two actors may send competing events on the same object, such as cancelling an order and confirming payment. Tests need to check consistency, absence of hybrid states or double effects, and compliance with defined arbitration rules.

## 12. State and Transition Coverage

Counting the states visited is not enough to conclude a model is thoroughly tested. There are multiple coverage levels:

- **State coverage:** every important state has been reached at least once.
- **Transition coverage:** every required transition has been executed at least once.
- **Valid and invalid transition coverage:** tests both allowed paths and important rejected cases.
- **Transition-pair coverage:** tests consecutive transition pairs to uncover history-dependent defects.
- **Transition-sequence coverage:** tests longer event sequences or high-risk paths.

For example, a test suite may traverse `PENDING_PAYMENT`, `PAID`, and `CANCELLED`, yet never test `PaymentSucceeded` arriving after the order is already `CANCELLED`. State coverage does not prove that transitions and event ordering were tested.

For large models, it is not necessary to test every possible sequence because the number of paths can grow rapidly. Determine coverage levels based on risk: states involving money, permissions, irreversible data, or critical integrations require deeper testing.

## 13. Writing Reproducible State Transition Test Cases

A test case should document enough detail:

| Field | Content |
|---|---|
| ID and source requirement | Test case ID, requirement, or business rule |
| Object | Entity type and test identifier |
| Prior state | Observable state before the operation |
| State source | Authoritative API, stored data, event, or observation point |
| Triggering event | Action/event name, actor, and required payload |
| Guard | Condition that must hold true or is intentionally violated |
| Operation | How to send the command, emit the event, or trigger time |
| Expected state | New state or confirmation of no change |
| Side effects | Data, resources, audit, notifications, or events to check |
| Observation window | Synchronous or asynchronous; timeout and convergence condition |
| Evidence | Request/event ID, correlation ID, responses, logs, and post-processing data |

### Test Case Template

```text
ID: ORDER-ST-014
Requirement: ORDER-RULE-07
Object: order-test-014
Prior state: PENDING_PAYMENT
State confirmation source: Order API
Event: PaymentSucceeded
Actor: Payment provider simulator
Guard:
  - payment.order_id = order-test-014
  - payment.amount = order.amount
  - payment.currency = order.currency
  - payment signature is valid
Steps:
  1. Confirm the order is in PENDING_PAYMENT.
  2. Send the PaymentSucceeded event with a valid payload.
  3. Wait for the Order API to reflect the new state within the specified window.
Expected result:
  - order.status = PAID
  - Exactly one logical payment transaction is recorded.
  - OrderPaid event exists per contract.
Evidence:
  - order_id, event_id, correlation_id
  - Sent payload and acknowledgment response
  - Before/after state and transaction record
```

This is a structural template. Status codes, event names, payload fields, SLAs, and data sources must match the contract of the system under test.

## 14. Common Mistakes

- **Treating the `status` field as the entire state:** ignoring other attributes or guards that affect behavior.
- **Not identifying the authoritative observation source:** concluding from cached UI or an un-updated read replica.
- **Confusing commands with events:** a sent request does not mean the business action occurred or the transition completed.
- **Checking only the final state:** skipping prior state, guards, side effects, or intermediate states.
- **Not specifying guards:** tests might transition state even when payment data, permissions, or conditions are invalid.
- **Skipping invalid transitions:** failing to catch actions executed in the wrong state.
- **Ignoring duplicate and late events:** can cause double transaction recording or revive a terminated object.
- **Using real time and arbitrary `sleep` calls:** makes tests hard to reproduce and dependent on environment load.
- **Unbounded waiting on async processing:** tests lack clear termination criteria.
- **Not verifying side effects:** state is right, yet inventory, balances, notifications, or audits are wrong.
- **Putting unstable internal details into business tests:** tests break easily when implementation changes even though behavior does not.
- **Not tracing events:** missing event IDs or correlation IDs makes root-cause analysis in distributed logs difficult.

## 15. Process for Identifying States and Triggering Events

1. **Select the object and business scope.** Identify which entity has a lifecycle or state-dependent behavior.
2. **List meaningful states.** Describe the conditions for an object to be in each state and the allowed actions.
3. **Select observation sources.** Identify which API, data, event, or behavior is authoritative; record allowed latency.
4. **List triggering events.** Identify actor, source, payload, timing, and how to reproduce each event.
5. **Define guards and rules.** Document conditions that must hold for transitions, plus handling when conditions fail.
6. **Describe transitions and effects.** State prior state, event, next state, data, and side effects.
7. **Identify prohibited transitions.** Choose invalid actions, wrong-object events, out-of-order events, or terminal states.
8. **Design test cases.** Set up initial state, trigger events, and record specific expected results.
9. **Add asynchronous risks.** Test duplicate events, late arrivals, concurrent runs, timeouts, and recovery where applicable.
10. **Determine coverage levels.** Choose state, transition, transition-pair, or sequence coverage based on risk.
11. **Establish evidence and traceability.** Store object IDs, event/correlation IDs, timestamps, observation sources, and links to requirements.
12. **Update when rules change.** Review the model, test cases, and required evidence.

### State Model Table Template

| Current State | Event / Action | Guard | Next State | Effects | Observation Point |
|---|---|---|---|---|---|
| `STATE_A` | `EVENT_X` | Conditions confirmed | `STATE_B` | Business data or effects | API / event / data |
| `STATE_A` | `EVENT_Y` | Guard fails | Unchanged or error state per contract | No prohibited effects | Response and post-state |

### State-Action Matrix Template

| State | Allowed Actions | Rejected Actions | Observable Expectations |
|---|---|---|---|
| `STATE_A` | List of valid actions | List of invalid actions | State, response, and effects |

## 16. Self-Review Before Handing Off Test Cases

Before moving to test preparation and execution, confirm:

- The object and state scope are clearly defined.
- Each state has business meaning and observable indicators.
- Source of truth, observation points, and update latency have been identified.
- Triggering events specify source, actor, payload, and timing.
- Commands and events are distinguished where the contract requires it.
- Each transition has prior state, guard, next state, and side effects.
- Tests exist for valid transitions and critical rejected cases.
- Duplicate, late, out-of-order, or concurrent events are addressed according to risk.
- Async tests have clear timeouts and completion criteria.
- Expected results are observable, with an oracle and traceability evidence.
- State/transition coverage matches the impact of potential defects.

When states and events are clearly defined, testers can accurately establish preconditions, trigger the right behavior, and observe results from reliable sources. This helps catch state transition defects, invalid events, and wrong side effects while keeping test cases aligned with business rules throughout the system's lifecycle of change.
