# Defining Start Points, End Points, and Behavior to Cover

## Learning Objectives

After this lesson, you will be able to define the scope and initial states of a test model; choose end points aligned with business objectives; describe actions, events, conditions, and observable outcomes between states; select coverage criteria to generate test paths; and check model completeness before turning paths into test cases with data, expected results, and traceability.

## 1. Why Define Start Points and End Points?

Model-Based Testing (MBT) uses a behavioral model to describe how a system can respond to actions, events, and conditions. From the model, teams can identify paths to test, create test cases, and assess which states or transitions have been covered.

A model is only useful when you know where testing begins, where it can go, and which behaviors must be checked. If the start point is unclear, initial data may not match the path. If the end point is unclear, executors may stop too early or continue past the objective. If coverage criteria are unclear, teams struggle to know whether key states and transitions have been sufficiently tested.

For example, when testing order checkout, one test might start with a valid cart, move through pending payment, and end when the order is confirmed paid. Another test might start in pending payment to verify a callback from the payment gateway. The start points differ because the two tests examine different behaviors.

End points must also be scoped. If the objective is to test order creation and payment recording, `PAID` can serve as the model's end point for that scope. Packing, shipping, and fulfillment can belong to another model or test scope. Defining boundaries keeps the model focused and testable.

## 2. Basic Components of a Behavioral Model

A behavioral model typically includes:

- **State:** a meaningful condition of the system or object at a point in time, e.g., `CART`, `PENDING_PAYMENT`, or `PAID`.
- **Action:** an operation performed by an actor, e.g., `SubmitOrder` or `CancelOrder`.
- **Event:** an occurrence that can trigger a reaction, e.g., `PaymentSucceeded`, `PaymentDeclined`, or `PaymentTimeout`.
- **Guard:** an expression that must be true for the transition to be allowed, e.g., sufficient inventory or current time before payment deadline.
- **Transition:** a relationship from a source state to a target state when the appropriate action/event and guard occur.
- **Output or effect:** an observable response, data change, or side effect when the transition occurs.
- **Start point (initial/start point):** the state and context used to begin a test path.
- **End point:** a state or stopping condition for a path per test objective.
- **Invariant:** a condition that must always hold within model scope, e.g., an order must never be recorded as successfully paid twice.

A transition can be represented as:

\[
\text{Source State}
\xrightarrow{\text{Action/Event [Guard] / Effect}}
\text{Target State}
\]

Example:

\[
\text{PENDING\_PAYMENT}
\xrightarrow{\text{PaymentSucceeded [valid reference] / record payment}}
\text{PAID}
\]

This representation shows that the system is awaiting payment; when receiving a payment-succeeded event with a valid reference, the system records the transaction and transitions the order to `PAID`.

### 2.1. Distinguishing State from Data

Not every data value needs its own state. A state should represent a meaningful difference in behavior. For example, an order totaling 100,000 or 200,000 VND can share the same `PENDING_PAYMENT` state; the monetary amount is data accompanying the state.

If the amount changes behavior, express it via a guard or parameter partition rather than creating a state per value. This prevents the model from having too many unnecessary states.

### 2.2. Distinguishing Actions from Events

Actions are usually initiated by a user or controlling component, such as clicking cancel order. Events can come from external systems or background processes, such as a payment gateway sending a callback or a scheduler firing an expiration event.

In the model, record the trigger source because it affects data setup and test execution. A tester can interact directly to perform an action, whereas external events may require stubs, simulators, simulated callbacks, or controlled waiting mechanisms.

## 3. Defining Model Scope Before Selecting Start Points

Before drawing states, decide which questions the model answers and where it stops. A large system has many linked lifecycles; putting everything into one model can cause states and paths to explode uncontrollably.

Specify:

1. **Modeled object:** order, account, login session, transaction, appointment, or a workflow.
2. **In-scope behavior:** which operations and events can change state.
3. **Actors and dependent systems:** who or which component can trigger transitions.
4. **System boundaries:** what is tested directly versus simulated or treated as an external dependency.
5. **Out-of-scope conditions:** behaviors handled in another model or phase.
6. **Level of abstraction:** which states must be represented separately to distinguish behavior.

