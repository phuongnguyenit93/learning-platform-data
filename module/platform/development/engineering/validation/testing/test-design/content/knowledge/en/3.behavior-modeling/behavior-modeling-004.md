# Modeling States, Events, Guards, and Transitions

In **VALIDATION_TESTING_TEST_DESIGN**, behavior modeling turns business rules into a structure that can be analyzed and tested. Many features do not merely take an input and return an output; the outcome also depends on the current state, the event that just occurred, and the conditions that must be satisfied. For example, an order can be paid while awaiting payment, but cannot transition to delivered before being processed and shipped.

A state model describes which states a system can be in and what causes it to move from one state to another. By explicitly defining states, events, guards, and actions for each transition, the team can identify valid paths, rejected scenarios, boundary cases, and risks from duplicate or out-of-order events. The model also establishes a basis for tracing from requirements to test cases and assessing behavior coverage.

## 1. Four Core Components

A basic state model has four interrelated components:

| Component | Meaning | Question during analysis |
|---|---|---|
| State | A meaningful condition of an object or process at a point in time | What stage is the object currently in? |
| Event | Something that occurs or a request sent that may trigger processing | What causes the system to consider a state change? |
| Guard | Logical condition that must be true for a transition to be permitted | Given this event, what conditions must be satisfied? |
| Transition | Rule moving from source state to target state when event and guard match | Where does the system go and what action does it perform? |

A transition can be represented with the structure:

~~~text
(Source State, Event, Guard)
    -> (Target State, Action)
~~~

For example: when an order is in **PENDING_PAYMENT**, the **paymentConfirmed** event moves the order to **PAID** only if the payment amount matches the order total and the transaction belongs to the right order. Accompanying actions may record the confirmed transaction and emit a business event per the contract.

### State

A state describes a stable situation meaningful to business rules. A good state typically has these characteristics:

- Distinguishable from other states by rules or behavior.
- Defines what is permitted and what is forbidden.
- Observable or inferable through an interface, contract, or published data.
- Has entry, retention, or exit conditions if business logic specifies them.

For example, **PENDING_PAYMENT** and **PAID** are two distinct states because they allow different actions. While awaiting payment, the system may accept payment confirmation or cancellation per policy. Once paid, the system may allow order fulfillment to start and must prevent recording a second successful payment as an unintended new transaction.

Do not create states merely to reflect individual technical operations if they create no difference in rules or behavior. Conversely, if two situations carry different permissions, obligations, or handling, merging them into one state can lose important test conditions.

### Event

An event is a signal causing the model to consider a transition. Events usually have names expressing what happened or the action requested, such as **submitOrder**, **paymentConfirmed**, **cancelRequested**, **paymentDeadlineReached**, or **deliveryConfirmed**. Events can carry data such as order ID, transaction ID, amount, timestamp, and origin.

In distributed systems, distinguish between:

- **Command:** a request an actor sends to the system proposing that something be done, such as requesting order cancellation.
- **Event:** information that something has happened, such as the order was cancelled or payment was confirmed.

Some simple models refer generically to transition-triggering inputs as events. Still, distinguishing commands from events clarifies who has authority to request an action, who is responsible for confirming the outcome, and which system emits information after the action completes.

An event needs enough data to test relevant rules. For example, a payment-confirmed event might carry transaction ID, order ID, amount, currency, and verification result. Tests must check both event contents and how the system handles missing fields, wrong formats, or mismatched data.

### Guard

A guard is a logical expression determining whether a transition is permitted to execute. A guard is evaluated in the context of the current state, event, and business data.

Example:

~~~text
event = paymentConfirmed
guard = orderIdMatches
        AND amountMatches
        AND currencyMatches
        AND paymentIsAuthentic
~~~

Guards should express clear, testable business conditions. If a guard is false, the corresponding transition is not executed. The system needs a defined policy for invalid events: reject with an appropriate error, ignore, log for investigation, queue for processing, or execute a compensation flow. The specific policy must come from requirements and contracts; do not assume every blocked event returns the same error code.

