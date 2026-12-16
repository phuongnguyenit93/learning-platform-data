# Model Limitations When Systems Have Multiple Concurrent States

In **VALIDATION_TESTING_TEST_DESIGN**, state transition models help describe which states a system can move from and to upon receiving an event. Simple models often assume an object holds only one primary state at a time. Yet real systems typically maintain multiple state dimensions simultaneously: an order has payment, warehouse fulfillment, shipping, refund, and notification states. These dimensions can change independently or coordinate via asynchronous events.

If you merge every dimension into a flat state machine, the number of combined states can grow rapidly. If you split them into independent models without describing their relationships, the team may miss invalid combinations, out-of-order events, or synchronization bugs. Therefore, designers must understand the limits of single-state models, know how to represent parallel state regions, and select interaction tests based on risk.

After this lesson, learners can:

- Explain why multiple state dimensions create a large combinatorial state space.
- Distinguish overall state, component states, and parallel state regions.
- Identify valid combinations, unreachable combinations, and cross-state invariants.
- Understand limitations of flat state models under async processing and out-of-order events.
- Choose techniques to reduce test count while retaining meaningful state transition coverage.
- Design tests for interactions, race conditions, and error recovery.
- Record initial states, events, outcomes, and traceability.

## 1. Why Can an Object Have Multiple States Simultaneously?

A business object typically has several aspects to track. For example, an order does not merely have a "Processing" or "Completed" state. It can simultaneously hold:

- Payment state: Unpaid, Verified, Captured, Failed, Refunded.
- Inventory state: Unreserved, Reserved, Dispatched, Released.
- Delivery state: No waybill, Handed over, In transit, Delivered, Delivery failed.
- Notification state: Pending send, Sent, Send failed.
- Cancellation request state: No request, Requested, Accepted, Rejected.

These dimensions do not necessarily change state at the same time. For instance, payment may already be captured while the warehouse is packing items; a notification may still be pending send even though the order is confirmed. With only a single generic status field, these situations easily get under-specified or forced into overly broad states.

### Overall State and Component States

A **component state** describes a single aspect, such as `PaymentStatus` or `FulfillmentStatus`. An **overall state** is how the system interprets multiple component states for UI display, reporting, or high-level workflows.

Example:

| Dimension | Component State | Meaning |
|---|---|---|
| Payment | Captured | Provider confirmed fund capture |
| Inventory | Reserved | Quantity allocated for the order |
| Delivery | Not handed over | Goods have not left warehouse |
| Notification | Sent | Customer received confirmation notice |

The order's overall state may display as "Processing." However, this label does not replace component details. When investigating defects, the team needs to know whether fund capture completed while goods were not handed over or notifications were not sent.

### Do Not Assume Every Dimension Transitions Together

A business operation can trigger multiple changes, yet those changes can occur at different times. For example, after successful payment:

1. The system records fund capture.
2. The system requests inventory reservation.
3. The notification service receives an event to send email.
4. The delivery service creates a waybill in the next step.

If one step fails or lags, component states can temporarily diverge. Models must show permitted intermediate states and how the system recovers.

## 2. How Rapidly Does the Combinatorial State Space Grow?

Suppose a system has n state components. The i-th component can take k_i states. Treating components as independent, the theoretical number of overall state combinations is the product of state counts:

~~~text
N = k1 × k2 × ... × kn
~~~

For example, an order has four dimensions:

| Component | Illustrative State Count |
|---|---:|
| Payment | 5 |
| Inventory | 4 |
| Delivery | 5 |
| Notification | 3 |
| **Total theoretical combinations** | **5 × 4 × 5 × 3 = 300** |

Just four components generate 300 theoretical combinations. Adding refunds, cancellations, reconciliation, or disputes increases the count further.

### Theoretical Combinations Are Not Equal to Reachable Combinations

Not every combination is valid or reachable in business workflows. Examples:

