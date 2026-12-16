# Distinguishing Test Models from Exact Replicas of Implementation Code

A test model describes how a system is expected to react to inputs, events, and states. The model helps testers derive situations to test, determine expected outcomes, and recognize important behavioral paths. A useful model retains rules meaningful to users or business logic, while omitting implementation details that do not affect the behavior to be verified.

By contrast, an exact replica of implementation code describes the system through program structure: classes, functions, variables, conditional statements, loops, and function call order. That representation can be helpful when planning structural testing, but using it as an independent standard for business behavior risks repeating the exact assumptions or defects present in the source code.

The key is distinguishing **modeling what the system must do** from **describing how the system is currently programmed**. Both perspectives can complement each other, provided each is applied to the right purpose. This lesson explains how to build behavior models at the right level, turn models into test cases, and avoid turning a model into a copy of the code.

After this lesson, learners can:

- Explain the purpose and abstraction level of a behavioral test model.
- Recognize how a requirement-based model differs from a structural code replica.
- Identify states, events, conditions, actions, and observable outcomes.
- Use state models and other model forms to derive valid, boundary, and invalid test cases.
- Evaluate models for completeness, consistency, traceability, and risk of depending on implementation defects.

## 1. What Is a Test Model?

A test model is a purposeful representation of part of a system designed to answer specific testing questions. Depending on the goal, a model may describe:

- Relationships between inputs and outputs.
- Possible states and events that change state.
- Business conditions and corresponding actions.
- Interaction sequences among users, the system, and external services.
- Data constraints, limits, and invariants that must always hold.

A model does not need to reproduce the entire product. It keeps only the elements needed to derive verifiable behavior. For instance, when testing a booking workflow, testers may need to know whether a seat is available, temporarily held, confirmed, or expired. They do not necessarily have to model database table names, payment handler classes, or how the system stores timers.

A good model answers three questions:

1. **Which conditions hold?** Example: seat is available, hold period has not expired, payment succeeded.
2. **Which event occurs?** Example: user holds seat, pays, cancels, or hold deadline expires.
3. **Which outcome must be observed?** Example: seat is confirmed, released, or request rejected with appropriate state.

Models are commonly expressed as tables, state diagrams, decision tables, activity diagrams, interaction diagrams, or a structured set of rules. Format does not dictate quality. What matters is that the model is unambiguous, consistent, and concrete enough to produce test cases with expected results.

## 2. How Do Behavior Models Differ from Implementation Code Replicas?

| Criterion | Behavior model for testing | Detailed replica of implementation code |
|---|---|---|
| Primary question | How must the system react in this situation? | By what structure does the program implement the behavior? |
| Common source | Requirements, business rules, contracts, acceptance criteria, policies | Source code, classes, functions, variables, branches, loops, and function calls |
| Abstraction level | Keeps states, conditions, and outcomes meaningful to behavior | Keeps many technical details and internal execution order |
| Test derivation | Select inputs, events, and states to verify rules | Select data to exercise statements, branches, conditions, or paths |
| Stability on refactoring | Usually stable if external rules do not change | May have to change when classes, functions, or code structure change |
| Main risk | Missing rules or oversimplifying behavior | Copying the same assumptions and the same bugs as the program |
| Target evidence | Does observable behavior satisfy requirements? | Has the target code structure been executed? |

For example, the rule "successful payment before the hold deadline confirms the seat" can be modeled as a transition `HELD -> CONFIRMED` with condition `now < holdUntil`. The model does not need to know whether this condition lives inside `PaymentService.confirm()`, an event handler, or a database query.

Conversely, a code replica might copy the exact handler function, the `holdUntil` variable name, every `if` branch, and the order of function calls. If the code wrongly uses `>` instead of `>=`, a faithful replica can repeat that mistake and cause tests to skip the exact expiration timestamp case.

### 2.1. A model is not a detailed blueprint of the entire system

A model can be much simpler than the real system. For instance, a booking process may be represented by five business states. The implemented system might contain dozens of classes, multiple tables, event queues, and payment services. Those details need to appear in the model only if they directly affect the testing question at hand.

