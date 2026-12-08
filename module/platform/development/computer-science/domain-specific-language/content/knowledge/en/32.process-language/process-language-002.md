# Transition Conditions

## What are transition conditions in a process DSL?

A domain-specific language for describing processes (workflow DSL) represents a body of work consisting of states, events, processing steps, and control relationships. A process can describe an order lifecycle, an approval workflow, case processing, permission provisioning, software deployment, or multi-service orchestration.

In a workflow, **state** indicates which stage an object or process is currently in. A **state transition** is the move from the current state to the next state when a condition is satisfied. That condition is commonly called a guard, transition condition, or predicate.

For example, an order may pass through the states:

~~~text
Draft -> Submitted -> Approved -> Paid -> Fulfilled
                    \
                     -> Rejected
~~~

Not every order is allowed to move from Submitted to Approved. Only when the record is valid, the approver has authority, and business limits are met is the transition permitted to occur.

A declaration in a workflow DSL might look like this:

~~~text
TRANSITION submitOrder
  FROM Draft
  TO Submitted
  ON SubmitRequested
  WHEN order.items.isNotEmpty
   AND customer.isActive
  DO validateOrder()
~~~

In this example:

- FROM specifies the source state.
- TO specifies the target state.
- ON describes the triggering event.
- WHEN describes the condition that must hold true for the transition to be permitted.
- DO describes the action attached to the transition.

Actual syntax varies by DSL. A language may use `when`, `guard`, `if`, `condition`, or another declarative expression. What matters is that semantics clearly separate events, conditions, states, and actions.

Transition conditions enable workflows to control execution flow based on real data and context. They prevent a process from entering invalid states, support branching and exception handling, and express business rules directly within the process model.

## Distinguishing state, event, guard, action, and invariant

These components are closely related but play distinct roles.

| Component | Question answered | Example |
|---|---|---|
| State | Where is the process right now? | Submitted |
| Event | What just happened or was requested? | ApprovalReceived |
| Guard / condition | Is the transition allowed? | amount <= approvalLimit |
| Transition | From which state to which state? | Submitted -> Approved |
| Action | What needs to be done when the transition occurs? | recordApproval() |
| Invariant | What must always hold in a state or process? | An approved order must have an approver |
| Timeout | When has a state or task waited too long? | ApprovalPending over 2 days |
| Compensation | How to offset an effect that has already occurred? | releaseReservedInventory() |

### State

A state describes a meaningful condition in the workflow lifecycle. It can be Draft, Submitted, Approved, Rejected, Running, Suspended, or Completed.

A state should represent a stable business condition. For example, PaymentAuthorized means payment has been authorized; it does not merely mean an `authorizePayment` function was called.

### Event

An event is a signal that causes the workflow to evaluate one or more transitions. Events can come from users, timers, message queues, external systems, or internal steps.

Examples:
- SubmitRequested.
- PaymentCaptured.
- DocumentVerified.
- ApprovalDenied.
- TimeoutElapsed.
- ExternalServiceFailed.

An event indicates something happened or a request was issued. The guard decides whether that event is eligible to change the state.

### Guard

A guard is a Boolean expression evaluated in a defined context. Guards do not mutate state themselves and normally should not have side effects.

Example:

~~~text
WHEN order.total <= approver.limit
 AND order.riskLevel != "HIGH"
~~~

If the guard is true, an eligible transition is selected. If the guard is false, the workflow stays in its current state or evaluates other transitions.

### Action

An action is work executed when a transition is selected or when entering/leaving a state. Actions can update data, send notifications, call services, create tasks, or emit events.

Actions need clear execution and error-handling rules. Actions should not be used to replace guards, because doing so delays knowing the transition decision until after side effects have already occurred.

### Invariant

An invariant is a condition that must always hold within a scope. A state invariant must hold while the workflow is in that state; a process invariant may need to hold throughout the entire lifecycle.

Examples:
- An order in Paid must have a payment reference.
- A record in Approved must have an approver.
- A workflow cannot be simultaneously in Completed and Cancelled.
- Total refunded amount cannot exceed total captured amount.

A guard determines whether a transition is allowed at a specific moment. An invariant determines the validity of state or data after operations.

## Structure of a transition

A transition typically needs the following fields:

~~~text
Transition
  id
  sourceState
  targetState
  trigger
  guard
  priority
  actions
  retryPolicy
  timeoutPolicy
  metadata
~~~

Not every DSL needs all fields. A simple transition may only have source, target, event, and guard. Complex workflows may need priority, retry, timeout, compensation, and metadata.

### Source state and target state

The source state specifies which state the process must be in for the transition to be considered. The target state specifies the new state if the transition completes.

A transition can be a self-transition, where source and target are the same state. Self-transitions can be used to handle repeated events, update data, or restart part of an activity. It must be specified whether they run exit/entry actions.

### Trigger

The trigger specifies the timing or event that causes the engine to evaluate the transition. It can be:
- A specific event.
- Task completion.
- A timer.
- A message from another system.
- A condition becoming true.
- A command sent by a user or API.

Triggers and guards should be kept separate. An `ApprovalReceived` event may arrive while the guard `amount <= limit` is still false; the workflow must not auto-approve just because the event appeared.

### Guard expression

A guard can reference:
- Process data.
- Business entity data.
- Results of previous tasks.
- Actor identity and roles.
- Time and deadlines.
- Permitted environment context.
- Results of verification steps.

Example:

~~~text
WHEN invoice.status == "VALID"
 AND invoice.total > 0
 AND actor.hasRole("FINANCE_APPROVER")
~~~

### Priority and selection order

If multiple transitions share the same source state and trigger, multiple guards may evaluate to true. The DSL needs to specify how selection works:
- Guards must be mutually exclusive.
- Use explicit priorities.
- Use declaration order.
- Report an error if multiple transitions are eligible.
- Allow nondeterministic choice if semantics support it.

