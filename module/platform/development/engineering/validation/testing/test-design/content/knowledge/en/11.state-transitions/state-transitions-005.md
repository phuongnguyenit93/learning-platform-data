# State Coverage and Valid Transition Coverage

A business object typically goes through multiple states during its lifecycle. An order may start in pending payment, move to confirmed, shipping, and completed; an account may be active, locked, or reopened; a support ticket may be received, processed, and closed. Testing needs to verify that the system recognizes each state accurately and allows only transitions that comply with business rules.

**State coverage** and **transition coverage** are two distinct criteria when testing a state model. State coverage measures whether the states in the model have been reached. Transition coverage measures whether the modeled transitions have been executed. A test suite may pass through every state yet still miss many transitions; thus achieving state coverage does not mean the business flow has been thoroughly tested.

Within **VALIDATION_TESTING_TEST_DESIGN**, these two criteria help turn an object's lifecycle into test cases with preconditions, triggering events, before and after states, and verification evidence. When requirements involve multiple branches, terminal states, duplicate events, or asynchronous processing, testers must clearly define the state transition model and coverage criteria before selecting test sequences.

## 1. State and Transition Models

A **state** describes the condition of an object at a point in time. A **transition** describes the object moving from one state to another when an event or action satisfies certain conditions.

A transition is typically described by:

- Source state.
- Triggering event or action (trigger).
- Guard condition that must hold true for the transition to be permitted.
- Action performed when the transition occurs.
- Target state.

For example, an order awaiting payment can move to confirmed when the system receives a valid payment confirmation. If the order has expired, the same event may be rejected or handled under a late-payment rule.

### 1.1. Example Order State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Order created successfully
    PENDING_PAYMENT --> CONFIRMED: Payment succeeded
    PENDING_PAYMENT --> CANCELLED: Valid customer cancellation
    PENDING_PAYMENT --> EXPIRED: Payment deadline expired
    CONFIRMED --> PROCESSING: Start processing
    PROCESSING --> SHIPPED: Hand over to shipping
    SHIPPED --> DELIVERED: Delivered successfully
    DELIVERED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

The diagram above is an illustrative model. In a real product, there may be additional states for refunds, delivery failure, pending verification, holds, or support requests. Do not add states to the test oracle if business documentation has not confirmed them.

### 1.2. Distinguishing State from Attribute Data

An attribute can change without causing the object to transition states. For example, a shipping address is edited while the order remains in **PENDING_PAYMENT**. Conversely, a state transition usually entails attribute changes or side effects such as recording a confirmation timestamp, creating a reservation, or emitting an event.

Clearly distinguish what is a meaningful lifecycle state versus a data attribute. Treating every field change as a separate state bloats the model and makes testing difficult. Ignoring genuine business states may cause the team to miss testing prohibited operations.

### 1.3. Initial, Intermediate, and Terminal States

- **Initial state:** the state the object has at the start of a scenario or right after creation.
- **Intermediate state:** a state the object passes through during processing.
- **Terminal state:** a state that ends the lifecycle per the model; there are no normal ongoing business transitions unless requirements define a special workflow.

For example, **PENDING_PAYMENT** is the initial state after order creation. **CONFIRMED**, **PROCESSING**, and **SHIPPED** are intermediate states. **DELIVERED**, **CANCELLED**, and **EXPIRED** may be terminal states for certain flows. Terminal states must be defined per model; not every state name that sounds final is actually terminal.

## 2. State Coverage

State coverage measures the proportion of states in the model reached by one or more test cases. The goal is to ensure every state in test scope is observed at least once.

Basic formula:

\[
\text{State coverage} =
\frac{\text{Number of visited states}}
{\text{Total number of states in scope}}
\times 100\%
\]

For example, an order model has 7 states in scope: **PENDING_PAYMENT**, **CONFIRMED**, **PROCESSING**, **SHIPPED**, **DELIVERED**, **CANCELLED**, and **EXPIRED**. If tests have visited 6 states, state coverage is:

\[
\frac{6}{7}\times 100\% \approx 85{,}7\%
\]

This number is meaningful only when the set of states in the denominator is clearly defined. If a state is excluded from scope, record the reason and scoping criteria.

### 2.1. What Does State Coverage Tell Us?

This criterion helps answer:

- Can each important state be created and observed?
- Is any state lacking a test case that reaches it?
- Can test setup establish the state to be checked?
- Are terminal or rare states covered?