Keep guards free of side effects. Evaluating a condition should not deduct inventory, send notifications, or record payments, because doing so makes results unpredictable when guards are re-evaluated. Data mutations should belong to the action of an accepted transition.

### Transition and actions

A transition specifies source state, triggering event, guard, target state, and related actions. Actions can update business data, send notifications, create tasks, or emit subsequent events.

A detailed model may distinguish:

- **Entry action:** runs when an object enters a state.
- **Exit action:** runs when an object exits a state.
- **Transition action:** runs when a specific transition is accepted.
- **Internal transition:** handles an event while remaining in the same state, if allowed by the model and business rules.

For each action, determine observable outcomes and handling when the action fails. For example, if moving an order to **EXPIRED** must release reserved inventory, tests must verify both the new state and that available inventory updates properly. Checking only the state label can miss side-effect bugs.

## 2. Building a Model from Business Rules

A model can be constructed in the following sequence:

1. **Choose the object and scope.** Determine whether the model applies to an order, account, support ticket, or an entire workflow. Avoid mixing states of multiple objects if they have different lifecycles.
2. **Collect meaningful states.** Find business stages and determine which permissions, actions, or obligations differ in each stage.
3. **List events.** Capture user actions, responses from other services, time milestones, and operational events.
4. **Identify transitions.** For each state-event pair, record the target state if the transition is accepted.
5. **Write guards.** Turn phrases like "if", "only when", "before deadline", "authenticated" into testable logical expressions.
6. **Record actions and side effects.** Identify changed data, notifications, emitted events, and resources to release.
7. **Identify invalid cases.** Consider events arriving in the wrong state, false guards, duplicate events, late events, or incomplete data.
8. **Confirm with the business owner.** Clarify ambiguous rules before using the model as a test oracle.

A model needs an initial state and should designate terminal states if the lifecycle has endpoints. A terminal state does not necessarily mean data is deleted; it may simply mean the process is complete and no longer accepts normal transitions.

### Example: order lifecycle

Suppose illustrative requirements state:

- When a customer submits a valid order, it moves to awaiting payment and the system reserves inventory.
- Upon receiving valid payment confirmation for the right order and amount, the order moves to paid.
- A paid order can move to processing, then be handed to a carrier, and finally be confirmed as delivered.
- An order awaiting payment can be cancelled or expire; in either case, reserved inventory is released.
- A payment event arriving after the order expires must be handled according to a separate agreed policy.

This is an illustrative model for practice. State names, cancellation policies, payment deadlines, and late-payment handling must be confirmed against each product's actual requirements.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submitOrder [authorized and cartValid and stockAvailable] / reserveStock
    PENDING_PAYMENT --> PAID: paymentConfirmed [orderMatches and amountMatches and paymentAuthentic] / recordPayment
    PENDING_PAYMENT --> CANCELLED: cancelRequested [cancellationAllowed] / releaseStock
    PENDING_PAYMENT --> EXPIRED: paymentDeadlineReached / releaseStock
    PAID --> FULFILLING: startFulfillment / allocateItems
    FULFILLING --> SHIPPED: dispatch / createShipment
    SHIPPED --> DELIVERED: deliveryConfirmed / closeOrder
    CANCELLED --> [*]
    EXPIRED --> [*]
    DELIVERED --> [*]
~~~

From the model, the team can read several rules:

- There is no direct transition from **DRAFT** to **SHIPPED**.
- **paymentConfirmed** can move an order from **PENDING_PAYMENT** to **PAID** only when all relevant guards are true.
- Once an order is **EXPIRED**, a late payment event cannot be processed as a normal payment confirmation.
- Inventory release actions must be tested when an order is cancelled or expires.
- **DELIVERED** is a terminal state in the illustrative model; return or refund requests will require an additional workflow or model.

A diagram does not replace a detailed rule table. For each transition, documentation should specify event data, guard expressions, actions, observable outcomes, and handling when conditions are not met.

