# Model-Based Testing and How to Generate Tests from Models

## Objectives

Model-based testing (MBT) uses a structured model to describe the behavior or rules of a system, and then uses that model to design, generate, execute, or evaluate tests. A model can describe states and state transitions, workflows, decisions, protocols, data, or interactions between components. When the model accurately reflects requirements, the team can generate consistent test sequences and measure behavioral coverage.

Within `VALIDATION_TESTING_TEST_DESIGN`, MBT helps turn requirements and business rules into test cases with clear inputs, actions, expected results, and traceability. This technique is especially useful when behavior depends on prior state, when multiple events can occur in different orders, or when long paths must be checked that manual test authoring can easily miss.

This lesson presents how to choose a model type, identify states, events, conditions, and actions, validate the model before generating tests, select coverage criteria, create executable test sequences, use the model as an oracle, and maintain links to requirements. The running example uses an order lifecycle to illustrate how to generate tests from both valid and invalid state transitions.

## 1. What Is Model-Based Testing?

MBT is an approach in which a behavioral or structural model is used as the basis for designing and testing a system. The model describes a portion of the behavior to be verified at an abstract level, such as:

- Which state the system is currently in.
- Which events or actions can occur.
- Which conditions allow a transition.
- Which actions or outputs are expected.
- Which states or paths are forbidden.
- Which invariants must always hold.

From the model, the team can derive event sequences, test data, expected states, and assertions. Execution can be automated via an adapter that connects the model to an API, UI, or device; the model can also be used to author manual tests.

### 1.1. Test Model and System Under Test

A test model is a selective representation of requirements. The System Under Test (SUT) is the actual software or component that the tests exercise.

These two play different roles:

- The model states the expected behavior according to requirements.
- The SUT performs the actual behavior.
- The test driver translates abstract actions into concrete calls to the SUT.
- The oracle compares observed results against the results predicted by the model.

Do not build a model by copying the current behavior of the SUT as-is and then using that same model as the standard. If the SUT contains a defect, the model will capture the defect and tests may falsely pass. The source of the model must be approved requirements, business rules, contracts, or decisions.

### 1.2. How Does MBT Differ from Manual Test Case Authoring?

With manual authoring, the tester chooses scenarios, data, and expected results directly. With MBT, these elements are derived from or supported by the model. Testers still need to understand the domain and validate the model; automatic test generation does not automatically produce correct requirements.

| Aspect | Manual Design | Model-Based Testing |
|---|---|---|
| Design source | Requirements and tester experience | Requirements represented as a model |
| Creating action sequences | Writing each scenario individually | Finding paths in the model according to coverage criteria |
| Consistency checking | Manual review | Model structure and rules can be checked |
| Scaling sequences | Labor-intensive as states and events grow | Can be generated automatically within bounds and criteria |
| Oracle | Writing expected results in each test | States and outputs can be derived from the model |
| Main risk | Missing branches or duplicating tests | Flawed or oversimplified model, or unsuitable generation criteria |

MBT does not eliminate manual design. Testers still must define scope, model exceptions, choose coverage criteria, and review generated tests.

### 1.3. When Should MBT Be Used?

MBT is typically suitable when:

- Behavior changes based on current state.
- Multiple events can occur in different orders.
- There are many branches, conditions, or protocol rules.
- Entire operation sequences must be checked rather than just a single isolated input.
- The business model can be clearly described and maintained alongside the product.
- The team needs to measure state, transition, or event-sequence coverage.

MBT may not provide commensurate value for very small features, features with few states, or a single simple transformation. In those cases, direct test cases, equivalence partitioning, or decision tables can be easier to understand and cheaper to maintain.

## 2. Commonly Used Model Types

Choose the model type according to the nature of the behavior to be tested. Do not force every requirement into a state machine if the problem is actually data relationships or condition combinations.

### 2.1. State Machine Model

A state machine describes states and events that move the system from one state to another. This model fits lifecycles of orders, accounts, login sessions, approval requests, devices, or transactions.

Basic components:

- **State:** the current condition of an object or system.
- **Event:** an occurrence or action that triggers processing.
- **Transition:** a change from a source state to a target state.
- **Guard:** a condition that must be true for the transition to be allowed.
- **Action:** an operation or effect performed when the transition occurs.
- **Output:** an observable response such as a result code, emitted event, or returned data.
- **Initial state:** the starting state of the model.
- **Final state:** an ending state if the model has a termination concept.

Simple example:

```text
CREATED --payment_confirmed--> PAID
PAID --start_packing----------> PACKING
PACKING --handover_to_carrier-> SHIPPED
SHIPPED --delivery_confirmed--> DELIVERED
```

A complete model also needs rejected transitions, conditions, and related side actions.

### 2.2. Activity / Workflow Model