- Delivery completed yet inventory never dispatched likely violates rules.
- Order cancelled and inventory released likely forbids moving to In transit.
- Notification sent may appear before order completion if the notification only confirms payment; thus you must know precisely which notification is being examined.

Invariants and constraints shrink the set of reachable states. Still, do not drop a combination merely because it "looks unlikely." Identify the business or technical constraint proving it unreachable, then test appropriate boundaries to protect that constraint.

### Reachable States vs. Unreachable States

- **Reachable:** there exists a sequence of valid events from the initial state leading to that state.
- **Unreachable:** no sequence of valid events per the model leads to that combination.
- **Invalid:** the combination violates a system rule or invariant.
- **Undefined:** the specification does not state whether the combination is allowed; clarify before using as an expected result.

Distinguishing "unreachable" from "disallowed" is vital. A disallowed combination can still arise due to integration bugs, legacy data, or out-of-order events. The system needs protective behavior when encountering such data.

## 3. Limitations of Flat State Machines

A flat state machine describes one set of states and transitions between them. It is easy to understand when an object has a relatively simple single lifecycle. Yet when multiple dimensions operate concurrently, flat representations hit several limits.

### State Explosion

Combining all component states into a single name turns every combination into a new flat state. Examples:

- Captured + Reserved + Undelivered + Notification sent.
- Captured + Reserved + Undelivered + Notification failed.
- Captured + Dispatched + In transit + Notification sent.

The state list balloons whenever a dimension is added. The model becomes hard to read, hard to review, and hard to update when a component gains a state.

### Duplicated Transitions

An event like "Captured" may have to be described across multiple combined states. If inventory or notification state varies, the same transition may be repeated across multiple branches. Repetition increases the risk of model inconsistency.

### Hard to Represent Independent Dimensions

If notification send failure does not alter payment state, a flat model must still create combined states to represent both outcomes. A small change in notifications makes the order model much larger.

### Easy to Hide Intermediate States

A generic state like "Processing" can hide that funds are captured while inventory is not yet reserved. Without representing component states, the team struggles to tell which next action is allowed and which error needs recovery.

### Hard to Express Concurrent or Out-of-Order Events

Flat state machines usually assume events are processed in a clear sequence. Distributed systems can receive duplicate callbacks, late events, or two requests updating the same object concurrently. If the model does not describe race conditions, sequential tests may pass while the system still fails under concurrent execution.

## 4. Using Parallel State Regions or Component Models

One way to reduce complexity is modeling each dimension as its own state region while specifying interaction rules among them. In hierarchical state models or state machines with orthogonal regions, multiple regions maintain their own current states and simultaneously receive relevant events.

For example, an order's state can be represented as a tuple:

~~~text
OrderState = (
  PaymentState,
  InventoryState,
  DeliveryState,
  NotificationState
)
~~~

Instead of naming hundreds of combinations individually, the model maintains four components and a set of linking rules.

### Example State Regions

### Payment Region

~~~text
Unpaid
  -> Verifying
  -> Captured
  -> Refunded

Verifying
  -> Failed
  -> Captured
~~~

### Inventory Region

~~~text
Unreserved
  -> Reserved
  -> Dispatched

Reserved
  -> Released
~~~

### Delivery Region

~~~text
No waybill
  -> Handed over
  -> In transit
  -> Delivered

In transit
  -> Delivery failed
~~~

### Notification Region

~~~text
Pending send
  -> Sent
  -> Send failed
  -> Retry pending
~~~

These regions can progress at different speeds. For example, email failure does not necessarily reverse fund capture. However, modeling regions separately does not mean they are completely independent.

### Cross-Region Rules

The system must define which events or conditions permit a region to transition state:

- Request warehouse stock reservation only after payment is verified or per confirmed reservation policy.
- Hand over to the delivery carrier only when inventory has been dispatched.
- Disallow a second refund for the same completed transaction.
- If order cancellation succeeds before handover, release stock per rules.
- Notification send events can retry without creating another payment transaction.

