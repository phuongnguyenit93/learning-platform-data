# State Models and Allowed or Forbidden Transitions

Many software features do not merely take an input and return an independent result. They maintain state and change state after each event or operation. An order can move through newly created, confirmed, shipping, delivered, or cancelled states. An account can be active, locked, or pending verification. A course registration can be pending, confirmed, rejected, or cancelled. The exact same operation may be valid in one state yet forbidden in another.

A **state model** describes the states an object or system can occupy and the events that transition it from one state to another. Based on the model, testers can identify valid paths, invalid transitions, conditions permitting transitions, accompanying effects, and states requiring verification.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on using state models to design test cases for both allowed and forbidden transitions.

After this lesson, learners can:

- Explain states, events, transitions, guards, actions, and initial/final states.
- Build state models from requirements, business rules, and object lifecycles.
- Distinguish state from data, UI labels, and event history.
- Identify allowed transitions, forbidden transitions, and boundary conditions.
- Design testable transition tables and state diagrams.
- Apply state coverage, transition coverage, transition-pair coverage, and transition-sequence testing.
- Test behavior upon invalid, repeated, late, or concurrent events.
- Verify invariants and side effects after every transition.
- Choose data, preconditions, and reset mechanisms so test cases remain reproducible.

## 1. What Are States and Transitions?

A **state** describes a meaningful condition of an object at a point in time. State determines which actions are allowed, which data is considered valid, and how the system must respond.

An **event** is something that occurs or a request sent to the system that can trigger a transition. Examples: user submits an order, payment is confirmed, staff approves a request, timer expires, or an external service sends a result.

A **state transition** is the change from the current state to a new state when an event is accepted and associated conditions are met.

Example with an order:

- Order is in **NEW** state.
- Event **confirm** is sent.
- If order info is valid and inventory can be reserved, the order transitions to **CONFIRMED**.
- The system records confirmation timestamp and reserves corresponding stock.

A transition can be written using the notation:

~~~text
Current state -- event [condition] / action --> next state

NEW -- confirm [orderValid && stockAvailable] / reserveStock --> CONFIRMED
~~~

Where:

- Current state identifies the starting point.
- Event indicates what triggers processing.
- Guard is the condition that must hold true for the transition to be allowed.
- Action is the effect performed when the transition succeeds.
- Next state is the resulting state after the transition.

A useful model captures elements meaningful to requirements. Not every system needs to model every internal variable. Include only states, events, and conditions that affect the behavior needing verification.

## 2. Why Are State Models Useful for Testing?

Testing screen by screen or API by API can miss bugs that only surface after a sequence of actions. An individual action might work properly on its own, yet prior state makes that action invalid.

For example, order cancellation might work when the order is **NEW**, yet the system might still allow cancellation after the order is delivered. Checking only the cancel button on one page can miss forbidden transitions in other states.

State models help:

- Enumerate valid states of an object.
- Identify allowed actions in each state.
- Spot disallowed transitions that could occur due to bugs.
- Design action sequences to test multi-step behavior.
- Identify boundary conditions, terminal states, and repeated events.
- Check side effects such as updating data, sending notifications, or releasing resources.
- Measure coverage by states and transitions rather than merely counting test cases.

Models are especially valuable for workflows, orders, payments, accounts, registrations, approvals, bookings, case processing, and asynchronous systems.

## 3. Components of a State Model

### 3.1. State Set

First, identify meaningful states. State names should describe the condition of the object, not merely a button or action.

Example course registration lifecycle:

| State | Meaning |
| --- | --- |
| **DRAFT** | Registration request created but not submitted yet. |
| **SUBMITTED** | Learner submitted request, awaiting review. |
| **CONFIRMED** | Registration confirmed and seat reserved. |
| **REJECTED** | Request denied. |
| **CANCELLED** | Registration cancelled per rules. |
| **COMPLETED** | Learner completed the course. |

Do not create a separate state for every notification or action unless it represents a distinct, meaningful condition. For instance, "reminder email sent" may be an event or history attribute rather than a registration state.

### 3.2. Initial and Final States

An **initial state** is the state where an object starts its lifecycle within the model's scope. A **final/terminal state** is a state where, by rule, the lifecycle or workflow has finished and no normal further transitions occur.