An activity model describes sequences of steps, conditional branches, loops, parallel processing, and synchronization points. It fits multi-step processes such as registration, approval, checkout, or application processing.

For example, a request might pass through authentication, eligibility checks, approval, and notification. One branch might require supplemental documents and then loop back to the check step. An activity model helps identify paths and places where the process can stop or loop.

### 2.3. Decision Model

A decision table represents combinations of conditions and corresponding actions. It fits when outcomes depend on multiple `AND`/`OR` conditions, precedence order, or values across several fields.

For example, a request is accepted when the user has permission, the record is complete, and it is within the time window. A decision table helps list valid combinations, invalid combinations, and rejection results. From this table, tests can be generated for each rule or for combinations selected by risk.

### 2.4. Protocol and Interaction Model

A protocol model describes messages and exchange order between client, server, or components. It is useful when the system has handshakes, authentication, retries, callbacks, timeouts, or asynchronous responses.

For example, a client sends a request, the server returns `PENDING`, and later emits a completion event. The model can specify which callbacks are accepted, how duplicate callbacks are handled, and whether out-of-order messages are rejected or ignored.

### 2.5. Data and Relationship Model

A data model describes entities, attributes, types, relationships, and invariants. It can serve as a source for generating test data, checking integrity, or verifying transformations.

For example, an order has multiple line items; each line references a SKU; the total amount must equal the sum of line items plus fees according to rules. A data model helps generate structured data and verify relationships after operations.

### 2.6. Combining Multiple Model Types

A real feature often requires multiple perspectives. An order lifecycle has a state machine to describe states, a decision table to decide whether cancellation is allowed, a data model to verify totals, and a protocol model to test payment integration.

When combining them, clearly document the boundaries and relationships between models. The output state of one model can become the input condition of another. Avoid modeling the same rule twice in two different ways without a primary source of truth.

## 3. Building a State Machine from Requirements

### Step 1: Identify Objects with a Lifecycle

Choose an object whose state changes behavior, such as an order, transaction, account, or support ticket. Decide whether one state machine describes a single object's state or the entire process.

Do not merge the states of different objects into a single state variable. For example, `paymentStatus` and `orderStatus` are related, but they do not necessarily change at the same time.

### Step 2: List Business-Meaningful States

States should represent distinctions that affect actions, permissions, data, or outcomes. Do not create a separate state merely because the UI displays a different label if behavior does not change.

An order lifecycle example might include:

- `CREATED`: the order has been created but payment is not yet confirmed.
- `PAID`: payment has been confirmed.
- `PACKING`: the order is being prepared.
- `SHIPPED`: the order has been handed over to the carrier.
- `DELIVERED`: the order has been confirmed as successfully delivered.
- `CANCELLED`: the order has been cancelled according to rules.

This is an illustrative set of order states. A product might have `PENDING_PAYMENT`, `PAYMENT_FAILED`, `RETURNED`, or other states. `REFUND_PENDING` and `REFUNDED` belong to a separate refund lifecycle in this example. Always use the state model approved by the business.

### Step 3: List Events and Triggering Actors

Events can come from users, internal systems, schedulers, or dependencies. For example:

- `payment_confirmed`
- `payment_rejected`
- `start_packing`
- `handover_to_carrier`
- `delivery_confirmed`
- `cancel_requested`
- `refund_confirmed`
- `timeout_elapsed`

Document the origin, conditions, and required data. An external event needs authenticity verification and binding to the correct object.

### Step 4: Define Transitions and Guards

Each transition must specify source state, event, guard, and target state. A guard can check permissions, timing, data, dependency results, or an invariant.

For example: allow `cancel_requested` only when the order is in `CREATED` or `PAID` and has not yet been handed over to shipping, if cancellation policy dictates so. If the guard is not met, the model must describe the rejection result or transition to another process.

### Step 5: Define Actions and Outputs

An action describes the effect when a transition occurs, such as releasing a reservation, recording history, emitting an event, or requesting a refund. Output is what the tester can observe, such as an API response, new state, event code, or persisted data.

Do not record only the target state. A transition might reach the right state while performing an incorrect or duplicate side effect.

### Step 6: Define Initial and Final States

Document how an object is created in the initial state, final states if any, and whether continuation is possible after a final state. A `DELIVERED` state may terminate the delivery process while still allowing a return or support process to proceed in another model.

### Step 7: Identify Invalid Transitions

List actions that are disallowed in each state. For example, do not transition directly from `CREATED` to `DELIVERED` if required confirmation steps are missing. Negative tests must verify that the system rejects the action and preserves invariants.

## 4. State Machine Example for an Order Lifecycle

Suppose the illustrative rules are:

1. An order is created in the `CREATED` state.
2. When payment is confirmed, the order transitions to `PAID`.
3. When staff start preparing the order, it transitions to `PACKING`.
4. Upon handover to the carrier, the order transitions to `SHIPPED`.
5. When successful delivery is confirmed, the order transitions to `DELIVERED`.
6. An order may only be cancelled before handover to the carrier, provided all other cancellation conditions are met.
7. If a paid order is cancelled, the order transitions to `CANCELLED` and creates a refund request according to workflow.
8. When the refund is confirmed, the refund state transitions from `REFUND_PENDING` to `REFUNDED`.

These rules separate order state and refund state in the illustration. In a real system, two linked state machines may be needed to prevent a single order-status field from carrying overloaded meanings.

### 4.1. Transition Table

| Source State | Event | Guard | Target State | Action / Output |
|---|---|---|---|---|
| `CREATED` | `payment_confirmed` | Transaction valid and matches order | `PAID` | Record payment; return confirmation result |
| `CREATED` | `payment_rejected` | Valid response matching request | `CREATED` (order state unchanged) | Record failed payment attempt; do not mark paid |
| `PAID` | `start_packing` | Order eligible for processing | `PACKING` | Record packing start timestamp |
| `PACKING` | `handover_to_carrier` | Package and tracking waybill valid | `SHIPPED` | Save tracking number; emit handover event |
| `SHIPPED` | `delivery_confirmed` | Authenticated event matching waybill | `DELIVERED` | Record delivery timestamp |
| `CREATED` | `cancel_requested` | Valid request; no successful payment to refund | `CANCELLED` | Cancel order; release related resources |
| `PAID` | `cancel_requested` | Policy permits and not yet handed over | `CANCELLED` | Cancel order; create refund request |
| `CANCELLED` | `refund_confirmed` | Refund transaction matches request | `CANCELLED` | Update refund state to `REFUNDED` |

In the last row, the order state remains `CANCELLED`; the refund state changes in the payment model. When cancelling a paid order, the action in the previous row creates the refund request and initializes `REFUND_PENDING` in that model. This is an example of separating two related lifecycles.

### 4.2. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: payment_confirmed
    CREATED --> CANCELLED: cancel_allowed
    PAID --> PACKING: start_packing
    PAID --> CANCELLED: cancel_allowed / request_refund
    PACKING --> SHIPPED: handover_to_carrier
    SHIPPED --> DELIVERED: delivery_confirmed
    CANCELLED --> [*]
    DELIVERED --> [*]