State coverage is especially useful when a state has distinct UI rendering, operation permissions, or data. For instance, you need to verify the screen and data of an **EXPIRED** order, even if the path to that state was exercised in another test.

### 2.2. State Coverage Does Not Prove Transitions Are Correct

Suppose there are two paths:

- Test A: **PENDING_PAYMENT → CONFIRMED → PROCESSING → SHIPPED → DELIVERED**.
- Test B: **PENDING_PAYMENT → CANCELLED**.

These two tests visit all states in the model. State coverage can reach 100%. However, they have not tested the **PENDING_PAYMENT → EXPIRED** transition, nor transitions between intermediate states if actual paths bypass them. They also have not verified whether specific events trigger the right transitions.

A system might let a user cancel an order in a prohibited state yet still achieve state coverage if tests only pass through the required states via another path. Therefore, track transition coverage separately.

## 3. Transition Coverage

Transition coverage measures the proportion of valid transitions in the model executed at least once. Each transition represents a relationship between source state, event, conditions, and target state.

Basic formula:

\[
\text{Transition coverage} =
\frac{\text{Number of valid transitions executed}}
{\text{Total number of valid transitions in scope}}
\times 100\%
\]

Suppose a model has 8 valid transitions. If the test suite executes 6 transitions, transition coverage is 75%.

### 3.1. Transitions Must Be Verified with Full Conditions

Do not mark a transition as covered merely because a test observed the target state. Prove that:

- The object was genuinely in the source state before the action.
- The right event or action was sent.
- Guards or preconditions of the transition were satisfied.
- The right target state appeared after processing.
- Actions and side effects tied to the transition executed properly.

For example, to test **PENDING_PAYMENT → CONFIRMED**, confirm the order is in **PENDING_PAYMENT**, send a valid payment confirmation, and read back the **CONFIRMED** state. If the flow also requires recording a transaction ID or emitting an **OrderConfirmed** event, verify those actions per contract.

### 3.2. Valid Transitions and Prohibited Transitions

A model typically defines permitted transitions. Operations disallowed in a state also need testing, especially when they carry high risk.

Examples:

| Current State | Action | Result per Illustrative Model |
|---|---|---|
| PENDING_PAYMENT | Valid payment success | Transition to CONFIRMED |
| PENDING_PAYMENT | Valid order cancellation | Transition to CANCELLED |
| PENDING_PAYMENT | Payment deadline expires | Transition to EXPIRED |
| CONFIRMED | Payment success again | No additional confirmation effect created |
| CANCELLED | Start shipping | Reject because transition is invalid |
| DELIVERED | Cancel order | Reject or handle per confirmed post-delivery policy |

Baseline transition coverage usually counts valid transitions in the model. Prohibited transitions should be tracked as **negative transition coverage** or a separate test set so as not to mix up the denominator of the valid transition criterion. If the team chooses a different calculation, define it clearly in the test plan.

### 3.3. Transition Coverage Is Not Transition-Pair Coverage

Transition coverage checks individual edges in the state graph. It does not necessarily check consecutive pairs of transitions.

For example, the following transitions each run in separate tests:

- **PENDING_PAYMENT → CONFIRMED**
- **CONFIRMED → PROCESSING**
- **PROCESSING → SHIPPED**

Yet without a test running all three consecutively, the team has not verified that this sequence works properly in combination. **Transition-pair coverage** requires testing feasible consecutive pairs of transitions. For multi-step or order-dependent workflows, this criterion can uncover bugs that transition coverage misses.

## 4. Comparing State Coverage and Transition Coverage

| Criterion | State Coverage | Transition Coverage |
|---|---|---|
| Measured entity | States | Transitions between states |
| Question | Has each state been visited? | Has each valid transition been executed? |
| Formula | Visited states / total states | Executed transitions / total transitions |
| Can reach 100% when the other does not? | Yes | Yes |
| Good at detecting | States that cannot be created or observed | Missing or faulty state transition branches |
| Limitation | Does not prove all entry/exit paths are correct | Does not prove all transition sequences or event combinations are correct |

<box border radius="lg" padding={3} gap={3}>
  **Example of Both Criteria on the Same Model**
  <text color="secondary" size="sm">The model has 5 states and 6 valid transitions. A test suite can visit all states while executing only a subset of edges.</text>
  <grid columns={2} gap={2}>
    <grid-item>
      <title size="2xl" color="success" tabularNums>5/5</title>
      **State coverage**
      <caption>100% states visited</caption>
    </grid-item>
    <grid-item>
      <title size="2xl" color="warning" tabularNums>4/6</title>
      **Transition coverage**
      <caption>66.7% transitions executed</caption>
    </grid-item>
  </grid>
  <text color="secondary" size="xs">Numbers only illustrate the calculation; take actual state and transition counts from the real model.</text>