For business workflows, ambiguous choices should generally be detected during model validation or execution rather than silently picking the first transition.

### Transition actions

Actions can run before, during, or after updating the state. The DSL needs to describe this order and rollback rules if an action fails.

A model may distinguish:
- prepare: validate or prepare resources.
- transition action: execute work tied to the decision.
- commit: persist the new state.
- after-commit action: emit notifications or asynchronous work.

How this is structured depends on the engine's transaction model.

## Guard and trigger: how do they differ in timing?

Triggers and guards are often conflated because both can appear in a `when` clause. However, they answer two different questions.

- Trigger: what causes the engine to evaluate the transition?
- Guard: once evaluated, is the transition eligible?

Example:

~~~text
TRANSITION approve
  FROM Submitted
  TO Approved
  ON ApprovalRequested
  WHEN document.isComplete
   AND actor.canApprove(document)
~~~

`ApprovalRequested` is the trigger. `document.isComplete` and `actor.canApprove` form the guard.

### Event-triggered transition

The engine receives an event and searches for matching transitions. The event may be retained if the process is not yet in a state that can handle it, or rejected per policy.

Rules must specify:
- Is an event incompatible with the current state ignored or stored as pending?
- Is the event re-evaluated after state changes?
- Are duplicate events deduplicated?
- How are out-of-order events handled?
- Are expired events discarded?

### Condition-triggered transition

Some workflows support transitioning when an expression becomes true without an explicit event.

Example:

~~~text
WHEN inventory.availableQuantity >= order.quantity
  TRANSITION WaitingForStock -> ReadyToFulfill
~~~

The engine must define when to re-evaluate the expression: after every relevant update, via polling, via subscription, or at a checkpoint. Without a re-evaluation mechanism, the guard could become true while the transition is never considered.

### Timer-triggered transition

Timers can trigger timeouts or reminders:

~~~text
TRANSITION escalateApproval
  FROM ApprovalPending
  TO Escalated
  AFTER 2 DAYS
  WHEN approval.status == "PENDING"
~~~

The guard still needs to check the current state because the approval might have completed before the timer was processed. A late timer event must not automatically transition the workflow incorrectly.

### Completion-triggered transition

When a task or subprocess completes, the engine can emit a completion event. A guard can inspect the result:

~~~text
ON VerificationCompleted(result)
WHEN result.score >= requiredScore
  TO Verified
~~~

If the task fails, another transition can route the process to RetryPending or ManualReview.

## Conditional expressions in a workflow DSL

Guards are typically Boolean expressions, though they can rely on a rich type system and context.

### Comparisons

Common operators:

- `==` and `!=`.
- `<`, `<=`, `>`, `>=`.
- `IN` and `NOT IN`.
- `MATCHES` or pattern matching.
- `IS NULL` and `IS NOT NULL`.
- `BEFORE` and `AFTER` for time.
- `CONTAINS` for collections or strings.

Example:

~~~text
WHEN order.total >= 1000000
 AND order.currency == "VND"
 AND order.items.size() > 0
~~~

The DSL needs to specify cross-type comparisons, null handling, and locale/collation rules for string comparisons.

### Boolean logic

Guards can combine conditions using `AND`, `OR`, and `NOT`:

~~~text
WHEN customer.isActive
 AND (order.total < 5000000 OR actor.hasRole("SENIOR_APPROVER"))
 AND NOT order.isFlagged
~~~

Operator precedence and parenthesization must be defined to avoid ambiguous interpretations.

### Collection predicates

A guard can inspect elements in a collection:

~~~text
WHEN order.items.any(item => item.quantity > 0)
 AND order.items.all(item => item.isValid)
~~~

Operations like `any`, `all`, `none`, `count`, and `contains` need clear semantics when a collection is empty or contains null elements.

For example, `all` on an empty collection normally returns true under universal logic, but the DSL should specify this rather than leaving users to guess.

### Checking task states and results

Guards can inspect the state of a subprocess or task:

~~~text
WHEN tasks["identity-check"].status == "COMPLETED"
 AND tasks["identity-check"].result.verified == true
~~~

Tasks that are not yet created, running, completed, failed, and canceled must be distinguished. Accessing the result of an incomplete task may be an error or return an Optional value depending on the DSL.

### Actor-based conditions

Workflows can depend on who is acting:

~~~text
WHEN actor.isAuthenticated
 AND actor.hasPermission("invoice.approve")
 AND actor.id != invoice.createdBy
~~~

Permissions must be authenticated at transition execution time. You should not trust a role value supplied by the client in the payload.

### Time conditions

Deadlines, business hours, or intervals can be checked:

~~~text
WHEN clock.now() < approval.deadline
 AND calendar.isBusinessDay(clock.today())
~~~

Time-dependent guards need a well-defined clock and timezone so they are testable and reproducible. If the engine re-evaluates a guard multiple times, the clock might advance between evaluations.

## Boolean semantics, null, and unknown values

Not every guard always returns true or false. A field might not be provided yet, a service might not have returned a result, or data might be null.

The DSL needs to choose a clear model.

### Two-valued Boolean

In a simple model, every guard returns true or false. Missing values may be coerced to false or trigger an evaluation error.

The advantage is that transition selection is easy to understand. However, forcing all unknown values to false can mask unready data.

### Three-valued logic

Some DSLs use TRUE, FALSE, and UNKNOWN. UNKNOWN can arise when comparing against null or unavailable data.

A safe policy is to permit the transition only when the guard returns TRUE. Both FALSE and UNKNOWN disallow the transition, though diagnostics or logs should distinguish the two cases.

### Evaluation error

Data access errors, division by zero, or failed function calls can be treated as evaluation errors. It must be defined whether:
- The transition is considered ineligible?
- The process moves to an error state?
- The engine retries evaluation?
- The error is surfaced to the caller?
- A dedicated error-handling transition exists?