For instance, a Checkout model may start from the cart and end when the order is paid, cancelled, or expired. Packing, shipping, and refunds can belong to separate models. If interactions between checkout and shipping must be tested, a higher-level integration model can be used, with those boundaries clearly stated.

## 4. Defining Start Points for the Model and Test Paths

A start point defines the initial state and context from which a test path begins. A model may have one or more start points depending on scope and objectives.

### 4.1. A Start Point Must Be a Valid, Settable State

A start point should describe:

- Initial state of the object.
- Required data and relationships.
- Role or permissions of the actor.
- Environment and dependency conditions.
- Invariants that must hold before execution.
- How to create or restore that state.

For example, to test successful payment, the start point can be an order in `PENDING_PAYMENT` with a valid payment reference, fixed amount and currency, and no successful transaction recorded yet.

Avoid writing simply "order is ready." Executors need to know which state, data, and conditions prove the order is truly ready.

### 4.2. Natural Start Points and Preconfigured Start Points

Two approaches are common:

- **Natural start point:** starts from the very beginning of the journey, e.g., no order yet, then creating a cart and submitting an order.
- **Preconfigured start point:** prepares an object already in the state under test, e.g., an order already in `PENDING_PAYMENT` to test a callback or timeout.

Preconfigured starts focus on target behavior and reduce run time. However, the state must be created through fixtures, data-setup APIs, or approved mechanisms. If a state can exist only after a chain of events, verify that setup does not bypass critical invariants.

For behaviors requiring full-journey verification, run from a natural start point to validate prior transitions. For an isolated transition, a preconfigured source state may be used if the setup method is reliable and documented.

### 4.3. Models with Multiple Start Points

A model can have multiple start points when:

- Users have multiple ways to start a workflow.
- The system receives events from multiple sources.
- Some tests focus on an already existing state.
- Different roles or object types initiate behavior differently.

For example, a payment-processing model can have `PENDING_PAYMENT` as a start point to test callbacks, or `PAYMENT_FAILED` to test retries. Both start points are valid if constructed via confirmed rules.

List each start point and why it is needed. Do not add a start point merely because data is easy to create if it does not represent a valid system state.

### 4.4. Do Not Start from Unreachable States

A state may exist in a diagram yet be unreachable from any valid start point. This could be a modeling defect, a state exclusive to an external system, or a deprecated state.

Check reachability for every state. If a state must be created directly, identify the authoritative source and rationale. If a state cannot occur within scope, mark it out of scope or remove it from the model with an explanation.

## 5. Defining End Points and Stopping Conditions

An end point specifies when a test path has met its goal or should stop for evaluation. Not every test-case end point is a permanent business terminal state.

Three concepts can be distinguished:

- **Model terminal state:** a state with no outgoing continuation transitions within the current model scope.
- **Test path end:** the point the team chooses to stop after gathering enough evidence for the test case objective.
- **Handoff point:** a state where behavior transfers to another system or workflow outside the model scope.

For example, `PAYMENT_FAILED` can be the stopping point for a test case verifying a payment-decline response. Yet if the system allows retries, `PAYMENT_FAILED` is not the terminal state of the entire checkout lifecycle. It is an intermediate state that can continue.

### 5.1. Common Types of End Points

| End Point Type | Meaning | Example |
|---|---|---|
| Success | Business goal of the model is complete. | Order in `PAID` state. |
| Valid rejection | System rejects per rules and preserves consistent state. | Order not created due to insufficient inventory. |
| Cancellation | Actor or system ends the flow via an allowed cancel operation. | Order transitions to `CANCELLED`. |
| Expiration | A timing condition ends continuation eligibility. | Order awaiting payment transitions to `EXPIRED`. |
| Blocked / waiting | No final result yet because a dependency or decision is incomplete. | Payment timed out, awaiting reconciliation. |
| Handoff | Process transfers to another model or system. | `PAID` order handed off to fulfillment workflow. |

A "blocked / waiting" end point is not necessarily a final business outcome. It can be a valid test-path stopping point if the objective is to verify the waiting state, displayed info, and absence of unintended effects.

### 5.2. Stopping Criteria Must Be Observable