```

The diagram above omits some details for readability. Refund states should be modeled separately if they have independent processing steps, failures, or retries.

### 4.3. Invariants to Preserve

In addition to transitions, the model must state invariants. For example:

- A cancelled order must not transition back to `PACKING` through the normal flow.
- A `DELIVERED` order must have a tracking number or proof of delivery per contract.
- A payment transaction must be recorded as successful at most once for the same idempotency request.
- Inventory must not be reserved beyond available quantity.
- When a state-transition request is rejected, order state and unrelated business effects must remain unchanged.
- A delivery event must be tied to the right order and the right waybill.

Invariants can be checked after every step of a test sequence, not only at the end of the journey.

## 5. Turning the Model into Test Sequences

A test sequence is an ordered sequence of events or actions applied to traverse one or more transitions. Each sequence needs an initial state, data, execution steps, and expected state after each step.

### 5.1. Basic Happy-Path Sequence

Example:

```text
Initial: CREATED
1. payment_confirmed  -> PAID
2. start_packing      -> PACKING
3. handover_to_carrier-> SHIPPED
4. delivery_confirmed-> DELIVERED
```

The expected state must be checked after each event. If only the final `DELIVERED` state is verified, an intermediate invalid state transition can be masked.

### 5.2. Cancellation Sequence Before Handover

```text
Initial: CREATED
1. payment_confirmed -> PAID
2. cancel_requested  -> order: CANCELLED; refund: REFUND_PENDING
3. refund_confirmed  -> order: CANCELLED; refund: REFUNDED
```

This sequence checks both order state and the refund workflow. Assert that the order cannot return to `PACKING` after cancellation and does not create duplicate refund requests when the confirmation event is resent.

### 5.3. Sequence with an Invalid Event

```text
Initial: CREATED
1. handover_to_carrier -> rejected; state remains CREATED
2. payment_confirmed  -> PAID
3. start_packing      -> PACKING
```

This test verifies that the guard blocks the handover event when the order is not yet in an allowed state. After rejection, the object can still proceed along a valid sequence.

### 5.4. Splitting Test Sequences into Test Cases

A sequence can form a single test case if the steps test one objective together and an error in an earlier step renders subsequent steps meaningless. If a long sequence spans multiple independent objectives, split it into smaller test cases or use fixtures to start at the target state.

Do not mechanically split every transition into a separate test if creating the initial state is costly or loses important interactions. Choose boundaries based on objective, diagnosability, and reproducibility.

## 6. Model Coverage Criteria

A coverage criterion determines which parts of the model a generator must traverse. No single criterion fits every risk.

### 6.1. State Coverage

State coverage requires tests to reach each state under test at least once.

\[
State\ Coverage = \frac{\text{Number of visited states}}{\text{Total feasible states}} \times 100\%
\]

This criterion helps detect states that have never been created or observed. However, it does not guarantee that every way of entering a state is correct. For example, `CANCELLED` can be reached from `CREATED` and `PAID`, yet the two paths have different side effects.

### 6.2. Transition Coverage

Transition coverage requires executing each valid transition in the model at least once.

\[
Transition\ Coverage = \frac{\text{Number of executed transitions}}{\text{Total feasible transitions}} \times 100\%
\]

This criterion is stronger than state coverage because it checks both events and paths between two states. Specify clearly whether transitions blocked by a guard are counted as separate rules requiring negative tests.

### 6.3. Transition-Pair Coverage

Transition-pair coverage requires testing consecutive transition pairs that can occur. It catches bugs dependent on recent history, such as a step being valid only after a specific preceding step.

For example, `PAID → PACKING → SHIPPED` is a valid transition pair. Both order and state after each step must be verified.

### 6.4. Bounded Path Coverage

Path coverage attempts to cover paths through the model. With loops, the number of paths can be infinite. Therefore, bound the length, iteration count, or select paths by risk.

A practical criterion can be covering all loop-free paths up to length N, all paths through critical transitions, or all sequences containing a target transition pair. State the bounds explicitly so reports are not misleading.

### 6.5. Guard, Action, and Requirement Coverage

Beyond states and transitions, you can measure:

- Each guard tested with both true and false outcomes where appropriate.
- Each critical action executed.
- Each rule or requirement linked to at least one test case.
- Each important output or response type observed.
- Each invariant checked at relevant points.

For example, transition coverage may reach 100% while guard `user_is_owner` is only tested with a true value. In that case, the access-denial branch remains uncovered.

### 6.6. Comparing Criteria

| Criterion | What It Checks | Limitations |
|---|---|---|
| State | Every required state has been visited | Does not prove every way into a state works |
| Transition | Every transition has been executed | Does not cover all orderings of multiple transitions |
| Transition pair | Consecutive transition pairs | Does not cover longer sequences or distant interactions |
| Bounded path | Paths up to a length or constraint | Cannot cover infinite paths when loops exist |
| Guard | Conditions checked for true and false | Requires identifying representative data for guards |
| Requirement | Source rules have linked tests | Does not by itself prove model completeness or correct execution |

Choose criteria based on risk, model structure, and resources. For transaction flows, transition coverage plus guard coverage for permissions, money, and state conditions may be needed.

## 7. Generating Tests from the Model

### 7.1. Building the Model Graph

For a state machine, states can be viewed as nodes and transitions as edges. The generator finds paths satisfying coverage criteria, starting from the initial state and traversing required edges.

Each edge needs an attached event, guard, action, expected output, and requirement ID. Once a path is found, the generator translates abstract events into concrete test steps.

### 7.2. Choosing a Path-Finding Algorithm

Common approaches include:

- Breadth-first search to find a short path to a state or transition.
- Depth-first search to explore branches and paths.
- Finding the shortest path across uncovered edges.
- Generating constrained random walks and then measuring coverage.
- Combining heuristics that prioritize high-risk or uncovered edges.

There is no need for a single optimal algorithm. What matters is that the generator can explain why a sequence was produced, which criteria were met, and which branches are unreachable.

### 7.3. Pseudocode for Generating Transition Sequences

```text
input: model, coverage_goal, max_steps
suite = []
covered = empty_set

while not coverage_goal.satisfied(covered):
    path = find_path(
        start = model.initial_state,
        target = next_uncovered_transition(model, covered),
        constraints = model.guards,
        max_steps = max_steps
    )

    if path does not exist:
        mark target as unreachable with reason
        continue

    test = materialize(path)
    suite.append(test)
    covered.add(transitions(path))