## 3. Representing the Model with a Transition Table

State diagrams provide an overview of paths. Transition tables are useful when thoroughly reviewing each combination of state and event:

| Current state | Event | Guard | Next state | Main action |
|---|---|---|---|---|
| DRAFT | submitOrder | User authorized, cart valid, stock available | PENDING_PAYMENT | Reserve stock, create payment request |
| PENDING_PAYMENT | paymentConfirmed | Order, amount, and transaction valid | PAID | Record payment |
| PENDING_PAYMENT | cancelRequested | Cancellation request valid | CANCELLED | Release stock |
| PENDING_PAYMENT | paymentDeadlineReached | Deadline reached and unpaid | EXPIRED | Release stock |
| PAID | startFulfillment | Order eligible for fulfillment | FULFILLING | Allocate items |
| FULFILLING | dispatch | Shipping details valid | SHIPPED | Create shipment details |
| SHIPPED | deliveryConfirmed | Delivery confirmation valid | DELIVERED | Complete order |

This table lists only valid transitions in the example. For a complete analysis, also list unaccepted events per state and corresponding response policies. If one state accepts the same event across multiple transitions, determine whether the guards are mutually exclusive. If two guards can be true simultaneously, the model can become non-deterministic because it is unclear which transition will be chosen.

To keep the model testable, answer these questions:

- Does each state have at least one appropriate entry path and exit path?
- Is any state unreachable or impossible to leave unintentionally?
- Does any transition lack a required guard, action, or observable outcome?
- Do two transitions share an event and satisfy guards simultaneously?
- Are any events forgotten, especially timeouts, cancellations, retries, and external error responses?
- Do terminal states truly prevent unauthorized transitions?

## 4. From State Model to Testing Strategy

The model reveals the behavior space; coverage techniques indicate which parts of that space the team has tested. No single coverage level fits all risks. Choose criteria based on impact, complexity, and defect likelihood.

### State coverage

**State coverage** requires tests to visit every state under test at least once. This criterion detects unreachable states or defects in state-entry handling. However, state coverage alone does not prove every way of changing state works.

For example, one test may pass through **DRAFT**, **PENDING_PAYMENT**, **PAID**, **FULFILLING**, **SHIPPED**, and **DELIVERED**, yet still leave cancellation or expiration paths untested.

### Transition coverage

**Transition coverage** requires executing each valid transition at least once. This is a useful criterion for testing events, guards, actions, and target states.

In the order example, tests are needed for submitting an order, confirming payment, cancelling, expiring, starting fulfillment, handing over to the carrier, and confirming delivery. Forbidden transitions also need dedicated tests when risk is sufficiently high.

### Transition-pair and path coverage

**Transition-pair coverage** tests consecutive pairs of transitions. This criterion can uncover defects that appear only after a sequence of actions, such as an order being paid before fulfillment is allowed to start.

**Path coverage** tests paths through the model. If the model contains loops or a very large number of paths, testing every path is usually infeasible. Path lengths can be bounded, representative paths chosen, or high-risk paths prioritized.

### Guard and condition coverage

Each guard should be tested both when true and when false. For multi-condition guards, design data to prove each condition affects the decision.

For example, the payment guard includes:

- Order ID matches.
- Amount matches.
- Currency matches.
- Transaction is authenticated.

Create a case where all conditions are true so the transition succeeds, then make one condition false at a time to confirm the transition is blocked. For complex, high-risk guards, apply decision coverage or modified condition/decision coverage (MC/DC) to demonstrate each condition can independently alter the decision outcome.

### Invalid event coverage

The model should be tested when receiving events that:

- Are invalid in the current state, such as requesting dispatch while the order is still in **DRAFT**.
- Have payloads missing required fields or having wrong data types.
- Repeat because the sender retried after a timeout.
- Arrive late or out of order, such as payment confirmation arriving after order expiration.
- Have identifiers or reference data that do not match the object.

For each case, the expected result must state whether the state remains unchanged, whether side effects occur, what response is returned, and whether the event is logged for further handling.