Avoid describing end points with vague phrases like "when processing finishes" or "when the system stabilizes." Define checkable conditions:

- Object state reaches a specific value.
- Event or callback has been processed.
- Record or transaction counts satisfy confirmed rules.
- A message or result code is returned.
- An invariant holds.
- Specified wait timeout expires without the required event.
- System transfers processing control to another component.

With asynchronous processing, stopping points should pair state conditions with bounded wait timeouts. Sending a request or receiving HTTP 202 does not necessarily prove business completion.

### 5.3. Bounding Loops

A model may contain loops, such as retrying payment or updating info and resubmitting. Without bounds, the number of paths can be infinite.

Define:

- Maximum attempt count per requirements.
- Event or condition terminating the loop.
- State after exceeding the limit.
- Which paths to check for one, multiple, or final iterations.
- How to prevent duplicate transactions or side effects during loops.

If requirements have not yet specified a retry limit, do not invent a count as an expected result. Record a clarification question and you may use a technical bound for exploratory path generation, provided it is labeled as a model/test-generation bound rather than product policy.

## 6. Defining Behavior to Cover

Once start and end points are defined, identify which behaviors must be tested in between. Checking only start and end states can miss bugs in intermediate transitions, conditions, or effects.

Typical coverage targets include:

- **State coverage:** each state to be checked is visited at least once.
- **Transition coverage:** each transition to be checked is executed at least once.
- **Transition-pair coverage:** consecutive transition pairs are checked to verify behavior dependent on recent history.
- **Path coverage:** transition sequences are checked within specified length or scope.
- **Condition / guard coverage:** each outcome of a condition is checked, e.g., met and unmet.
- **Action / event coverage:** each relevant action or event type is triggered and processed.
- **Output and invariant coverage:** responses, data, and always-true conditions are verified after transitions.

### 6.1. State Coverage

State coverage checks that states in scope are reached. It is useful for detecting unreachable states or untested states.

However, visiting a state does not prove every way into that state is correct. For example, a `PAID` order might be produced by a success callback or a reconciliation replay flow. Corresponding transitions must be checked if they have distinct behavior.

### 6.2. Transition Coverage

Transition coverage requires each transition to execute at least once. This is usually a key baseline for state models because defects can hide in conditions, actions, or state-change effects.

A state may be covered while an outgoing transition from it remains untested. For example, `PAYMENT_FAILED` was visited, yet the Retry and Cancel branches have not run.

### 6.3. Transition-Pair Coverage

Transition-pair coverage tests two consecutive transitions that can occur. It helps reveal bugs dependent on recent history, such as retrying after decline or cancelling after a payment attempt.

Not every graph-adjacent transition pair is valid. Count only pairs that can follow one another given model states, guards, and constraints.

### 6.4. Path Coverage

Path coverage checks longer transition sequences. Covering all paths may be infeasible when models have loops or huge path counts. In that case, define maximum length, loop counts, high-risk paths, or business-critical sequences.

For example, check paths:
- Create order → pending payment → payment succeeded.
- Create order → pending payment → payment declined → retry → succeeded.
- Create order → pending payment → cancel.
- Create order → pending payment → expire.

These paths represent distinct behaviors even though they may start from the same state.

### 6.5. Guard and Action Coverage

A transition may occur only when its guard is true. Test both true and false guard outcomes if the two cases produce different behavior.

For example, order cancellation is allowed only before the order moves to shipping. Test cancelling before the allowed boundary and requesting cancellation after that boundary. A false guard may lead to a rejection transition or hold the state unchanged; expected results must be confirmed.

For parameterized actions, combine equivalence partitioning and boundary value analysis to select data. For conditions depending on multiple factors, decision tables or combinatorial testing can be used.

## 7. Running Example: Order Payment State Model

Suppose the business owner confirmed these illustrative rules for the checkout scope:

- A valid order is created in `PENDING_PAYMENT` after inventory checks.
- When payment is confirmed successful, the order transitions to `PAID` and payment is recorded only once.
- When payment is explicitly declined, the order transitions to `PAYMENT_FAILED`; the customer may retry before deadline or cancel.
- If the payment deadline passes while the order is waiting or in `PAYMENT_FAILED`, the order transitions to `EXPIRED` and reserved inventory is released.
- The customer can cancel the order before successful payment; the order transitions to `CANCELLED` and reserved inventory is released.
- If a payment request times out with unknown outcome, the system queries by payment reference before resending.
- A repeated payment-success event must not create a second payment record.