You should not silently turn every evaluation error into false if doing so causes the workflow to stall without diagnostics.

### Optional and missing values

Safe navigation or defaults can be used:

~~~text
WHEN applicant.address?.country == "VN"
~~~

or:

~~~text
WHEN applicant.riskScore ?? 0 < 30
~~~

Illustrative syntax; the DSL must clearly define null coalescing and optional navigation. Defaults in guards should be used deliberately because they can turn missing data into a false positive valid value.

## Transition conditions and invariants

Guards validate a specific transition. Invariants protect the validity of a state or the entire process.

Payment workflow example:

~~~text
STATE Paid {
  INVARIANT payment.reference IS NOT NULL
  INVARIANT payment.amount == order.total
}
~~~

The transition from Authorized to Paid might have the guard:

~~~text
WHEN payment.captureResult == "SUCCESS"
 AND payment.capturedAmount == order.total
~~~

The guard checks whether the transition can execute at that point. The invariant checks the Paid state after the transition occurs.

### Entry invariants and exit conditions

A state can have:
- Entry condition: condition that must hold upon entering the state.
- State invariant: must always hold while in the state.
- Exit condition: condition that must hold when leaving the state.

For example, ApprovalPending requires an assigned approver. A state invariant may require that the deadline has not been cleared. An exit condition may require that an approval decision exists.

### Process invariants

Process invariants apply across multiple states:

- Total refunded amount does not exceed total captured amount.
- No two approvals at the same level for the same record.
- Every reserved resource must be released or consumed.
- A process has only one terminal outcome.
- The event's tenant must match the process's tenant.

Invariants can be checked on transition commit or at checkpoints. For critical security and financial invariants, checks must occur at the server/runtime boundary rather than relying solely on editor validation.

### Transition invariants

Some conditions only need to hold during the transition:

- Actor must be authorized.
- Process version must match.
- Event has not been processed previously.
- Required resources have been reserved.
- No competing transition has already committed.

These conditions are typically checked right before commit to prevent race conditions.

## Example order approval workflow

Suppose an order has the states Draft, Submitted, Approved, Rejected, Paid, and Fulfilled.

~~~text
WORKFLOW OrderApproval {
  STATE Draft
  STATE Submitted
  STATE Approved
  STATE Rejected
  STATE Paid
  STATE Fulfilled

  TRANSITION submit
    FROM Draft
    TO Submitted
    ON SubmitRequested
    WHEN order.items.size() > 0
     AND customer.isActive
    DO validateOrder()

  TRANSITION approve
    FROM Submitted
    TO Approved
    ON ApprovalGranted
    WHEN actor.hasRole("APPROVER")
     AND actor.id != order.createdBy
     AND order.total <= actor.approvalLimit

  TRANSITION reject
    FROM Submitted
    TO Rejected
    ON ApprovalDenied
    WHEN actor.hasRole("APPROVER")
     AND rejection.reason.isNotEmpty

  TRANSITION pay
    FROM Approved
    TO Paid
    ON PaymentCaptured
    WHEN payment.status == "CAPTURED"
     AND payment.amount == order.total

  TRANSITION fulfill
    FROM Paid
    TO Fulfilled
    ON FulfillmentCompleted
    WHEN shipment.status == "DELIVERED"
}
~~~

The conditions reflect multiple rule categories:
- `submit` checks data and customer status.
- `approve` checks role, separation of duties, and limits.
- `reject` requires a rejection reason.
- `pay` checks payment status and amount.
- `fulfill` checks delivery outcome.

A production process also needs to verify actor identity from a trusted context, payment event idempotency, timeouts, and external error handling.

### Transition table

| Source state | Event | Key guard | Target state |
|---|---|---|---|
| Draft | SubmitRequested | Has items, customer active | Submitted |
| Submitted | ApprovalGranted | Authorized, within limit | Approved |
| Submitted | ApprovalDenied | Authorized, reason present | Rejected |
| Approved | PaymentCaptured | Payment succeeded, exact amount | Paid |
| Paid | FulfillmentCompleted | Delivery succeeded | Fulfilled |

This table can serve as documentation for designers, but the engine needs an executable typed representation with source mapping.

## Multiple eligible transitions

A state can have multiple transitions waiting for the same event or evaluated when conditions change.

Example:

~~~text
STATE Submitted {
  ON ReviewCompleted:
    WHEN riskScore >= 80 -> ManualReview
    WHEN riskScore < 80 AND amount <= autoLimit -> Approved
    WHEN riskScore < 80 AND amount > autoLimit -> SeniorApproval
}
~~~

If the guards are mutually exclusive, only one transition can be selected. If they can simultaneously evaluate to true, clear semantics are required.

### Guard disjointness

Two guards are disjoint if they cannot both be true in the same context. For example, `amount < 100` and `amount >= 100`.

A static analyzer can prove mutual exclusivity for some simple conditions. With complex expressions or arbitrary functions, it cannot always be proven.

### Priority

Priorities can be assigned:

~~~text
TRANSITION emergencyReview
  FROM Submitted
  TO ManualReview
  ON ReviewCompleted
  PRIORITY 100
  WHEN riskScore >= 80

TRANSITION autoApprove
  FROM Submitted
  TO Approved
  ON ReviewCompleted
  PRIORITY 10
  WHEN riskScore < 80
~~~

The engine evaluates higher-priority transitions first. Equal priorities, guard evaluation errors, and whether lower-priority guards are evaluated when a higher-priority guard is UNKNOWN must all be specified.

### First-match semantics

A DSL can choose the first transition whose guard evaluates to true in declaration order. This is simple, but file ordering becomes part of the semantics. Refactoring or reordering declarations can alter behavior.

If first-match is used, ordering must be documented and tooling should show users which transition wins.