## 5. Designing Test Cases from a Transition

A model-based test case should contain at least:

| Field | Content |
|---|---|
| Test ID | Unique identifier of the test case |
| Requirement / transition | Requirement ID and relevant model rule |
| Initial state | State of the object before sending the event |
| Setup data | Objects, permissions, business data, and time needed |
| Event | Event name and payload |
| Guard | Condition values configured in the test |
| Expected result | New state or preserved state |
| Actions and side effects | Data, notifications, events, or resources that must change |
| Evidence | Supported API, UI, event, business log, or observation channel |

Example test transitioning an order from awaiting payment to paid:

~~~text
ID: TC-SM-004
Objective: Accept payment confirmation only when matching the order
Transition: PENDING_PAYMENT -> PAID
Initial state:
  - Order ORD-100 is in PENDING_PAYMENT.
  - Order total is 500000 VND.
Event data:
  - event: paymentConfirmed
  - orderId: ORD-100
  - amount: 500000
  - currency: VND
  - payment authentication: valid
Execution:
  - Send payment confirmation event for ORD-100.
Expected result:
  - Order transitions to PAID.
  - Transaction is linked to the exact ORD-100.
  - Payment recording action runs only once
    per published duplicate-handling policy.
Evidence:
  - Order status via supported lookup API or UI.
  - Transaction details via published business channel.
  - Subsequent event if contract requires emission.
~~~

From this successful test, create negative guard variants: wrong order ID, wrong amount, wrong currency, and invalid transaction. Each variant should alter one condition at a time to pinpoint which guard blocks the transition. Expected results should follow the system's error contract and transaction-handling policy.

Another test checking an event arriving in the wrong state:

~~~text
ID: TC-SM-009
Objective: Disallow shipping an order before fulfillment
Initial state:
  - Order ORD-101 is in PENDING_PAYMENT.
Event:
  - dispatch
Execution:
  - Send dispatch request for ORD-101.
Expected result:
  - Do not transition order to SHIPPED.
  - Do not create shipment information.
  - System responds or logs event according to the agreed
    policy for invalid events.
Evidence:
  - Order state.
  - Shipment lookup result.
  - Published response or business record.
~~~

## 6. Testing Time and Distributed System Scenarios

State models are especially valuable when workflows involve timeouts, retries, or events from multiple systems.

**Timeout:** Identify the timer start point, deadline, time zone, and handling when an event arrives right on the boundary. Tests should check immediately before the deadline, at the deadline, and immediately after the deadline if timing rules distinguish these cases. Test clocks should be controlled or injected where supported to avoid flaky tests dependent on real-time execution.

**Duplicate events:** An external system may resend the same event when no response is received. If requirements mandate idempotent handling, sending the same event ID multiple times must not create multiple payments, multiple shipments, or multiple inventory deductions. Check both the final state and the number of side effects executed.

**Out-of-order events:** Networks or queues can deliver messages out of emission order. For example, a delivery notice arrives before the system records dispatch. Determine whether the system rejects, buffers, retries, or compensates. Do not pick a policy if requirements have not specified one.

**Concurrency races:** Two events may simultaneously attempt to modify one object, such as order cancellation and payment confirmation occurring nearly at the same time. The model must define valid outcomes, precedence, or arbitration rules. Tests must verify only one consistent outcome is recorded and no conflicting side effects are created.

**Mid-transition failures:** State may have updated while notification emission failed, or data updates succeeded partially. Identify transaction boundaries, retry mechanisms, and compensation rules. Tests should verify recovery and consistency per system guarantees.

## 7. Common Modeling Mistakes

