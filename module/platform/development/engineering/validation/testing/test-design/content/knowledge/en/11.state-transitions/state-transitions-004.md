# Representing Models with State Diagrams or State Transition Tables

## Objectives and Scope

Many features do not simply take one input and return a result. They maintain state, receive events over time, and permit only certain actions at each point in time. An order awaiting payment may be confirmed, fail, expire, or be cancelled. An account may be active, temporarily locked, unlocked, or disabled. If you test each operation in isolation without considering prior state, the team can easily miss defects such as allowing payment after an order is cancelled, unlocking a disabled account, or processing a duplicate notification twice.

A state transition model represents how an object changes state when receiving events. You can describe the model with a **state diagram** to visualize flows and branches, or with a **state transition table** to systematically list conditions, actions, and results. Both representations complement each other and establish a foundation for designing test cases covering states, transitions, event sequences, and invalid transitions.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on turning business rules into test cases with preconditions, input events, expected states, observable results, and traceability links. Learners will practice modeling a lifecycle, identifying valid and invalid transitions, reading diagrams, constructing transition tables, and deriving test suites with risk-appropriate coverage.

After this lesson, learners can:

- Distinguish states, events, transitions, guards, and actions.
- Define the scope of the modeled object along with its initial and terminal states.
- Represent lifecycles using state diagrams and state transition tables.
- Choose between diagrams and tables depending on communication and completeness-checking goals.
- Describe conditional transitions, self-transitions back to the current state, and invalid events.
- Distinguish unreachable states from prohibited transitions.
- Design test cases from initial states, events, conditions, and expected results.
- Apply state coverage, transition coverage, and transition-sequence coverage.
- Test duplicate events, out-of-order events, timeouts, and asynchronous processing.
- Maintain invariants, trace requirements, and prioritize testing by risk.

## 1. What Is a State Transition Model?

A State Transition Model describes the states an object can be in throughout its lifecycle and the events that move the object from one state to another.

A transition typically has the structure:

\[
\text{Current State} + \text{Event} + \text{Condition}
\rightarrow
\text{Action} + \text{Next State}
\]

Where:

- **State:** the object's current business-meaningful condition.
- **Event:** something that occurs and can trigger processing, such as a user submitting a request, the system receiving a webhook, or a timer expiring.
- **Guard:** an expression that must be true for the transition to be allowed, such as the payment amount matching the amount due.
- **Action:** what the system performs upon transitioning, such as recording payment, emitting an event, or releasing inventory.
- **Next State:** the state after the event is processed successfully.

For example, an order is in `PENDING_PAYMENT`. When the system receives a payment success notification, verifies the signature, and confirms the amount matches the order, the order transitions to `PAID`. If the notification has an invalid signature, the condition fails and the order must not transition to `PAID`.

### 1.1. A State Is Not an Action

Names like `PENDING_PAYMENT`, `PAID`, and `CANCELLED` represent conditions of the order. Names like `submit_order`, `payment_success`, and `cancel_order` represent events or actions.

Do not name a state `PAYMENT_SUCCESS_EVENT` or name an event `IS_PAID` if doing so blurs the difference between a lasting condition and an event occurring at a moment in time.

A state typically persists after the event finishes. An event may occur instantaneously yet alter the state.

### 1.2. An Object Can Have Multiple Possible States but Only One at a Time

In a simple state model, an order is in exactly one state at a time. For example, an order cannot simultaneously be `PAID` and `CANCELLED` if the model defines them as mutually exclusive states.

If the business domain has multiple independent dimensions—such as order state, payment state, and shipping state—do not merge all combinations into one giant state list. You can model them as separate state machines and define coordination rules between them.

Examples:

- Order: `CREATED`, `CONFIRMED`, `CANCELLED`, `COMPLETED`.
- Payment: `NOT_STARTED`, `PENDING`, `SUCCEEDED`, `FAILED`, `REFUNDED`.
- Delivery: `NOT_FULFILLED`, `PACKING`, `SHIPPED`, `DELIVERED`.

An order may be `CONFIRMED` while payment is `SUCCEEDED` and delivery is `PACKING`. These are states of three different objects or three different dimensions. Merging them into a single state like `CONFIRMED_PAID_PACKING` causes combinations to grow rapidly and makes the model hard to maintain.

### 1.3. Initial States and Terminal States

- **Initial State:** the state when the object begins the modeled lifecycle.
- **Final / Terminal State:** the state where, by rule, the object does not continue normal transitions in that lifecycle.

For example, `CANCELLED`, `EXPIRED`, or `REFUNDED` may be terminal states of a specific workflow. However, some systems allow restoring a cancelled order through a special workflow. In that case, model the restore event and its conditions explicitly rather than assuming the state is strictly final.

Terminal states must be defined by the model's scope, not merely by the state name.

## 2. Components to Identify Before Drawing

Before creating a diagram or table, identify the components of the model.

### 2.1. The Modeled Object

State clearly which object the states belong to:

- An order.
- A payment transaction.
- A user account.
- A support ticket.
- A login session.
- An approval record.