### Ambiguous transition

If multiple transitions are eligible and there is no priority or ordering rule, the engine can report an ambiguous transition. This is usually safer than picking randomly.

Diagnostics should list competing transitions and the guards that evaluated to true, along with source locations.

## Conditional transitions and decision nodes

Some workflows have decision nodes that separate condition evaluation from transitions.

~~~text
Submitted
    |
    v
Decision: riskScore?
    |
    +-- < 30 ------> AutoApprove
    |
    +-- 30..79 ----> ManagerReview
    |
    +-- >= 80 -----> ManualInvestigation
~~~

A decision node can have:
- A set of branches with guards.
- A default branch.
- Priority or ordering.
- Rules for handling UNKNOWN.
- Diagnostics when no branch matches.

### Exclusive gateway

An exclusive gateway selects exactly one branch. Guards should be mutually exclusive or have clear priorities. If no branch matches, the workflow can take a default path or error handling.

### Inclusive gateway

An inclusive gateway can select multiple branches if multiple guards evaluate to true. Selected branches are activated concurrently or according to specific semantics. Synchronization when branches finish must be specified.

### Parallel gateway

A parallel gateway activates all branches independently. It is not a guard-based choice, though each branch may have subsequent transitions.

### Default branch

A default branch is taken when no guard evaluates to true. It can route the process to ManualReview, WaitingForInput, or Rejected. Default branches should not mask data errors or evaluation errors unless the DSL explicitly specifies so.

## Guard evaluation order and purity

Guards are frequently evaluated multiple times, potentially after each event or during process recovery. Therefore, guards should be pure expressions: the same input and context produce the same result without creating side effects.

Example of a proper guard:

~~~text
WHEN order.total > approvalLimit
 AND customer.status == "ACTIVE"
~~~

A guard should not:
- Send emails.
- Write to databases.
- Deduct inventory.
- Call payment creation APIs.
- Increment business counters.
- Mutate process data.

Those belong in actions.

### Why must guards be pure?

If a guard sends a request to an external service and the engine re-evaluates it on retry, side effects could happen multiple times. If a guard depends on randomness or uncontrolled time, the same process snapshot could select different transitions.

Pure guards enable:
- Easier testing.
- Easier evaluation caching when context has not changed.
- Easier process recovery.
- Easier explanation of why a transition was chosen.
- Avoiding side effects when evaluating multiple candidate transitions.

### Function metadata

If a DSL permits calling functions inside guards, the function registry can declare metadata:

~~~text
FUNCTION isEligible(customer)
  PURE
  DETERMINISTIC
  RETURNS Boolean
~~~

Functions that fetch external data can be modeled as preceding tasks or service activities, after which the guard checks the result saved in the process context.

### Time and nondeterminism

If checking deadlines is needed, use a recorded timestamp or a clock injected into the evaluation context. Avoid calling the system clock arbitrarily across multiple evaluations where changing time alters outcomes unpredictably.

## Transition actions and commit ordering

Guards determine whether a transition is valid; actions perform the work attached to the transition. The ordering between actions and state updates affects consistency.

A simple model:

~~~text
1. Receive event
2. Load process snapshot
3. Find candidate transitions
4. Evaluate guards
5. Select one transition
6. Execute transition actions
7. Validate target state invariants
8. Commit state and data
9. Publish outgoing events
~~~

However, if actions have external side effects, a database transaction cannot automatically roll everything back. An appropriate execution model is required.

### Prepare before commit

Some actions can run before commit to validate or prepare:
- Validate external references.
- Reserve resources.
- Calculate quotes.
- Verify signatures.

If prepare fails, the transition does not commit. If prepare creates a reservation, compensation is needed if commit fails.

### Commit state

State, process data, and event records usually need to be persisted consistently. Transactions or optimistic concurrency control can be used. Do not update state first and only later write required data if that creates an invalid state.

### After-commit action

Notifications, webhooks, or tasks that do not affect core validity can run after commit. A transactional outbox stores events in the same transaction as the state and publishes them asynchronously.

### Action failure

Behavior when an action fails must be specified:
- Keep the old state.
- Retry the action.
- Move to an error state.
- Execute compensation.
- Mark the transition pending.
- Require manual intervention.

A workflow should not report that it transitioned states if a mandatory action has not completed when semantics require that action to succeed before commit.

## Atomicity and race conditions

Two events can arrive nearly simultaneously and both try to transition a process out of its current state. For example, `PaymentCaptured` and `CancelRequested` are processed concurrently while an order is `Approved`.

If both workers read `Approved`, both may evaluate their guards as true and try to commit different states.

### Optimistic concurrency

The process has a version incremented on every commit:

~~~text
ProcessSnapshot
  id
  state
  version
  data
~~~

A transition commit succeeds only if the current version still equals the version that was read. If the version changed, the worker must reload and re-evaluate the event against the new state.

### Serialization per process

Another approach is processing events sequentially per process ID. This simplifies state transitions but can limit throughput if a single process receives many events.

### Idempotency

Events can be delivered repeatedly due to network or broker retries. Each event should have a stable ID; the engine records processed events so it does not commit the same transition multiple times.

External actions also need idempotency keys if they can be retried.

### Exactly-once and at-least-once

In distributed systems, guaranteeing end-to-end exactly-once is usually difficult. Workflow engines commonly use at-least-once delivery combined with idempotent processing, deduplication, and transactional state updates.

Do not assume an event arrives only once. Transition conditions and actions must be safe against duplicates by contract.

## Timeouts and deadlines as transition conditions

Workflows often need to react when a state or task waits too long.

Example:

~~~text
STATE ApprovalPending {
  TIMEOUT 48 HOURS
  ON TIMEOUT
    WHEN approval.status == "PENDING"
    -> Escalated
}
~~~