Cross-region rules are where many interaction defects arise. They must be written as invariants, transition guards, or decision tables so they can be tested.

## 5. Invariants Across States

An invariant is a condition that must always hold true within the model's scope. Invariants help identify invalid state combinations and define expected results when the system receives out-of-order events.

Examples for an order:

- If delivery state is Delivered, inventory state must indicate goods were dispatched or handed over per workflow.
- If payment succeeded, total refunded amount must not exceed captured amount.
- If the order was cancelled before dispatch, no new shipping waybill may be created.
- One payment transaction ID must not create multiple successful charges.
- Notification state may fail without altering payment state.

### Invariants Require Scope and Timing

Some invariants hold true only after a transaction or workflow completes. During processing, the system can temporarily sit in an intermediate state.

For example, after receiving successful payment yet before the warehouse processes the event, `PaymentState` may be Captured while `InventoryState` is still Unreserved. If the architecture allows this delay, do not immediately flag the combination as a bug. Instead, specify:

- Final state must be reached within a deadline.
- If not reached, the system must raise an alert or run a recovery workflow.
- Goods must not be handed over without reservation or dispatch confirmation.

Distinguish immediate invariants from eventual conditions after asynchronous processing.

### Invariants and Transition Guards

The two concepts are related yet distinct:

- **Invariant:** describes what must always be true, such as no two successful charges for the same idempotency key.
- **Guard:** a condition that must be satisfied for an event to be allowed to change state, such as transitioning to In transit only when goods are handed over.

Tests can verify invariants by observing multiple components simultaneously. Transition tests verify events are accepted only when guards pass and rejected or handled safely when guards fail.

## 6. Combined State Models and Asynchronous Events

In distributed systems, one action can emit events to multiple services. Services process independently, so states may converge over time rather than changing simultaneously.

Example:

1. Payment service emits `PaymentCaptured`.
2. Order service updates payment status.
3. Warehouse service receives the event and reserves stock.
4. Notification service receives the event and sends email.
5. Delivery service receives a request after warehouse confirms dispatch.

Steps can succeed or fail independently. Therefore, the model must state:

- Which events are emitted and what identifiers they carry.
- Which service owns each component state.
- Whether events can be sent repeatedly or arrive late.
- How the system handles out-of-order events.
- Which retry, deduplication, timeout, or compensation mechanisms exist.
- What condition determines the workflow has converged or needs intervention.

### Duplicate Events

If `PaymentCaptured` is sent twice, the system must not record two charges or trigger non-idempotent actions twice. Tests must send the same event with the same identifier multiple times and verify:

- Final payment state does not change outside rules.
- Only one charge exists for that identifier.
- Duplicate events do not create extra orders or shipping requests.
- Logging or receipt counters may increment if that is specified behavior, yet business effects are not duplicated.

### Out-of-Order Events

Suppose the system receives `DeliveryStarted` before receiving `InventoryDispatched`. If rules require stock dispatch before starting delivery, the early event must be held, retried, rejected, or queued per policy.

Tests must verify the specified handling. Do not assume the system must drop the event or auto-transition warehouse state. If specifications do not say, this is a gap needing clarification.

### Late Events After Cancellation

A cancelled order may receive a late payment or shipping callback. The system must clarify:

- Accept the event and start compensation?
- Reject and log for reconciliation?
- Refund or release inventory?
- Which state is retained as final?

These cases are usually high risk because they involve money, goods, and data across multiple services.

## 7. Choosing the Right Level of Abstraction

Not every internal state needs to appear in test models. An overly detailed model is hard to manage; an overly generic model hides critical conditions.

### Business-Level Model

Suitable for discussing with product owners and defining user-visible behavior:

- Order awaiting payment.
- Order confirmed.
- Order in delivery.
- Order completed.
- Order cancelled.

This model is easy to understand yet may not suffice to test payment, warehouse, and notification services operating independently.

### Component-Level Model