Avoid using a single model for multiple objects with distinct lifecycles. For example, payment state is not necessarily identical to order state. A transaction may be `FAILED` while the order remains `PENDING_PAYMENT` waiting for the user to retry.

### 2.2. List of States

Each state should have:

- A unique, understandable name.
- A business definition.
- Entry conditions for entering the state.
- Actions permitted while in that state.
- Events that can leave the state.
- Whether it is an initial or terminal state.

Example:

| State | Meaning | Can Continue? |
|---|---|---|
| CART | Order created but not yet submitted for payment | Yes |
| PENDING_PAYMENT | Waiting for payment result | Yes |
| PAID | Valid payment confirmed | Yes, can enter refund workflow |
| PAYMENT_FAILED | Most recent payment attempt failed | Yes, can retry or cancel |
| CANCELLED | Order cancelled per rules | No in normal flow |
| EXPIRED | Payment deadline elapsed | No in normal flow |
| REFUNDED | Payment refunded per workflow | Ends refund workflow |

State definitions must be clear enough for testers to distinguish them via observable data or behavior.

### 2.3. List of Events

Events are what trigger transitions. Examples:

- `submit_order`: submit the order.
- `payment_success`: receive payment success result.
- `payment_failure`: receive payment failure result.
- `retry_payment`: request to retry payment.
- `cancel_order`: request cancellation.
- `payment_timeout`: wait timeout elapsed.
- `refund_approved`: refund approved.
- `duplicate_callback`: receive an already-processed notification again.

Events can come from users, internal systems, external services, or timers. You need to identify the source, accompanying data, and how the event is verified.

### 2.4. Guards

An event is not always valid. For instance, `payment_success` can only confirm an order if:

- The notification signature is valid.
- The transaction ID matches the pending transaction.
- The amount and currency match the order.
- The transaction has not been processed before.
- The order is still in a state that accepts payment.

Guards must be explicitly documented whenever they affect state transitions. If a guard fails, specify whether the system rejects, ignores, keeps the state, or queues the event for later processing.

### 2.5. Actions and Side Effects

A transition can update state and perform other actions:

- Recording the payment timestamp.
- Creating ledger entries.
- Sending notifications.
- Reserving or releasing inventory.
- Writing audit logs.
- Emitting events to the shipping service.

Test cases must verify meaningful effects, not just the `status` value. For example, a correct `PAID` state that creates two charge records is still a severe defect.

## 3. Representing with a State Diagram

A State Diagram depicts states as nodes and transitions as arrows. Labels on arrows typically include events, conditions, and actions.

### 3.1. Example Diagram of an Order Payment Lifecycle

Suppose the illustrative rules are:

- An order in `CART` can be submitted to start payment.
- A valid successful payment moves the order to `PAID`.
- A failed payment moves the order to `PAYMENT_FAILED`.
- From `PAYMENT_FAILED`, the user can retry if attempts remain.
- An order awaiting payment can be cancelled if policy allows.
- An order awaiting payment that exceeds its deadline moves to `EXPIRED`.
- A paid order can move to `REFUNDED` when a refund request is approved.
- A duplicate success notification after payment is idempotent: it creates no duplicate effects and the state remains `PAID`.

~~~mermaid
stateDiagram-v2
    [*] --> CART
    CART --> PENDING_PAYMENT: submit_order [valid]
    CART --> CANCELLED: cancel_order
    PENDING_PAYMENT --> PAID: payment_success [verified and amount matches]
    PENDING_PAYMENT --> PAYMENT_FAILED: payment_failure [verified]
    PENDING_PAYMENT --> CANCELLED: cancel_order [cancellation allowed]
    PENDING_PAYMENT --> EXPIRED: payment_timeout
    PAYMENT_FAILED --> PENDING_PAYMENT: retry_payment [attempts < max]
    PAYMENT_FAILED --> CANCELLED: cancel_order
    PAID --> REFUNDED: refund_approved
    PAID --> PAID: duplicate_success [idempotent no-op]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REFUNDED --> [*]
~~~

The diagram shows allowed states and paths. Labels in square brackets represent guards; the part after the colon describes the event or action per the diagram's convention.

This is an illustrative model. Before using it as a test oracle, confirm actual policies for cancellation, retries, expiration, refunds, and duplicate notification handling.

### 3.2. How to Read a Diagram

When reading a diagram, trace:

1. Initial state.
2. Events that may occur.
3. Guards that must pass.
4. Target state.
5. Triggered actions or side effects.
6. Terminal states and paths no longer allowed.

An arrow from `PENDING_PAYMENT` to `PAID` means there is a model-allowed transition from pending payment to paid. It does not mean every event received in `PENDING_PAYMENT` moves the order to `PAID`.

### 3.3. Advantages of Diagrams

Diagrams are useful when:

- Quickly discussing lifecycles with BAs, developers, testers, and business users.
- There are many branches and states.
- You need to visualize paths, endpoints, and states with no exit.
- You want to detect unreachable states or missing transitions.
- You need to explain a test sequence or an event-ordering defect.

### 3.4. Limitations of Diagrams

Diagrams can become cluttered when:

- There are many complex guards.
- One transition has multiple actions.
- There are many data variables such as attempt counts, amounts, deadlines, or roles.
- There are many invalid events to describe.
- There are many combined states from independent state machines.