A timeout can:
- Transition to Escalated.
- Create a reminder.
- Cancel a task.
- Route the process to ManualReview.
- Flag an SLA breach.
- Trigger compensation.

### Timeout is not the only guard

A timer event only indicates that the wait duration expired. A guard must verify that the process is still in the relevant state and the condition has not been resolved.

For example, an approval timer might arrive after the approval already completed. If the engine does not check the current state and version, a stale timer could transition an `Approved` process to `Escalated`.

### Absolute deadlines and durations

Distinguish between:
- Duration: wait 48 hours from entering the state.
- Absolute deadline: must complete before a timestamp.
- Business duration: 2 business days, excluding holidays.
- Calendar event: until a specific time in a timezone.

Business calendars and timezones must be specified to prevent differing outcomes across environments.

### Timer persistence

Timers need to be durably persisted so processes still wake up after restarts. Timer events should be tied to a process ID, state instance, or token ID so the engine knows which timers remain valid.

If a process leaves a state early, the timer must be canceled or verify upon firing that it still applies.

## Retry, error transitions, and compensation

A transition can fail because a service is temporarily unavailable, data is invalid, or business conditions no longer hold.

### Retry policy

A retry policy can specify:

~~~text
RETRY
  MAX_ATTEMPTS 5
  INITIAL_DELAY 2 SECONDS
  BACKOFF EXPONENTIAL
  MAX_DELAY 1 MINUTE
  JITTER true
~~~

Retries suit transient errors like timeouts or throttling. Permanent errors like invalid input or permission denied should not be retried.

### Error state

Workflows can have dedicated states:
- Failed.
- RetryPending.
- ManualIntervention.
- CompensationPending.
- Compensated.

An error transition can be described as:

~~~text
ON PaymentFailed(error)
  WHEN error.isRetryable -> RetryPending
  WHEN error.isPermanent -> PaymentRejected
~~~

An error taxonomy and mapping from connector errors to domain errors must be defined.

### Compensation

In long-running workflows, earlier steps may have committed side effects. If a later step fails, transaction rollback cannot undo all external systems.

Compensation is a compensating business action:
- Release inventory reservation.
- Cancel shipment request.
- Refund payment.
- Revoke temporary access.

Compensation does not necessarily restore the exact initial physical state. For example, a refund creates a new transaction rather than deleting the captured payment.

### Saga

A saga consists of steps with corresponding compensating actions:

~~~text
ReserveInventory
      |
      v
CapturePayment
      |
      v
CreateShipment
      |
      v
CompleteOrder
~~~

If CreateShipment fails, the workflow can refund payment and then release inventory. Guards decide which compensation matches the state and outcome of each step.

### Compensation condition

Not every error requires compensation. Compensation may be needed only when side effects have completed:

~~~text
WHEN payment.captureStatus == "CAPTURED"
 AND shipment.status == "FAILED"
 -> RefundPayment
~~~

Compensation state must be recorded to avoid duplicate execution or omissions.

## State hierarchy and nested transition conditions

Large workflows can have nested states to reuse common rules.

Example:

~~~text
STATE OrderProcessing {
  STATE Payment {
    STATE Pending
    STATE Authorized
    STATE Captured
  }

  STATE Fulfillment {
    STATE Waiting
    STATE Picking
    STATE Shipped
  }
}
~~~

A parent-level transition can apply to multiple child states, such as `CancelRequested`. Rules must specify:
- Whether child or parent transitions take priority.
- Whether parent state guards are evaluated first.
- How ancestor entry/exit actions execute.
- Whether history states are restored.
- Which exit actions run when transitioning from a child state outside the hierarchy.

### Internal and external transitions

External transitions exit a state and enter a target state, potentially running exit/entry actions. Internal transitions handle events inside a state without leaving the parent state.

The same source and target can yield different semantics when a state hierarchy exists. A DSL needs to represent transition types explicitly or define a default rule.

### History state

A history state allows returning to the previous child state when a composite state is reopened. Guards can decide whether to restore history or restart from the initial child.

History must be persisted durably if the workflow has to recover after restarts.

## Parallel states and synchronization conditions

A workflow can run multiple branches concurrently, such as identity verification, credit check, and inventory check.

~~~text
STATE Review {
  PARALLEL {
    identityCheck
    creditCheck
    inventoryCheck
  }

  WHEN allCompleted -> Ready
  WHEN anyRejected -> Rejected
}
~~~

Transition conditions can depend on:
- All branches completing.
- One branch failing.
- A subset completing.
- Timeout.
- Aggregated results.

### Join condition

A join condition defines when parallel branches are considered sufficient to proceed, such as all-of, any-of, or quorum.

If using any-of, remaining branches must be handled: cancel, continue in the background, or compensate. If using quorum, the outcome when too few branches complete before the deadline must be defined.

### Races between branches

Two branches can finish nearly simultaneously and both trigger transitions. The engine needs to synchronize the join and guarantee the transition commits only once.

### Partial failure

One branch failing does not necessarily fail the entire workflow. A DSL can permit fallbacks or manual review. Guards need to inspect individual branch states and the aggregation policy.

## Transition conditions based on external data

Workflows may need information from APIs, message brokers, or other systems. Guards should read data that has been brought into the process context via a controlled activity.

Example:

~~~text
TASK verifyCredit
  CALL creditService.check(applicant.id)
  STORE result AS creditResult

TRANSITION accept
  FROM CreditReview
  TO Accepted
  ON CreditCheckCompleted
  WHEN creditResult.score >= 700
~~~

This separates side effects and network I/O from guards.

### Data snapshots

If a guard reads external data directly on every evaluation, the same event could yield different results as the external service changes. The result or version of data used for decisions should be persisted.

### Staleness

Data can expire. Guards can require:
- Result has a timestamp within limits.
- Source version matches.
- Verification has not been revoked.
- External status is still valid.