This is a hypothetical model confirmed for a learning example. State names, deadlines, inventory reservation policies, and retry rules must be replaced with the actual product's rules in practice.

### 7.1. Defining Scope and States

Model scope begins when the customer has a valid cart and ends at one of checkout's outcomes: payment succeeded, cancelled, or expired. Packing and delivery sit outside this model.

States:

| State Code | Meaning | Type |
|---|---|---|
| `CART_READY` | Valid cart, ready to submit an order request. | Natural start point |
| `PENDING_PAYMENT` | Order created and awaiting payment result. | Intermediate |
| `PAYMENT_FAILED` | Payment gateway returned an explicit failure. | Intermediate, retryable or cancellable |
| `PAID` | Successful payment has been recorded. | Success end point |
| `CANCELLED` | Order validly cancelled before successful payment. | End point |
| `EXPIRED` | Order exceeded payment deadline. | End point |

`PAYMENT_FAILED` is not a terminal state because the model allows Retry or Cancel. However, a test case verifying a decline response may stop at `PAYMENT_FAILED` after checking state, error code, and data. That is a test path end, not the end of the order's lifecycle.

### 7.2. Defining Transitions

| ID | Source State | Action / Event and Guard | Target State | Effects to Verify |
|---|---|---|---|---|
| T1 | `CART_READY` | `SubmitOrder`; valid data and sufficient inventory | `PENDING_PAYMENT` | Create one order; reserve quantity per rules; generate payment reference. |
| T2 | `CART_READY` | `SubmitOrder`; final check detects insufficient inventory | `CART_READY` | Reject request; do not create confirmed order or unintended inventory hold; update cart info per rules. |
| T3 | `PENDING_PAYMENT` | `PaymentSucceeded`; valid reference | `PAID` | Record payment once; update order state. |
| T4 | `PENDING_PAYMENT` | `PaymentDeclined`; explicit decline result | `PAYMENT_FAILED` | Record failure; do not record successful payment. |
| T5 | `PAYMENT_FAILED` | `RetryPayment`; within deadline and retry allowed | `PENDING_PAYMENT` | Continue processing same order using confirmed anti-duplication mechanism. |
| T6 | `PENDING_PAYMENT` or `PAYMENT_FAILED` | `CancelOrder`; cancellation still allowed | `CANCELLED` | Cancel order; release inventory hold. |
| T7 | `PENDING_PAYMENT` or `PAYMENT_FAILED` | `PaymentDeadlineReached` | `EXPIRED` | Expire order; release inventory hold. |
| T8 | `PENDING_PAYMENT` | `PaymentRequestTimeout`; outcome unknown | `PENDING_PAYMENT` | Keep order pending, flag for reference lookup; do not send duplicate transaction. |
| T9 | `PAID` | `DuplicatePaymentSucceeded`; same already-recorded reference | `PAID` | Do not create a second payment record. |

T2 covers only the case where the cart was valid during preparation but inventory changed before final confirmation. Initially invalid data does not belong to the `CART_READY` start point; model that with a separate start state or validation test. T8 may need its own state such as `PAYMENT_PENDING_RECONCILIATION` if the product defines one. In this example, `PENDING_PAYMENT` is kept along with a lookup flag or info. If actual states differ, model faithfully to the contract rather than forcing them into a generic state.

### 7.3. Illustrative State Diagram

~~~text
                 Valid SubmitOrder
    CART_READY --------------------------> PENDING_PAYMENT
        |                                       |
        | Invalid SubmitOrder                   | PaymentSucceeded
        |                                       v
        +----> CART_READY                     PAID [END]
                                                ^
                                                | Duplicate success
                                                | (no second recording)
                                                |
    PAYMENT_FAILED <---- PaymentDeclined ------+
          |                (from PENDING_PAYMENT)
          |
          | RetryPayment within deadline
          +-------------------------------> PENDING_PAYMENT
          |
          +---- CancelOrder -------------> CANCELLED [END]
          |
          +---- Expired -----------------> EXPIRED [END]

    PENDING_PAYMENT
          | CancelOrder still allowed
          +-------------------------------> CANCELLED [END]
          |
          | PaymentDeadlineReached
          +-------------------------------> EXPIRED [END]
          |
          | Timeout / unknown outcome
          +----> Query by payment reference