Describes states specific to each service or data domain. Use when testing integration contracts, events, and state ownership.

Examples:

- Payment: Pending, Captured, Failed, Refunded.
- Inventory: Available, Reserved, Dispatched, Released.
- Delivery: NotCreated, InTransit, Delivered, Failed.

### Combined Model

Combines overall business state with component states and cross-region invariants. This is often the right approach when you need both high-level workflow alignment and inter-service interaction testing.

Avoid putting every technical variable like retry count, debug flags, or polling timestamps into business states if they do not affect decisions under test. Manage them as observable data or environment conditions.

## 8. Reducing State Explosion Without Missing Interactions

The goal is not to test every theoretical combination, but to test meaningful states and transitions per rules and risk.

### Splitting Models by Component

Build separate state machines for payment, warehouse, delivery, and notifications. Clearly define which component owns each state and which events change it.

Benefits:

- Each model is small and easy to review.
- Adding a state in one component does not force creating every combination across other components.
- Internal transitions can be tested individually before integration testing.

Limitation: testing each component in isolation can miss cross-region bugs. Thus an additional interaction test suite is needed.

### Using Hierarchical States

Group related states under a parent state. For example, "In delivery" can contain substates Handed over, In transit, and Out for final delivery. Shared rules sit on the parent state, while specific details sit on substates.

Hierarchy reduces transition duplication and improves readability. However, check inheritance behavior carefully: which events apply to all substates, and which apply only to a specific substate.

### Using Parallel Regions for Independent Aspects

If payment and notifications progress independently, model them as separate regions. Then define critical cross-region conditions instead of creating a combined state for every pair.

### Keeping Only Meaningful Combinations

List invariants and exclude unreachable combinations from valid states. Retain negative tests to verify the system safely handles data or events that could produce invalid combinations.

### Using Risk-Based Coverage

Prioritize interactions with high consequences:

- Payment succeeds yet warehouse fails to reserve stock.
- Order cancelled while payment is processing.
- Duplicate or late callbacks.
- Delivery starts before warehouse confirms dispatch.
- Refund after delivery completed.
- Two services updating state from competing events.

Combinations affecting only display or notifications can be tested at lower depth if risk and requirements permit.

## 9. Coverage Techniques for Multi-State Systems

No single coverage criterion suffices for every system. Choose coverage levels by objective and risk.

### Component State Coverage

Ensure every important state of each component is reached at least once. For instance, `PaymentState` must cover Unpaid, Captured, Failed, and Refunded.

State coverage does not prove all transitions are right. A state may be reached via one valid path while another path remains broken.

### Transition Coverage

Ensure every important transition executes at least once:

- Unpaid → Verifying.
- Verifying → Captured.
- Verifying → Failed.
- Captured → Refunded.

For multi-component systems, explicitly note which component owns the transition and the related event.

### Transition-Pair Coverage

Test consecutive transition pairs to detect history-dependent bugs. For instance, a success callback after a failure callback may be handled differently from a first-time success callback. Cancelling after warehouse dispatch differs from cancelling before reserving stock.

### Cross-Component Interaction Coverage

Select pairs or groups of components with constraints:

- Payment × Inventory.
- Inventory × Delivery.
- Payment × Cancellation.
- Delivery × Refund.
- Notification × business state.

Pairwise can help select initial combinations, yet it does not guarantee catching defects appearing only when three or more components interact. Invariants and high-risk paths require dedicated tests.

### Invariant Coverage

Verify conditions that must always hold true or hold true after system convergence:

- No duplicate charges.
- No dispatch without reserving or confirming stock.
- No refund exceeding captured amount.
- No restoring cancelled orders to active shipping if policy forbids.
- Overall state does not declare completion when required conditions remain unmet.

### Recovery and Compensation Coverage

Test how the system behaves when one component succeeds and another fails:

- Retries are bounded and create no duplicate effects.
- Timeouts do not break reconciliation capability.
- Failed events can be resent or routed to manual handling.
- Compensation workflows bring data back to a consistent state per policy.

This is crucial for asynchronous architectures and distributed transactions.

## 10. Example of Test Design for Payment and Warehouse Interaction

Suppose illustrative rules state:

- When payment is confirmed, the system requests warehouse stock reservation.
- Only reserved stock may be dispatched.
- If reservation fails, the system must not declare the order ready to ship and must raise an alert or trigger policy handling.
- Duplicate payment callbacks with the same identifier must not create duplicate charges.

### Component Model

| Component | Key States | State-Changing Events |
|---|---|---|
| Payment | Unpaid, Verifying, Captured, Failed, Refunded | Payment request, success/failure callback, refund |
| Inventory | Unreserved, Reserved, Dispatched, Released, Reserve failed | Reserve request, reserve confirmation, dispatch, release |
| Overall Order | Pending payment, Processing, Ready to ship, Cancelled | Payment outcome, reservation outcome, cancel request |

### Cross-Region Invariants and Conditions

- If inventory is Dispatched, a reservation confirmation must have occurred earlier.
- Order is marked Ready to ship only after payment and inventory conditions are satisfied.
- Duplicate success callbacks do not increase charge count.
- If reservation fails after payment succeeds, the order must follow the defined error-handling branch; do not auto-move to Ready to ship.

### Representative Interaction Tests

| Test ID | Initial State | Event | Expected Result |
|---|---|---|---|
| TC-STATE-01 | Payment Unpaid; Inventory Unreserved | Payment success callback; warehouse reserve succeeds | Payment Captured; Inventory Reserved; order moves to processing state per rules |
| TC-STATE-02 | Payment Unpaid; Inventory Unreserved | Success callback; warehouse returns reserve error | Do not mark Ready to ship; log error and trigger policy handling |
| TC-STATE-03 | Payment Captured; Inventory Reserved | Resend success callback with same transaction ID | Only one charge; warehouse and order states not duplicated |
| TC-STATE-04 | Payment Captured; Inventory Reserved | Dispatch request | Moves to Dispatched if dispatch conditions are valid |
| TC-STATE-05 | Payment Captured; Inventory Unreserved | Dispatch request | Reject dispatch; inventory does not move to Dispatched |
| TC-STATE-06 | Order cancelled; Inventory released | Late payment success callback arrives | Handle per late-event rule; do not auto-restore order to Ready to ship |

These tests examine relationships across multiple components. TC-STATE-02, TC-STATE-05, and TC-STATE-06 are especially important because they test unsynchronized states or mistimed events. Specific expectations for error branches and late callbacks must be confirmed in policy; if absent, log business questions rather than deciding on your own.

## 11. Testing Competing Events and Processing Order

A sequential state model can miss defects occurring when two events arrive almost simultaneously. Examples:

- Two requests competing to reserve the last unit of stock.
- Cancel request and payment success callback arriving together.
- Two callbacks with different statuses for the same transaction arriving out of order.
- A retry task running concurrently with a reconciliation task.

### Testing Atomicity and Uniqueness

If two requests simultaneously attempt to change state, the system must ensure only one valid transition is recorded or provide an explicit conflict-resolution mechanism.

Example with a product having one unit left:

1. Create two separate orders both requesting the last unit.
2. Send both requests nearly concurrently.
3. Verify only one request succeeds in reserving.
4. Verify available stock is non-negative and two orders do not both own one unit.

### Testing Reversed-Order Events

If the system receives Failed after already receiving Succeeded, determine which event is authoritative per contract and current state. Do not assume later-arriving events are always more accurate. Tests must rely on confirmed versions, timestamps, sequence numbers, or business rules.

### Testing Retries

When a service receives no response, it may resend the same request. Tests must verify:

- Idempotency key remains stable across retries.
- Action is not executed multiple times.
- Final state is consistent.
- Retry count and intervals follow policy.
- Upon exhausting attempts, the system records a state requiring handling and remains recoverable.