For instance, a request may start in **DRAFT**. **COMPLETED**, **CANCELLED**, or **REJECTED** may be terminal states of a specific workflow. However, do not assume every terminal state is immutable across every system. There may be approved reopen, appeal, or undo workflows. If those exist, they are distinct transitions that must be modeled.

### 3.3. Events

Events can originate from:

- A user performing an action.
- An internal component issuing a command.
- An external service returning a result.
- A scheduler or timer emitting an event.
- Another business event occurring.
- The system automatically detecting a condition.

Examples: **submit**, **approve**, **reject**, **cancel**, **paymentSucceeded**, **paymentFailed**, **timeout**. Events must be clearly named and not confused with states. **APPROVE** is an event or command; **APPROVED** is the state after acceptance.

### 3.4. Guards — Conditions Protecting Transitions

A guard is an expression or condition that must be true for a transition to occur. If the guard evaluates to false, the system must handle it per defined rules: reject, stay in current state, return an error, ask for more info, or route to another flow.

Examples:

- Confirm registration only when the account is active.
- Allow cancellation only before the course start time.
- Allow refund only when payment was captured and meets refund policy.
- Allow approval only when the approver is authorized and is not self-approving.

Guards must be tested on both sides: condition true so the transition succeeds, and condition false so the transition is blocked.

### 3.5. Actions — Effects Accompanying Transitions

An action is an effect executed when a transition occurs. Actions can update data, write history, reserve or release resources, send notifications, emit events, or call external systems.

For example, when registration moves from **SUBMITTED** to **CONFIRMED**:

- Persist confirmed state.
- Decrement remaining seats or create reservation.
- Record confirmation timestamp and actor.
- Emit registration-confirmed event.

Tests must verify both the new state and the actions. The state might update properly while the notification fails to send; or the notification might send even after the transaction rolled back. Both are bugs worth checking.

### 3.6. Invalid Events

An event may be unsupported in the current state. For example, **completeCourse** is invalid when registration is still in **DRAFT**. The model must indicate how the system handles this.

Depending on the contract, the system may:

- Reject with a clear business error.
- Return an appropriate status code or response.
- Keep the state unchanged with no side effects.
- Log the rejected attempt if policy requires auditing.
- Route to a defined exception flow.

Never assume every invalid event must make the application return HTTP 400 or throw an exception. Expected behavior must follow the system's requirements and contracts.

## 4. Building a State Model from Requirements

A good model starts from the test basis such as user stories, business rules, acceptance criteria, design docs, or workflow documentation. Do not invent states solely from labels currently shown in the UI.

### 4.1. Identify Objects with a Lifecycle

Ask:

- Which objects maintain state?
- Who or what can change state?
- Which states matter to the business?
- Where does the lifecycle start and end?
- Are there multiple object types with separate lifecycles?

For instance, order, payment, and shipment can be three distinct objects with separate state models. Do not collapse everything into a single status field if their lifecycles evolve independently.

### 4.2. Gather Events and Actions

From requirements, list possible events and their sources. Distinguish user-initiated events, system-generated events, and external-service events.

Example approval workflow:

- Creator submits request.
- Manager approves or rejects.
- Creator withdraws request.
- System auto-closes request upon expiration.

For each event, ask whether it is valid in all states or only specific states.

### 4.3. Identify Guards and Permissions

Current state alone does not dictate transitions. Roles, data, and time conditions can also matter.

For example, a request in **SUBMITTED** can be approved if:

- Actor holds the approver role.
- Request lies within the actor's approval scope.
- Approver is not the creator under separation-of-duties policy.
- Request has not expired or been withdrawn.

Describe guards independently so test cases can target individual conditions and important combinations.

### 4.4. Identify Actions and Postconditions

For each valid transition, record actions and postconditions:

- What is the new state?
- Which data changes?
- Which data must not change?
- Which resources are allocated or released?
- Which events or notifications are emitted?
- If an action fails mid-way, how does the system roll back or compensate?

### 4.5. Clarify Unresolved Cases

Common open questions:

- Can a rejected request be reopened?
- Can it be cancelled after confirmation?
- Does repeated cancellation return idempotent success or reject?
- Are late events applied?
- Can a user withdraw while an approver is reviewing?
- Does state transition automatically upon timeout?

Record undecided questions and confirm with business owners. Never pick behavior just because it seems technically "reasonable."

## 5. Representing Models with Diagrams and Transition Tables