Simplification does not mean skipping important rules. The model must preserve distinctions that change outcomes. If two internal states lead to different observable behaviors, do not merge them just to make the diagram look neater. Conversely, if two internal states always exhibit identical behavior within the test scope, they can be merged at an appropriate abstraction level.

### 2.2. Behavior models can still be used alongside white-box testing

Behavior models are usually built from requirements and used to verify external behavior. However, modeling is not restricted to black-box testing. Teams can use a model to select business paths, then inspect code to verify the corresponding branches have been executed. Separate structural models can also be built for branch or data-flow coverage goals.

What to avoid is confusing the two types of evidence. A behavior model answers whether the system obeys the rules; a structural model answers which parts of code were executed. High structural coverage does not replace verifying business outcomes.

## 3. Building a Behavior Model from Business Rules

Consider an illustrative example of booking a seat for a service session. Hypothetical rules are defined clearly as follows:

1. Only an available seat can be temporarily held.
2. A successful hold creates a 5-minute hold deadline from the moment the system accepts the request.
3. If payment succeeds before the hold deadline, the seat transitions to confirmed.
4. If the current time is equal to or greater than the hold deadline without a successful payment, the hold expires and the seat returns to available.
5. Payment arriving at or after the hold deadline must not confirm the seat.
6. A confirmed seat can be cancelled before the session start time; upon successful cancellation, the seat is released.
7. A cancelled or expired seat cannot be confirmed by a late payment operation. The user must create a new hold request.
8. Given two simultaneous requests to hold the same seat, at most one request is accepted.

These are example rules to illustrate modeling. In an actual project, policies on refunds, cancellation fees, service start timing, late-payment handling, and request contention must be confirmed by the business owner.

### 3.1. Identifying boundaries and the object to model

First, identify which part of behavior is in scope. In this example, the modeled object is the state of a seat in a service session. Users, the payment gateway, and the notification system are actors or event sources interacting with the object.

Separating business objects from technical components prevents pulling unnecessary details into the model. "Seat" and "hold request" are business concepts. `ReservationEntity`, `PaymentHandler`, or `RedisLock` may be implementation components, but are not necessarily states or actors in a behavior model.

### 3.2. Identifying states

A state signifies a current condition meaningful for subsequent actions. For the booking example, these states can be used:

| State | Business meaning | Primary permitted behaviors |
|---|---|---|
| `AVAILABLE` | Seat is unoccupied | Can request a hold |
| `HELD` | Seat is temporarily held for a period | Can pay before deadline; can expire |
| `CONFIRMED` | Seat is confirmed | Can be used or cancelled per policy |
| `CANCELLED` | Seat was successfully cancelled | Cannot be re-confirmed by old request |
| `EXPIRED` | Hold period ended without successful payment | Cannot be confirmed by old request |

`CANCELLED` and `EXPIRED` can be viewed as terminal states of a hold request. The seat is released and a new hold request can be created; that does not mean the old request loops back to `AVAILABLE`.

### 3.3. Identifying events, conditions, and outcomes

A transition should state the prior state, event, applicable condition, and next state. The table below is a business-level behavior model:

| Current state | Event | Condition | Next state | Observable outcome |
|---|---|---|---|---|
| `AVAILABLE` | Hold request | Seat is still available at processing time | `HELD` | Return hold success result and 5-minute deadline |
| `AVAILABLE` | Hold request | Seat already held or confirmed by another request | `AVAILABLE` | Reject request; do not create a second hold |
| `HELD` | Payment succeeded | `now < holdUntil` | `CONFIRMED` | Return seat confirmation result |
| `HELD` | Deadline expired or check at `now >= holdUntil` | No valid successful payment yet | `EXPIRED` | Old hold expires; release seat |
| `HELD` | Late successful payment | `now >= holdUntil` | `EXPIRED` | Do not confirm; old request expires |
| `CONFIRMED` | Cancellation request | Before session start time | `CANCELLED` | Confirm cancellation and release seat |
| `CONFIRMED` | Cancellation request | At or past session start time | `CONFIRMED` | Reject cancellation per example rule |
| `CANCELLED` or `EXPIRED` | Payment for old request | Any | Unchanged | Reject confirmation from old request |