return suite, coverage_report(covered, model)
```

This is high-level pseudocode. A real generator must handle data, fixture states, asynchronous events, SUT resets, and nondeterministic paths.

### 7.4. Materialize: Turning Abstract Actions into Executable Steps

The model may state `payment_confirmed`, but the adapter must know how to produce a valid payment response: calling a sandbox, emitting a simulated callback, or updating fixtures per the test environment. Each abstract event needs a concrete mapping.

Example:

| Model Action | Possible Execution Mechanism | Observable Result |
|---|---|---|
| `payment_confirmed` | Send signed callback or use sandbox | Transaction confirmed; order transitions to `PAID` |
| `start_packing` | Call internal API or authorized user action | Order transitions to `PACKING` |
| `handover_to_carrier` | Send valid handover event | Order transitions to `SHIPPED`; tracking number saved |
| `delivery_confirmed` | Send delivery event from trusted source | Order transitions to `DELIVERED` |
| `cancel_requested` | Call cancel API with customer role | Accepted or rejected per guard |

If an adapter bypasses authentication, permissions, or realistic data, the test may fail to verify SUT behavior and instead only mutate simulated state.

### 7.5. Generating Data Based on Guards

The generator needs data that makes guards true or false. For example, guard `is_owner` needs two fixtures: the owner and a non-owner. Guard `before_handover` needs states before and after the handover point.

For numeric conditions, use equivalence partitioning and boundary value analysis. For multiple conditions, use decision tables. For relational data, use the data model to build consistent fixtures.

### 7.6. Test Minimization and Deduplication

Multiple paths may cover the same transition. You can choose a shorter path or merge transitions into one sequence if merging does not make failures hard to diagnose.

When minimizing, do not delete important sequences that test history, retries, ordering, or side effects. A smaller test suite that stops checking critical risks is not optimal.

## 8. Using the Model as an Oracle

The oracle in MBT predicts the expected state and result after each action. After the SUT executes, the test compares the observed state against the model state.

### 8.1. Step-by-Step Comparison

For the sequence `CREATED → PAID → PACKING`, check after each event:

- After `payment_confirmed`, the SUT must be in `PAID`.
- After `start_packing`, the SUT must be in `PACKING`.
- Each step must produce the action or output specified by the rules.

Step-by-step comparison pinpoints the exact transition causing a discrepancy. Comparing only the final state can hide bugs if a later step accidentally brings the SUT back to the expected state.

### 8.2. Checking Rejected Transitions

If the model has no valid transition for an event in the current state, the SUT must respond per contract and preserve invariants. For example, `handover_to_carrier` from `CREATED` is rejected; the state remains `CREATED`, no handover event is emitted, and no tracking number is created.

The model must explicitly state behavior when no transition exists: reject, ignore, return an idempotent result, or enter error handling. Do not assume every system uses the same response.

### 8.3. Checking Actions and Side Effects

A transition may produce the right state while performing the wrong action. For example, the order transitions to `CANCELLED` yet the system fails to release the reservation or create a refund request. Therefore, the oracle must check:

- Current state.
- Object data.
- Events emitted or not emitted.
- Transactions and side effects.
- Observable result codes and responses.

### 8.4. Nondeterministic Models

An event may lead to multiple valid outcomes depending on dependency responses or timing. For example, `payment_requested` can lead to `PAID`, `PAYMENT_FAILED`, or `PAYMENT_PENDING`.

In that case, the model must represent the branches and conditions determining the outcome. If the outcome is undetermined beforehand, the oracle may accept a valid set of states rather than a single state. However, the allowed set must be bounded by the contract, never broadened so much that any behavior passes.

## 9. Testing Invalid Transitions and Invariants

Valid tests check that the system takes allowed paths. Invalid tests check that the system cannot take forbidden paths and does not corrupt state.

### 9.1. Generating Tests for Disallowed Events

For each state, list events that have no valid transition. Select cases with high business significance and risk. Example:

| Current State | Event | Expected Result |
|---|---|---|
| `CREATED` | `handover_to_carrier` | Rejected; no tracking waybill created |
| `CREATED` | `delivery_confirmed` | Reject premature event |
| `SHIPPED` | `start_packing` | Reject backward transition |
| `DELIVERED` | duplicate `payment_confirmed` | Do not record payment a second time |
| `CANCELLED` | `start_packing` | Rejected; preserve cancelled state |

These are examples based on the illustrative state model. If the product supports order editing, redelivery, or a different completion workflow, update the model.

### 9.2. Checking Invariants After Every Step

Invariants can be checked after every transition, even when a transition is rejected:

- No state exists outside the defined state set.
- No duplicate transactions or events are created outside policy.
- No order is both `CANCELLED` and continuing along the normal delivery flow.
- Total reserved quantity does not exceed available inventory.
- Every `SHIPPED` state has required shipping data.
- Relationships between order and payment remain consistent.

### 9.3. Negative Transition Coverage

You can track separately the number of invalid `(state, event)` pairs tested. It is unnecessary to try every invalid event if the count is huge; prioritize by risk, security, integrity, and potential for side effects.

Document the considered event set, the number of tested cases, and exclusion reasons. Do not merge this ratio into valid transition coverage without explanation.

## 10. Managing State and Test Data

MBT requires the SUT to start in a known state. If initial state is uncontrolled, generated sequences can produce different results across runs.

### 10.1. How to Establish Initial State

Common methods:

- Create a new object via API or UI.
- Use controlled fixtures or seeded data.
- Execute a sequence of valid actions to reach the required state.
- Use a sandbox or simulator for dependencies.
- Restore a snapshot if the environment supports it.

Choose a state-setup approach close to real paths when integration needs testing. Direct fixtures may suit component tests but can skip bugs in the steps that construct that state.

### 10.2. Reset and Independence

After each test sequence, define how to reset the SUT and dependencies. Resetting can mean deleting fixtures, creating new objects, rolling back data, or restoring the environment.

If a full reset is impossible, use data with unique IDs and design tests to be order-independent. Avoid sharing one mutable object such that an earlier test alters state for a later test.

### 10.3. Asynchronous States

An event may be processed after some delay. Tests must define meaningful wait conditions, such as waiting until state reaches the expected value or a correlation ID is received, with a timeout specified for the test environment.

Do not use fixed sleeps as proof that processing finished. Whenever possible, wait on a specific event or state condition and log a timeout if it is not reached.

### 10.4. Model-Driven Data

A state model may require data matched to each transition. For example, `payment_confirmed` needs a transaction ID and amount matching the order; `delivery_confirmed` needs a tracking number and trusted event source.

Specify minimal fixtures for each action. If a test simply updates a `status` field directly without creating accompanying data and effects, it may fail to test real logic.

## 11. Example Test Suite Generated from the Order Model

Assuming the model in Section 4 is the source of expectations, a small suite can be built with different goals.

### 11.1. Test Sequence Covering the Happy Path

**TC-MBT-ORDER-01 — Traverse the successful order lifecycle**

- **Objective:** Cover primary transitions from order creation to successful delivery.
- **Initial state:** `CREATED`.
- **Event sequence:** `payment_confirmed` → `start_packing` → `handover_to_carrier` → `delivery_confirmed`.
- **Result after each step:** `PAID` → `PACKING` → `SHIPPED` → `DELIVERED`.
- **Assertions:** Each observed state matches the model; tracking number saved at handover; delivery timestamp recorded upon confirmation; no out-of-sequence transitions or transactions.
- **Evidence:** Order ID, state history, tracking number, and delivery event.

### 11.2. Guard and Rejected Transition Test

**TC-MBT-ORDER-02 — Do not hand over an order not yet prepared**

- **Objective:** Verify the guard prevents an out-of-order transition.
- **Initial state:** `CREATED`.
- **Action:** Send `handover_to_carrier`.
- **Expected result:** System rejects per contract; state remains `CREATED`.
- **Assertions:** No tracking number; no handover event emitted; order data unchanged aside from allowed rejection logs.
- **Evidence:** Response, before/after states, and event list.

### 11.3. True and False Guard Test

**TC-MBT-ORDER-03 — Only the owner can request order cancellation**

- **Objective:** Cover both outcomes of guard `is_order_owner`.
- **Data:** Account A is the order owner; Account B is not the owner.
- **Case 1:** A sends `cancel_requested`; proceed to check remaining cancellation guards.
- **Case 2:** B sends the same event; system rejects and preserves state.
- **Assertions:** Owner is processed per rules; others cannot alter state or cause side effects.
- **Evidence:** Authenticated identity, order ID, responses, and before/after states.

### 11.4. Duplicate Event Test

**TC-MBT-ORDER-04 — Do not reprocess duplicate payment confirmation events**

- **Objective:** Verify that a redelivered payment event does not create duplicate effects.
- **Initial state:** `CREATED`.
- **Action:** Send `payment_confirmed` with the same transaction ID twice.
- **Expected result:** Order transitions to `PAID` only once; redelivery response follows idempotency policy.
- **Assertions:** Only one payment transaction is recorded; no duplicate confirmation event outside contract; total amount is not added twice.
- **Evidence:** Transaction ID, state history, and event count.

### 11.5. Illustrative Coverage Matrix

| Test case | State coverage | Transition coverage | Guard / negative coverage |
|---|---|---|---|
| TC-MBT-ORDER-01 | `CREATED`, `PAID`, `PACKING`, `SHIPPED`, `DELIVERED` | Happy-path transitions | Passing guards for main steps |
| TC-MBT-ORDER-02 | `CREATED` | No additional valid transition | One invalid transition blocked |
| TC-MBT-ORDER-03 | Order state before and after cancellation per data | Cancel transition if allowed | True and false permission guard |
| TC-MBT-ORDER-04 | `CREATED`, `PAID` | `payment_confirmed` once | Duplicate event and idempotency |

This matrix only illustrates how to record coverage. A complete list of states and transitions in the model is required to compute actual coverage percentages.

## 12. Model and Test Traceability

Each model element should link to a requirement source. This helps reviewers understand why a state or transition exists and which test verifies it.

### 12.1. Sample Traceability Matrix

| Requirement ID | Model Element | Test Case | Evidence |
|---|---|---|---|
| BR-ORDER-01 | `CREATED → PAID` | TC-MBT-ORDER-01 | State history and transaction |
| BR-ORDER-02 | `PAID → PACKING` | TC-MBT-ORDER-01 | State and start timestamp |
| BR-ORDER-03 | `PACKING → SHIPPED` | TC-MBT-ORDER-01 | Tracking number and handover event |
| BR-ORDER-04 | `SHIPPED → DELIVERED` | TC-MBT-ORDER-01 | Delivery evidence |
| BR-ORDER-05 | Order cancellation guard | TC-MBT-ORDER-03 | Permissions, response, and state |
| BR-ORDER-06 | Payment idempotency | TC-MBT-ORDER-04 | Transaction ID and recording count |
| BR-ORDER-07 | Forbid handover from `CREATED` | TC-MBT-ORDER-02 | Rejection response and absence of waybill |

These IDs are examples. When applying in practice, use official requirement IDs and versions.

### 12.2. Bidirectional Traceability

- Requirements to model: Is every important rule or state represented?
- Model to requirements: Does every state, guard, action, and transition have an explanatory source?
- Model to tests: Does every transition or guard within the coverage criterion have a test?
- Tests to evidence: Which observed results prove the test traversed the transition?

A model element without a source may be an assumption. A requirement without a model element may be a gap. A transition without a test may be a coverage gap or a justified exclusion.

### 12.3. Managing Model Changes

When requirements add a state or change a guard, review dependent test sequences. Changes can invalidate old tests or create new paths. Store the model version, requirement version, and test suite version so you know which source produced the results.

Do not modify the model just to make current tests pass. First verify whether requirements changed or the SUT is wrong; then update the model and tests per authoritative decisions.

## 13. Checking Model Quality

The model is the foundation for tests, so inspect it before trusting generated results.

### 13.1. Unreachable States

A state unreachable from the initial state may be:

- A redundant state from a modeling mistake.
- A state reachable only through an undescribed condition or data.
- A state created only by an external system not yet in the model.

Run reachability analysis to find unreachable states. Confirm with the requirement owner before removing or adding paths.

### 13.2. Meaningless or Conflicting Transitions

Check for:

- Transitions with nonexistent source or target states.
- The same state and event yielding multiple outcomes without distinguishing guards.
- Overlapping guards or guards missing possible cases.
- Actions contradicting the target state.
- Paths that put an object into a state violating an invariant.

### 13.3. Dead Ends and Terminal States

A state with no outgoing transitions may be a valid final state or an unintended dead end. Clearly define which states end the lifecycle and which require continuation, cancellation, or recovery capabilities.

### 13.4. Oversimplified Models

If a model only has `SUCCESS` and `FAILED`, it may miss `PENDING`, `UNKNOWN`, `RETRYING`, or partial failures. An oversimplified model prevents tests from detecting ordering, timeout, and recovery defects.

### 13.5. Overly Detailed Models

Conversely, modeling every UI label, technical value, or data variant as a separate state can bloat the model and make it hard to maintain. Only separate states when the difference affects behavior or test objectives.

### 13.6. Reviewing with Domain Experts

The model must be confirmed by people who understand the rules. Use transition tables, diagrams, and example sequences to ask:

- Are any states missing?
- Can any events arrive out of order yet still happen?
- Are any guards or precedence orders unclear?
- When errors occur, what data and side effects must be preserved?
- Are there temporary or uncertain states that need modeling?

## 14. Risks and Limitations of Model-Based Testing

| Risk | Consequence | Mitigation |
|---|---|---|
| Model mismatches requirements | Generated tests may falsely pass | Trace and review the model with business owners |
| Model misses branches | Generator cannot create tests for omitted branches | Review sources, exceptions, risks, and external events |
| Model is too abstract | Important data or side effects go untested | Add necessary guards, actions, outputs, and invariants |
| Model is too detailed | Hard to read, many paths, high maintenance cost | Model only behaviorally meaningful differences |
| Weak coverage criterion | High percentage yet misses interactions | Combine state, transition, guard, and risk coverage |
| Overly long test sequences | Hard to diagnose, costly resets | Bound length, split goals, pick meaningful short paths |
| Adapter misrepresents real actions | Tests verify simulation instead of SUT | Review action mappings and evidence from SUT |
| Oracle taken from SUT | Existing defects treated as standard | Use requirements or independent contracts as model source |
| Unstable initial state | Non-reproducible run results | Control fixtures, resets, and unique data |
| Ignoring asynchrony | Tests observe too early or out of order | Wait on conditions/events and check eventual state per contract |
| Outdated model | Tests no longer reflect product | Version and update with requirement changes |

## 15. When to Combine MBT with Other Techniques

MBT works best when combined with other test design techniques.

| Need | Complementary Technique | Role |
|---|---|---|
| Guards dependent on numeric thresholds or ranges | Equivalence Partitioning and Boundary Value Analysis | Pick data making guards true/false and test boundaries |
| Multiple conditions deciding a transition | Decision Table Testing | Enumerate combinations and expected actions |
| State dependent on multiple attributes | Data modeling and invariant testing | Verify relationships and data integrity |
| Many independent parameters | Controlled pairwise testing | Reduce number of data combinations |
| Branches with severe impact | Risk-based testing | Prioritize critical paths and guards |
| Asynchronous dependencies | Integration, contract, and concurrency testing | Verify ordering, timeouts, callbacks, and duplicate events |
| Complex input data | Property-based or fuzz testing | Generate diverse data and check invariants |

For example, the state machine allows order cancellation before handover. BVA can test timestamps right before and after handover; decision tables test roles, payment states, and cancellation rules; risk-based testing prioritizes paid orders due to refund impact.

## 16. Process for Implementing MBT in a Project

A practical process can include the following steps:

1. **Select scope:** identify use cases or objects whose behavior is complex enough to benefit from a model.
2. **Gather sources:** requirements, acceptance criteria, business rules, state definitions, and integration contracts.
3. **Choose model type:** state machine, activity, decision, protocol, or data model.
4. **Model:** states, events, guards, actions, outputs, invariants, and initial state.
5. **Review model:** check completeness, reachability, dead ends, guards, and conflicts.
6. **Choose coverage criterion:** state, transition, transition pair, guard, requirement, or bounded paths.
7. **Generate tests:** produce sequences and data per guards, length bounds, and risk.
8. **Map actions:** connect abstract events to APIs, UI, simulators, or fixtures.
9. **Execute and compare:** verify state, output, action, and invariants after each step.
10. **Analyze coverage:** report executed, unexecuted, unreachable parts, and reasons.
11. **Maintain:** update model, adapter, tests, and traceability when requirements change.

### 16.1. Information Needed in a Generated Test Case

| Field | Content |
|---|---|
| Test Case ID | Unique identifier |
| Model ID / Version | Model and version that generated the test |
| Requirement ID | Source requirement or rule |
| Coverage goal | Coverage criterion the test contributes to |
| Initial state | Starting state and fixture creation method |
| Event sequence | Sequence of actions or events |
| Guard data | Data making conditions true/false |
| Expected state | Expected state after each step |
| Expected action/output | Side effects and responses to observe |
| Invariants | Invariants to preserve |
| Reset strategy | How to return SUT to a reproducible state |
| Evidence | Logs, responses, events, database state, or correlation IDs |

### 16.2. Meaningful Coverage Reporting

A report should state:

- Total feasible states, transitions, and guards for the model version.
- Counts and percentages executed by tests.
- Uncovered transitions or guards.
- Unreachable states and reasons.
- Sequences bounded by length, data, or environment.
- Generated tests, executed tests, passed/failed tests, and blocked tests.
- Remaining risks and who accepted them.

Do not report "100% MBT coverage" if only state coverage was achieved. Always specify the coverage type and denominator.

## 17. Checklist Before Finalizing the Model and Test Suite

- [ ] Business objectives and model boundaries are defined.
- [ ] Model type fits the behavior under test.
- [ ] Every meaningful state has a definition and source.
- [ ] Events have origins and required data.
- [ ] Transitions have source/target states, guards, actions, and outputs.
- [ ] Initial states, final states, and temporary states are defined.
- [ ] Invalid transitions and rejection behaviors are described.
- [ ] Invariants are defined and covered by assertions.
- [ ] Model has no unintended unreachable states or dead ends.
- [ ] Guards do not overlap or omit unexplained cases.
- [ ] Coverage criteria are chosen by risk with stated bounds.
- [ ] Test sequences are reproducible and have data to construct initial states.
- [ ] Adapters execute abstract actions accurately on the SUT.
- [ ] Oracle checks state, actions, outputs, and side effects after each step.
- [ ] Retries, duplicate events, timeouts, and asynchronous handling are considered where relevant.
- [ ] Each critical state, transition, and guard traces to requirements and tests.
- [ ] Reports distinguish generated, executed, passed, failed, and blocked tests.
- [ ] Models and test suites are versioned for maintenance across changes.

Model-based testing turns behavior described in requirements into a model that can be analyzed and used to generate tests. Its value comes from an accurate model, suitable coverage criteria, and an oracle that checks the SUT's real behavior. When states, events, guards, actions, and invariants are clearly modeled, teams can produce systematic test sequences, uncover missed transitions, and explain precisely what behavior has been tested.