Diagrams give a big-picture view of paths, while transition tables check every event and condition systematically. Both representations complement each other.

### 5.1. Simple State Diagram

Example course registration lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    SUBMITTED --> CONFIRMED: approve [eligible and seats available]
    SUBMITTED --> REJECTED: reject [policy not met]
    SUBMITTED --> CANCELLED: withdraw
    CONFIRMED --> CANCELLED: cancel [before deadline]
    CONFIRMED --> COMPLETED: complete
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
~~~

This is an illustrative model. In real systems, conditions like zero seats, deadlines, payments, or permissions can add transitions or branches. If **REJECTED** can be appealed or resubmitted, add paths per policy.

### 5.2. Transition Table

A transition table lists current state, event, guard, next state, and key actions. Example:

| Current state | Event | Guard | Next state | Key actions |
| --- | --- | --- | --- | --- |
| DRAFT | submit | Valid data | SUBMITTED | Record submission timestamp |
| SUBMITTED | approve | Eligible and seats available | CONFIRMED | Reserve seat, record approver, emit event |
| SUBMITTED | reject | Rejection grounds | REJECTED | Record reason and approver |
| SUBMITTED | withdraw | Creator allowed to withdraw | CANCELLED | Record withdrawal timestamp |
| CONFIRMED | cancel | Before deadline | CANCELLED | Release seat, record reason |
| CONFIRMED | complete | Course completed | COMPLETED | Record completion outcome |

Combinations absent from the table are not permitted by default. Treat them as invalid or unspecified until confirmed. In test design, verify both defined cells and high-risk forbidden cells.

### 5.3. Decision Table for Guards

A transition may depend on multiple conditions. Decision tables clarify combinations:

| Account active | Prerequisites met | Seats available | Result on submit |
| --- | --- | --- | --- |
| Yes | Yes | Yes | Proceed in workflow |
| Yes | Yes | No | Reject due to full class |
| Yes | No | Yes | Reject due to missing prerequisites |
| No | Yes | Yes | Reject due to inactive account |
| No | No | No | Reject; reason prioritized per business rules |

The table should express possible combinations and precedence when multiple conditions fail together. If the system returns multiple errors simultaneously, the expected result may be an error set rather than a single reason.

## 6. Allowed Transitions and Forbidden Transitions

This is the core of state-model test design. Testing must prove the system accepts valid transitions properly and prevents invalid transitions.

### 6.1. Verifying Allowed Transitions

For each valid transition, verify:

- Correct source state.
- Correct event.
- Guard satisfied.
- Correct target state.
- Actions executed accurately and completely.
- Invariants continue to hold.
- Output returned or displayed properly.

Example: registration in **SUBMITTED**, learner meets prerequisites, course has open seats, and approver is authorized. Upon receiving **approve**, state moves to **CONFIRMED**, one seat is reserved, approval history is recorded, and confirmation event is emitted per contract.

### 6.2. Verifying Forbidden Transitions

For each important forbidden transition, verify:

- System rejects or handles per rules.
- State does not move to the invalid target state.
- Data and resources are not improperly altered.
- No success notification or event is emitted.
- Rejection reason is appropriate without leaking sensitive data.
- Subsequent valid actions remain possible if policy permits.

Example: a request in **DRAFT** cannot receive **complete**. The system must reject it without recording completion, issuing certificates, or updating learning records.

### 6.3. Forbidden Transition Does Not Mean the System Should Crash

An invalid event is usually predictable input that must be handled safely. Unless required otherwise, the system should not crash, leave half-finished states, or cause partial side effects.

However, exact responses depend on the contract: returning a business error, no-op, returning an idempotent result, or logging a denied attempt. Tests must verify the agreed behavior rather than imposing one error code across all products.

### 6.4. Testing Repeated Events

An event may arrive multiple times due to double-clicking, client retries, or message broker redelivery. Determine whether the system guarantees idempotency.

Example: receiving two **cancel** events for the same registration:

- The first might move **CONFIRMED** to **CANCELLED**, and the second return already-cancelled without releasing an extra seat.
- Or the contract might specify the second is rejected because state already changed.

Either can be valid if specified. What is forbidden is releasing two seats or triggering duplicate unintended business side effects.

### 6.5. Testing Late or Out-of-Order Events