In such cases, use a diagram to show the main structure and use a table to detail conditions, actions, and results.

## 4. Representing with a State Transition Table

A State Transition Table lists the current state, event, conditions, actions, and next state. Tables help systematically review that every important state and event has a handling rule.

There are two common table formats:

- **Record-based transition table:** each row is a specific transition. Suitable when guards and actions are detailed.
- **State–event matrix:** rows are current states, columns are events; cells indicate the target state or behavior. Suitable when the number of states and events is moderate and you want to spot undefined cells.

### 4.1. Record-Based Transition Table

For the order model above:

| ID | Current State | Event | Guard | Action | Next State |
|---|---|---|---|---|---|
| TR-01 | CART | submit_order | Order is valid and payable | Create transaction, set payment deadline | PENDING_PAYMENT |
| TR-02 | CART | cancel_order | Order not yet submitted for payment | Mark cancelled | CANCELLED |
| TR-03 | PENDING_PAYMENT | payment_success | Signature valid, transaction ID and amount match | Record payment exactly once | PAID |
| TR-04 | PENDING_PAYMENT | payment_failure | Failure result verified | Record failed attempt | PAYMENT_FAILED |
| TR-05 | PENDING_PAYMENT | cancel_order | Policy allows cancellation before payment | Cancel pending transaction and release reservation | CANCELLED |
| TR-06 | PENDING_PAYMENT | payment_timeout | Payment deadline passed without valid result | Close pending session, release reservation per policy | EXPIRED |
| TR-07 | PAYMENT_FAILED | retry_payment | Attempt count below limit and order not expired | Create new payment attempt, increment attempt count | PENDING_PAYMENT |
| TR-08 | PAYMENT_FAILED | cancel_order | Order not yet closed | Mark cancelled | CANCELLED |
| TR-09 | PAID | refund_approved | Refund request verified and approved | Create refund transaction | REFUNDED |
| TR-10 | PAID | duplicate_success | Duplicate notification with already-processed event/transaction ID | Return processed result, do not record again | PAID |

This table clarifies details that diagrams struggle to show. For instance, TR-03 requires a valid signature, matching transaction ID, and matching amount. TR-10 is a self-transition back to the current state, yet still has a business outcome to verify: no duplicate charge or event is produced.

### 4.2. State–Event Matrix

This can be condensed into a matrix to review states and events:

| Current State | submit_order | payment_success | duplicate_success | payment_failure | retry_payment | cancel_order | payment_timeout | refund_approved |
|---|---|---|---|---|---|---|---|---|
| CART | PENDING_PAYMENT | Not allowed | Not allowed | Not allowed | Not allowed | CANCELLED | Not applicable | Not allowed |
| PENDING_PAYMENT | Not allowed | PAID if valid | Not allowed in this flow | PAYMENT_FAILED if verified | Not allowed | CANCELLED if permitted | EXPIRED if expired | Not allowed |
| PAYMENT_FAILED | Not allowed | Not allowed in normal flow | Not allowed | Not allowed | PENDING_PAYMENT if attempts remain | CANCELLED | Not applicable | Not allowed |
| PAID | Not allowed | Not allowed in this flow | Keep PAID if event ID already processed | Not allowed | Not allowed | Not allowed in this flow | Not applicable | REFUNDED if approved |
| CANCELLED | Not allowed | Not allowed; exception handling if funds were actually captured | Not allowed in this flow | Not allowed | Not allowed | Keep unchanged or return already-cancelled result | Not applicable | Per separate workflow if any |
| EXPIRED | Not allowed | Not allowed; exception handling if payment arrives late | Not allowed in this flow | Not allowed | Not allowed | Not allowed | Keep unchanged | Not allowed |
| REFUNDED | Not allowed | Not allowed | Not allowed in this flow | Not allowed | Not allowed | Not allowed | Not applicable | Not allowed or idempotent by refund ID |

In the matrix, "Not allowed" is behavior that must be specified, not a cell to ignore. The system might reject with an explicit error, ignore the event, keep state unchanged, or route to a reconciliation workflow. These treatments differ and must be defined by requirements.

### 4.3. Why Tables Help Detect Gaps

A matrix immediately reveals:

- In which states an event is processed.
- Which states must not accept that event.
- Whether any cell lacks a rule.
- Whether any transition is missing from the diagram.
- Whether any state has no exit despite not being considered terminal.
- Whether any event is accidentally permitted in a terminal state.

If a cell is left blank, you cannot yet conclude it is an invalid transition. A blank cell may indicate a missing specification. Clearly distinguish Not allowed, Not applicable, No-op, Ignore, and Pending clarification.

### 4.4. Choosing the Right Table Format

Use a record-based transition table when you need details on guards, actions, event data, and expected results. Use a state–event matrix when you want to review completeness across state–event combinations.

In practice, you can use both: a matrix for the overview, and a record table for meaningful valid and invalid transitions.

## 5. Distinguishing Valid and Invalid Transitions

A good model describes both what the system is allowed to do and what the system must prevent.

### 5.1. Valid Transitions