</box>

The two metrics complement each other. If the goal is checking whether an object can appear in every state, state coverage is necessary. If the goal is verifying the events and actions that move an object from one state to another, transition coverage is more important. For high-risk workflows, both are typically needed, potentially along with transition-sequence criteria.

## 5. Modeling to Calculate Coverage

Before calculating coverage, agree on a list of states and transitions. The model can be presented as a state diagram, transition table, or both.

### 5.1. Transition Table

An illustrative order transition table:

| ID | Source State | Event / Action | Guard / Condition | Target State |
|---|---|---|---|---|
| T1 | No order yet | Create order | Valid data, stock reserved | PENDING_PAYMENT |
| T2 | PENDING_PAYMENT | Payment succeeded | Transaction confirmed | CONFIRMED |
| T3 | PENDING_PAYMENT | Customer cancels | Order still within cancellation window | CANCELLED |
| T4 | PENDING_PAYMENT | Expires | Payment deadline passed | EXPIRED |
| T5 | CONFIRMED | Start processing | Order accepted for fulfillment | PROCESSING |
| T6 | PROCESSING | Hand over to shipping | Order packed and handed over | SHIPPED |
| T7 | SHIPPED | Delivered successfully | Valid delivery confirmation exists | DELIVERED |

This table creates the edge list for calculating transition coverage. Each transition ID must be unique and stable so execution results remain traceable.

### 5.2. Defining State and Transition Scope

Not every state or transition in the entire product belongs to one test cycle. Identify:

- Which object and lifecycle are under test.
- Which states are in scope.
- Which transitions are valid per requirements.
- Which transitions are prohibited and need negative testing.
- Which transitions cannot occur under the current configuration.
- Which states or transitions are excluded from scope and why.

The denominator must come from the agreed model in scope. Do not alter the denominator after seeing test results just to inflate coverage percentages.

### 5.3. Guards and Dependent Conditions

A transition may be valid only when a guard is true. For example, a customer can cancel an order only when it is **PENDING_PAYMENT** and before the cancellation deadline. If the guard is false, the system must preserve state or return a result per defined rules.

When a transition has multiple conditions, combine with a decision table to test guard combinations. For example:

- Is the order pending payment?
- Is the cancellation deadline still valid?
- Is the requester the order owner or an authorized user?
- Has the order not yet been confirmed as paid?

The transition occurs only when the proper combination of conditions holds. Thus, one test traversing an edge may require multiple sets of test data to verify important guards, not just one happy case.

## 6. Designing Tests to Achieve State Coverage

To achieve state coverage, create at least one path bringing the object to each state in scope. You can create multiple test cases or a few longer test sequences, depending on reset capability and state independence.

### 6.1. Listing Unvisited States

From the model, create a list of states and record which states have tests. For example:

| State | Has Reaching Test? | Test Case |
|---|---|---|
| PENDING_PAYMENT | Yes | TC-ORD-01 |
| CONFIRMED | Yes | TC-ORD-02 |
| PROCESSING | Yes | TC-ORD-03 |
| SHIPPED | Yes | TC-ORD-04 |
| DELIVERED | Yes | TC-ORD-05 |
| CANCELLED | Yes | TC-ORD-06 |
| EXPIRED | Not yet | None yet |

In this table, **EXPIRED** is a state coverage gap. You need to set up preconditions and trigger a timeout or expiration event to reach that state. If you cannot wait in real time, use a controllable clock or an approved test scheduler mechanism.

### 6.2. Choosing Short and Feasible Paths

A state can be reached through multiple paths. Choose paths such that:

- Preconditions can be prepared reliably.
- Intermediate transitions do not create out-of-scope side effects.
- The target state can be observed.
- Data can be reset after the test.
- Execution does not depend on uncontrolled wait times.

The shortest path is not always the best. If you want to verify **DELIVERED** in a real flow, go through the relevant confirmation and handover steps; using a script to update the database directly might only test the status screen without proving the real transition.

### 6.3. Terminal States Require Appropriate Setup