For example, **paymentSucceeded** arrives after an order was already cancelled. The system needs rules for rejecting, refunding, routing to exception handling, or triggering reconciliation. Order state must not revert unconditionally to **CONFIRMED**.

Tests should vary event orderings, record timestamps/sequence IDs, and verify final states against policy.

## 7. State-Based Test Design Techniques

There are multiple coverage levels for state models. Which to choose depends on complexity, risk, and cost.

### 7.1. State Coverage

Ensure every state is visited at least once during testing.

For example, the suite needs paths reaching **DRAFT**, **SUBMITTED**, **CONFIRMED**, **REJECTED**, **CANCELLED**, and **COMPLETED**.

State coverage helps detect unreachable states or UI screens for a state that was never tested. However, it does not guarantee every transition between states was tested.

### 7.2. Transition Coverage

Ensure every modeled transition executes at least once. This checks events, guards, and target states.

A state may be reachable via several distinct transitions. Achieving only state coverage can miss one of the incoming paths to that state. Transition coverage catches that gap.

### 7.3. Transition-Pair Coverage

Ensure important consecutive transition pairs are tested. A transition might work in isolation yet break the next transition due to prior state or side effects.

Examples:

- **SUBMITTED → CONFIRMED → CANCELLED**.
- **SUBMITTED → REJECTED**, followed by trying to resubmit.
- **CONFIRMED → COMPLETED**, followed by trying to cancel.

This level helps workflows with cross-step dependencies.

### 7.4. Transition-Sequence Coverage

Test longer sequences involving multiple events and states. Covering all sequences is not always possible because paths can grow exponentially or contain loops. Teams must bound length, prioritize high-risk chains, and define stopping criteria.

Example sequence:

~~~text
DRAFT -> SUBMITTED -> CONFIRMED -> CANCELLED
~~~

Another sequence:

~~~text
DRAFT -> SUBMITTED -> REJECTED
~~~

After the second sequence, try sending **complete** or **cancel** to verify behavior forbidden by the model.

### 7.5. Invalid-Transition Coverage

Choose meaningful forbidden events and verify the system rejects them safely. You do not have to try every wrong event in every state if combinations explode; prioritize by risk.

Examples:

- **DRAFT → complete** is forbidden.
- **REJECTED → complete** is forbidden.
- **CANCELLED → CONFIRMED** is forbidden if no reopen workflow exists.
- **COMPLETED → cancel** is forbidden if policy disallows cancelling after completion.

### 7.6. Comparing Coverage Levels

| Coverage level | Requirement | Limitation |
| --- | --- | --- |
| State coverage | Each state visited. | Can miss transitions. |
| Transition coverage | Each modeled transition executed. | Does not cover all pairs or sequences. |
| Transition-pair coverage | Selected consecutive pairs tested. | Longer sequences may still be missed. |
| Transition-sequence coverage | Sequences tested up to selected length/scope. | Impractical to demand all infinite paths. |
| Invalid-transition coverage | Important forbidden events tested. | Must prioritize by risk rather than trying arbitrary combinations. |

Exact names and definitions vary across methodologies and tools. Reports should state the actual coverage criterion used rather than quoting an undefined percentage.

## 8. Designing Test Cases for State Transitions

A state-based test case needs initial state, event, guard, expected state, and actions to check.

### 8.1. Test Case Structure

| Component | Question |
| --- | --- |
| Object & initial state | Which object is under test and what state is it in? |
| Event | Which event or action is sent? |
| Guard | Which conditions hold true/false at submission time? |
| Expected state | Does state change? If so, to what? |
| Expected actions | What data, resources, notifications, or history change? |
| Invariants | Which rules must continue to hold? |
| Evidence | Which response, database, log, event, or UI should be observed? |
| Cleanup | How to restore state without losing evidence? |

### 8.2. Example: Allowed Transition

**ID:** ST-ENR-001  
**Objective:** verify an eligible request can be approved.

**Preconditions:**

- Request is in **SUBMITTED**.
- Learner is active and meets prerequisites.
- Course has open seats.
- Approver has permission and does not violate separation of duties.

**Action:** approver sends **approve** event.

**Expected result:**

- State transitions to **CONFIRMED**.
- One seat is reserved exactly once.
- Approver and timestamp are written to history.
- Confirmation event is emitted per contract.
- No duplicate registration is created.

### 8.3. Example: Forbidden Transition