If a refresh is required, the workflow should run a new activity and then evaluate the guard on the fresh result.

### Timeouts and service failures

An external service timeout should not be treated as a business `false` result. It is a technical error or unknown state. The workflow can move to `RetryPending` or `WaitingForExternalService`.

### Event correlation

Events from external systems must be correlated with a verified process ID or business key. An event for one order must never update another order's process just because the payload contains an unverified ID.

## Authorization in transition conditions

Some transitions may only be executed by authorized actors.

Example:

~~~text
TRANSITION approveInvoice
  FROM Submitted
  TO Approved
  ON ApproveRequested
  WHEN actor.authenticated
   AND actor.hasPermission("invoice.approve")
   AND actor.id != invoice.createdBy
~~~

Authorization guards can check:
- Authenticated identity.
- Role or permission.
- Resource scope.
- Separation of duties.
- Tenant membership.
- Amount or business-type limits.
- Delegation or approval chain state.

### Checking permissions at commit time

Permissions can be revoked between guard evaluation and transition commit. For sensitive operations, permissions must be checked near commit time or use an authorization decision with explicit version/expiry.

### Do not trust self-declared client context

Actor identity, tenant, and permissions must come from a trusted runtime context or authorization service. Clients can send requests and metadata, but must never self-assert their roles.

### Audit decisions

For critical transitions, audits can record:
- Actor.
- Transition ID.
- Process ID.
- Decision outcome.
- Policy version.
- Timestamp.
- Correlation ID.

It is not necessary to log all sensitive data used in the guard.

## Transition selection in the engine

An engine needs a deterministic algorithm to handle events and candidate transitions.

A general pipeline:

~~~text
Receive event
    |
    v
Load current process snapshot
    |
    v
Find transitions for current state and event
    |
    v
Check transition eligibility
    |
    v
Evaluate guards
    |
    v
Resolve priority / ambiguity
    |
    v
Validate authorization and invariants
    |
    v
Execute prepare actions
    |
    v
Commit state transition
    |
    v
Run after-commit actions
    |
    v
Persist outcome and emit events
~~~

### Candidate selection

The engine first filters transitions by source state and trigger. There is no need to evaluate every guard of every transition in the entire workflow.

### Guard evaluation context

A context can include:

~~~text
TransitionContext
  processSnapshot
  currentState
  incomingEvent
  actor
  clock
  serviceResults
  tenantContext
  schemaVersion
~~~

The context must be immutable during a single evaluation so guards are compared against the same data. If data changes, the engine must create a new snapshot and re-evaluate.

### No matching transition

If no transition matches, the engine can:
- Ignore the event per policy.
- Buffer the event as pending.
- Report an invalid transition.
- Route to an error handler.
- Mark the event irrelevant.
- Wait for another condition or event.

Unmatched events should not default to fatal errors. Some events may be valid but arrive before the workflow is ready.

### Guard evaluation error

Distinguish between:
- No candidates.
- Candidate with guard false.
- Guard unknown.
- Guard threw an error.
- Multiple guards true.
- Transition rejected by authorization.
- Commit failed due to concurrency.

Diagnostics and logs must keep these outcome categories separate.

## DSL syntax and data model for guards

A DSL can use declarative syntax:

~~~text
TRANSITION release
  FROM QualityCheck
  TO Released
  ON InspectionCompleted
  WHEN inspection.result == "PASS"
   AND inspection.defectCount == 0
  PRIORITY 20
  DO publishArtifact()
~~~

The parser can produce a model:

~~~text
TransitionDeclaration
  id: Identifier
  source: StateReference
  target: StateReference
  trigger: TriggerExpression
  guard: Optional<BooleanExpression>
  priority: Optional<Integer>
  actions: List<ActionDeclaration>
  sourceSpan: SourceSpan
~~~

Guard expressions should use a dedicated AST with typed nodes:

~~~text
BooleanExpression
  Comparison
  LogicalAnd
  LogicalOr
  LogicalNot
  FunctionCall
  PropertyAccess
  Literal
  CollectionPredicate
  OptionalAccess
~~~

### Static type checking

The compiler needs to verify that guards have a Boolean type or a DSL-supported condition type. Standalone numeric or string expressions should not be implicitly treated as truthy unless the language defines coercion.

Invalid example:

~~~text
WHEN order.total
~~~

If `total` is Decimal, the guard must compare against a value or use an explicit predicate:

~~~text
WHEN order.total > 0
~~~

### Name resolution

Property accesses must resolve against the process context schema. If `order.approvalLimt` has a typo, the language server can report an unknown property before the workflow runs.

### Source mapping

Each guard node should preserve its source span so runtime errors or decision explanations can point back to the original expression. This helps operators identify which condition blocked the transition.

### Function allowlist

If guards are stored or sent from untrusted sources, function calls must resolve through an allowlisted registry. Expressions should not be able to invoke arbitrary methods on runtime objects.

## Integration with state machines and workflow patterns

Transition conditions are the foundation of state machines. A workflow DSL can support patterns such as sequence, choice, parallel split, synchronization, event wait, retry, and compensation.

### Sequence

Steps execute one after another. Guards can decide whether to proceed to the next step or branch elsewhere.

### Choice

A decision node chooses a branch based on guards. Multiple simultaneous true guards and default branches must be handled.

### Parallel split and join

Multiple branches are activated concurrently. Join conditions determine when the process can continue.

### Event wait

The process waits for an external event. Triggers and correlation policies determine which events are accepted.

### Retry loop

A task can loop back to a retry state on transient errors when attempts are within limits. Guards check retry count, error class, and deadline.

### Compensation

When a later step fails, the workflow can run compensating actions based on steps that have already committed.

### Human task

Transitions can depend on user decisions, deadlines, permissions, and separation of duties. Events from UIs must be authenticated and idempotent.