States like **CANCELLED**, **EXPIRED**, or **DELIVERED** may not allow returning to the initial state. Therefore, you typically need to create a new object for each test or have a safe reset mechanism. Do not reuse a terminated order for a test needing **PENDING_PAYMENT** if there is no defined restore operation.

## 7. Designing Tests to Achieve Valid Transition Coverage

To achieve transition coverage, every valid transition in scope must be executed at least once. One test case can execute multiple consecutive transitions; one transition may need multiple test cases if it has different important guards or data.

### 7.1. Building a Transition and Test Case Matrix

| Transition ID | Transition | Test Case | Evidence |
|---|---|---|---|
| T1 | No order yet → PENDING_PAYMENT | TC-ORD-01 | Order created with initial state |
| T2 | PENDING_PAYMENT → CONFIRMED | TC-ORD-02 | Payment confirmed and state changed |
| T3 | PENDING_PAYMENT → CANCELLED | TC-ORD-03 | Cancellation succeeded and reservation released |
| T4 | PENDING_PAYMENT → EXPIRED | TC-ORD-04 | Expired and reservation released |
| T5 | CONFIRMED → PROCESSING | TC-ORD-05 | Processing started and timestamp recorded |
| T6 | PROCESSING → SHIPPED | TC-ORD-06 | Shipping handover details recorded |
| T7 | SHIPPED → DELIVERED | TC-ORD-07 | Valid delivery confirmation recorded |

The matrix highlights which transitions lack tests. When a test case is blocked by a dependency, do not count that transition as covered because the target behavior has not been executed.

### 7.2. Verifying Guards for the Same Transition

If a transition has multiple conditions, test both passing-guard and failing-guard cases. For example, **PENDING_PAYMENT → CANCELLED** may require:

- The order belongs to the requesting user.
- The order has not been confirmed as paid.
- The cancellation deadline has not ended.
- The user has permission to cancel.

The case where all guards are true verifies the valid transition. Cases where one guard is false verify that the action is rejected and state remains unchanged. These negative tests do not increase the count of valid transitions executed, but they add evidence protecting the model.

### 7.3. Counting Transitions by ID, Not Just Target State

If two different transitions lead to the same target state, checking only the target state is not enough to conclude both are covered.

For example, an account can move to **LOCKED** either because an administrator locks it or because failed login attempts exceed the threshold. Both paths end at **LOCKED**, yet they have different triggers, permissions, audit logs, and notifications. Track each Transition ID and verify the right trigger along with its accompanying actions.

## 8. Example of Calculating Coverage on the Order Model

Suppose the model in scope has 7 states and 7 transitions as in the tables above.

### 8.1. Initial Test Suite

| Test | Sequence of States Traversed |
|---|---|
| TC-01 | PENDING_PAYMENT → CONFIRMED → PROCESSING → SHIPPED → DELIVERED |
| TC-02 | PENDING_PAYMENT → CANCELLED |
| TC-03 | PENDING_PAYMENT → EXPIRED |

States visited include: **PENDING_PAYMENT**, **CONFIRMED**, **PROCESSING**, **SHIPPED**, **DELIVERED**, **CANCELLED**, **EXPIRED**.

State coverage:

\[
\frac{7}{7}\times 100\% = 100\%
\]

Executed transitions include T2, T3, T4, T5, T6, and T7. If T1 (creating the order) is not counted because test setup pre-created the order directly in **PENDING_PAYMENT**, transition coverage is:

\[
\frac{6}{7}\times 100\% \approx 85{,}7\%
\]

This example shows a test suite can reach 100% state coverage without reaching 100% transition coverage. You must add a test executing T1 via the actual order creation action rather than pre-constructing the initial state directly.

### 8.2. Updating the Test Suite to Cover the Missing Transition

Add TC-00:

- Prepare valid customer, cart, and inventory.
- Submit order creation request.
- Verify the newly created order is in **PENDING_PAYMENT**.
- Verify the reservation and order-created event per contract.

After TC-00 executes T1, transition coverage reaches:

\[
\frac{7}{7}\times 100\% = 100\%
\]

A 100% result reflects only the seven modeled transitions in scope. It does not prove every transition pair, guard combination, duplicate event, race condition, or dependency failure has been tested.

## 9. Transition Sequence Coverage and Deeper Criteria

When a system has multiple consecutive steps, transition coverage may be insufficient. Some bugs appear only due to the order or combination of multiple transitions.

### 9.1. Transition-Pair Coverage

Transition-pair coverage requires executing every feasible pair of two consecutive transitions. Examples:

- T1 then T2: create order then pay.
- T1 then T3: create order then cancel.
- T1 then T4: create order then expire.
- T2 then T5: pay then start processing.

Not every pair of edges in a graph is valid. Count only pairs where the target state of the first transition matches the source state of the next transition and satisfies business rules.

### 9.2. Path Coverage

Path coverage tests sequences of transitions. If a model contains loops, the number of paths can be infinite; therefore, bound the length or identify a set of critical paths.

For example, an order may return to processing after a delivery failure. If the model allows repeating transitions, specify the maximum repetition count or representative paths based on risk.

### 9.3. Negative Transition Coverage

You can maintain a separate test set for invalid actions:

- Cancelling an already delivered order.
- Paying for a cancelled order.
- Handing over for shipping when the order is not yet confirmed.
- Sending the same payment callback multiple times.
- Executing an action by an unauthorized user.

For each case, the expected result must state clearly whether the system rejects or handles idempotently, whether the state remains unchanged, and which side effects must not occur. Negative tests complement valid transition coverage; do not mix the two sets without stating how metrics are calculated.

## 10. States and Transitions in Asynchronous Processing

In asynchronous systems, events can arrive late, repeat, or arrive out of order. Observable states may change after a delay, so tests must specify timing and wait mechanisms clearly.

### 10.1. Late or Duplicate Events

For example, a payment success callback arrives after the order moved to **EXPIRED**. Requirements may dictate refunding, placing the order in pending handling, or rejecting the update. Do not guess behavior; use a confirmed rule.

Test cases need to check:

- State before receiving the event.
- Event content and identifier.
- Final state within the specified window.
- Transaction recording count.
- Downstream event emission count.
- Side effects such as releasing or restoring inventory.

If a callback is resent, the system must handle it per idempotency policy so it does not confirm payment or send notifications multiple times.

### 10.2. Concurrency and State Contention

Two actions can occur nearly simultaneously, such as a user cancelling an order while a payment callback arrives. Tests need to determine:

- Whether processing order is guaranteed by the system.
- Locking or version control mechanisms.
- Which transition wins under business rules.
- Whether the final state is consistent.
- Whether side effects are rolled back or compensated.

Do not test each transition individually and conclude concurrent processing is right. This is a separate risk category requiring integration or contention tests.

### 10.3. How to Wait for the Target State

Avoid using a fixed sleep duration if the system can provide an observable condition. Prefer bounded polling, an event probe, or a state query API. Expected results should specify the completion deadline and the target state to reach.

If the timeout expires before state transitions, record clearly whether this is an asynchronous behavior timeout or an unavailable dependency. Collect correlation IDs and logs to distinguish the cause.

## 11. Building Test Sequences and Managing State Data

A test sequence is a series of operations designed to traverse one or more states and transitions. The sequence must be feasible, reproducible, and have a way to restore data.

### 11.1. Creating Independent Tests When States Cannot Revert

For terminal states like **CANCELLED** or **DELIVERED**, it is usually best to create a new object for each test sequence. This avoids run-order dependencies and enables parallel test execution.

If multiple tests share one order, the first test may transition state and deprive subsequent tests of their precondition. Use separate fixtures, data seeded by run ID, or controlled reset mechanisms.

### 11.2. Reusing Sequences When Beneficial

A long sequence can cover multiple transitions:

~~~text
Create order
  -> PENDING_PAYMENT
Pay successfully
  -> CONFIRMED
Start fulfillment
  -> PROCESSING
Hand over to carrier
  -> SHIPPED
Confirm delivery
  -> DELIVERED
~~~

This sequence saves setup, yet if it fails at payment, subsequent steps do not execute. When independent diagnosis of each transition is needed, split into separate tests with fixtures at the source state prepared via APIs or trusted test helpers.

If using a helper to set up state, document clearly whether the helper executes real transitions or updates data directly. Do not count a transition as covered if the state was created by editing the database directly without running business triggers.

### 11.3. Recording Step-by-Step Results

Each step in a sequence should record:

- Transition ID.
- Source state prior to the action.
- Trigger and sent data.
- Response result.
- Target state after processing.
- Related actions or side effects.
- Completion time and evidence.

If a sequence fails partway through, the report must indicate which transitions executed successfully and which did not run. Do not count subsequent steps as covered simply because they were in the test plan.

## 12. Templates for State and Transition Coverage Matrices

Two separate tables can be used to track both criteria.