A valid transition occurs when an event is accepted in the current state and all necessary guards pass.

Examples:

- `PENDING_PAYMENT` + `payment_success` with valid signature and amount → `PAID`.
- `PAYMENT_FAILED` + `retry_payment` when attempts remain → `PENDING_PAYMENT`.
- `PAID` + valid `refund_approved` → `REFUNDED`.

### 5.2. Invalid Transitions

An invalid transition occurs when an event is not allowed in the current state or a guard fails.

Examples:

- `CANCELLED` + `submit_order`.
- `PAID` + `retry_payment`.
- `PENDING_PAYMENT` + `payment_success` with invalid signature.
- `PAYMENT_FAILED` + `retry_payment` when maximum attempts are reached.

Two causes must be distinguished:

1. **Wrong state:** the event is not permitted in the current state.
2. **Failed guard:** the event is the right type, but its accompanying conditions are invalid.

These two cases may require different error codes, logs, or handling.

### 5.3. Example Table of Invalid Transitions

| ID | Current State | Event / Data | Cause | Expected Result |
|---|---|---|---|---|
| INV-01 | CANCELLED | submit_order | Order already terminated | Reject; keep CANCELLED |
| INV-02 | PAID | retry_payment | Already paid | Reject; do not create new transaction |
| INV-03 | PENDING_PAYMENT | payment_success with wrong signature | Verification guard failed | Reject; keep state; do not record funds |
| INV-04 | PENDING_PAYMENT | payment_success with wrong amount | Matching guard failed | Do not move to PAID; record discrepancy per rules |
| INV-05 | PAYMENT_FAILED | retry_payment when attempts = max | Attempt-count guard failed | Reject; keep state |
| INV-06 | EXPIRED | retry_payment | Deadline already expired | Reject; keep EXPIRED |

If the system has a workflow for late funds arriving after cancellation or expiration, explicitly model a separate state or reconciliation workflow. Do not simply ignore an actual payment event where funds were captured, as doing so can cause financial discrepancies.

### 5.4. Unchanged State Can Still Be a Transition

An event can be accepted without changing the state, such as a duplicate success notification on an already `PAID` order. This is a self-transition or idempotent handling.

Distinguish among:

- **Valid self-transition:** the event is received and handled per contract; state remains unchanged, though a response may be returned or a log written.
- **Ignored event:** no state change or side effect occurs.
- **Rejected event:** returns an error or records a violation.
- **Event requiring reconciliation:** does not perform a normal transition, but creates an exception-handling task.

If you only compare before and after states, tests might falsely conclude the system ignored the event. Always check responses, record counts, notifications, and side effects as well.

## 6. From Diagrams and Tables to Test Cases

Once the model is confirmed, each test case must specify initial state, event, conditions, action, and expected state.

### 6.1. State Transition Test Case Structure

| Component | Content |
|---|---|
| Test Case ID | Unique identifier |
| Requirement / Rule ID | Source rule of the transition |
| Transition ID | Transition identifier in the model |
| Initial state | State before sending the event |
| Preconditions | Data, permissions, deadlines, and dependent states |
| Event | Triggering event or action |
| Guard / Event data | Required conditions and data |
| Expected next state | Expected resulting state |
| Expected action | Side effects that must or must not occur |
| Expected response | Result observable via API/UI/event |
| Oracle | Approved diagram, table, rule, or contract |
| Evidence | Before/after state, logs, events, records, and response |

Do not merely write "perform successful payment." Specify that the initial state is `PENDING_PAYMENT`, amount and signature are valid, the event is received, target state is `PAID`, and only one transaction is recorded.

### 6.2. Test Cases for Valid Transitions

| Test ID | Initial State | Event | Condition | Expected State | Additional Checks |
|---|---|---|---|---|---|
| TC-ST-001 | CART | submit_order | Valid order | PENDING_PAYMENT | Exactly one pending transaction created |
| TC-ST-002 | PENDING_PAYMENT | payment_success | Signature and amount match | PAID | Payment recorded exactly once |
| TC-ST-003 | PENDING_PAYMENT | payment_failure | Valid failure result | PAYMENT_FAILED | Failure code stored |
| TC-ST-004 | PAYMENT_FAILED | retry_payment | Attempts remaining | PENDING_PAYMENT | Attempt count incremented, new transaction created |
| TC-ST-005 | PENDING_PAYMENT | payment_timeout | Deadline passed | EXPIRED | Reservation released per policy |
| TC-ST-006 | PAID | refund_approved | Refund approved | REFUNDED | Exactly one refund transaction created |
| TC-ST-007 | PAID | duplicate_success | Event ID already processed | PAID | No second payment recorded |
| TC-ST-008 | CART | cancel_order | Order not yet submitted for payment | CANCELLED | No payment transaction created |
| TC-ST-009 | PAYMENT_FAILED | cancel_order | Order not yet closed | CANCELLED | Retry disallowed after cancellation |
| TC-ST-010 | PENDING_PAYMENT | cancel_order | Policy allows cancellation before payment | CANCELLED | Pending transaction cancelled and reservation released |

### 6.3. Test Cases for Invalid Transitions

