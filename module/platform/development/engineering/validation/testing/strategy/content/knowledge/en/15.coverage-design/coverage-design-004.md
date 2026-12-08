# Coverage Design: Choosing Decision Tables or State Models for Business Rules

## 1. Why Choose the Right Way to Model Rules?

Business rules are rarely a single isolated condition. Outcomes can depend on multiple factors such as user role, transaction type, timing, balance, current state, permissions, and processing history. Writing only a few convenient example test cases makes it easy to miss condition combinations or invalid state transitions.

Two useful techniques for clarifying and designing coverage are the **decision table** and the **state model/state machine**:

- A decision table describes how combinations of input conditions select a business action or outcome.
- A state model describes an object's lifecycle, events that can change its state, and conditions required for transitions.

In **VALIDATION_TESTING_STRATEGY**, choosing the right technique helps teams turn rules into structured test suites, uncover missing or conflicting cases, and clearly explain which behaviors are covered.

Do not pick a technique out of habit or because of existing tools. Look at what drives the rule's outcome:

- If the main question is "given this combination of conditions, what must the system do?", a decision table is usually appropriate.
- If the main question is "what state is the object in, and which events are allowed to move it to another state?", a state model is usually appropriate.
- If the business logic has both multi-condition decisions and a multi-step lifecycle, use both and link them together.

## 2. What Is a Decision Table?

A decision table presents conditions, combinations of condition values, and corresponding actions. Each rule column represents a case or group of cases where the outcome must be consistent.

A basic table includes:

| Component | Content |
| --- | --- |
| Conditions | Factors influencing the decision, e.g., role, deadline, balance, or state |
| Condition values | Possible values or domains, e.g., Yes/No, True/False, within deadline/overdue |
| Rules | Each column or row defines one combination of conditions to handle |
| Actions | Business outcomes to execute or reject |
| Notes/priority | Rule explanations, precedence, or requirement source when needed |

In the common layout, conditions and actions occupy rows, while each column is a rule. Some teams orient tables by row, where each row is a rule; either works as long as the structure is consistent and traceable.

### 2.1. When to Use a Decision Table?

Decision tables work well when:

- Outcomes depend on multiple combined conditions.
- Rules govern fees, discounts, limits, permissions, classification, or approvals.
- Multiple condition combinations lead to the same action.
- Undefined combinations or conflicting rules need to be spotted.
- Business stakeholders need to review logic visually.
- The team needs to generate test cases covering identified rules.

For example, an appointment cancellation fee depends on remaining time before the appointment, payment status, and appointment state. This is a decision driven by combined conditions; a decision table clarifies which cases allow cancellation, which trigger refunds, and which must be rejected.

### 2.2. Defining Conditions at the Right Granularity

Conditions should be semantically independent and specific enough to distinguish outcomes. Avoid bundling multiple concepts into a vague condition like "valid customer." Break it into verifiable factors:

- Is the account active?
- Does the user have permission to perform the action?
- Does the transaction belong to the customer's scope?
- Is required data complete?

Not every mathematical combination is valid in business terms. For example, a cancelled appointment cannot simultaneously be pending confirmation. Identify impossible combinations and document why, rather than silently ignoring them.

### 2.3. Using "Don't Care" Values with Discipline

The symbol "–" or "don't care" can be used when a condition's value does not affect the action in that rule.

For instance, if an appointment is already cancelled, the system does not process another cancellation request; payment status and remaining time do not alter the outcome. Thus, those two conditions can be marked "–" in the rule where the appointment is no longer active.

Only use don't care when justified by business rules. Do not use it to skip an unclarified condition.

## 3. Process for Building a Decision Table

### 3.1. Step 1 — Identify the Decision to Test

Write down the exact question the system must answer. Example:

> When a user requests to cancel an appointment, does the system allow cancellation and which refund action must it perform?

The table's scope should focus on one specific decision. Trying to model booking, payment, notifications, and reconciliation in one table causes conditions to grow rapidly and hurts readability.

### 3.2. Step 2 — List Conditions and Value Domains

For the appointment cancellation decision, conditions might be:

- Is the appointment still active or already ended/cancelled?
- Does the request time fall within the allowed cancellation window?
- Has payment been recorded?

Conditions must rely on rules confirmed by the business owner. If cancellation policies vary by service type, customer tier, or booking channel, include that factor in the table or split tables by scope.

### 3.3. Step 3 — List Rules and Actions

The example below uses an illustrative policy:

- Only active appointments can be cancelled.
- An appointment is cancelled if the request arrives before or at the cancellation cutoff.
- If already paid, the system initiates a full refund.
- If unpaid, the system cancels the appointment without creating a refund.
- If past the cutoff, the request is rejected.
- Duplicate requests on an already cancelled appointment produce no second side effect.

| Condition / Rule | R1 | R2 | R3 | R4 | R5 |
| --- |:---:|:---:|:---:|:---:|:---:|
| Appointment still active? | No | Yes | Yes | Yes | Yes |
| Within allowed cancellation window? | – | Yes | Yes | No | No |
| Already paid? | – | Yes | No | Yes | No |
| **Actions** | | | | | |
| Accept cancellation request | No | Yes | Yes | No | No |
| Transition appointment to cancelled | Unchanged | Yes | Yes | Unchanged | Unchanged |
| Initiate refund | No | Yes | No | No | No |
| Keep current state | Yes | No | No | Yes | Yes |

R1 represents an inactive appointment; remaining conditions do not alter the outcome. R2 and R3 distinguish refund actions. R4 and R5 represent overdue requests being rejected regardless of payment status.

This is an illustrative example, not a default cancellation policy. In a real product, confirm cutoffs, time zones, refund amounts, cancellation fees, in-progress states, and exceptions with the business owner.

### 3.4. Step 4 — Check Completeness and Consistency

After building the table, verify:

- Have critical conditions been included?
- Do value domains cover valid and boundary cases?
- Does every valid combination have a handling rule?
- Do any two rules match the same input yet specify conflicting actions?
- Is any action left undefined for a case that requires handling?
- Are impossible combinations explicitly noted?
- What is the default rule when no condition matches?

With multi-valued conditions, theoretical combinations grow by the product of each condition's values. You do not need a column for every combination if you can prove certain conditions have no effect or share the same action per business rules. Any reduction must preserve meaning and remain explainable.

### 3.5. Step 5 — Convert Rules into Tests

A basic approach is creating at least one test case per feasible rule. For each case, specify:

1. Initial data and state.
2. Values for each condition.
3. Action triggering the decision.
4. Expected result.
5. Evidence and oracle used for verification.

For threshold-based rules, add near-boundary tests. For instance, if cancellation is permitted up to exactly 24 hours before the appointment, test 24 hours + one small time unit, exact 24 hours, and 24 hours - one small time unit according to supported system precision.

## 4. Coverage Levels for Decision Tables

No single coverage level fits every table. Choose levels based on risk and number of conditions.

| Coverage level | Meaning | When appropriate |
| --- | --- | --- |
| Rule coverage | Each rule has at least one test case | Small tables, critical rules, and identified combinations |
| Condition coverage | Each condition takes each relevant value at least once | Need to confirm every condition factor is handled |
| Condition combination coverage | Combinations of condition values are tested per chosen level | Rules with interactions across multiple conditions |
| Boundary coverage | Near-threshold and at-threshold values are tested | Fees, durations, limits, quantities, or scores |
| Invalid combination coverage | Invalid or conflicting combinations are tested to ensure safe handling | Inputs can be tampered with or data may be inconsistent |

Rule coverage does not guarantee condition coverage. For example, a rule using "user has permission" might be tested in the permitted branch without testing the unauthorized case.

Condition coverage also does not guarantee every condition combination was tried. For high risk, consider combinatorial, pairwise, or stronger coverage techniques. If safety standards or regulations mandate a specific level, comply with that requirement.

### 4.1. Controlling Combination Volume

When conditions are numerous, combinations multiply quickly. You can reduce the test set by:

- Grouping conditions with the same action when differing values do not alter the decision.
- Using don't care when a condition genuinely has no impact.
- Splitting large tables into smaller decisions with clear boundaries.
- Using pairwise or combinatorial testing for multi-factor interactions where appropriate.
- Prioritizing combinations with high risk, defect history, or major impact.

