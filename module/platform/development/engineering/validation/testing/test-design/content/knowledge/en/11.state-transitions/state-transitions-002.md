# Distinguishing State from Plain Data Values

In a system, many data fields can take finite values such as `draft`, `approved`, `high`, `VND`, or `card`. However, not every field with multiple values describes the state of a workflow. A state represents a mode of existence of an object or process at a point in time; it determines which events are accepted, which actions are allowed, and which conditions must always hold true. Plain data values describe an attribute of the object and can typically change without altering the object's lifecycle.

Distinguishing these two concepts is critical when designing tests. If you treat every enum value as a state, the team may build unnecessary state transition models. Conversely, if you treat state merely as a string stored in a database, the team can easily miss transition rules, invalid events, and state-dependent side effects. In **VALIDATION_TESTING_TEST_DESIGN**, testers need to turn business rules into test cases with clear preconditions, events, expected results, and traceability.

## 1. Concepts to Distinguish

| Concept | Meaning | Example in an Order System |
|---|---|---|
| Entity (object) | An identifiable entity with a lifecycle to manage | Order `ORD-1001` |
| State | The mode of an object at a point in time, tied to rules and allowed behavior | Draft, pending payment, paid, cancelled |
| Data value | The value of an attribute describing the object | Total 500,000 VND, currency VND, method card |
| Event | Something that happens and can trigger processing or a state transition | User submits order, payment gateway confirms success |
| Transition | A rule transforming the current state into the next state given an event and matching conditions | Pending payment + confirmation succeeded → Paid |
| Guard | A condition that must hold true for the transition to occur | Order submitted, valid amount, transaction belongs to the right order |
| Action / effect | Work the system performs when a transition occurs | Record transaction, issue receipt, write log |
| Invariant | A rule that must hold true in one or more states | A paid order must have a linked successful transaction |

A state is not just a stored name or code. It carries business meaning and constrains behavior. For example, when an order is in `Paid`, the system may disallow editing the total amount or submitting another payment request. When the order is in `Draft`, the creator can edit the address and product list. It is these rules that differentiate a state from an ordinary data attribute.

## 2. State Is Not Synonymous with an Enum Value

A database field is often used to store a state code, such as `order.status = "PAID"`. This field is the representation of the state. The meaning of the state also includes allowed transitions, transition conditions, accompanying actions, and invariants to maintain.

Conversely, a field with a restricted set of values is not necessarily a state:

| Field | Example Values | Is It a State? | Reason |
|---|---|---|---|
| `orderStatus` | `DRAFT`, `SUBMITTED`, `PAID` | Usually yes | Each value corresponds to a phase of the order lifecycle and governs allowed actions |
| `paymentMethod` | `CARD`, `WALLET`, `BANK_TRANSFER` | No | Describes payment method; changing method does not by itself create a new lifecycle phase |
| `priority` | `LOW`, `MEDIUM`, `HIGH` | Usually no | Describes priority level; can change while the object remains in the same processing phase |
| `currency` | `VND`, `USD`, `EUR` | No | Describes currency unit |
| `accountStatus` | `ACTIVE`, `SUSPENDED`, `CLOSED` | Likely yes | If each value governs behavior, permissions, and account lifecycle transitions |
| `temperatureUnit` | `C`, `F` | No | Describes unit of measurement, not a processing phase |

A field's name does not determine its nature. `status` could be misused to store an attribute like `HIGH` or `INTERNAL`; a field named `phase` or `mode` can still describe a state if it governs lifecycle and behavior. Look at business rules and actual transitions rather than concluding from variable names or data types.

### 2.1. A Data Change Might Not Be a State Transition

Suppose an order is in `Draft`. The user changes the shipping address, adds a note, or switches the payment method. The order's attributes changed, but the order remains in `Draft`. When the user selects "Submit Order," the system validates mandatory data and moves the order to `Pending Confirmation`. Only this is a state transition because the lifecycle phase and set of allowed actions have changed.