| Test ID | Initial State | Event | Invalid Reason | Expected Result |
|---|---|---|---|---|
| TC-ST-101 | CANCELLED | submit_order | Terminal state | Reject; keep CANCELLED |
| TC-ST-102 | PAID | retry_payment | Already paid | Do not create new transaction |
| TC-ST-103 | PENDING_PAYMENT | payment_success with invalid signature | Guard fails | Do not move to PAID; do not record payment |
| TC-ST-104 | PAYMENT_FAILED | retry_payment when out of attempts | Limit exceeded | Reject; keep state |
| TC-ST-105 | EXPIRED | retry_payment | Already expired | Keep EXPIRED; do not create transaction |

Invalid transition test cases are often high-value because they verify the system blocks wrong actions in the right states.

## 7. Coverage Levels in State Transition Testing

You do not always need to test every sequence of events. Choose coverage criteria based on complexity and risk.

### 7.1. State Coverage

Goal: visit every state to be tested at least once.

Example states to reach:

- `CART`
- `PENDING_PAYMENT`
- `PAYMENT_FAILED`
- `PAID`
- `CANCELLED`
- `EXPIRED`
- `REFUNDED`

State coverage helps detect unreachable states or states lacking tests. However, visiting each state does not prove all transitions are correct.

### 7.2. Transition Coverage

Goal: execute every valid transition in the model at least once.

Example transitions to cover:

- `CART` → `PENDING_PAYMENT`
- `CART` → `CANCELLED`
- `PENDING_PAYMENT` → `PAID`
- `PENDING_PAYMENT` → `PAYMENT_FAILED`
- `PENDING_PAYMENT` → `CANCELLED`
- `PENDING_PAYMENT` → `EXPIRED`
- `PAYMENT_FAILED` → `PENDING_PAYMENT`
- `PAYMENT_FAILED` → `CANCELLED`
- `PAID` → `REFUNDED`
- `PAID` → `PAID` for duplicate notifications

Transition coverage is stronger than state coverage because a state can be reached via different paths and each transition can have its own guards and actions.

### 7.3. Transition Pair Coverage

Goal: test pairs of two consecutive transitions that can occur.

Examples:

- `CART` → `PENDING_PAYMENT` → `PAID`
- `CART` → `PENDING_PAYMENT` → `PAYMENT_FAILED`
- `CART` → `PENDING_PAYMENT` → `PAYMENT_FAILED` → `PENDING_PAYMENT`
- `CART` → `PENDING_PAYMENT` → `CANCELLED`
- `CART` → `PENDING_PAYMENT` → `EXPIRED`
- `CART` → `PENDING_PAYMENT` → `PAID` → `REFUNDED`

Transition pairs can catch defects that appear only after a sequence—for example, retrying after a failure fails to increment the attempt counter properly, or refunds fail after a successful payment.

### 7.4. Path Coverage

Goal: test longer state sequences. For systems with loops such as payment retries, the number of paths can grow without bound. It is unnecessary to cover every path.

You can bound by:

- Maximum sequence length.
- Number of retries.
- Business-critical paths.
- High-risk paths or paths with defect history.
- Paths leading to terminal states.

State the chosen bound explicitly. Do not claim full path coverage if the model contains loops and not every path was tested.

### 7.5. Invalid Transition Coverage

Beyond valid transitions, verify disallowed events in critical states. You do not have to try every event in every state if combinations are huge; select based on risk.

Prioritize testing:

- Payment events on cancelled or expired states.
- Retry events on paid states.
- Cancelling after payment.
- Duplicate events after state has changed.
- Out-of-order events.
- Failing guards such as bad signature, wrong amount, or exhausted attempts.

### 7.6. Coverage Comparison Table

| Criterion | Unit Tested | Good at Detecting | Limitation |
|---|---|---|---|
| State coverage | Individual states | Unreachable states | Does not prove all transitions |
| Transition coverage | Individual transitions | Missing or mishandled transitions | May miss sequence-dependent bugs |
| Transition pair coverage | Consecutive transition pairs | Two-step ordering defects | Does not cover all longer sequences |
| Path coverage | Paths | Long sequence-dependent bugs | Explodes or infinite when loops exist |
| Invalid transition coverage | Prohibited events / bad guards | System accepting wrong actions | Must select subset based on risk |

### 7.7. Calculating Coverage Percentage

If percentage reporting is needed, clearly define the set of transitions in the denominator:

\[
StateCoverage = \frac{\text{States visited}}{\text{States to test}} \times 100\%
\]

\[
TransitionCoverage = \frac{\text{Valid transitions executed}}{\text{Total valid transitions in scope}} \times 100\%
\]

You can report the percentage of tested invalid transitions separately. Do not put Not applicable or unspecified cells into the denominator as if they were valid transitions. When the model changes, update the denominator and model version for accurate comparisons.

## 8. Building a Test Suite from the Model

Follow this process:

1. Identify the object and lifecycle scope.
2. List states, definitions, and terminal states.
3. List events along with their origin sources.
4. Identify guards and event data.
5. Record actions and side effects for each transition.
6. Draw a diagram to illustrate primary paths.
7. Create a transition table to document details.
8. Review every state–event cell: valid, invalid, not applicable, or unclear.
9. Determine required coverage levels.
10. Select event sequences covering important states, transitions, and transition pairs.
11. Add invalid-transition and failing-guard tests.
12. Define initial states, data, oracle, and expected results.
13. Tag test cases with requirement ID, transition ID, and risk.
14. Execute, collect evidence, and update the model when unmodeled rules are discovered.

### 8.1. Transition–Test Traceability Matrix

| Transition ID | Rule | Test Case | Coverage |
|---|---|---|---|
| TR-01 | Submit valid order to start payment | TC-ST-001 | Covered |
| TR-02 | Cancel unsubmitted order | TC-ST-008 | Covered |
| TR-03 | Valid payment success | TC-ST-002 | Covered |
| TR-04 | Payment failure | TC-ST-003 | Covered |
| TR-05 | Cancel order while pending | TC-ST-010 | Covered |
| TR-06 | Payment timeout | TC-ST-005 | Covered |
| TR-07 | Retry while attempts remain | TC-ST-004 | Covered |
| TR-08 | Cancel after failed payment | TC-ST-009 | Covered |
| TR-09 | Approved refund | TC-ST-006 | Covered |
| TR-10 | Duplicate success notification | TC-ST-007 | Covered |

This matrix illustrates how to link transitions to test cases. TC-ST-010 is only valid once a policy permitting cancellation of pending-payment orders is confirmed. If the policy is unclear, log it as a clarification item rather than inventing an outcome.

### 8.2. Choosing Test Sequences to Cover Multiple Transitions

A single sequence can cover multiple transitions:

~~~text
Create order
  -> CART
Submit order
  -> PENDING_PAYMENT
Payment fails
  -> PAYMENT_FAILED
Retry
  -> PENDING_PAYMENT
Payment succeeds
  -> PAID
Approve refund
  -> REFUNDED
~~~

This sequence covers multiple states and transitions, but if one step fails, subsequent steps cannot run. In automation, consider splitting tests by objective or preparing independent initial states for better defect diagnosis.

A long test sequence can save setup time but creates dependencies. Choose sequence lengths based on coverage goals and fault-isolation capability.

## 9. Testing Guards and Event Data

A transition may have multiple guards. Checking a single passing-guard case is insufficient to verify the rule.

For example, transitioning `PENDING_PAYMENT` to `PAID` requires:

- Valid signature.
- Matching transaction ID.
- Matching amount.
- Matching currency.
- Transaction not yet recorded.
- Order still in a state accepting payment.

You can design:

| Test ID | Signature | Transaction ID | Amount | Currency | Already Processed? | Result |
|---|---|---|---:|---|---|---|
| TC-GUARD-01 | Valid | Match | Match | Match | No | Transition to PAID |
| TC-GUARD-02 | Invalid | Match | Match | Match | No | Reject |
| TC-GUARD-03 | Valid | Mismatch | Match | Match | No | Reject / reconcile |
| TC-GUARD-04 | Valid | Match | Wrong | Match | No | Do not move to PAID |
| TC-GUARD-05 | Valid | Match | Match | Wrong | No | Reject |
| TC-GUARD-06 | Valid | Match | Match | Match | Yes | Idempotent, do not record duplicate |

When multiple guards fail simultaneously, determine whether the system returns one prioritized error or a list of errors. Do not guess validation order if the contract does not specify it.

To test each guard independently, keep the remaining conditions valid and vary only one condition. This helps pinpoint the exact cause when a test fails.

## 10. Conditional States and Extended Data Variables

A basic model may need additional data variables to decide transitions—for example, payment attempt counts, deadlines, amounts, user roles, or payment methods.

An **extended state machine** adds data variables and guards to the state model. You do not need a separate state for every variable value.

For example, instead of creating `PAYMENT_FAILED_1`, `PAYMENT_FAILED_2`, `PAYMENT_FAILED_3`, you can keep the `PAYMENT_FAILED` state and an `attempts` variable:

- `retry_payment` is allowed if `attempts < maxAttempts`.
- On retry, increment `attempts`.
- When reaching the limit, disallow retry or transition to `RETRY_EXHAUSTED` if business rules require.

Table:

| State | Event | Guard | Action | Next State |
|---|---|---|---|---|
| PAYMENT_FAILED | retry_payment | attempts < maxAttempts | attempts = attempts + 1; create new transaction | PENDING_PAYMENT |
| PAYMENT_FAILED | retry_payment | attempts >= maxAttempts | Do not create transaction; log rejection reason | PAYMENT_FAILED or RETRY_EXHAUSTED per contract |

Tests should cover:

- `attempts = maxAttempts - 1`: retry is allowed.
- `attempts = maxAttempts`: retry is blocked.
- `attempts > maxAttempts`: anomalous state data handled per rules.
- Negative or null `attempts` values if data corruption is possible.
- Changing `maxAttempts` configuration while an order is pending, if dynamic configuration is supported.

Do not create new states merely to represent every numeric value. Use extended variables when values only affect guards or actions without altering the meaning of the state.

## 11. Duplicate, Out-of-Order Events and Asynchronous Processing