Do not omit combinations capable of severe consequences just because they are rare. Record clear reasons when excluding a combination from testing scope.

## 5. What Is a State Model?

A state model describes the lifecycle of an object or process. It defines:

- **State:** the object's current status, e.g., DRAFT, PENDING, CONFIRMED, CANCELLED.
- **Event:** something that occurs and can trigger a state transition, e.g., Submit, PaymentSucceeded, Expire, or Cancel.
- **Guard:** a condition that must be true for a transition to be permitted.
- **Transition:** change from the current state to the next state.
- **Action:** side effect executed when a transition occurs, e.g., recording a timestamp, emitting an event, or creating a refund request.

A useful state machine must clearly separate current state from incoming events. The same event can produce different outcomes depending on state and guards.

### 5.1. When to Use a State Model?

State models fit well when:

- An object has a lifecycle spanning multiple stages.
- Permitted actions depend on current state.
- Valid and invalid state transitions need verification.
- Events can arrive late, duplicated, or out of order.
- Terminal states, timeouts, retries, or recovery need testing.
- A defect could trap an object or move it into an irreversible state.

Common examples: orders, payment transactions, approval requests, accounts, service subscriptions, support tickets, and appointments.

### 5.2. Defining Meaningful States

States should describe differences that affect behavior. If two values do not change actions, permissions, or business outcomes, they may not need to be separate states.

For example, an order might have:

- CREATED: created but not yet sent for processing.
- PAYMENT_PENDING: awaiting payment result.
- CONFIRMED: confirmed.
- CANCELLED: cancelled.
- EXPIRED: expired without completion.

Avoid creating excessive states merely to reflect internal technical steps. Conversely, do not merge two states if they have distinct permissions, data impacts, or subsequent actions.

### 5.3. Defining Events and Guards

Events need clear names and meanings. Examples:

- SubmitOrder: user submits order.
- PaymentSucceeded: provider confirms successful payment.
- PaymentFailed: provider confirms final failure.
- PaymentTimedOut: synchronous response wait time elapsed.
- CancelRequested: user requests cancellation.
- ExpirationReached: resource hold period ends.

Guards define when an event is accepted. For example, CancelRequested is only valid when the order is CONFIRMED and the request time is still within the cancellation window.

Do not conflate timeout with final failure unless the system has evidence that the transaction failed. A timeout may simply mean no response arrived within the deadline.

## 6. Process for Building a State Model

### 6.1. Step 1 — Select Object and Lifecycle Boundaries

Identify which object's state requires management: order, appointment, payment, or refund request. Do not mix multiple independent lifecycles into one state machine if they have different rules and owners.

For instance, booking status and refund status may relate yet not belong in the same state variable. A booking could be cancelled while a refund request remains pending.

### 6.2. Step 2 — List States and Terminal States

For each state, record:

- Business meaning.
- Entry conditions.
- Permitted actions.
- Prohibited actions.
- Exit conditions.
- Whether return/re-entry is possible.

A terminal state is a state from which the current lifecycle has no further normal business transitions. If a reopen or recovery workflow exists, clearly describe the permitting event and authority.

### 6.3. Step 3 — List Events and Transitions

Each transition must identify source state, event, guard, target state, and accompanying action.

| Current state | Event | Guard | Next state | Action |
| --- | --- | --- | --- | --- |
| CREATED | SubmitOrder | Valid data and resource available | PAYMENT_PENDING | Create payment request |
| PAYMENT_PENDING | PaymentSucceeded | Transaction ID matches and confirmation valid | CONFIRMED | Record transaction and confirm order |
| PAYMENT_PENDING | PaymentFailed | Provider confirms final failure | CANCELLED | Release resources per rules |
| PAYMENT_PENDING | ExpirationReached | Time limit expired with no success confirmation | EXPIRED | Close request and release reservation |
| CONFIRMED | CancelRequested | Within cancellation window and user authorized | CANCELLED | Initiate refund flow if needed |
| CANCELLED | CancelRequested | Order already cancelled | CANCELLED | Return idempotent response, no duplicate side effects |
| EXPIRED | PaymentSucceeded | No recovery flow allowed | EXPIRED or defined exception state | Route to reconciliation; do not auto-confirm order |