Another example: the priority of a support ticket changes from `Low` to `High`. If both values still permit the same actions such as assigning, commenting, and closing the ticket, this is only an attribute change. If policy dictates that high-priority tickets enter a separate workflow with different SLAs and handling permissions, the system might model that difference as a state or a separate workflow dimension. The decision must be based on business meaning, not solely on whether a value changed.

### 2.2. A State Can Be Derived from Multiple Fields

Not every system stores state in a single column. State can be derived from multiple pieces of data, for example:

- Application submitted (`submittedAt` has a value) and not yet approved (`approvedAt` is empty) → pending approval.
- Contract has reached effective date (`effectiveAt`) and has not reached end date (`endAt`) → currently active.
- Account locked (`locked = true`) or closed (`closedAt` has a value) → cannot log in, though the two cases may have different recovery rules.

When state is derived, you need to define the expression or precedence order of conditions. If two fields produce conflicting results—for instance, `closedAt` is populated while `active = true`—the system must have a consistency rule. Tests should check both derived states and inconsistent data combinations.

## 3. State and Transition Models

A state transition model describes the set of states, events, conditions, and actions that alter state. A simple model can be represented as a finite state machine. The model helps answer four questions:

1. Which states can the object be in?
2. Which events can occur in each state?
3. Which conditions must hold true to accept an event?
4. After transitioning state, what data must the system update and what actions must it perform?

Example of a minimal order lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit [valid order]
    PendingPayment --> Paid: PaymentSucceeded [verified]
    PendingPayment --> PaymentFailed: PaymentFailed
    PaymentFailed --> PendingPayment: Retry [retry allowed]
    Draft --> Cancelled: Cancel
    PendingPayment --> Cancelled: Cancel [not captured]
    Paid --> Refunded: RefundApproved [refundable]
    Paid --> Completed: FulfilmentCompleted
    Refunded --> [*]
    Completed --> [*]
    Cancelled --> [*]