In distributed systems, events can be resent, arrive late, or arrive out of the expected order. This is a major risk area for state transition models.

### 11.1. Duplicate Events

For example, a payment gateway sends the same success webhook multiple times. The system must ensure the same event does not create duplicate business effects.

Verify:

- State remains `PAID`.
- Only one charge transaction is recorded.
- Only one ledger update occurs.
- No duplicate confirmation notification is emitted if the contract forbids it.
- Response to the duplicate webhook matches the integration contract.
- Idempotency key or event ID is stored and matched accurately.

### 11.2. Out-of-Order Events

Example:

1. Receive `payment_success`.
2. Receive an old, delayed `payment_failure`.

If the order is already `PAID`, the old failure notification must not revert the order back to `PAYMENT_FAILED`. The system must compare transaction IDs, event versions, or timestamps per contract.

Tests should verify:

- Final state does not regress to an older state.
- The stale event is ignored or recorded per rules.
- No conflicting side effects occur.
- Logs have sufficient detail for investigation if needed.

### 11.3. Timeouts and Concurrent Events

`payment_success` and `payment_timeout` can arrive almost simultaneously. Outcomes must be determined by precedence rules, cutoff timestamps, or synchronization mechanisms.

Do not assume which event arrived first based solely on send time. Identify the authoritative time source, processing order, and atomicity of the state transition.

Tests may include:

- Success processed before timeout.
- Timeout processed before success notification.
- Two events arriving concurrently or racing to update.
- Retry after timeout.
- Callback arriving after order expiration.

Expected results must come from approved policy. If the business has not decided how to handle late payments, log it as a clarification point instead of inventing an oracle.

### 11.4. Atomicity of Transitions

A transition may need to update multiple pieces of data: order status, transaction, ledger, and inventory. If one part succeeds while another fails, the system can end up in an inconsistent state.

Determine:

- Are the updates within a single transaction?
- If one step fails, is there a rollback?
- Is there an outbox, retry, or compensation mechanism?
- Can events be replayed safely?
- Are intermediate states exposed publicly?

State transition tests should verify invariants and side effects after failures, not only target states when everything succeeds.

## 12. State Invariants

An Invariant is a condition that must always hold true across all states or at certain points in the lifecycle.

Examples:

- A `PAID` order must have a valid payment transaction.
- A transaction ID can record a charge at most once.
- A `CANCELLED` order must not continue normal shipping processing.
- A `REFUNDED` order must have a corresponding refund transaction.
- Payment attempt count must not be negative.
- An `EXPIRED` order must not create a new payment session if policy disallows it.

Invariants help test beyond individual arrows. A transition might move an order to the right state while corrupting related data.

### 12.1. Invariant and Verification Table

| Invariant ID | Invariant | Check Timing | Suggested Test |
|---|---|---|---|
| INV-PAY-01 | PAID must have a valid payment transaction | After payment confirmation | TC-ST-002 |
| INV-PAY-02 | One transaction ID is never recorded twice | After duplicate callback | TC-ST-007 |
| INV-ORD-01 | CANCELLED must not spawn new shipments | After cancellation and after late events | Cancellation / late-event test |
| INV-PAY-03 | Retry count does not exceed limit | After each retry | Guard attempts test |
| INV-REF-01 | REFUNDED must have a refund record | After refund | TC-ST-006 |

## 13. Distinguishing State Models from Linear Workflows

A linear workflow describes steps in a fixed sequence. A state model describes conditions that can exist and events that can alter them, including branches, loops, and prohibited paths.

For example, a workflow "create order → pay → ship" does not tell you:

- How many times can a failed payment be retried?
- Can an order be cancelled while awaiting payment?
- When does timeout occur?
- How are duplicate callbacks handled?
- Can a refund occur after payment?
- How are out-of-order events handled?

State diagrams or transition tables clarify these questions. If a system only has a sequence of steps without branches or persistent states, an activity diagram or sequence diagram may fit better. Choose the representation based on the questions you need to answer.

## 14. Choosing a State Diagram or a State Transition Table?

| Criterion | State Diagram | State Transition Table |
|---|---|---|
| Primary purpose | See overall lifecycle and paths | Detail conditions and actions |
| Visibility of branches and loops | Very good | Good if table is well organized |
| Many guards | Can clutter the diagram | Expresses details well |
| Reviewing invalid events | Hard if combinations are large | State–event matrix is convenient |
| Communicating with business | Visual | Structured, easy to check row by row |
| Generating test cases | Supports choosing path sequences | Supports creating tests for each transition and guard |
| Spotting unspecified cells | Harder | Easy to spot blank cells in matrix |