### Testing Convergence

With asynchronous processing, component states may temporarily differ. Define convergence deadlines or completion conditions. Tests should observe final conditions rather than relying on arbitrary `sleep` durations.

If the system cannot converge because a service is down, expected behavior may be a pending-handling state, alert, or error queue per contract. Do not demand every component finish instantaneously if the architecture does not guarantee it.

## 12. Limitations of Combination-Reduction Techniques

Techniques reducing test counts help manage scale yet can miss interaction defects. Understand their limits before applying.

| Technique | Benefit | Limitation to Note |
|---|---|---|
| Split state machines per component | Reduces individual model size, easy to review | May miss inter-component defects without integration tests |
| Hierarchical states | Reduces duplicated transitions, groups related states | Event inheritance rules may be misunderstood |
| Parallel regions | Represents independently progressing aspects | Does not automatically express all cross-region constraints |
| Pairwise | Reduces combinations and covers value pairs | Does not guarantee catching bugs depending on three or more components |
| Check only final state | Simple and easy to observe | May miss dangerous intermediate states or duplicate effects |
| Test only per-component transitions | Covers internal flows | Does not test event ordering, contention, or overall consistency |
| Exclude unreachable states | Shrinks model space | If constraints are wrong, may exclude buggy paths needing detection |

### Do Not Equate Independence with Non-Interaction

Two components can have separate lifecycles yet still influence each other via events, conditions, or shared resources. For example, notification state may be independent of payment state, yet a payment event triggers notification. When testing notification retries, verify resending does not re-trigger payment capture.

### Do Not Skip Intermediate States

If the system permits an order to be in Captured yet Unreserved for up to a period of time, tests must verify:

- Intermediate state is accurately recorded.
- Disallowed actions such as dispatch are blocked.
- Warehouse reservation workflow retries or raises alerts.
- Upon timeout expiration, the system takes the specified recovery branch.

Checking only final state can miss bugs happening during the transition window.

## 13. Process for Designing Models and Tests for Multiple States

### Step 1: Identify State Dimensions

List domains or services owning state. For each component, record business-meaningful states and events that can alter them.

### Step 2: Define Initial and Terminal States

Record valid initial states, completion conditions, and terminal states such as cancelled, failed, or refunded. Avoid using one generic final state if outcomes carry different meanings.

### Step 3: Describe Internal Transitions

For each component, record:

- Source state.
- Triggering event.
- Guard or condition.
- Target state.
- Side actions.
- Rejection or error cases.

### Step 4: Define Cross-Region Constraints

Write invariants and transition conditions between components. Explicitly distinguish immediate conditions from conditions that need hold only after system convergence.

### Step 5: List Asynchronous Events and Concurrency Potential

Identify events that may duplicate, arrive late, arrive out of order, or run concurrently. Note idempotency, retry, timeout, deduplication, and compensation mechanisms if any.

### Step 6: Estimate the State Space

Calculate theoretical combinations by multiplying component state counts. Then apply constraints to identify reachable combinations and combinations needing rejection testing.

### Step 7: Select Coverage Levels

Cover states and transitions of each component, then add transition pairs, cross-region interactions, invariants, and high-risk paths. Do not use a single coverage criterion to replace all others.

### Step 8: Design Concrete Tests

Each test records the initial state set, events, ordering, data, component outcomes, and overall state. For async tests, document wait conditions, deadlines, and observation methods.

### Step 9: Test Recovery and Error States

Inject controlled failures in each component; verify retries, compensation, reconciliation, and alerts. Ensure the system creates no duplicate effects and does not leave invalid states lingering past limits.

### Step 10: Maintain Model and Traceability

Link states, events, invariants, and test cases to requirements. When adding a new state, review affected transitions, interactions, and combinations.

## 14. Templates for Documenting Combined State Models

The following table can be used for each component:

| Field | Content |
|---|---|
| Component ID | Identifier of the component owning state |
| Owner | Responsible service or domain |
| State | State name and meaning |
| Event | Triggering event |
| Guard | Condition to satisfy |
| Transition | Source state → target state |
| Side effect | Emitted event or update |
| Failure path | Handling when condition or dependency fails |
| Requirement / Rule ID | Source requirement and rule |

For cross-component relationships:

| Field | Content |
|---|---|
| Invariant ID | Invariant identifier |
| Related components | States evaluated together |
| Condition | Expression that must hold true |
| Time scope | Always true or true after convergence window |
| Violation behavior | Reject, alert, retry, compensate, or manual handling |
| Test ID | Test verifying invariant |

Test case template:

~~~text
Test ID:
Title:
Objective:
Requirement / Rule / Invariant ID:

Initial state:
- Payment:
- Inventory:
- Delivery:
- Notification:
- Order:

Events and order:
1.
2.
3.

Data / identifiers:
- Order ID:
- Transaction ID:
- Event ID / Idempotency key:

Expected result:
- Component states:
- Overall state:
- Side events or actions:
- Invariants to preserve:
- Effects that must not occur:

Wait condition / deadline:
Environment / configuration:
Postconditions:
~~~

Not every test needs every component. Record only relevant states and events, yet enough to reproduce and evaluate the interaction under test.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Merging all dimensions into one overall state | State name explosion and hidden intermediate states | Separate component states and define overall state |
| Splitting components while ignoring relationships | Misses invalid combinations or integration bugs | Document cross-region invariants and transition guards |
| Assuming all theoretical combinations can occur | Oversized model and many meaningless tests | Analyze reachability based on rules |
| Dropping combinations just as "impossible" | Misses bad data or out-of-order events | Verify constraints and protective behavior at boundaries |
| Checking only final state | Misses defects in intermediate states | Check intermediate states and convergence windows |
| Testing only each component separately | Misses interaction defects | Add cross-region tests based on risk |
| Treating later-arriving events as always truer | Can overwrite valid state with stale events | Base on confirmed sequence, version, or precedence rules |
| Retrying without keeping idempotency key | Creates duplicate transactions or effects | Verify stable identifiers and safe duplicate handling |
| Using fixed sleep for async processing | Tests flaky under varying load | Wait for bounded, observable completion conditions |
| Using pairwise as proof of full coverage | Misses bugs appearing only in multi-component interactions | Add tests for invariants and high-risk paths |
| Not identifying state owners | Hard to trace data sources and update responsibility | Document component owner and event source |

## 16. Checklist Before Finalizing Models and Tests

- [ ] State dimensions and component owners are identified.
- [ ] Component states and overall state are distinguished.
- [ ] Internal transitions have clear events and guards.
- [ ] Cross-region invariants are documented.
- [ ] Reachable combinations are distinguished from invalid or undefined combinations.
- [ ] Intermediate states and convergence deadlines are described.
- [ ] Duplicate, late, out-of-order, and concurrent events are considered.
- [ ] Retries, timeouts, idempotency, and compensation are tested where relevant.
- [ ] Per-component state and transition coverage has been considered.
- [ ] Cross-region interactions and high-risk intersections have dedicated tests.
- [ ] Pairwise is not used as a substitute for multi-component invariant checks.
- [ ] Expected results state per-component states and critical side effects.
- [ ] Async wait conditions are bounded and observable.
- [ ] Every test links to a requirement, rule, or Invariant ID.
- [ ] There is a plan to update tests when states are added or changed.

## Conclusion

When a system maintains multiple concurrent states, a flat model can quickly explode and struggle to express inter-component relationships. Splitting models by component and using hierarchical states or parallel regions reduces duplication, yet invariants and interaction tests remain necessary to protect consistency. Combining state coverage, transition coverage, asynchronous events, race conditions, and risk-based prioritization enables designing meaningful tests without mechanically enumerating every theoretical combination.