**ID:** ST-ENR-002  
**Objective:** disallow completing an unconfirmed request.

**Preconditions:**

- Request is in **DRAFT**.
- No confirmation record or reservation exists.

**Action:** send **complete** event.

**Expected result:**

- System rejects per contract.
- State remains **DRAFT**.
- No completion outcome created.
- No completion event emitted.
- Seat count and related data remain unchanged.

### 8.4. Example: Unsatisfied Guard

**ID:** ST-ENR-003  
**Objective:** do not approve when course has no seats left.

**Preconditions:** request **SUBMITTED**, learner meets prerequisites, course has 0 seats left.

**Action:** send **approve**.

**Expected result:** request does not move to **CONFIRMED**; system returns result per full-class policy; no reservation created; no confirmation event emitted.

### 8.5. Example: Repeated Event

**ID:** ST-ENR-004  
**Objective:** handle repeated **cancel** event without releasing two seats.

**Preconditions:** registration in **CONFIRMED**, holding one seat.

**Action:** send **cancel** twice with the same logical operation identifier.

**Expected result:** final state is **CANCELLED**; seat released exactly once; history and responses match the idempotency contract.

## 9. Testing Action Sequences and State Paths

Some defects appear only after a sequence of events. Therefore, tests must verify meaningful paths as well as individual transitions.

### 9.1. Selecting Representative Paths

Paths should cover:

- Common happy path.
- Rejection or exception branches.
- Terminal states.
- Transitions with important actions.
- Repeated or reversible transitions.
- Chains involving permissions and deadlines.

Example approval request paths:

~~~text
Path A: DRAFT -> SUBMITTED -> CONFIRMED -> COMPLETED
Path B: DRAFT -> SUBMITTED -> REJECTED
Path C: DRAFT -> SUBMITTED -> CANCELLED
Path D: DRAFT -> SUBMITTED -> CONFIRMED -> CANCELLED
~~~

After each path, check final state, actions, history, and invariants.

### 9.2. Testing Reverted or Reopened Transitions

Some systems allow backward or reopen transitions. For example, a returned request may move from **SUBMITTED** to **NEEDS_INFO**, after which the creator edits and resubmits.

Do not assume this is a simple reverse transition. Determine:

- Who can request additional info?
- Which data can be edited?
- How is prior approval history preserved?
- Are deadlines recalculated?
- Are old actions duplicated upon resubmission?

### 9.3. Testing Loops

Loops can appear in workflows, such as requests returned multiple times for more info. Tests should bound iteration counts, verify termination conditions, and ensure no infinite loops or duplicated side effects occur.

### 9.4. Checking Unreachable Paths

An unreachable state may be dead state or indicate a missing event/guard. Review the model to check:

- Does every state have a valid incoming path?
- Can any state be reached only via an impossible sequence?
- Is any transition never executable due to contradictory guards?
- Is there a terminal state that still has an event changing it?

Such findings improve both requirements and design, not just test cases.

## 10. Verifying Actions and Invariants After Transitions

Confirming a state label changed is not enough. Each transition can carry multiple effects and invariants to preserve.

### 10.1. Verifying Side Effects

For example, when an order transitions to **CONFIRMED**:

- Inventory is reserved or decremented per design.
- Payment transaction is linked properly.
- State history captures actor and timestamp.
- Confirmation event is emitted once in terms of business effect.
- Notifications are sent per policy.

If an action fails, determine whether the system rolls back everything, uses transactions, outbox, saga, or compensation. Tests must reflect the confirmed design.

### 10.2. Invariants to Check

Common invariants after every transition:

- No two mutually exclusive states hold true at once.
- Confirmed registrations never exceed capacity.
- Cancelled orders do not keep holding inventory if policy requires release.
- One logical operation never causes duplicate side effects when resent.
- Terminal states never revert to active states without an allowed transition.
- Every critical transition has an audit record as required.

### 10.3. Verifying Atomicity and Recovery

When a transition comprises multiple actions, mid-way failure can create inconsistent states. For instance, an order moves to **PAID** while payment recording fails; or registration state turns **CANCELLED** while the seat is never released.

Inject controlled faults at critical points and verify:

- Final state matches policy.
- Actions completed or were compensated.
- No unexplainable side effects remain.
- Safe retry or reconciliation routing is possible.
- Logs and history suffice for investigation.