~~~

The diagram illustrates main paths within scope. T8 is depicted as a lookup behavior; if the system has a dedicated pending-reconciliation state, add the corresponding state and transitions.

### 7.4. Choosing Start Points for Each Test Objective

| Objective | Start Point | Rationale |
|---|---|---|
| Test entire checkout journey | `CART_READY` | Covers order creation and initial transitions. |
| Test successful payment callback | `PENDING_PAYMENT` | Focuses on handling success events and recording `PAID`. |
| Test retry after decline | `PAYMENT_FAILED` | Starts at the state allowing retries. |
| Test order cancellation while waiting | `PENDING_PAYMENT` | Verifies cancel guard and reservation release. |
| Test expiration | `PENDING_PAYMENT` or `PAYMENT_FAILED` | Verifies deadline event and `EXPIRED` state. |
| Test duplicate success callback | `PAID` | Verifies idempotency and no double charge recording. |

Preconfigured states must have reliable fixtures or data-preparation paths. If the path leading into `PAYMENT_FAILED` needs verification, run T1 then T4 instead of inserting the state via an uncontrolled admin action.

### 7.5. Choosing End Points for Each Objective

| Objective | Stopping Point | What to Verify |
|---|---|---|
| Successful payment | `PAID` | Order state correct; payment reference correct; only one record. |
| Declined payment | `PAYMENT_FAILED` | Decline recorded; no successful payment; retry/cancel still available if policy allows. |
| Order cancellation | `CANCELLED` | Order cancelled; inventory hold released; no payment recorded. |
| Expiration | `EXPIRED` | Order expired; cannot continue paying per rules; inventory hold released. |
| Duplicate callback | `PAID` | State unchanged and payment record count unchanged. |
| Unknown timeout | Pending-lookup state | Do not conclude success/failure prematurely; no duplicate transaction created. |

The stopping point for timeout is a waiting state, not a terminal state. A test case can stop there if the goal is checking initial reaction; a follow-up case can verify lookup outcome and subsequent paths.

## 8. Choosing Suitable Coverage Criteria

No single coverage criterion fits all models. Choose based on risk, complexity, and business objectives.

| Criterion | Requirement | Suitable When |
|---|---|---|
| State coverage | Visit every state in scope. | Verifying states are reachable and carry valid data. |
| Transition coverage | Execute every transition in scope. | Verifying each action, event, and guard. |
| Transition-pair coverage | Execute valid consecutive transition pairs. | Behavior depends on recent history or event ordering. |
| Bounded path coverage | Cover paths up to a defined length or loop bound. | Model has many paths or loops. |
| Guard coverage | Check true/false outcomes of conditions. | A transition has conditions or rejection branches. |
| Action / event coverage | Trigger each action or event type. | Verifying trigger sources and responses. |
| Invariant coverage | Check invariants at appropriate points. | Requirements enforce consistency, uniqueness, or data safety. |

### 8.1. State Coverage Does Not Replace Transition Coverage

If tests only traverse `CART_READY`, `PENDING_PAYMENT`, and `PAID`, those states have been visited. Yet T4, T5, T6, T7, T8, and T9 may still be untested. Thus, state coverage can pass while many vital behaviors remain uncovered.

### 8.2. Transition Coverage Does Not Guarantee All Action Sequences

A test suite might run each transition separately from its fixture without testing chaining two transitions. For example, testing T4 and T5 individually might not prove that after an order moves to `PAYMENT_FAILED`, the system actually permits a retry properly.

When behavior depends on sequence, add transition-pair or path coverage.

### 8.3. Path Coverage Needs Bounds

If a retry loop exists, paths can be infinite. Set bounds from requirements, such as testing one retry, the final allowed retry, and exceeding the limit. If no business limit exists yet, log an open question; do not treat a test bound as product policy.