This table is only an illustrative model. Specific states and actions must be verified against product policy, especially for late callbacks arriving after expiration.

### 6.4. Step 4 — Check Completeness and Consistency

Check that:

- Every meaningful state is defined.
- Every critical event has an outcome in each relevant state.
- There are no impossible or unowned transitions.
- Guards do not conflict with business rules.
- Terminal states are clearly defined.
- Timeouts, retries, duplicate events, and out-of-order events are handled.
- Actions with side effects have idempotency or duplication controls.
- No path leaves an object stuck indefinitely without alerts or handling procedures.

### 6.5. Step 5 — Convert Transitions into Test Cases

For each important transition, create a test case consisting of:

1. Putting the object into the source state.
2. Sending the corresponding event.
3. Setting the guard to true or false.
4. Checking the target state.
5. Checking actions and side effects.
6. Checking duplicate or invalid events if applicable.

Besides valid transitions, test rejected transitions. For example, a CANCELLED order must not revert to CONFIRMED simply because an old payment callback arrives late, unless the business has a defined recovery procedure.

## 7. Coverage Levels for State Models

| Coverage level | Meaning | Limitations |
| --- | --- | --- |
| State coverage | Each state is visited at least once | Does not prove transitions were tested |
| Transition coverage | Each transition is executed at least once | Does not necessarily cover multi-step sequences |
| Transition-pair coverage | Each valid consecutive pair of transitions is tested | May miss defects appearing only in longer sequences |
| Transition-path coverage | Tests paths across multiple states within chosen scope | Path count can grow huge or infinite if loops exist |
| Invalid-transition coverage | Tests disallowed events in current state | Must specify responses and side effects to prevent |

State coverage alone is usually too weak. A test can visit every state yet fail to check important transitions or wrong guards. For high risk, prioritize transition coverage and invalid-transition testing.

### 7.1. Testing Guards on Both Sides

For each guard, include cases where the condition is true and false. If a guard depends on a threshold, test:

- Immediately below the threshold.
- Exactly at the threshold.
- Immediately above the threshold.

For instance, if appointments can be cancelled up to 24 hours before the appointment time, specify exact time zone, time precision, and handling at exactly 24 hours. Do not let different environments interpret thresholds differently.

### 7.2. Event Sequence Testing

Some defects only surface when events arrive in unexpected orders:

- PaymentSucceeded arrives after ExpirationReached.
- CancelRequested arrives twice.
- PaymentFailed arrives after PaymentSucceeded.
- Event reprocessed after worker restart.
- Callback arrives before consumer saves initial state.

Determine which orders are valid, which can occur in practice, and how the system must respond. For duplicate events, test idempotency and ensure side effects do not execute multiple times against policy.

## 8. When to Use a Decision Table vs. a State Model?

| Criterion | Decision table | State model |
| --- | --- | --- |
| Focus | Condition combinations leading to actions | Object lifecycle and transitions |
| Primary question | "Given these conditions, what is the decision?" | "In this state, which events are allowed and where do they lead?" |
| Input data | Condition values at decision time | Current state, event, and guard |
| Output | Action, outcome, fee, permission, or decision | Next state and transition action |
| Common defects caught | Missing combinations, conflicting rules, unexamined conditions | Wrong state transitions, unreachable states, duplicate or out-of-order events |
| Well suited for | Approvals, fee calculation, classification, permission rules | Orders, transactions, appointments, requests, and multi-step workflows |

### 8.1. Using Both When Business Logic Has Both Decisions and Lifecycles

Appointment cancellation example:

- The state model determines whether the appointment is currently active and whether a cancel event is allowed at this stage.
- The decision table determines whether cancellation is accepted based on deadline, payment status, and service type; if accepted, what refund amount or cancellation fee applies.

The processing flow can be:

1. Read the appointment's current state.
2. Check whether the cancel event is valid per the state model.
3. If valid, evaluate conditions using the decision table.
4. Execute actions and transition state.
5. Verify final state and side effects.