## Persistence and workflow recovery

Long-running workflows can span hours, days, or months. States, process data, timers, and events must be durably persisted.

### Persisting state and version

A process record can contain:
- Process ID.
- Current state or active tokens.
- Process data.
- Version.
- Last processed event ID.
- Pending timers.
- Active task IDs.
- Correlation metadata.

### Event history

Event history helps reconstruct why a workflow reached its current state. It can store:
- Event received.
- Candidate transitions.
- Guard outcomes per policy.
- Selected transition.
- Committed state.
- Action outcomes.
- Retries or compensations.

It is not necessary to store all guard values if they are sensitive. Decision codes, policy versions, and references to protected audit data can be stored instead.

### Recovery

After restart, the engine loads process snapshots, restores timers and tasks, and resumes processing events. Guards need to be evaluated on persisted contexts or versioned data so outcomes do not change unexpectedly.

### Replay

Replaying events can be useful for debugging and migration. However, replaying real side effects is dangerous. A simulation or dry-run mode is needed, where external actions are blocked or mocked.

### Durable timer

Timers must be persisted alongside state/version or carry a dedicated token. When a process changes states, old timers must be canceled or become stale. When a timer event is processed, the engine re-verifies the state before committing.

## Versioning and workflow definition changes

A workflow definition can change while many processes are running. A process created under an old version may need to continue under old semantics.

Questions to settle:
- Do process instances pin their definition version?
- Are instances automatically migrated to new versions?
- How are removed or renamed states handled?
- Do changed guard expressions affect waiting processes?
- How are in-flight timers and tasks mapped?
- Are event schemas compatible?

### Definition version pinning

A safe approach is pinning each process instance to the workflow definition version at creation time. The process continues under that version until completion or deliberate migration.

### Migration

Migration can change state mappings, process data, or pending activities. It needs to check invariants of the target workflow and log an audit record. You should not simply rename a state in the database without handling pending timers, tasks, and events.

### Guard semantics version

If functions, the type system, or null semantics change, the same guard expression can return different results. Workflow versions need to encompass semantics or dependency versions that affect decisions.

## Diagnostics and explaining transition decisions

When a transition does not occur, operators need to know why.

A decision record can include:

~~~text
TransitionDecision
  processId
  eventId
  currentState
  candidateTransitions[]
  guardResults[]
  selectedTransition
  outcome
  reasonCode
  definitionVersion
  processVersion
  timestamp
~~~

Example explain output:

~~~text
Event: ApprovalGranted
Current state: Submitted

Candidate: approveStandard
  Guard: order.total <= actor.approvalLimit
  Result: false

Candidate: approveSenior
  Guard: actor.hasRole("SENIOR_APPROVER")
  Result: true

Selected: approveSenior
Target state: Approved
~~~

### Diagnostics when a guard is false

A guard evaluating to false is not necessarily an error. However, if an event cannot be processed due to an unmet condition, the engine can provide reason codes such as:
- MISSING_REQUIRED_DATA.
- ACTOR_NOT_AUTHORIZED.
- LIMIT_EXCEEDED.
- DEADLINE_EXPIRED.
- EXTERNAL_RESULT_PENDING.

Do not always expose all internal data back to clients. Explanations must respect access permissions and masking.

### Guard trace

For complex workflows, an evaluation tree can be logged:

~~~text
AND
  customer.isActive = true
  OR
    order.total < 1000 = false
    actor.isSupervisor = true
  RESULT = true
~~~

Guard traces help during debugging, but may contain sensitive data. Retention policies, redaction, and view permissions are required.

### Observability

Metrics to track:
- Transitions evaluated.
- Transitions succeeded.
- Guard false/unknown/error counts.
- Ambiguous decision count.
- Events not matching state.
- Timeout and retry counts.
- Transition latency.
- Compensation failures.
- Process stuck duration.

Metric labels should be controlled transition categories or workflow versions, not process IDs or raw business keys.

## IDE and Language Server integration

A workflow DSL can provide static support so designers catch errors before runtime.

Useful features:
- Completion for state names, events, and process properties.
- Hover explanations for guard types and semantics.
- Diagnostics for non-existent target states.
- Checking that guards return Boolean.
- Warnings for unreachable transitions.
- Detecting states with no exit path.
- Detecting always-false guards or transitions shadowed by higher priorities.
- Checking if multiple transitions can simultaneously be true.
- Go to definition from state references.
- Find references for events and states.
- Previewing state graphs and decision branches.

### Static reachability

The compiler can build a graph from states and transitions to detect states unreachable from the initial state. However, graph reachability does not prove a guard can be satisfied. An edge may exist while its guard is always false.

### Guard satisfiability

For simple expressions, an analyzer can detect contradictions like `amount > 100 AND amount < 50`. With arbitrary functions or external data, it cannot always be proven.

Diagnostics should distinguish:
- Definitely unreachable.
- Possibly unreachable.
- Unknown because of dynamic data.
- Guard may overlap with another transition.

### Visual state graph

The editor can render a state graph with:
- State nodes.
- Transition edges.
- Guard labels.
- Event triggers.
- Priorities.
- Terminal states.
- Timeout and error paths.

Selecting an edge can open the guard expression in source. Selecting a state can display entry/exit actions and invariants.

## Testing transition conditions

Guards and transitions must be tested independently, in integration, and under concurrent scenarios.

### Unit tests for guards

Each guard should have test cases for:
- Condition true.
- Condition false.
- Null or missing data.
- Boundary values.
- Invalid data types.
- Evaluation errors.
- Timezone and deadline boundaries.
- Actor with and without permission.

Example with a limit:

~~~text
WHEN order.total <= approvalLimit
~~~

Test `total` less than, equal to, and greater than `limit`, as well as cases where either value is missing.

### Transition tests