### 8.4. Guard Coverage Must Test Both Sides

For the guard "within payment deadline," verify:

- Before deadline: retry or cancel allowed per rules.
- At deadline boundary: behavior follows confirmed time comparison operators.
- After deadline: retry or cancel handled per expiration policy.

Running only the true-guard case cannot prove the system handles a false guard properly.

### 8.5. Covering Invariants Across Paths

Some conditions must hold across multiple states, not only at the end point. For example:

- One payment reference does not create multiple successful records.
- `CANCELLED` or `EXPIRED` orders do not transition to `PAID` on a late callback if disallowed by rules.
- Reserved inventory does not exceed available capacity.
- An order belongs only to the right customer and confirmed cart.

Verifying invariants after relevant transitions catches defects that checking only the final state could miss.

## 9. Generating Paths from the Model into Test Cases

Once the model and coverage criteria are defined, pick paths meeting the goals. Each path should become an executable and repeatable test case.

### Step 1: List States and Transitions to Cover

Assign stable IDs to states and transitions. List states, guards, actions, events, outputs, and invariants.

### Step 2: Choose Start Points and Stopping Points

For each objective, define start state, setup conditions, and stopping point. If a path has multiple possible end points, pick one specific outcome per test case so expected results stay unambiguous.

### Step 3: Find Paths Satisfying Coverage Criteria

Paths can be found manually for small models or via an MBT tool. The tool needs the model, start points, end points, constraints, and coverage criteria.

### Step 4: Check Path Feasibility

Ensure each transition can occur given state, guards, and data. Do not merely connect arrows on a diagram; verify inputs and conditions at every step.

### Step 5: Translate Paths into Test Procedures

For each step, record action, data, triggering event, wait timing, and observable outcome. Determine how to simulate dependencies if needed.

### Step 6: Record Expected Results at Key Points

Do not record only the final result. For transitions with critical effects, verify response, intermediate state, records, events, and invariants.

### Step 7: Record Evidence and Cleanup

Save object IDs, correlation IDs, payment references, logs, and before/after states. After verification, clean up resources per test-run scope and evidence retention policy.

### Step 8: Reconcile Coverage After Execution

Distinguish transitions generated in tests, executed, passed, and blocked. A generated path that never ran does not count as executed. A transition that ran with a failing assertion still counts as executed for coverage, while recording the failure.

## 10. Examples of Turning Paths into Test Cases

### 10.1. Successful Payment Test Case

| Field | Content |
|---|---|
| Test case ID | TC-MBT-001 |
| Objective | Cover T1 and T3 from the natural start point. |
| Start point | `CART_READY`; valid cart; sufficient stock; no corresponding order yet. |
| Path | `CART_READY` → `PENDING_PAYMENT` → `PAID`. |
| Actions / events | `SubmitOrder`; then `PaymentSucceeded` with valid reference. |
| Expected result | Order created; final state `PAID`; payment recorded exactly once. |
| Evidence | Order ID, payment reference, order state, payment record count, inventory status. |
| Stopping point | `PAID` after data and invariant checks complete. |

### 10.2. Declined Payment Followed by Successful Retry Test Case

| Field | Content |
|---|---|
| Test case ID | TC-MBT-002 |
| Objective | Cover T1, T4, and T5, then verify T3. |
| Start point | `CART_READY`; valid cart and inventory. |
| Path | `CART_READY` → `PENDING_PAYMENT` → `PAYMENT_FAILED` → `PENDING_PAYMENT` → `PAID`. |
| Actions / events | `SubmitOrder`; `PaymentDeclined`; `RetryPayment`; `PaymentSucceeded`. |
| Expected result | First attempt records decline; retry uses same order and reference per rules; finally order is `PAID`; no duplicate charge recorded. |
| Evidence | Stable Order ID, payment references per attempt, state history, transaction count, logs. |
| Stopping point | `PAID` after verifying retry history. |

### 10.3. Cancellation While Pending Payment Test Case