A good practice is using a diagram to describe structure and a table to check completeness. When a model is small, either may suffice; for multi-branch or high-risk flows, using both reduces misunderstandings.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing states with events | Hard-to-understand model, tests cannot specify initial state | Use nouns or adjectives for states, verbs for events |
| Merging multiple objects into one state machine | State count explodes and is hard to maintain | Model order, payment, and shipping separately when needed |
| Not defining terminal states | System may accept invalid events after completion | Define terminal states per scope |
| Omitting guards | Tests do not know which conditions allow the transition | Explicitly record guards and required data |
| Skipping invalid transitions | System may accept wrong actions | Create tests from prohibited events in key states |
| Meaningless blank cells in table | Unclear whether prohibited, N/A, or unspecified | Use clear labels like Not allowed, N/A, No-op, TBD |
| Checking only target state | Misses duplicate side effects or inconsistent data | Verify transactions, events, audits, and invariants |
| Not testing event sequences | Bugs appear only after retries, timeouts, or duplicate callbacks | Add transition-pair and path tests based on risk |
| Modeling every variable value as a state | State machine bloats | Use extended variables and guards |
| Not defining duplicate event behavior | May charge or notify multiple times | Test idempotency and self-transitions |
| Assuming event ordering is always right | Stale callbacks can regress state | Test late, out-of-order, and competing events |
| Diagram and table out of sync | Conflicting test oracle | Use transition IDs and cross-review both representations |
| Calling state coverage transition coverage | Coverage reported higher than actual | Report exact criterion and denominator used |

## 16. Practical Process from Requirements to Test Model

Follow this sequence:

1. **Select object:** identify a specific entity or state dimension.
2. **Define scope:** which event starts it and where it ends.
3. **Read source rules:** identify requirements, acceptance criteria, and policies.
4. **List states:** name, define, and classify initial/terminal states.
5. **List events:** record origin sources and accompanying data.
6. **Define transitions:** current state, event, guard, action, and target state.
7. **Describe invalid events:** reject, ignore, no-op, or route to exception handling.
8. **Draw diagram:** check main paths, branches, loops, and unreachable states.
9. **Build tables:** record details of every transition and the state–event matrix.
10. **Cross-check model:** ensure diagram and table share identical transition IDs, guards, and outcomes.
11. **Select coverage criteria:** state, transition, transition pair, path, and invalid transition.
12. **Design test cases:** set initial state, emit event, verify state and side effects.
13. **Check invariants:** verify conditions that must always hold after each transition.
14. **Assess risk:** prioritize financial, security, data, and asynchronous event flows.
15. **Trace and maintain:** link tests to requirements, transitions, defects, and model versions.

### 16.1. State Transition Table Template

| Transition ID | Current State | Event | Guard | Action | Next State | Requirement ID |
|---|---|---|---|---|---|---|
| TR-001 | STATE_A | EVENT_X | Condition met | Action to execute | STATE_B | REQ-001 |
| TR-002 | STATE_B | EVENT_Y | Condition not met | Reject / keep unchanged | STATE_B | REQ-002 |

### 16.2. State–Event Matrix Template

| Current State | EVENT_A | EVENT_B | EVENT_C |
|---|---|---|---|
| STATE_A | STATE_B | Not allowed | TBD |
| STATE_B | No-op | STATE_C | STATE_A |
| STATE_C | Not allowed | Not allowed | Final / N/A |

TBD must be clarified before considering the model complete. Not allowed is an intentional rule. N/A is used only when an event makes no sense for that object or state.

### 16.3. State Transition Test Case Template

| Field | Content |
|---|---|
| Test Case ID | TC-STATE-001 |
| Title | Transition from state A to B on receiving event X |
| Requirement ID | REQ-001 |
| Transition ID | TR-001 |
| Initial state | STATE_A |
| Preconditions | Required data and permissions ready |
| Event | EVENT_X |
| Guard data | Values used to verify conditions |
| Expected state | STATE_B |
| Expected action | Business action performed exactly once |
| Negative assertion | No prohibited side effects occur |
| Oracle | Approved state model |
| Evidence | Before/after state, response, event, and related records |

## 17. Pre-Handoff Checklist

- [ ] Object and lifecycle scope are clearly defined.
- [ ] States have unambiguous names and definitions.
- [ ] Initial and terminal states are defined.
- [ ] Events include origin sources and required data.
- [ ] Each transition has source state, event, guard, and target state.
- [ ] Actions and side effects are described.
- [ ] Self-transitions back to the current state are explicitly noted if any.
- [ ] Invalid transitions are distinguished from failing guards.
- [ ] Matrix cells are classified: valid, not allowed, not applicable, or pending clarification.
- [ ] Diagram and transition table are consistent.
- [ ] Independent state machines are not merged into a giant state list.
- [ ] Extended data variables and retry conditions are described.
- [ ] Duplicate, late, out-of-order, and timeout events are considered.
- [ ] State invariants and side effects are verified.
- [ ] Coverage criteria are clearly stated without confusing state and transition coverage.
- [ ] Test cases have specific initial states, events, guards, and expected states.
- [ ] Test cases link to requirement IDs, transition IDs, and risks.
- [ ] Unclear rules are logged for confirmation with the business owner.

## Conclusion

State diagrams show an object's lifecycle, branches, and paths; state transition tables detail current states, events, guards, actions, and next states. Using both representations together lets the team see the overall structure while systematically reviewing each rule.

From a confirmed model, testers can design tests for each state, transition, event sequence, and invalid transition. Verifying both states and side effects, duplicate events, and invariants uncovers lifecycle defects that testing single operations in isolation struggles to catch. Each test case must be traceable back to the requirement or rule that created that transition.