### 12.1. State Coverage Matrix

| State ID | State Name | In Scope? | Reaching Test Case | Result |
|---|---|---|---|---|
| S1 | PENDING_PAYMENT | Yes | TC-ORD-00 | Covered |
| S2 | CONFIRMED | Yes | TC-ORD-02 | Covered |
| S3 | PROCESSING | Yes | TC-ORD-05 | Covered |
| S4 | SHIPPED | Yes | TC-ORD-06 | Covered |
| S5 | DELIVERED | Yes | TC-ORD-07 | Covered |
| S6 | CANCELLED | Yes | TC-ORD-03 | Covered |
| S7 | EXPIRED | Yes | TC-ORD-04 | Covered |

### 12.2. Transition Coverage Matrix

| Transition ID | Source | Trigger | Target | Test Case | Result |
|---|---|---|---|---|---|
| T1 | No order yet | Create valid order | PENDING_PAYMENT | TC-ORD-00 | Covered |
| T2 | PENDING_PAYMENT | Payment succeeded | CONFIRMED | TC-ORD-02 | Covered |
| T3 | PENDING_PAYMENT | Valid cancel | CANCELLED | TC-ORD-03 | Covered |
| T4 | PENDING_PAYMENT | Expired | EXPIRED | TC-ORD-04 | Covered |
| T5 | CONFIRMED | Start processing | PROCESSING | TC-ORD-05 | Covered |
| T6 | PROCESSING | Hand over to shipping | SHIPPED | TC-ORD-06 | Covered |
| T7 | SHIPPED | Delivered successfully | DELIVERED | TC-ORD-07 | Covered |

The states and transitions here are examples only. In a project, use IDs and names matching the model confirmed by the business owner. Out-of-scope states or transitions must be documented separately with reasons.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming 100% state coverage means 100% transition coverage | Misses many transition paths between states | Track the two criteria separately |
| Checking only the target state | Fails to prove the right trigger or source state | Verify source, trigger, guard, and target |
| Merging transitions with the same target | Misses differing actions per trigger | Assign a distinct Transition ID to each transition |
| Creating state by directly editing the database | Fails to test actual transition flow | Execute via appropriate API or business mechanism |
| Not testing prohibited transitions | System may allow operations in wrong states | Create negative transition tests |
| Not testing duplicate or late events | Can cause duplicate changes or out-of-order effects | Test idempotency and event handling |
| Sharing objects across tests | Results depend on execution order | Isolate fixtures or reset state |
| Calculating coverage over arbitrarily changing scope | Percentage does not reflect true coverage | Lock model and denominator before running |
| Using only one long sequence | An early failure blocks all later steps, hard to diagnose | Combine sequence tests and independent tests |
| Not saving evidence for each transition | Cannot verify coverage or trace bugs | Record Transition ID, before/after state, and correlation ID |

## 14. Pre-Coverage-Report Review Checklist

**Model**
- Have the list of states and transitions been confirmed?
- Are source state, trigger, guard, action, and target state clear?
- Have terminal states and special flows been described?
- Are valid and prohibited transitions distinguished?

**State coverage**
- Has every state in scope been reached?
- Do rare or terminal states have proper test setup?
- Are target states created via meaningful business workflows?
- Does the denominator accurately reflect the agreed scope?

**Transition coverage**
- Does each valid transition have an executing test?
- Do tests verify the right source state and trigger?
- Are important guards and side effects checked?
- Are transitions sharing a target but differing in trigger tracked separately?
- Do prohibited transitions and duplicate events have appropriate negative tests?

**Sequences and evidence**
- Have high-risk transition pairs or paths been considered?
- Is state data isolated and restorable?
- Do async tests have clear timeouts and state-wait mechanisms?
- Does each result have evidence, Transition ID, and requirement links?
- Does the report separate state coverage, transition coverage, and negative coverage?

## 15. Conclusion

State coverage verifies that the states in the model have been visited. Transition coverage verifies that each valid transition has been executed. Both criteria measure different facets of the same model: state describes an object's condition, while transition describes how the object changes given matching events and conditions.

To design meaningful tests, create a confirmed list of states and transitions, assign stable IDs, specify guards and actions, and track two separate coverage matrices. For complex workflows, add checks for transition pairs, long sequences, prohibited transitions, duplicate events, late arrivals, and concurrent contention. Every coverage conclusion must rest on transitions genuinely executed and evidence of before state, after state, and related side effects.