| Field | Content |
|---|---|
| Test case ID | TC-MBT-003 |
| Objective | Cover T1 and T6. |
| Start point | `CART_READY` with valid data. |
| Path | `CART_READY` → `PENDING_PAYMENT` → `CANCELLED`. |
| Actions / events | `SubmitOrder`; `CancelOrder` before deadline and before successful payment. |
| Expected result | Order `CANCELLED`; no successful payment; inventory reservation released. |
| Evidence | Order ID, order state, payment state, inventory count, event history. |
| Stopping point | `CANCELLED` and related invariants verified. |

### 10.4. Duplicate Payment Callback Test Case

| Field | Content |
|---|---|
| Test case ID | TC-MBT-004 |
| Objective | Cover T3 and T9. |
| Start point | `PENDING_PAYMENT` with valid payment reference. |
| Path | `PENDING_PAYMENT` → `PAID` → `PAID`. |
| Actions / events | Send `PaymentSucceeded`; resend the same event with the same reference. |
| Expected result | Order stays `PAID`; successful payment record count does not increase; duplicate-event response matches contract. |
| Evidence | Payment reference, payment record count, callback history, order state. |
| Stopping point | After duplicate callback is processed and uniqueness invariant is verified. |

Example T9 shows that a transition can be a self-loop: source and target states are both `PAID`, yet the behavior still requires testing because the system must handle duplicate events safely.

## 11. Checking Model Quality and Completeness

Before generating test cases, review the model as a testable specification.

### 11.1. Checking Reachability

From valid start points, determine which states can be reached. Unreachable states must be explained: possibly a modeling error, an obsolete state, or a state created only by an out-of-scope system.

### 11.2. Checking States Without Exits

A state with no outgoing transitions may be a valid terminal state. If not terminal, it may be a dead end from a missing transition. Clarify the meaning of each state lacking an exit.

### 11.3. Checking Missing or Conflicting Transitions

For each state and relevant event, ask:

- Is there a required transition not yet modeled?
- Do two transitions apply simultaneously with conflicting results?
- Do guards cover all necessary values?
- Is there a false-guard case whose behavior is undefined?
- Are there late or duplicate events that need handling?

If the system allows priority-based transitions, document the priority order. If unclear, raise a clarification question.

### 11.4. Checking Loops and Bounds

Identify any loops that could repeat indefinitely, such as retries or data updates. The model must indicate continuation conditions, stopping conditions, and behavior at the limit. If the limit belongs to business policy, obtain it from an approved source.

### 11.5. Checking Invariants

Identify conditions that must always hold on every valid path. For example, no two successful payment transactions for the same payment reference; cancelled orders must not revert to pending; inventory counts must not go negative if disallowed by rules.

Invariants should be checked at transitions that could violate them, not only at the final state.

### 11.6. Checking Asynchronous Events and Timing

The model should represent events that can arrive late, arrive repeatedly, or fail to arrive within a deadline. For timeouts, distinguish "no response yet" from "known failure." For timers, identify timestamps and exact boundary rules.

## 12. Managing Start State, End State, and Test Data

Each test case should specify how to create the start state and handle data after execution. This is required for paths to be repeatable.

### 12.1. Setting Up the Start State

You can use:

- Supported data-preparation APIs.
- Test-environment fixtures or factories.
- A verified standard path.
- Dedicated test-admin tools.
- Snapshots or isolated environments if permitted by process.

Whichever method is used, record how the state is created and check invariants before execution. Do not edit production data directly or bypass controls merely to set up a convenient state.

### 12.2. Recovery Between Runs

If a test modifies state, the next run may no longer start from the defined start point. Specify fixture cleanup or reset after saving evidence.

For tests running in parallel, each run should use distinct identifiers for objects, payment references, and related data. Cleanup must affect only resources belonging to that test run.

### 12.3. Do Not Delete States Needed as Evidence

If the objective is verifying `CANCELLED` or `EXPIRED`, verify and capture evidence before cleaning up fixtures. Records can be kept in test environments or stored via an approved retention mechanism for investigation.

### 12.4. Handling Interrupted Tests

If a test stops midway, actual state may be unknown. Query the object by ID, determine the last transition that occurred, and inspect effects in dependent systems before retrying or cleaning up. Do not assume an aborted test means the last operation was never processed.

## 13. Tracing from Requirements to Covered Behavior

A model has value when each state, transition, and invariant is justified. Maintain a traceability chain:

**Requirement → Business rule → Model state/transition/guard → Coverage objective → Test path → Test case → Execution evidence / Defect**

Each item should have a stable identifier:

| Item | Example ID | Information to Store |
|---|---|---|
| Requirement | `REQ-PAY-01` | Source, version, and business criteria. |
| State | `ST-PENDING` | Meaning and existence conditions. |
| Transition | `TR-PAY-SUCCESS` | Source/target states, event, guard, and effects. |
| Invariant | `INV-PAY-UNIQUE` | Condition that must hold across relevant paths. |
| Coverage goal | `COV-TRANSITION` | Criterion and list of elements to cover. |
| Path | `PATH-RETRY-01` | Transition sequence and start/end points. |
| Test case | `TC-MBT-002` | Data, steps, expected results, and evidence. |
| Defect | `BUG-PAY-...` | Reproduction path and related model elements. |

When requirements change, determine which states, guards, transitions, end points, and paths are impacted. Changing from "retryable" to "non-retryable" can remove transition T5, change `PAYMENT_FAILED` into a terminal state, and invalidate old test cases.

## 14. Common Mistakes

- **Undefined start points:** tests start from unsourced data or invalid states. Record initial state, fixtures, and starting invariants.
- **Using one start point for every goal:** key transitions become hard to test or require traversing many unrelated steps. Use multiple valid start points where needed and document setup.
- **Starting from unreachable states:** paths may execute in tests without representing real behavior. Verify reachability or state-creation source.
- **Treating every stopping point as a terminal state:** intermediate states like `PAYMENT_FAILED` may allow further transitions. Distinguish test stopping points from model terminal states.
- **Stopping right after UI response:** asynchronous data and effects may still be pending. Use observable stopping conditions and bounded wait timeouts.
- **Unbounded loops:** generates infinite paths or non-terminating tests. Specify limits from requirements or explicitly labeled generation bounds.
- **Measuring only state coverage:** many transitions and guards remain untested. Add transition, transition-pair, or path coverage per risk.
- **Including infeasible transitions in the denominator:** distorts coverage percentages. Identify reachable elements and constraints before calculating.
- **Ignoring duplicate and late events:** state may be misrecorded or effects duplicated. Model duplicate callbacks, timeouts, and event ordering.
- **Not checking invariants:** final state looks right while related data broke at an intermediate step. Verify invariants after critical transitions.
- **Not tracing the model to requirements:** unclear why a state or transition exists. Attach IDs and sources to each element.
- **Overly detailed modeling:** state count explodes because every data value becomes its own state. Use parameters, guards, and partitioning when more appropriate.

## 15. Checklist Before Handing Off Model and Test Cases

Before handoff, confirm:

- Model scope and objectives are defined.
- Objects, actors, and dependent systems are described.
- Each state has clear behavioral meaning.
- Start points are valid states with repeatable setup methods.
- Every start point links to an appropriate test objective.
- End points are classified into success, rejection, cancellation, expiration, waiting, or handoff.
- Test-path stopping points are not confused with terminal states.
- Every transition has source state, action/event, guard, effect, and target state.
- Key guards are tested on both true and false sides.
- Unreachable states, dead ends, and infeasible transitions are explained.
- Loops have appropriate conditions and bounds.
- State, transition, transition-pair, or path coverage criteria are justified.
- Invariants and data effects are verified at relevant points.
- Asynchronous events, timeouts, duplicates, and late arrivals are considered.
- Paths become test cases with data, expected results, and evidence.
- Cleanup and reset guarantee independent runs.
- Every model element links to related requirements and test cases.
- Reports distinguish generated, executed, passed, failed, and blocked elements.

## 16. Practical Principles

Start by bounding scope and identifying the behaviors to verify. Describe settable start states, transitions with their conditions, and end points aligned with objectives. Distinguish terminal states from a test path's stopping point so continuable behaviors from intermediate states are not overlooked.

Next, select coverage criteria by risk: state coverage to check states, transition coverage to check transition behavior, transition-pair or path coverage when event ordering matters, and guard/invariant coverage to verify conditions and consistency. Every path must become a repeatable test case with evidence and traceability to requirements.