## 11. Permissions, Timing, and Concurrency in State Models

Current state is not the only factor governing transitions. Transitions can depend on the actor, time, or concurrent events.

### 11.1. Actor Permissions

Two users viewing the same object in the same state can have different rights. For example, the creator can withdraw when **SUBMITTED**, the approver can approve or reject, while unrelated users cannot change anything.

Tests should combine:

- Current state.
- Event.
- Role and permission scope.
- Object ownership.
- Business guards.

Try both authorized transitions and transitions forbidden due to missing permissions. Test both API and UI if the two surfaces can behave differently.

### 11.2. Time Conditions

A transition may be allowed only within a time window. For example, cancel registration before deadline; approve before expiration; auto-transition to **EXPIRED** when time runs out.

Test:

- Just before deadline.
- Exact boundary instant.
- Just after deadline.
- Timezone and clock source.
- Late or duplicated timeout events.

Expected results must rest on the exact time-interval definition, such as endpoint inclusivity.

### 11.3. Near-Simultaneous Events

For example, a user cancels an order while the system receives payment confirmation. Both events race to update the same state.

The team must clarify:

- Which ordering does the system treat as valid?
- Are versioning, optimistic locking, or transactions used?
- If one event wins, is the other rejected or handled via compensation?
- Are final state and actions consistent?

Tests should introduce controlled concurrency and record timestamps, versions, and traces. Do not assume execution order from client send timestamps.

## 12. Hierarchical and Parallel State Models

Complex systems can have sub-states or parallel state regions. Representing every combination as flat states causes state explosion.

### 12.1. Hierarchical States

For example, an order has parent state **ACTIVE** containing sub-states:

- **UNPAID**.
- **PAID**.
- **FULFILLING**.

Later the order moves to **CLOSED**. Hierarchical models allow grouping shared rules across **ACTIVE** sub-states while describing internal transitions in detail.

### 12.2. Parallel State Regions

An order can concurrently hold payment state and fulfillment state:

- Payment: **PENDING**, **PAID**, **REFUNDED**.
- Fulfillment: **NOT_READY**, **PACKING**, **SHIPPED**, **DELIVERED**.

Do not flatten every pair into a long list like **PAID_PACKING**, **PAID_SHIPPED**, **REFUNDED_DELIVERED** if the two lifecycles are independent. Instead, model each region separately and define invariants linking them—for instance, shipping starts only after payment confirmation unless policy permits advance shipping.

### 12.3. Avoiding Over-Modeling

State models serve testing; they do not need to simulate every internal detail. If a state does not affect behavior, permissions, data, or risks under test, omit it. Conversely, never merge two states that have different transition rules just to shorten a diagram.

## 13. Automating State Transition Tests

State models can be turned into automated tests by defining states, events, guards, and expected actions. Test runners can generate paths, dispatch events, and verify states after every step.

### 13.1. State Transition Test Pseudocode

~~~python
def test_approval_transition(model, system):
    request = system.create_request(state="SUBMITTED")
    model.state = "SUBMITTED"

    result = system.send_event(request.id, "approve", actor="authorized_approver")
    model.apply("approve", guard=True)

    assert result.accepted is True
    assert system.get_state(request.id) == model.state
    assert system.reserved_capacity(request.course_id) == 1
    assert system.has_approval_audit(request.id)
~~~

This is illustrative pseudocode. The reference model must stay independent enough from production logic to avoid repeating the same bug. Real tests also need data setup, cleanup, side-effect checks, and asynchronous state handling.

### 13.2. Generating Event Sequences

Sequences can be generated such as:

~~~text
submit -> approve -> cancel
submit -> reject -> complete
submit -> withdraw -> approve
submit -> approve -> approve
~~~

The third sequence tests `approve` arriving after withdrawal. The fourth tests repeated `approve`. Each step needs defined guards, outcomes, and invariants.

Do not generate arbitrary event sequences if most are meaningless. Use the model to produce valid chains plus targeted invalid chains, then verify the system handles them properly.

### 13.3. Using a Model as Oracle

Models can predict expected state after each event. However, the model must come from confirmed requirements and be independently reviewed. If the model copies implementation code, both can share the same defect.

For external actions like sending emails or payments, the model may verify only that the event was emitted or transaction recorded per contract; it need not hit real external providers on every run.