~~~mermaid
flowchart TD
    START["Receive cancel request"] --> STATE["Read appointment state"]
    STATE --> VALID{"Does state allow<br/>handling cancellation?"}
    VALID -->|"No"| REJECT["Reject or return idempotent result"]
    VALID -->|"Yes"| TABLE["Evaluate decision table"]
    TABLE --> ALLOW{"Do rules allow cancellation?"}
    ALLOW -->|"No"| KEEP["Keep current state"]
    ALLOW -->|"Yes"| ACTION["Execute cancellation and related actions"]
    ACTION --> VERIFY["Verify final state<br/>and side effects"]
~~~

Separating the two models prevents one decision table from encoding full state history or one state machine from encoding every detailed condition combination.

## 9. Complete Example: Booking and Payment

### 9.1. Time Slot State Model

A time slot might have the states:

~~~mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> HELD: HoldRequested / available
    HELD --> BOOKED: BookingConfirmed
    HELD --> AVAILABLE: HoldExpired
    HELD --> AVAILABLE: PaymentFailed
    BOOKED --> CANCELLED: CancelAccepted
    CANCELLED --> [*]
~~~

This model shows a time slot being temporarily held before confirmation. If the hold expires or payment finally fails, the slot is released. Once a booking is confirmed, cancellation must pass through corresponding business rules.

### 9.2. Decision Table for Cancellation Requests

Suppose an illustrative policy:

- Only confirmed bookings may request cancellation.
- Cancellation within the allowed window is accepted.
- If already paid, the system creates a refund request.
- If past the deadline, the system rejects and keeps the booking.

| Condition / Rule | R1 | R2 | R3 | R4 |
| --- |:---:|:---:|:---:|:---:|
| Booking CONFIRMED? | No | Yes | Yes | Yes |
| Within cancellation window? | – | Yes | Yes | No |
| Already paid? | – | Yes | No | – |
| **Actions** | | | | |
| Accept cancellation | No | Yes | Yes | No |
| Transition booking to CANCELLED | Unchanged | Yes | Yes | Unchanged |
| Create refund request | No | Yes | No | No |

In a real system, include refund states, pending cancellation requests, fee policies, and late callbacks if they influence the decision. The table and state model must reference a shared definition of deadlines and business states.

### 9.3. Representative Test Suite

| ID | Initial state | Condition/event | Expected result |
| --- | --- | --- | --- |
| T1 | Booking CONFIRMED | Cancel within window, paid | Booking transitions to CANCELLED; creates exactly one refund request |
| T2 | Booking CONFIRMED | Cancel within window, unpaid | Booking transitions to CANCELLED; creates no refund request |
| T3 | Booking CONFIRMED | Cancel past deadline | Request rejected; booking remains CONFIRMED |
| T4 | Booking CANCELLED | Send cancel request again | No duplicate side effects; responds per idempotency contract |
| T5 | Booking HELD | Hold duration expires | Time slot returns to AVAILABLE |
| T6 | Booking HELD | PaymentSucceeded arrives after hold expired | Does not falsely confirm booking; routes to defined reconciliation/exception flow |
| T7 | Booking CONFIRMED | Two cancel requests arrive concurrently | Only one state transition and one side effect per rules |

This test suite combines rule coverage for the decision table with transition and invalid-transition coverage for the state model. For T6 and T7, collect correlation IDs, final states, and reconciliation evidence to confirm consistency.

## 10. Organizing Data and Oracles for Model-Based Testing

### 10.1. Data Must Reflect Rule Conditions

For decision tables, generate data so each condition can take the values under test. For state models, prepare objects in the right source state before sending events.

Options include:

- Fixtures or factories creating data in deterministic states.
- Test-support APIs to create objects.
- Event fixtures matching published schemas.
- Mocked clocks or time-control mechanisms in test environments.
- Sandboxes for external services.

If setting up the database directly, note that it only prepares initial state and must not bypass behavior under verification. For example, writing BOOKED directly to the database cannot serve as evidence that the booking confirmation flow works properly.

### 10.2. Oracles for Decision Tables

Oracles can be:

- Permitted or rejected actions.
- Expected fees, refund amounts, or limits.
- Error codes or responses per contract.
- Data states and related invariants.
- Side effects created the exact number of times.

### 10.3. Oracles for State Models

Oracles need to verify:

- State before and after the event.
- Guard true/false evaluation.
- Actions upon transition.
- Side effects and emitted events.
- State unchanged when transition is rejected.
- No invalid states or stuck paths occur.

For asynchronous systems, wait conditionally with a timeout rather than relying on fixed sleeps. If the final state is not reached, preserve the event sequence and traces for analysis.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a decision table for a long lifecycle | Table bloats, struggles to show order and history | Split lifecycle into a state model; use decision tables for individual decisions |
| Using a state machine for every condition combination | State count explodes unnecessarily | Move decision conditions into a table or structured guards |
| Ignoring invalid combinations | Conflicting inputs can trigger undefined behavior | Define rejection behavior and test invalid combinations |
| Using don't care carelessly | Skipping conditions that actually matter | Reduce only with business justification |
| Testing only state coverage | Important transitions can be missed | Add transition and invalid-transition coverage |
| Not testing duplicate or late events | May double-record or transition state wrongly | Test idempotency, ordering, and reconciliation |
| Failing to define terminal states | Objects may remain stuck indefinitely | Define timeouts, terminal states, and exception handling |
| Checking actions without checking final state | Tests pass even when business data is wrong | Use oracles that verify state and side effects |
| Model and code out of sync | Tests verify an outdated model | Review models when rules or architecture change |

## 12. Managing Rule and Model Changes

Business rules change when policies, products, or dependencies change. When a change occurs, the team should:

1. Record the source and version of the change.
2. Identify affected conditions, actions, states, or transitions.
3. Check whether new rules conflict with existing rules.
4. Check whether new states have clear entry paths, exit paths, and terminal states.
5. Update related test cases, data, and oracles.
6. Analyze impact on APIs, events, reports, and users.
7. Save evidence and the business rule confirmer.

Do not merely update expected test outputs to match current code without business confirmation. If a model changes, leave a trace of the rationale and approver.

## 13. Templates for Documenting Decision Tables and State Models

### 13.1. Decision Table Template

~~~text
Decision name:
Business objective:
Scope / object:
Rule source and confirmer:

Conditions:
- C1:
- C2:
- C3:

Value domains:
Rules:
Corresponding actions:
Invalid combinations:
Default rule:
Thresholds / boundary cases:

Selected coverage level:
Test cases and data:
Oracle / evidence:
Assumptions and exceptions:
~~~

### 13.2. State Model Template

~~~text
Object / lifecycle name:
Business objective:
Owner:

States:
- Name:
- Meaning:
- Terminal or not:

Events:
Guards:
Transitions:
- Source state:
- Event:
- Guard:
- Target state:
- Action:

Duplicate / late / out-of-order events:
Timeouts and retries:
Invariants:
State/transition/path coverage level:
Test cases and oracles:
~~~

## 14. Checklist for Selecting and Applying Techniques

- [ ] Business question to model has been identified.
- [ ] Decision table chosen for condition combinations and state model chosen for lifecycles as appropriate.
- [ ] Conditions have clear meanings and value domains are defined.
- [ ] Don't care is used only when a condition truly has no effect on the decision.
- [ ] Every valid combination has a rule or a documented reason for exclusion.
- [ ] No conflicting rules or undefined actions exist.
- [ ] States, events, guards, transitions, and terminal states are defined.
- [ ] Invalid transitions, duplicate, late, and out-of-order events are considered.
- [ ] Coverage levels are chosen based on risk and requirements.
- [ ] Test data can reproducibly place objects into needed states.
- [ ] Oracles verify decisions, final states, and critical side effects.
- [ ] Models are linked to requirements, confirmers, and test suites.
- [ ] Rule changes have a process for updating models and assessing regressions.

Decision tables clarify how conditions lead to actions; state models clarify how events change an object's lifecycle. By selecting the right technique, checking completeness, and converting models into test cases with oracles, teams can systematically cover business rules and explain which behaviors have been verified.