Simplified diagram:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> HELD: Hold request accepted
    HELD --> CONFIRMED: Payment succeeded before deadline
    HELD --> EXPIRED: now >= holdUntil
    CONFIRMED --> CANCELLED: Cancel before start time
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The diagram depicts the lifecycle of a hold request; `CANCELLED` and `EXPIRED` are terminal states. Once either state is recorded, the seat is freed so a new request can begin its own lifecycle from `AVAILABLE`. If both aspects must be shown simultaneously, split the model into two objects: hold request state and seat availability state. Separating them avoids confusion between "request expired" and "seat currently available".

### 3.4. Identifying invariants

An invariant is a condition that must always hold in every valid state. Invariants help spot defects not only in individual transitions but also in the consistency of the overall model.

For the booking example, invariants may include:

- A seat has at most one active hold request at a time.
- A request can be in only one state at a time.
- A request in `CONFIRMED` state must have a valid successful payment result.
- An `EXPIRED` request cannot be confirmed by a late payment event.
- A `CANCELLED` request cannot return to `CONFIRMED` under the same request ID.
- The hold deadline is calculated from hold acceptance time with a duration matching the rule.

Invariants are often a strong source for risk-based test design. For example, testing two concurrent hold requests verifies the invariant "at most one active hold request". A test checking only the response of a single isolated request may miss race conditions.

## 4. From Model to Test Cases

A model has value when it produces concrete test cases. Testers need to select appropriate coverage criteria, then specify initial state, event, data, timing, and expected results.

### 4.1. State and transition coverage

Commonly used criteria include:

- **State coverage:** every state in scope is reached at least once.
- **Transition coverage:** every valid transition is executed at least once.
- **Transition-pair coverage:** testing consecutive pairs of transitions to uncover defects dependent on event order.
- **Invalid transition coverage:** trying an event disallowed in a state and verifying the system rejects safely.
- **Boundary condition coverage:** testing immediately before, right at, and immediately after time milestones or limits.

State coverage does not guarantee transition coverage. For instance, tests might take the system to `HELD` and `CONFIRMED`, yet never test the transition from `HELD` to `EXPIRED`. Nor should tests run only valid transitions: verifying that an old payment request cannot re-confirm an expired seat is an essential part of behavior.

### 4.2. Test cases derived from the model

| ID | Initial state | Event and data | Expected result | Modeled aspect tested |
|---|---|---|---|---|
| TC-RES-001 | `AVAILABLE` | User requests hold; seat has no active request | Transition to `HELD`; return 5-minute deadline | Transition `AVAILABLE -> HELD` |
| TC-RES-002 | `HELD` | Payment succeeds at `holdUntil - 1 second` | Transition to `CONFIRMED` | Payment before deadline |
| TC-RES-003 | `HELD` | Payment succeeds at exact `holdUntil` | Old request expires; seat not confirmed | Boundary `now = holdUntil` |
| TC-RES-004 | `HELD` | Payment succeeds at `holdUntil + 1 second` | Seat not confirmed; old request in expired state | Payment after deadline |
| TC-RES-005 | `CONFIRMED` | Cancellation request before session start | Transition to `CANCELLED`; release seat | Valid cancellation |
| TC-RES-006 | `CONFIRMED` | Cancellation request at or after session start | Remain `CONFIRMED`; return rejection | Cancellation policy boundary |
| TC-RES-007 | `EXPIRED` | Resend payment of old request | Do not confirm; do not invalidate expired state | Invalid transition |
| TC-RES-008 | `AVAILABLE` | Two users send hold requests for the same seat nearly simultaneously | At most one request accepted; never two active holds | Uniqueness invariant |