1. **Confusing state with event.** "Paid" is a state; "payment confirmation received" is an event. Mixing the two makes the model hard to interpret and hard to test from.
2. **Defining states too vaguely.** Without pointing out distinct permissions or behaviors, the team struggles to determine how that state should be tested.
3. **Missing guards or writing untestable guards.** Phrases like "valid" must be broken down into specific conditions and verification data sources.
4. **Overlapping guards.** Multiple transitions satisfying the same event can yield non-deterministic results. Clarify mutual exclusion or precedence.
5. **Ignoring invalid events.** Testing only the happy path does not prove the system protects states from out-of-order actions.
6. **Checking only the final state.** The right state alongside duplicate notifications, doubly deducted inventory, or an unlinked transaction is still a defect.
7. **Using overly long paths for every test.** A large test traversing many states can be hard to diagnose when it fails. Combine short tests focused on single transitions with a few end-to-end flow tests.
8. **Skipping unclear requirements.** Deadlines, late-payment handling, and event races must be confirmed before turning into expected results.

## 8. Model Traceability and Change Management

Each important state and transition should link to one or more requirements. Each test case should also specify which state, guard, event, or action it verifies.

| Illustrative requirement ID | Behavioral rule | Model part | Illustrative test case |
|---|---|---|---|
| REQ-STATE-01 | Valid order moves to awaiting payment | DRAFT → PENDING_PAYMENT | TC-SM-001 |
| REQ-STATE-02 | Valid payment moves order to paid | Guard paymentConfirmed | TC-SM-004 |
| REQ-STATE-03 | Order awaiting payment can expire and release inventory | PENDING_PAYMENT → EXPIRED | TC-SM-006 |
| REQ-STATE-04 | Do not ship order before fulfillment | Transition dispatch | TC-SM-009 |

The IDs above are examples of traceability, not pre-existing requirement IDs of a product.

When business rules change, update the model before or alongside the related test cases. Then review:

- Do added or removed states change existing paths?
- Do added or modified guards require adding true/false tests for each condition?
- Do new actions have side effects needing additional evidence?
- In which states can new events arrive, and do they conflict with existing events?
- Which test cases are outdated or no longer trace to a requirement?

A model versioned alongside requirements and tests helps the team assess change impact systematically while keeping test results explainable and reproducible.

## 9. Review Checklist Before Using the Model for Testing

- [ ] Object and scope of the state machine are identified.
- [ ] Initial state, terminal states, and meaning of each state are clear.
- [ ] Events have names, origins, and required payloads.
- [ ] Each transition has a source state, guard, target state, and actions.
- [ ] Guards can be evaluated with deterministic data and produce no side effects.
- [ ] Handling of invalid, duplicate, late, and out-of-order events is defined.
- [ ] Actions with significant side effects have observation points.
- [ ] State, transition, transition-pair, and guard coverage criteria match the risk.
- [ ] Test cases include initial state, event, payload, expected result, and evidence.
- [ ] Ambiguous rules are raised for confirmation before locking expected results.

## 10. Practice Exercise

A support ticket system has the following illustrative rules:

- When a user submits a new request, the ticket is in state **OPEN**.
- When an agent picks it up, the ticket moves to **IN_PROGRESS**.
- An agent can mark **RESOLVED** once a solution is provided.
- When the user confirms the solution, the ticket moves to **CLOSED**.
- If the user replies that the issue is not yet solved, the ticket returns to **IN_PROGRESS**.

Carry out the following:

1. Draw a state diagram with the triggering event for each transition.
2. Identify needed guards, such as agent authorization to handle the ticket and the confirmer being the ticket owner.
3. Build a transition table, including rejected actions such as closing a ticket before it is resolved.
4. Write tests for every valid state and transition.
5. Write tests for true guards, false guards, duplicate events, and replies arriving after the ticket is closed.
6. Choose appropriate coverage criteria and link each test to a business rule.

**Self-assessment criteria:** Someone else can read the model and determine the current state, event, transition conditions, and expected outcome. Each test is reproducible with deterministic data, verifies both state and side effects, and relies solely on confirmed rules.

State modeling helps the team view behavior as a rule-governed set of states and transitions. When events, guards, actions, and exception-handling policies are clearly described, the model becomes a traceable foundation for generating test cases, selecting coverage levels, and uncovering requirement gaps before they appear in the product.