```

This diagram is only an example. Each product needs to clearly define terminal states, refund conditions, cancellation capabilities, and specific transitions. Avoid adding states merely to reflect every value of a data field.

### 3.1. Specifying a State Transition

A transition should be described clearly enough to be testable:

| Component | Question to Answer | Example |
|---|---|---|
| Source state | Which state must the object currently be in? | `PendingPayment` |
| Event | What triggers processing? | `PaymentSucceeded` |
| Actor / event source | Who or which system emits the event? | Authenticated payment gateway |
| Guard | Which condition must hold true? | Valid transaction ID, matching order, and matching amount |
| Target state | If accepted, where does the object move? | `Paid` |
| Action / effect | What does the system need to do? | Save transaction, write log, send receipt |
| Invariant | Which rule must hold true after the transition? | Do not record payment twice |

A transition description can be written concisely as: "When an order in `Pending Payment` receives a `PaymentSucceeded` event, if the callback signature is valid and the order ID and amount match the pending transaction, the system moves the order to `Paid`, records the transaction ID, and produces payment effects exactly once." This description provides the source for writing preconditions, input data, execution steps, and expected results.

### 3.2. Initial, Intermediate, and Terminal States

An initial state is the starting point of an object's lifecycle. Intermediate states permit ongoing activities, such as `Pending Approval` or `Processing`. Terminal states denote that a lifecycle branch has ended, such as `Cancelled`, `Completed`, or `Closed`.

Not all terminal states are alike. `Cancelled` may end before payment; `Refunded` may end after a paid transaction; `Completed` may disallow editing contents while still permitting viewing or downloading invoices. You need to specify actions still allowed after a terminal state and identify which states can be reopened if business rules allow.

## 4. Rules to Determine Whether a Value Is Truly a State

When it is unclear whether a field should be modeled as a state, check the following indicators:

- The value represents a phase or mode of existence of the object rather than merely describing a characteristic.
- Allowed or prohibited actions change depending on that value.
- There is a set of events or conditions to transition from this value to another.
- Transitions carry business significance, require audit trails, or enforce permission controls.
- There are invariants that must be maintained when the object holds that value.
- Some values may serve as initial, terminal, or temporary states.

Not every indicator must appear. However, if a value does not change behavior, has no transition rules, and only describes an attribute, it usually does not need to be treated as a state in a state machine.

A practical question is: "If this value changes, which actions become allowed or prohibited, and what rules govern that change?" If there is no concrete business answer, the field may just be descriptive data.

## 5. Designing Tests for States and Transitions

State testing does not stop at verifying a value was saved. You must verify source state, event, guard, target state, actions, and invariants. Common coverage criteria include:

| Criterion | Coverage Scope | Testing Question |
|---|---|---|
| State coverage | Each state is reached at least once | Can each state be created and observed? |
| Transition coverage | Each allowed transition is executed at least once | Have all valid transition paths been tested? |
| Transition-pair coverage | Each consecutive pair of transitions is tested | Does the result of the prior transition properly affect the next one? |
| Guard coverage | Both true and false guards are tested | Does the system reject when conditions are missing? |
| Invalid-transition coverage | Events not allowed in the current state are attempted | Are invalid events rejected without corrupting data? |
| Path / sequence coverage | Important sequences of events are tested | Are ordering, repetition, cancellation, or retries correct? |

Covering all states is not synonymous with covering all transitions. For example, tests might create `Draft`, `Pending Payment`, and `Paid`, without testing the `Payment Failed` or `Cancelled` branches. Similarly, covering every single transition individually does not guarantee that every sequence of two or three transitions works properly. Choose coverage levels based on workflow complexity and risk.

### 5.1. Testing Valid Transitions

For each specified transition, create at least one test with the right source state, appropriate actor and event, satisfied guard, and valid input data. Verify the target state, changed data fields, history records, notifications, and integration effects.

### 5.2. Testing Invalid Transitions

Try sending an event not permitted in the current state, such as requesting a refund when the order is still a draft or sending an initial payment for a cancelled order. Expected results usually include:

- The request is rejected per the API or UI contract.
- State and business data are not unintentionally modified.
- No side effects occur, such as deducting money, sending notifications, or creating duplicate records.
- Errors are logged sufficiently for investigation without exposing sensitive data.

### 5.3. Testing Guards and Condition Boundaries

A transition may only be allowed when conditions hold, such as an order having a positive total, the approver not being the creator, or a transaction matching the amount. Test both true and false guard cases. If a guard is based on numeric values, combine with boundary value analysis; if based on permissions, combine with authorization testing; if based on deadlines, test before, exactly at, and after expiration.

### 5.4. Testing Duplicate, Out-of-Order, and Concurrent Events

In asynchronous systems, callbacks or messages can arrive late, repeatedly, or out of the expected order. For example, a payment success callback may arrive twice, or a failure callback may arrive after a success callback. The system must define handling rules based on transaction ID, state version, or idempotency key.

Tests should verify that duplicate events do not produce effects twice, old events do not overwrite newer states, and two concurrent requests do not leave the object in an inconsistent state. For retryable operations, verify idempotency per contract. Do not assume later-arriving events are always newer; use defined business ordering or timestamps/versions.

## 6. Test Example for an Order Lifecycle

Suppose the system has the following illustrative rules:

- Newly created orders are in `Draft`; the creator can edit data.
- An order can only be submitted when it has at least one item and a valid shipping address.
- Submitted orders transition to `Pending Payment`.
- A valid payment callback matching the amount transitions the order to `Paid`.
- Orders in `Draft` or `Pending Payment` can be cancelled conditionally; paid orders must go through the refund workflow.
- A successful transaction is recorded only once.

These rules are illustrative assumptions. When applying to a real product, replace them with requirements confirmed by the business owner.

| Test ID | Initial State | Event / Condition | Expected Result |
|---|---|---|---|
| ST-01 | No order yet | Create order with valid data | Creates object in `Draft` state |
| ST-02 | Draft | Edit valid shipping address | Address is updated; state remains `Draft` |
| ST-03 | Draft | Submit order with valid items and address | Transitions to `Pending Payment`; submission timestamp recorded |
| ST-04 | Draft | Submit order without items | Rejected; state remains `Draft`; no payment request created |
| ST-05 | Pending payment | Valid success callback, matching order and amount | Transitions to `Paid`; transaction saved and history recorded |
| ST-06 | Pending payment | Callback with invalid signature or wrong amount | Rejected / routed to error handling per contract; does not transition to `Paid` |
| ST-07 | Paid | Resend the same success callback | Does not record transaction or produce effects a second time |
| ST-08 | Paid | Direct cancellation request | Rejected or routed to refund workflow per policy; does not silently transition to `Cancelled` |
| ST-09 | Cancelled | Late payment success callback arrives | Does not auto-transition order to `Paid`; handles transaction per late-event rules |
| ST-10 | Draft | Send `PaymentSucceeded` event before order is submitted | Does not accept state transition; does not record payment |

ST-02 is an important example for distinguishing a data change from a state transition: the address changes, yet the lifecycle remains in `Draft`. ST-03 is a true state transition because submitting the order changes the phase and the actions permitted next. ST-07 through ST-10 verify safety when events are duplicated, late, or out of order.

## 7. Common Model Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating every enum as a state | Bloated, hard-to-understand model and testing many cases without lifecycle meaning | Identify which values genuinely alter behavior and transition rules |
| Storing state names without specifying transitions | Unclear which events are allowed or which conditions must be checked | Write a transition table including source, event, guard, target, and action |
| Allowing arbitrary state updates | Objects can skip business steps or enter invalid states | Allow transitions only through defined events and rules |
| Ignoring terminal states | Finished objects still get modified or reprocessed | Clearly define allowed actions and reopening rules |
| Not testing duplicate events | May charge payment, send notifications, or create records twice | Design idempotency and transaction locking tests |
| Checking only the target state | Misses side effects, history, and invariants | Verify data, actions, event logs, and integration effects |
| Merging multiple states with different rules | Wrong permissions and behavior get applied | Split states when actions, transitions, or invariants differ |
| Confusing attributes with states | Ordinary data changes are mistaken for workflow steps | Analyze business meaning and the set of allowed actions |

## 8. Process for Analyzing and Designing State Transition Tests

1. **Select the object with a lifecycle:** identify the entity or process to test and its start/end points.
2. **List business-meaningful states:** describe conditions for an object to belong to each state and the allowed actions.
3. **Classify data fields:** determine which fields only describe attributes and which represent or help derive state.
4. **List events and actors:** record event sources, trigger conditions, and permissions of the person or system sending the event.
5. **Build a transition table:** for each source state and event, specify guards, target state, actions, and invariants.
6. **Identify prohibited transitions:** clearly note invalid events and expected responses, including whether data remains unchanged.
7. **Select coverage criteria:** consider state, transition, transition-pair, guard, and high-risk sequences.
8. **Write tests and prepare data:** each test includes initial state, actor, event, data, execution steps, results, and evidence.
9. **Test asynchronous scenarios:** examine duplicate events, late arrivals, out-of-order events, retries, and concurrent requests.
10. **Trace and maintain:** link tests to requirements and transitions; update the model when workflows or policies change.

Before finalizing, self-check:

- Does each state have a clear definition and is it distinguishable from other states?
- Have enum values that are merely data attributes been separated from the state model?
- Does each transition have a specific source state, event, guard, and target state?
- Are both valid and invalid transitions tested?
- Are post-transition side effects and invariants verified?
- Have terminal states, duplicate events, late events, and retries been considered?
- Are coverage criteria clearly stated and traced to requirements?

## 9. Conclusion

State describes an object's mode of existence and governs which events, actions, and rules are permitted at that moment. Plain data values describe attributes; they can change without moving the object to a different lifecycle phase. A `status` field may store a state code, but the meaning of the state resides in the transition model, conditions, actions, and accompanying invariants.

When analyzing requirements, clearly distinguish what is a state, what is an attribute, which events change state, and which conditions must hold true. When designing tests, verify source states, valid and prohibited transitions, guards, side effects, duplicate events, and processing order. This approach catches workflow defects that testing individual data values in isolation cannot detect.