### 13.4. Shrinking Failing Sequences

If a long sequence triggers an invalid transition, reduce the event list to find the minimal sequence. For example, a 20-step chain might shrink to **submit → cancel → approve** while still causing a cancelled request to become confirmed. Minimal sequences produce readable regression tests.

## 14. Evaluating Coverage and Risk of the Model

Not every state and transition carries equal weight. A bug in payment or authorization states can be far more severe than one in a minor display state.

### 14.1. State and Transition Coverage

You can report:

- Number of states in the model and number reached.
- Number of valid transitions and number tested.
- Number of high-risk forbidden transitions tested.
- Transition pairs or sequences covered.
- Guards tested on both true and false branches.
- Actions and invariants backed by evidence.

For example, if a model has 6 states and 8 valid transitions, a report might state 6/6 states reached, 7/8 valid transitions tested, and 5 high-risk forbidden transitions tested. Explicitly list what is missing and why.

### 14.2. Prioritizing by Risk

Prioritize transitions involving:

- Money, payments, refunds, and transactions.
- Access permissions and personal data.
- Allocation or release of limited resources.
- Irreversible or hard-to-recover states.
- Asynchronous events, retries, and duplicate handling.
- Deadlines, expirations, and automatic transitions.
- Multiple actors or concurrent operations.

A compact model that deeply tests high-risk transitions is more valuable than visiting every trivial state without verifying actions.

### 14.3. Documenting Limitations

If a transition could not be tested because an environment or dependency was unavailable, document it explicitly. If an action was stubbed, the report must note that real integration remains unverified. Never claim full model coverage solely from the count of visited states.

## 15. Common Mistakes

- **Confusing events with states:** naming a state **APPROVE** instead of **APPROVED** or failing to separate actions from resulting conditions.
- **Ignoring guards:** checking source and target states without testing the enabling conditions.
- **Testing only valid paths:** neglecting forbidden events or events arriving in wrong states.
- **Checking only final state:** ignoring actions, history, and side effects between steps.
- **Merging objects with separate lifecycles:** making the model hard to read and masking independent states.
- **Omitting terminal states:** allowing invalid operations after workflow completion.
- **Not testing repeated events:** causing duplicate transactions, notifications, or resource releases.
- **Ignoring late events:** letting state regress or overwrite unexpectedly.
- **Omitting concurrency testing:** missing race conditions between two transitions.
- **Over-detailed models:** inflating state counts without clarifying behavior needing verification.
- **Ungrounded models:** inferring rules not confirmed by the business.
- **Measuring only state coverage:** visiting every state while missing critical transitions or guards.

## 16. State-Model Test Design Checklist

### Model

- [ ] Stateful objects and lifecycles are clearly identified.
- [ ] State set is meaningful and non-redundant.
- [ ] Initial and terminal states are defined.
- [ ] Events, guards, and actions are clearly specified.
- [ ] Allowed and forbidden transitions are grounded in requirements.
- [ ] Hierarchical or parallel states are modeled when needed.

### Test Design

- [ ] Tests cover allowed transitions with satisfied guards.
- [ ] Tests cover forbidden transitions and unsatisfied guards.
- [ ] Tests cover repeated, late, or out-of-order events.
- [ ] Tests cover important transition chains and terminal states.
- [ ] Tests cover permissions, timing, and concurrency where relevant.
- [ ] Post-transition actions, side effects, and invariants are verified.
- [ ] State coverage and transition coverage are evaluated by risk.

### Execution and Evidence

- [ ] Preconditions and initial states are reproducible.
- [ ] Each test has clear expected results and oracles.
- [ ] State after every critical step is observed.
- [ ] History, logs, events, and persisted data are saved when needed.
- [ ] Cleanup does not destroy failure evidence.
- [ ] Reference models are independent and reviewed.
- [ ] Untested transitions and residual risks are reported.

## Conclusion

State models describe valid conditions of an object and the events that transition it. When designing tests, identify states, events, guards, actions, initial/terminal states, and forbidden transitions. Verification must not stop at target states; it must check data, history, side effects, and invariants. State coverage, transition coverage, and sequence testing assess scope at multiple levels, while repeated, late, out-of-order, unauthorized, or concurrent events expose hard-to-spot bugs. A grounded, risk-prioritized model turns business lifecycles into clear, reproducible, evidence-backed test cases.