For TC-RES-008, observe the final outcome and active hold data, not merely the response code of each request. If the system processes asynchronously, define how to wait for a stable state and identify a trustworthy data source to verify against.

Timestamps in tests must use the same clock convention as the system. If time is stored to milliseconds, use `T - 1 ms`, `T`, and `T + 1 ms`. If precision is seconds, use seconds. Control time with fake clocks or time-freezing mechanisms in the test environment to prevent flaky results.

### 4.3. Combining state models with decision tables

A state model describes an object's journey over time. A decision table complements it with condition combinations governing an action. For example, when processing payment, the outcome depends on hold state and payment timing:

| Hold state | Payment succeeded? | Timing vs. `holdUntil` | Expected action |
|---|---|---|---|
| `HELD` | Yes | Before deadline | Confirm seat |
| `HELD` | Yes | At or after deadline | Expire; reject confirmation |
| `HELD` | No | Before deadline | Keep holding until another event or expiration |
| `EXPIRED` | Yes | Late arrival | Reject confirmation from old request |
| `CONFIRMED` | Yes, duplicate notification | Any | Keep existing confirmation; duplicate handling must follow payment contract |

The last row surfaces a question to confirm in requirements: can the system receive duplicate payment notifications, and how must idempotency be handled? Do not invent behavior solely from the current model. Record that question as an assumption or clarification item, then update the model once a business or integration contract decision is made.

### 4.4. Identifying oracles for each test

An oracle is the basis for deciding whether an actual result is right or wrong. The model should help identify what must be observed, such as:

- API response or UI message.
- Business state persisted after the operation.
- Hold deadline or cancellation timestamp.
- Ability for another user to hold the seat after release.
- Events emitted to related services.
- Absence of unauthorized transitions or duplicate records.

Not every internal detail is a suitable oracle. If the requirement only commits to the seat being confirmed, an integration-level test can check the outcome via API and business state. A unit test may test the internal state transition function, but behavioral tests are still needed to verify the system truly satisfies external rules.

## 5. Why Copying Implementation Code into a Model Can Cause Defects

### 5.1. The same mistake appears in both code and model

Suppose the rule specifies the hold period ends when `now >= holdUntil`. Implementation code instead uses `now > holdUntil`, allowing a payment arriving right at the deadline to still be accepted.

If the model is created by copying conditions from code, it will likewise describe `now > holdUntil`. Tests generated from this model may omit `now = holdUntil`, or wrongly conclude that payment at that instant must be accepted. Both the model and program agree with each other, yet both are wrong against the business rule.

To avoid this defect, determine boundary conditions from authoritative requirement sources, write comparison operators explicitly, and design tests right at the boundary. If requirements do not specify whether a value equal to the deadline counts as valid or expired, clarify before locking the oracle.

### 5.2. Models become brittle when code is refactored

If a model contains class names, function names, internal variables, and exact call sequences, architectural changes can force model rewrites even when user behavior has not changed. The team wastes effort maintaining the model without gaining understanding of requirements.

A behavior model should change when rules, contracts, or behavior scope change. A structural model can change when code is reorganized. Keeping each model's purpose clear tells the team which changes truly require updates.

### 5.3. Overly detailed models increase case counts without adding value

A model can generate vast numbers of combinations if every internal variable is included. For instance, adding every cache flag, library retry count, queue name, and database column can sharply inflate state counts. Most of those combinations do not change the business behavior under test.

Include a factor only when it changes behavior, risk, or observable outcomes. If a technical detail carries its own risk, build a technical model or test group suited to that goal rather than complicating the business model.

### 5.4. Models without clear oracles

A diagram containing only states and arrows without stating conditions or expected outcomes is hard to turn into tests. Every important transition should include event, guard condition, target state, and observable effects. For rejected transitions, state explicitly which state the system retains and how it responds.

## 6. Process for Creating and Maintaining Models Independent of Code

The following process can be used for a feature or business flow:

1. **Choose scope:** identify objects, actors, system boundaries, and behavior to verify.
2. **Collect authoritative sources:** read requirements, acceptance criteria, API contracts, business policies, and relevant standards. Record versions or approvers.
3. **Extract rules:** list states, events, conditions, limits, actions, and observable outcomes.
4. **Select abstraction level:** keep differences that alter behavior; drop internal details unrelated to test goals.
5. **Represent the model:** choose state diagrams, decision tables, input/output models, interaction diagrams, or a combination.
6. **Check consistency:** scan for unreachable states, unconditioned transitions, overlapping conditions, omitted cases, and invariants.
7. **Confirm with domain experts:** clarify ambiguous rules before locking expected results.
8. **Derive test cases:** choose coverage criteria, representative data, boundary values, valid and invalid transitions based on risk.
9. **Cross-check with implementation:** use code and architecture to spot structural risks or extra paths to add, while checking behavior against the confirmed model.
10. **Manage change:** when requirements change, identify affected models, test cases, and runs; when only code is refactored, review structural tests without automatically altering behavioral rules.

### 6.1. Checking model quality

Before using a model to generate tests, review:

- **Complete within scope:** all important states and events in requirements are represented.
- **Clear conditions:** every transition has conditions specific enough to distinguish allowed and rejected cases.
- **Consistent:** the same state and event do not lead to conflicting outcomes without distinguishing conditions.
- **Reachable:** important states have at least one valid event sequence to reach them.
- **Observable outcomes:** tests can verify outputs or post-operation states.
- **Traceable:** rules and model decisions link to requirements or confirmed sources.
- **Reasonably independent:** the model does not copy code conditions or structure verbatim without checking against requirements.
- **Right-sized:** details are included because they affect behavior or risks under test.

Not every model must cover the entire product. Document limits and assumptions clearly. A small model that is accurate within its stated scope is more valuable than a large diagram full of unconfirmed assumptions.

### 6.2. Controlling state explosion

When there are many states, roles, payment methods, and time milestones, combinations can grow quickly. Manage this by:

- Splitting models by objects or business flows with clear boundaries.
- Merging states that are behaviorally equivalent within the scope under test.
- Using equivalence partitioning to pick representative data.
- Using boundary values at risky thresholds.
- Choosing transition or transition-pair coverage by criticality.
- Prioritizing high-likelihood, high-impact combinations, especially around payments, access control, and unrecoverable data.
- Using combinatorial techniques like pairwise when multiple independent factors produce too many combinations, while keeping special cases demanded by risk or business rules.

Reducing cases must be grounded in behavioral understanding. Never drop a rare transition with severe consequences simply because it happens infrequently.

## 7. Traceability Across Requirements, Models, and Test Cases

Models should form an auditable bridge between business rules and test cases. A typical traceability chain:

```text
Requirements / Business rules
          |
          v
States, events, conditions, and invariants
          |
          v
Confirmed behavior model
          |
          v
Coverage criteria and test cases
          |
          v
Execution results, evidence, and defects
```

Simplified traceability matrix example:

| Rule | Model element | Related test cases | Main evidence |
|---|---|---|---|
| R1: Only available seats can be held | `AVAILABLE -> HELD` | TC-RES-001, TC-RES-008 | Hold result and count of active requests |
| R2: Hold for 5 minutes | `holdUntil` deadline | TC-RES-002, TC-RES-003, TC-RES-004 | Creation time and payment processing time |
| R3: Payment before deadline confirms | `HELD -> CONFIRMED` | TC-RES-002 | Confirmed state and response |
| R4-R5: Expires at or after milestone | `HELD -> EXPIRED` | TC-RES-003, TC-RES-004 | Expired state; seat not confirmed |
| R6: Cancel before start time | `CONFIRMED -> CANCELLED` | TC-RES-005, TC-RES-006 | Cancellation result and seat state |
| R7: Old request cannot re-confirm | Invalid transition from `EXPIRED` or `CANCELLED` | TC-RES-007 | Final state and rejection result |
| R8: Only one concurrent hold accepted | Uniqueness invariant | TC-RES-008 | Final hold data |