Verify:
- Correct source state allows the transition to be evaluated.
- Wrong source state prevents the transition from running.
- Correct event triggers it.
- Guard false preserves the current state.
- Guard true moves to the right target.
- Actions run in the right order.
- Target invariants are verified.
- Duplicate events do not repeat side effects.
- No-match is handled according to policy.

### Decision table testing

With multiple conditions, a decision table covers important combinations:

| Customer active | Amount within limit | Approver role | Outcome |
|---|---|---|---|
| Yes | Yes | Yes | Approve |
| Yes | No | Yes | Senior review |
| Yes | Yes | No | Reject or wait |
| No | Any | Any | Block submission |

It is not necessary to test every combination if the number of conditions is huge, but meaningful branches and boundaries must be covered.

### Property-based testing

Random process data and events can be generated to verify invariants:
- Cannot enter Paid if payment is not captured.
- Cannot enter Approved if the actor lacks permission.
- A process never has two terminal states simultaneously.
- An event ID is committed at most once.
- Every transition preserves state invariants.
- Retry count does not exceed the limit.

### Concurrency tests

Concurrently dispatch:
- Two approval events.
- `PaymentCaptured` and `CancelRequested`.
- Two identical timer events.
- Old and new events in reversed order.
- Two workers processing the same process version.

Verify optimistic locking, deduplication, idempotency, and state consistency.

### Recovery and replay tests

Restart the engine while a process is waiting for a timer, external task, or compensation. Confirm the process recovers the right state, loses no events, and does not repeat side effects outside policy.

Replays should run in a simulated environment and must not execute real external actions.

### Model-based testing

A simple reference state machine can be built and compared against execution traces of the workflow engine. This helps uncover discrepancies between specified semantics and runtime implementation.

## Common design mistakes

### Conflating triggers and guards

An event arriving does not mean business conditions are met. Separate triggers from guards so decisions can be controlled and explained.

### Putting side effects in guards

Guards can be evaluated multiple times. Sending emails or calling payments inside guards easily causes repeated side effects. Keep guards pure and place work in actions/tasks.

### Not defining null behavior

Missing data can cause guards to return unpredictable results or runtime errors. Specify Boolean/three-valued logic and UNKNOWN handling.

### Multiple transitions eligible at once

Without priorities, disjoint guards, or ambiguity errors, the engine may pick branches unstably. Clear selection semantics are needed.

### Checking permissions only in the UI

Clients can be spoofed or permissions revoked. Authorization must be verified at runtime and near commit time.

### Not controlling duplicate events

Message brokers can redeliver events. Without deduplication and idempotency, a transition can run multiple times.

### Not synchronizing state updates

Two workers can simultaneously transition a process from an old state. Use versioning, locks, or per-process serialization.

### Timers not checking current state

A stale timer can arrive after a process already left a state. When handling timeouts, verify state/version and timer tokens.

### Missing compensation

Multi-system workflows may have already created side effects before a later step fails. Define compensations and tracking states.

### Changing workflow definitions without versioning

Old processes may be evaluated with new guards or incompatible state mappings. Pin versions or migrate in a controlled manner.

### Not explaining why a transition was blocked

Operators only see a stalled process without knowing which guard returned false. Provide decision records and access-controlled diagnostics.

### Testing only the happy path

Boundaries, nulls, duplicate events, timeouts, concurrency, and recovery are where critical bugs surface. Test using decision tables and invariants.

## Process for designing transition conditions in a workflow DSL

A design process can follow these steps:

1. **Model states:** identify business-meaningful states, initial states, and terminal states.
2. **List events and triggers:** determine sources, payloads, correlation, and activation timing.
3. **Define guards:** write pure predicates over process context, actor, and task results.
4. **Identify invariants:** specify what must hold when entering, staying in, and leaving a state.
5. **Define actions:** separate side effects from guards and specify prepare/commit/after-commit ordering.
6. **Specify selection rules:** disjoint guards, priority, first-match, or ambiguity error.
7. **Define null/error semantics:** Boolean, UNKNOWN, missing data, and evaluation failures.
8. **Add timeouts and retries:** deadlines, timer persistence, retryable errors, and attempt limits.
9. **Design concurrency:** process versions, optimistic locking, idempotency, and event deduplication.
10. **Design compensation:** describe compensating actions and trigger conditions.
11. **Enforce authorization:** identity, permissions, tenant scope, and separation of duties.
12. **Design persistence/versioning:** process snapshots, event history, definition versions, and migrations.
13. **Provide diagnostics:** explain decisions, guard outcomes, source mapping, and audits.
14. **Integrate tooling:** static analysis, state graphs, completion, and transition previews.
15. **Test:** guard boundaries, decision tables, invariants, concurrency, recovery, and replay.

Each transition should have a readable contract: source state, trigger, guard, target, priority, action, possible errors, and behavior when ineligible. For critical transitions, explicitly record authorization, idempotency, and transaction requirements.

## Conclusion

Transition conditions decide when a workflow is allowed to move from its current state to the next state. In a workflow DSL, transitions typically combine source state, trigger, guard, target state, and action. Triggers prompt the engine to evaluate a transition; guards evaluate data and context; actions execute work after a transition is chosen; invariants protect state and process validity.

A reliable design must clearly define guard types and semantics, handle null and UNKNOWN, distinguish evaluation errors, control multiple eligible transitions, and keep guards pure to avoid side effects. The runtime must handle transactions, concurrency, duplicate events, timeouts, retries, compensation, authorization, persistence, and versioning.

Tooling such as static analysis, state graphs, diagnostics, and explain decisions helps designers understand why a transition can or cannot occur. Testing guards, decision tables, invariants, race conditions, and recovery ensures workflows continue functioning properly in both normal and failure scenarios. When these rules are clearly specified, a workflow DSL can describe complex business processes in a readable, verifiable, and reliably operable way.