Bidirectional traceability answers: which tests verify a rule; and for which rule or risk does a test exist? When a rule changes, the team can find affected tests. When a test reveals a defect, the team can inspect which transition, condition, or invariant the model missed.

If a test is added from reading code without a corresponding business rule, it can still be kept when testing structural risk or preventing regressions. Clearly state its objective so readers do not mistake it for a confirmed business rule.

## 8. Common Model Types and When to Use Them

| Model type | Representation | Suitable for questions about |
|---|---|---|
| State model | States, events, conditions, and transitions | Lifecycle processes such as orders, bookings, login sessions |
| Decision table | Condition combinations and actions | Rules with multiple conditions, permissions, fee tiers, or policies |
| Input/output model | Inputs, conditions, and corresponding outputs | APIs, calculations, data transformers, and pure functions |
| Activity diagram | Workflows, branches, synchronization points | Multi-step or multi-role processes |
| Interaction diagram | Message order among actors or systems | Integrations, service calls, asynchronous responses |
| Data and constraint model | Entities, relationships, value domains, and invariants | Checking data validity and consistency |

Model types can be combined. For instance, use a state diagram to describe the booking lifecycle, a decision table for payment conditions, and an interaction diagram to test receiving payment gateway callbacks. Each model should have a clear scope and link to the same set of source rules.

## 9. Common Misconceptions

**"The closer the model is to source code, the more accurate it is."** Accuracy must be evaluated by how faithfully the model captures the rules and behavior under test. Code detail does not guarantee business correctness.

**"A model is just a diagram for presentation."** A test model must contain enough conditions, events, states, or outputs to derive test cases and oracles. An illustration without expected results is not yet a useful test model.

**"Only every state needs to be tested."** One state can be reached through multiple transitions. Defects often hide in transition conditions, event order, or time boundaries. Choose appropriate coverage criteria.

**"A model must include every implementation detail."** Include technical details only when relevant to test objectives. Structural risks can be modeled separately.

**"If the model and code produce the same result, the system is right."** Both can stem from the same wrong assumption. Cross-check against requirements, policies, and business owners to preserve oracle independence.

**"Any undescribed behavior can simply be inferred."** If a rule is unclear, log a question or assumption and ask for confirmation. Never turn a tester's guess into a product commitment.

## 10. Knowledge Self-Check

1. A requirement states payment right at the hold deadline must be rejected. Why might a model copied from code conditions miss this bug?
2. A diagram includes `AVAILABLE`, `HELD`, and `CONFIRMED` states, but has not described the expiration event. Is that diagram sufficient to test the hold lifecycle? Why or why not?
3. When code is refactored without changing business rules, what should stay stable and what might need updates?
4. Why does state coverage not replace transition coverage?
5. Two users concurrently try to hold the same seat. Which invariant needs testing and what evidence should be observed?

**Suggested answers:**

1. Code may wrongly use `>` instead of `>=`; a model copying the code will repeat the flawed condition and skip the exact-boundary case. Conditions must come from authoritative rules.
2. Not yet sufficient. Expiration creates an important transition and can free the seat; timing conditions and expected results must be described.
3. Behavior models and requirement-based tests should remain stable if behavior is unchanged. Structural models, tests relying on internal details, and code-coverage checks may need updating.
4. Reaching every state does not mean every way of moving between states has been tested. Bugs can lie in a transition's condition or action.
5. The invariant is at most one active hold request per seat. Observe the count of accepted requests, final state, and active hold data.

## 11. Takeaways for Behavior Modeling

- Test models represent behavior to verify at a purposeful level of abstraction.
- Use requirements, business rules, and contracts as sources for defining behavior; use code to add structural perspective and technical risks.
- Model states, events, conditions, observable outcomes, and invariants.
- Test states, valid transitions, invalid transitions, and boundary values alike.
- Avoid copying code conditions and structure as an independent behavioral standard.
- Maintain traceability from requirements to models, test cases, evidence, and defects so models can be reviewed when rules change.
