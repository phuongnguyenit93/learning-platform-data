# States and Transitions

In a workflow DSL, a program typically describes work that spans multiple steps, waits for events, calls external services, and reacts to results. A process does not only need to know which step executes next; it also needs to track which stage it is currently in, which conditions allow moving forward, and which events change the situation. Two central concepts for describing that behavior are **state** and **transition**.

A state describes the current condition of a workflow, a step, a request, or a business object. A transition is a rule that moves the system from one state to another when an event occurs and the relevant conditions are satisfied. For example, an order can move from PENDING to CONFIRMED when payment is accepted, or to CANCELLED when the user cancels before processing begins.

A workflow DSL typically allows declaring states, initial states, final states, triggering events, guard conditions, actions, and transition rules. The runtime interprets those declarations to drive the process. An explicit model helps prevent invalid states, handle errors and retries, and create an observable, auditable history.

This lesson covers state modeling, state machines, transitions, events, guards, actions, workflow lifecycles, parallel and hierarchical states, timeout and error handling, consistency, state persistence, versioning, security, testing, and how to design a workflow DSL with clear state semantics.

## 1. What is a state?

A state is a description of the current condition of an object or process at a point in time.

For example, an order may have the states:

~~~text
PENDING
CONFIRMED
PAID
FULFILLED
CANCELLED
FAILED
~~~

An order processing workflow may have:

~~~text
CREATED
VALIDATING
WAITING_FOR_PAYMENT
PROCESSING
COMPLETED
REJECTED
~~~

A state answers the question: where is the system in the business lifecycle? It can determine which actions are permitted, which events are accepted, and which step can run next.

### 1.1. A state is more than just a label

A state typically has multiple pieces of related information:

- State identifier.
- Current data or context.
- Events that can be received.
- Allowed transitions.
- Invariants that must be maintained.
- Entry actions or exit actions.
- Start or end timestamps of the state.
- Metadata for observability and auditing.

For example, WAITING_FOR_PAYMENT may hold `paymentRequestId`, expiration timestamp, request attempt count, and a correlation ID to receive the response from the payment gateway.

### 1.2. State and status

In practice, state and status are sometimes used interchangeably. They can be distinguished as follows:

- State is part of the behavioral model and defines valid transitions.
- Status is usually a field representing the current condition in data or the user interface.

For example, a state machine defines that an order can only move from PENDING to CONFIRMED after validation. The `status` field in the database stores the value PENDING or CONFIRMED.

An unconstrained status field can hold any value if there are no constraints. A state machine establishes rules for which values are allowed and how transitions happen.

### 1.3. Current state and state history

The current state is the latest result of processing. State history records the transitions:

~~~text
10:00 CREATED
10:01 VALIDATING
10:02 WAITING_FOR_PAYMENT
10:05 PAYMENT_CONFIRMED
10:05 PROCESSING
10:08 COMPLETED
~~~

History is useful for auditing, error investigation, processing-time reporting, and reconstructing progress. You should not store only the final state if the business needs to know the preceding steps.

## 2. State machine

A state machine is a model that describes a system using a set of states and rules for moving between them. A finite state machine typically has:

- A set of states.
- An initial state.
- A set of final or accepting states.
- A set of events.
- Transition rules.
- Guard conditions.
- Actions executed upon transition.

A simple model:

~~~text
             submit
   +-------+ ---------> +---------+
   | DRAFT |            | PENDING |
   +-------+ <--------- +---------+
       |       edit          |
       |                     | approve
       | cancel              v
       v                 +----------+
   +-----------+         | APPROVED |
   | CANCELLED |         +----------+
   +-----------+              |
                              | complete
                              v
                         +-----------+
                         | COMPLETED |
                         +-----------+
~~~

The diagram illustrates only part of the lifecycle. A real model also needs to define rejection branches, errors, timeouts, and permissions for executing transitions.

### 2.1. State set

The state set is the set of states declared for a machine. Each state needs a unique name or ID within the scope of the machine.

~~~text
state DRAFT
state SUBMITTED
state APPROVED
state REJECTED
state COMPLETED
~~~

You should not create a state just to represent auxiliary information that can be stored in a data field. States should reflect stages or modes that change the behavior of the workflow.

### 2.2. Initial state

The initial state is the state an instance receives when it is created.

~~~text
initial state DRAFT
~~~

A machine typically has exactly one initial state per active state region. If a DSL allows multiple initial states, deterministic selection rules are required.

### 2.3. Final state

A final state indicates that the machine or workflow has ended in a business sense.

~~~text
final state COMPLETED
final state REJECTED
final state CANCELLED
~~~

A final state does not necessarily mean all resources have been released or all notifications have been sent. The runtime needs to distinguish logical completion from post-processing work, if any.

### 2.4. Transition relation

The transition relation describes the source state, trigger, guard, and target state:

~~~text
transition DRAFT -> SUBMITTED
  on submit
~~~

Conditions can be added:

~~~text
transition SUBMITTED -> APPROVED
  on approve
  when reviewer.hasPermission
~~~

### 2.5. Determinism

A machine is deterministic in a context if the same state, the same event, and the same relevant data lead to a single deterministic outcome.

If two transitions match simultaneously, the runtime needs an explicit rule: reject ambiguous configurations, select by priority, or allow multiple parallel branches if the semantics support it. It should not rely on the accidental order of the declaration list.

## 3. What is a transition?

A transition is a rule that moves a machine from a source state to a target state. A transition is usually triggered by an event or trigger, may have a guard, and executes an action.

General structure:

~~~text
transition SOURCE -> TARGET
  on EVENT
  when GUARD
  do ACTION
~~~

Example:

~~~text
transition PENDING -> CONFIRMED
  on payment.accepted
  when payment.amount == order.total
  do markOrderConfirmed(order)
~~~

The transition is executed only when the workflow is in PENDING, the matching event is received, and the guard returns true.

### 3.1. Source state

The source state is the current state required by the transition. If the machine is not in this state, the event does not trigger that transition.

### 3.2. Trigger

The trigger specifies the event or condition that causes the transition to be evaluated. A trigger can be:
- Domain event.
- User command.
- Timer.
- Action result.
- Signal from an external system.
- Completion of a sub-workflow.

### 3.3. Guard

A guard is a Boolean condition that determines whether the transition is allowed to execute. Guards are usually evaluated before state-changing actions run.

### 3.4. Target state

The target state is the new state after the transition succeeds. The runtime needs to define when the state is updated relative to actions, transactions, and event emission.

### 3.5. Transition action

An action is work attached to a transition, such as updating data, writing an audit record, or sending a command. Actions can have side effects, so clear retry and error policies are needed.

### 3.6. Internal transition

An internal transition handles an event without changing state. It can update data or dispatch an action while the machine remains in the current state.

For example, while in WAITING_FOR_PAYMENT, a `payment.reminderRequested` event can send a reminder without changing state.

### 3.7. External transition

An external transition leaves the current state and enters another state. It can trigger the exit action of the source state and the entry action of the target state.

## 4. Event and trigger

An event represents something that has happened. A trigger is what causes the runtime to evaluate a transition. In many DSLs, events are the primary triggers.

Example:

~~~text
event PaymentAccepted {
  orderId: OrderId
  paymentId: PaymentId
  amount: Decimal
  occurredAt: Instant
}
~~~

An event carries the data needed for processing. A transition can use that payload in guards and actions.

### 4.1. Event vs. command

A command requests the system to perform an action; an event notifies that something has happened.

| Concept | Meaning | Example |
| --- | --- | --- |
| Command | Request to execute | ApproveOrder |
| Event | Fact that has occurred | OrderApproved |
| Trigger | What causes a transition to be evaluated | on OrderApproved |
| Action | Work to be performed | SendConfirmation |

A command can be rejected. An event usually represents an accepted outcome or an occurrence according to the producer's contract.

### 4.2. Event payload

A payload needs a schema and a version. An event can contain:
- Entity ID.
- Event ID.
- Correlation ID.
- Causation ID.
- Occurrence timestamp.
- Data version.
- Business attributes.

You should not put an entire large object into an event if consumers only need a few identifiers and necessary values.

### 4.3. Event correlation

A workflow can emit many requests and receive many responses. A correlation ID or business key helps determine which instance an event belongs to.

For example, `payment.accepted` needs to be linked with `orderId` and `paymentRequestId` to prevent a stale response from modifying a different order.

### 4.4. Event ordering

Events can arrive late or out of order. The runtime needs to define:
- Is ordering required per aggregate?
- Is there a sequence number?
- Are stale events ignored?
- Are events that arrive before the workflow is ready buffered or rejected?
- How are duplicate events handled?

### 4.5. Duplicate event

A message broker or network may cause the same event to be delivered multiple times. A workflow needs idempotency or deduplication to avoid executing transitions and side effects repeatedly by mistake.

### 4.6. Event with no matching transition

When an event arrives with no matching transition, the runtime can:
- Ignore and log it.
- Store it in a dead-letter or unmatched-event queue.
- Mark the instance as failed.
- Route to a default handler.
- Return a rejection result if the event is a command.

The policy must be explicitly configured and appropriate for the event type.

## 5. Guard condition

A guard is an expression that determines whether a transition is permitted. A guard should read current data and the event payload, then return a Boolean result.

Example:

~~~text
transition PENDING -> APPROVED
  on approveRequested
  when order.total <= approvalLimit
    and reviewer.role in [MANAGER, ADMIN]
~~~

### 5.1. Guards should be pure

A good guard does not mutate state, send messages, or perform side effects. If a guard has side effects, the runtime may call it multiple times during retries or when checking candidate transitions, leading to unpredictable behavior.

### 5.2. Guards can use the event payload

~~~text
transition WAITING_FOR_PAYMENT -> PAID
  on payment.accepted
  when event.orderId == order.id
    and event.amount == order.total
~~~

The condition links the event to the right instance and checks the payment amount.

### 5.3. Guards and permissions

A guard can express business conditions such as the reviewer belonging to an approver group. However, access permissions must be verified at an authoritative service. You should not rely on role data self-reported by the client.

### 5.4. Multiple guards with the same trigger

There can be multiple transitions listening for the same event:

~~~text
transition SUBMITTED -> APPROVED
  on reviewCompleted
  when event.decision == APPROVE

transition SUBMITTED -> REJECTED
  on reviewCompleted
  when event.decision == REJECT
~~~

If guards are mutually exclusive, the outcome is unambiguous. If multiple guards evaluate to true simultaneously, the runtime needs to report ambiguity or apply a declared priority.

### 5.5. Guard evaluating to false

A guard evaluating to false is not necessarily an error. It may mean the transition is not yet eligible. The runtime can continue searching for another transition, keep the event waiting, or reject the event depending on semantics.

You must distinguish a guard returning false from an error during guard evaluation, such as a null dereference or service timeout.

### 5.6. Complex guards

If a guard is long, extract it into a named predicate:

~~~text
predicate canApprove(order, reviewer) {
  order.total <= reviewer.approvalLimit
    and reviewer.active
}
~~~

Naming improves readability, testability, and reuse. Guards should still remain pure.

## 6. Entry action, exit action, and transition action

A state machine can attach actions at three points:

- Entry action: runs when the machine enters a state.
- Exit action: runs when the machine leaves a state.
- Transition action: runs as part of a specific transition.

Example:

~~~text
state WAITING_FOR_PAYMENT {
  onEntry:
    schedulePaymentTimeout(order.id, 15 minutes)

  onExit:
    cancelPaymentTimeout(order.id)
}

transition WAITING_FOR_PAYMENT -> PAID
  on payment.accepted
  do recordPayment(event.paymentId)
~~~

### 6.1. Entry action

Entry actions are typically used to start timers, record start timestamps, send notifications, or prepare state data.

It must be defined whether entry actions run before or after the state is durably persisted. If an action fails, the runtime can retry or move to an error state.

### 6.2. Exit action

Exit actions clean up resources or cancel work associated with the old state, such as canceling a timer when payment arrives.

Exit actions must be idempotent if the runtime is capable of retrying.

### 6.3. Transition action

Transition actions usually perform changes tied to the event, such as saving the payment result before transitioning to PAID.

It must be defined whether the action runs before or after updating the state and how recovery works if the action fails.

### 6.4. Execution order

A possible policy is:

1. Receive the event and identify candidate transitions.
2. Evaluate guards.
3. Run exit actions.
4. Run transition actions.
5. Persist the new state and data.
6. Run entry actions.
7. Emit post-transition events.

This is not a mandatory order for every runtime. A DSL needs to define transaction boundaries and commit points. The order affects retryability and consistency.

### 6.5. Asynchronous actions

An action may return a result after some duration. The runtime must define whether the transition is committed before waiting for the action or only completes when the action returns. For long-running actions, intermediate states such as PROCESSING or WAITING can be modeled.

## 7. State machine modeling in a workflow DSL

A DSL can provide syntax to declare a state machine directly.

~~~text
workflow orderLifecycle(order: Order) {
  initial state PENDING

  state CONFIRMED
  state PAID
  state FULFILLED
  state CANCELLED
  state FAILED

  final state FULFILLED
  final state CANCELLED
  final state FAILED

  transition PENDING -> CONFIRMED
    on confirm
    when order.isValid

  transition CONFIRMED -> PAID
    on payment.accepted

  transition PAID -> FULFILLED
    on shipment.delivered

  transition PENDING -> CANCELLED
    on cancel

  transition CONFIRMED -> CANCELLED
    on cancel
}
~~~

### 7.1. State declaration

State declarations define the valid value set. A type checker or validator needs to ensure every target state exists.

### 7.2. Transition declaration

Each transition references a source state and a target state. A validator needs to check that state names, triggers, guards, and actions are valid.

### 7.3. Initial and final

The initial state is used when creating an instance. Final states mark that an instance has completed. Final success should be distinguished from final failure if the system needs to report outcomes.

### 7.4. Default transition

Some machines can have a fallback transition when no specific transition matches. Fallbacks must be used carefully because they can mask invalid events.

### 7.5. Transition priority

If a DSL allows priorities, it needs to define whether smaller or larger numbers take precedence, how two transitions with equal priority are handled, and whether the ordering is deterministic.

### 7.6. Self-transition

A transition whose source and target are the same state can:
- Only run an action without invoking exit/entry.
- Leave the state and re-enter the state.
- Update data and reset timers.

These semantics differ. A DSL should distinguish internal transitions from external self-transitions.

## 8. State data and context

A state machine typically needs to store business data in a context. The state represents the stage; the context holds the information needed to evaluate guards and run actions.

Example:

~~~text
context OrderProcess {
  orderId: OrderId
  customerId: CustomerId
  total: Decimal
  paymentId: PaymentId?
  retryCount: Integer
  lastError: String?
}
~~~

### 8.1. State does not replace data

You should not create a separate state for every data value. Instead of creating a state `HAS_THREE_ITEMS`, store `itemCount` in the context if the count is just data.

States should represent modes that are meaningful to control flow.

### 8.2. State-dependent data

Some data is only meaningful in a specific state. For example, `paymentId` may be required after entering PAID. A validator can support per-state invariants:

~~~text
invariant state == PAID implies paymentId != null
~~~

### 8.3. Context mutation

Actions can update the context. It must be defined whether mutation is allowed directly or must go through commands or events. An immutable state transition model can create a new context instead of mutating the old object.

### 8.4. Context version

When persisting context, a version or revision can be used to detect concurrent updates. This is especially important when multiple workers process events for the same workflow instance.

### 8.5. Context schema evolution

Workflows can run for days or months. Context schemas need to be versioned and have migrations so old instances continue working when the DSL changes.

## 9. Workflow state and step state

A workflow typically has an overall state and individual states for each step.

### 9.1. Workflow state

A workflow can be in:
- CREATED.
- RUNNING.
- WAITING.
- SUSPENDED.
- COMPLETED.
- FAILED.
- CANCELLED.

### 9.2. Step state

Each step can be in:
- PENDING.
- READY.
- RUNNING.
- WAITING.
- RETRYING.
- COMPLETED.
- SKIPPED.
- FAILED.
- COMPENSATED.

### 9.3. Relationship between the two levels

A RUNNING workflow can contain multiple COMPLETED steps, one RUNNING step, and one PENDING step. A WAITING workflow may be waiting for an event at a specific step.

You should not infer workflow state from just a single step if there are parallel branches or optional steps.

### 9.4. Step transition

A step can have a lifecycle:

~~~text
PENDING -> READY -> RUNNING -> COMPLETED
                         |
                         +-> WAITING
                         |
                         +-> FAILED
                         |
                         +-> RETRYING
~~~

The runtime needs to specify when a step becomes READY, when it is scheduled, and when it is marked COMPLETED.

### 9.5. Skip and cancellation

SKIPPED may mean a branch condition did not select the step. CANCELLED may mean execution was aborted. The two states should not be merged if reporting and compensation need to distinguish them.

## 10. Hierarchical states

A state can contain substates. A hierarchical model helps avoid repeating common transitions.

Example:

~~~text
state PROCESSING {
  initial state VALIDATING
  state RESERVING
  state CHARGING
  final state DONE
}
~~~

PROCESSING is a composite state containing child states.

### 10.1. Composite state

A composite state can have its own entry/exit actions. When entering PROCESSING, the runtime enters the initial substate. When leaving a composite state, the order in which exit actions of the substate and composite state run must be defined.

### 10.2. Parent-level transitions

A transition declared at the PROCESSING level can apply to all substates, such as `cancel`. This avoids having to declare `cancel` from every child state.

### 10.3. Event bubbling

If a substate does not handle an event, the runtime can propagate the event up to the parent state to find a handler. Bubbling rules must be clearly defined, especially when both parent and child have matching transitions.

### 10.4. History state

A history state allows returning to the previous substate when re-entering a composite state. It can store:
- Shallow history: remembers the direct substate.
- Deep history: remembers the entire nested state structure.

History is useful when a workflow pauses and resumes, but it must be defined whether data and timers are restored.

### 10.5. Benefits and limitations

Hierarchy keeps models concise, but too many levels make it hard for readers to understand event processing order. It should be used when multiple states genuinely share behavior or form a meaningful business phase.

## 11. Parallel states and active regions

Some processes have independent branches running concurrently. A state machine can support orthogonal regions or parallel states.

For example, after confirming an order, the system can simultaneously prepare shipping and issue an invoice:

~~~text
state PROCESSING {
  parallel {
    region shipping {
      initial state PREPARING
      state SHIPPED
    }

    region invoicing {
      initial state CREATING
      state ISSUED
    }
  }
}
~~~

### 11.1. Parallel region

Each region has its own child state machine. The workflow may require all regions to finish before transitioning to COMPLETED.

### 11.2. Join condition

A join condition defines when parallel branches have reached the required states:

~~~text
transition PROCESSING -> COMPLETED
  when shipping.state == SHIPPED
    and invoicing.state == ISSUED
~~~

### 11.3. Race condition

Two events may arrive nearly simultaneously and both try to change state or context. The runtime needs serialization, optimistic locking, or transactions to protect invariants.

### 11.4. Failure in one branch

If shipping fails while invoicing has already completed, the workflow needs a policy:
- Retry the shipping branch.
- Cancel the invoicing branch if possible.
- Run compensation.
- Mark the workflow as needing manual handling.

### 11.5. Cancellation propagation

When a workflow is canceled, running branches need to receive a cancellation signal. Not every external action can stop immediately, so states like CANCELLING or CANCEL_REQUESTED may be needed before reaching CANCELLED.

## 12. Timeout and timer transitions

A workflow may need to transition states when a wait duration expires.

Example:

~~~text
state WAITING_FOR_PAYMENT {
  after 15 minutes -> PAYMENT_EXPIRED
}
~~~

### 12.1. Timer trigger

A timer can be measured from:
- Entering the state.
- Starting the workflow.
- A timestamp in the context.
- An external schedule.

Timezones and daylight saving time handling must be specified if calendar time is used.

### 12.2. Deadline and duration

A duration is a time span such as 15 minutes. A deadline is an absolute point in time. A workflow can store the deadline and compute the remaining time upon restart. You should not rely solely on in-memory timers if an instance must survive process restarts.

### 12.3. Timer cancellation

When leaving WAITING_FOR_PAYMENT because payment arrived, the timer must be canceled or marked stale. If a timer event is still delivered afterward, a guard must prevent it from turning a PAID order into EXPIRED.

### 12.4. Timeout transition

A timeout can be a separate transition:

~~~text
transition WAITING_FOR_PAYMENT -> PAYMENT_EXPIRED
  on payment.timeout
~~~

The timeout event should carry the instance ID, timer ID, and a generation or token to recognize stale timers.

### 12.5. Clock and testing

To test timers, the runtime should allow injecting a mock clock or scheduler. There is no need to wait 15 real minutes to test a timeout transition.

## 13. Retry, errors, and recovery states

Actions can fail due to network issues, temporary service unavailability, or invalid data. A workflow needs to distinguish retryable errors from errors that cannot recover automatically.

### 13.1. Retry state

A step can transition:

~~~text
RUNNING -> FAILED_TEMPORARY -> RETRY_WAIT -> RUNNING
~~~

Or the runtime keeps the state as RUNNING and manages attempts separately. Either way, the state must reflect that a retry is in progress.

### 13.2. Retry policy

A policy can declare:

~~~text
retry {
  maxAttempts: 5
  initialDelay: 2 seconds
  multiplier: 2
  maxDelay: 1 minute
  jitter: true
}
~~~

Backoff reduces pressure on a failing service. Jitter prevents many workflows from retrying simultaneously.

### 13.3. Error classification

Errors can be classified as:
- Transient: timeouts, temporary connection drops.
- Permanent: invalid data, non-existent account.
- Business rejection: valid business refusal.
- Technical failure: runtime error or bug.
- Unknown: not yet classified.

You should not retry all errors the same way. Retrying permanent errors wastes resources and can create unwanted side effects.

### 13.4. Error transition

A state machine can define transitions when an action fails:

~~~text
transition CHARGING -> PAYMENT_FAILED
  on action.failed
  when error.kind == PERMANENT
~~~

Transient errors can route to RETRY_WAIT; permanent errors can terminate or route to manual handling.

### 13.5. Dead-letter and manual intervention

After maximum retries, a workflow can transition to MANUAL_REVIEW or DEAD_LETTER. The cause, attempt count, relevant input, and correlation ID must be stored for operators to handle.

### 13.6. Compensation

If an earlier step produced a side effect and a later step fails, the workflow may need compensating actions. For example, if inventory was reserved but charging payment fails, the system can release the inventory.

Compensation is not automatic database rollback; it is a separate business action and can also fail. Every compensation needs idempotency, timeouts, retries, and auditing.

## 14. Transactions and transition consistency

A transition can update context, persist state, and emit events. These operations need a consistency policy.

### 14.1. Atomic state change

A logical transition may need to ensure:
- The source state is still valid at commit time.
- Guards are evaluated on consistent data.
- Internal actions and context updates are consistent.
- The target state is persisted.
- Emitted events are neither lost nor unintentionally duplicated.

### 14.2. Optimistic concurrency

Each instance can have a version. When handling an event, the runtime reads version `v`, computes the transition, and writes conditionally on the version still being `v`. If another worker updated it first, the operation conflicts and must re-read or retry.

### 14.3. Compare-and-set

A transition can be persisted conditionally:

~~~sql
UPDATE WorkflowInstance
SET state = 'PAID', version = version + 1
WHERE id = :id
  AND state = 'WAITING_FOR_PAYMENT'
  AND version = :expectedVersion;
~~~

If the updated row count is 0, the state has already changed or the version no longer matches.

### 14.4. Transactional outbox

If a transition updates a database and needs to publish an event to a message broker, the two operations are not automatically atomic across separate systems.

The transactional outbox stores events to be published in the same transaction as the state update. A separate publisher sends outbox records to the broker and marks them as sent.

### 14.5. Exactly-once and delivery reality

Many messaging systems provide at-least-once delivery. Workflows should be designed with idempotent handlers, event deduplication, and transactional state updates rather than assuming events arrive strictly once.

### 14.6. State commit and external actions

An HTTP request or payment operation cannot automatically participate in a local database transaction. Intermediate states, idempotency keys, timeouts, and reconciliation must be designed to handle ambiguous external outcomes.

## 15. Persistence and workflow recovery

Long-running workflows need to persist state and context so they can resume after process restarts.

### 15.1. Data to persist

A workflow instance may persist:
- Instance ID.
- Workflow definition ID and version.
- Current state.
- Context data.
- Active timers.
- Pending events or subscriptions.
- Attempt and retry metadata.
- Parent/child instance IDs.
- Version or revision.
- Timestamps.
- Error and correlation metadata.

### 15.2. Checkpoint

A checkpoint is durably saved state at a point in time. The runtime can restore an instance from a checkpoint and continue waiting for events or running the next step.

### 15.3. Restart recovery

When the runtime restarts:
1. Load unfinished instances.
2. Check workflow definition versions.
3. Restore context and state.
4. Restore timers or subscriptions.
5. Detect in-flight actions that were interrupted.
6. Apply resume, retry, or reconciliation policies.
7. Continue processing events.

You should not automatically re-run every action in the RUNNING state if the action has side effects and lacks idempotency.

### 15.4. Event sourcing

Some systems store an event sequence instead of only storing state snapshots. Current state is reconstructed by replaying events.

Event sourcing supports auditing and temporal reconstruction, but requires stable event schemas, migrations, and snapshots to avoid overly slow replays.

### 15.5. Snapshot and history

Snapshots reduce replay cost. Event history still needs to be retained according to retention and security policies. It must be defined which data can be deleted or anonymized after a retention period.

## 16. Workflow versioning and state migration

A workflow definition can change while old instances are still running. This is an important issue for long-running workflows.

### 16.1. Definition version

Each workflow definition should have an ID and an immutable version once released:

~~~text
workflow orderProcess version 3 {
  ...
}
~~~

New instances use the current version. Old instances can continue on their launch version or be migrated according to policy.

### 16.2. State changes

Changes can include:
- Adding a state.
- Removing a state.
- Renaming a state.
- Adding or removing transitions.
- Changing guards.
- Changing actions.
- Changing context schemas.
- Changing retry or timeout policies.

Not every change is compatible with running instances.

### 16.3. Renaming a state

If an instance stores the state `PAYMENT_PENDING` and a new definition renames it to `WAITING_FOR_PAYMENT`, the runtime needs an alias or migration mapping. Otherwise, old instances cannot resolve their current state.

### 16.4. Adding a new state

Adding a state can be compatible with old instances if old instances are never in that state. However, new events or new transitions can alter how old instances behave if the definition is updated in place.

### 16.5. Migration function

A migration from an old version to a new one can be defined:

~~~text
migration orderProcess from 2 to 3 {
  mapState PAYMENT_PENDING -> WAITING_FOR_PAYMENT
  renameContextField paymentRef -> paymentId
}
~~~

Migration needs to verify that states and context can be converted while preserving source history for auditing.

### 16.6. Pinning and rolling upgrade

Instances can be pinned to the definition version that created them. This reduces risk, but requires the runtime to remain compatible with multiple versions. Rolling migrations require clear procedures and observability.

## 17. Invariants and state validity

An invariant is a condition that must always hold within a state or across the entire machine.

Example:

~~~text
invariant state == PAID implies paymentId != null
invariant state == FULFILLED implies shipmentId != null
invariant retryCount >= 0
~~~

### 17.1. State invariant

A state invariant only needs to hold when the instance is in the corresponding state. When transitioning into the state, the runtime or validator checks the condition.

### 17.2. Global invariant

A global invariant holds in every state:

~~~text
invariant orderId != null
invariant total >= 0
~~~

### 17.3. Transition invariant

A transition can have preconditions and postconditions:

~~~text
transition WAITING_FOR_PAYMENT -> PAID
  on payment.accepted
  require event.amount == total
  ensure paymentId == event.paymentId
~~~

Preconditions check before the transformation; postconditions check the state after the transformation.

### 17.4. Where are invariants checked?

Invariants can be checked:
- Upon instance creation.
- Before a transition.
- After a transition.
- Before commit.
- Upon instance recovery.
- During validation or testing.

For critical data, checking at the runtime or persistence boundary protects against non-compliant clients or workers.

### 17.5. Invariants and asynchronous data

If multiple tasks update context concurrently, invariants can be violated due to races. Transactions, locking, or instance-level command serialization are needed.

## 18. Statecharts and complex transition semantics

Simple state machines may not suffice for workflows with many branches and nested states.

### 18.1. Statechart

Statecharts extend state machines with:
- Composite states.
- Parallel regions.
- History states.
- Entry/exit actions.
- Internal transitions.
- Event hierarchies.

### 18.2. Transition priority

If multiple transitions match, precedence can be given to:
1. The most specific transition in a child state.
2. A transition in a parent state.
3. A transition with higher priority.
4. Default transitions.

This precedence order must be defined in the DSL rather than depending on AST traversal order.

### 18.3. Event propagation

An event can be handled in a substate and then bubble up to the parent if there is no handler. A transition on the parent can exit the entire composite state.

### 18.4. Completion transition

When all child states reach a final state, the composite state can emit a completion event or transition automatically. It must be defined whether completion runs entry/exit actions.

### 18.5. Internal event queue

Events emitted during transition processing can be queued for execution after commit. This avoids re-entrant transitions changing the state machine mid-action.

## 19. Sub-workflows and parent-child states

A workflow can invoke a child workflow to reuse processes.

~~~text
workflow processOrder(order) {
  step payment {
    call workflow collectPayment(order)
  }

  step shipping {
    call workflow arrangeShipping(order)
  }
}
~~~

### 19.1. Parent-child instance

The parent workflow stores child instance IDs and the state of each child workflow. The parent can wait for the child to complete, fail, or be canceled.

### 19.2. Completion mapping

Child outcomes can be mapped to parent events:

~~~text
on child.completed -> PAYMENT_COMPLETED
on child.failed -> PAYMENT_FAILED
~~~

### 19.3. Cancellation propagation

When a parent is canceled, the runtime can send cancellation to the child. The child needs its own cleanup and compensation policy.

### 19.4. Failure isolation

A failing child does not necessarily fail the parent immediately. The parent can retry, run an alternative branch, or move to manual review.

### 19.5. Deadlock and dependency cycles

Nested workflows can create wait cycles. Validators or the runtime must detect dependency cycles or bound workflow call depth.

## 20. Security and state transition permissions

Transitions can modify data or trigger critical actions. Not every actor should be allowed to execute every transition.

### 20.1. Actor and role

Actors can be modeled:

~~~text
transition SUBMITTED -> APPROVED
  on approve
  when currentActor.hasRole("APPROVER")
~~~

However, identity and roles must come from a trusted security context, not from an arbitrary payload.

### 20.2. Authorization before transition

The runtime needs to authenticate the actor and check permissions before running actions. If unauthorized, the transition is rejected and an audit event can be recorded.

### 20.3. Separation of duties

Some processes require that the creator cannot self-approve. Guards can check:

~~~text
when currentActor.id != request.createdBy
  and currentActor.hasRole("APPROVER")
~~~

### 20.4. State tampering

Clients should not be allowed to send a target state directly to update the database. Clients send valid commands or events; the runtime validates the transition graph before writing the state.

### 20.5. Audit trail

Sensitive transitions need to record:
- Actor.
- Source state.
- Target state.
- Trigger or command.
- Timestamp.
- Correlation ID.
- Guard outcome or rejection reason.
- Workflow definition version.

Do not log secrets or full sensitive payloads unnecessarily.

## 21. Observing and operating state machines

A workflow can be long-lived and run across multiple workers. Operators need to know which instances are waiting, failing, or stuck.

### 21.1. State dashboard

A dashboard can aggregate instance counts by state:

| State | Instance count |
| --- | ---: |
| RUNNING | 120 |
| WAITING_FOR_PAYMENT | 43 |
| RETRY_WAIT | 8 |
| COMPLETED | 980 |
| FAILED | 12 |

These numbers are illustrative. Dashboards need filters by workflow version, tenant, time range, and error type.

### 21.2. State duration

Time spent in a state helps detect stuck processes. For example, WAITING_FOR_PAYMENT exceeding 30 minutes may require an alert or timeout.

### 21.3. Transition metrics

Metrics to measure include:
- Transition count.
- Guard false rate.
- Rejected transitions.
- Retry count.
- Action duration.
- Error rate.
- Number of instances stuck in a state too long.

### 21.4. Correlation and trace

Each workflow instance should have a correlation ID to link logs, traces, events, and actions. Transition records should indicate the before/after states and the event that caused the change.

### 21.5. Stuck workflow

An instance can get stuck due to a lost timer, an event that never arrives, or an infinitely running action. Operational tooling needs to detect:
- Missing heartbeat.
- Expired timers.
- Pending actions taking too long.
- States with no viable outgoing transitions.
- Events sitting in a dead-letter queue.

### 21.6. Manual repair

Operational actions can be provided to retry, resume, or move an instance to manual handling. These operations must enforce authorization, require a reason, produce an audit record, and check invariants. Arbitrary state edits that bypass transition contracts should not be permitted.

## 22. Testing states and transitions

State machines can be tested with unit tests, model-based tests, property-based tests, and integration tests.

### 22.1. Transition test

Each transition needs tests for:
- Correct source state.
- Correct trigger.
- Guard true.
- Guard false.
- Target state.
- Correct action invocation.
- Context updates.
- Entry/exit action ordering.

### 22.2. Invalid transition test

Test events not permitted in the current state:
- Events with no matching transition.
- Transitions with guard false.
- Non-existent target state.
- Unauthorized actor.
- Events belonging to another instance.

### 22.3. State invariant test

After every transition, verify global and state invariants, including when actions fail or transactions roll back.

### 22.4. Path coverage

Important paths can be tested:
- Happy path.
- Rejection path.
- Cancellation path.
- Timeout path.
- Retry path.
- Permanent failure path.
- Compensation path.

Exhausting every possible event sequence is not always necessary, as the number of paths can grow rapidly.

### 22.5. Model-based testing

Create a simple reference model and generate event sequences. Compare the runtime state machine against the model to find discrepancies.

### 22.6. Property-based testing

Randomly generate valid and invalid events and contexts, then check invariants such as:
- Final states never revert to active states on their own.
- No transition leads to an undeclared state.
- Payments cannot be recorded twice.
- The PAID state always has a payment reference.
- Instance version increments properly after commit.

### 22.7. Time-based testing

Use a fake clock to test timeouts, deadlines, and retry backoffs. Verify that stale timers do not trigger transitions after the state has already changed.

### 22.8. Concurrency testing

Dispatch two concurrent events to the same instance and verify that only one valid transition commits, or that both are processed in the specified order.

### 22.9. Persistence recovery test

Stop the runtime mid-step, restart it, and verify the instance resumes with the right state, context, timers, and retry metadata.

## 23. Complete DSL example: order approval workflow

Suppose we need to build an order approval workflow with validation, approval, payment, and cancellation.

~~~text
workflow orderApproval(order: Order) version 1 {
  context {
    reviewerId: UserId?
    paymentId: PaymentId?
    rejectionReason: String?
    retryCount: Integer = 0
  }

  initial state DRAFT

  state SUBMITTED
  state UNDER_REVIEW
  state APPROVED
  state WAITING_FOR_PAYMENT
  state PAID
  state REJECTED
  state CANCELLED
  state PAYMENT_FAILED

  final state PAID
  final state REJECTED
  final state CANCELLED

  invariant order.total >= 0
  invariant state == PAID implies paymentId != null

  transition DRAFT -> SUBMITTED
    on submit
    when order.items.count() > 0
    do recordSubmission(order.id)

  transition SUBMITTED -> UNDER_REVIEW
    on reviewStarted
    when currentActor.hasRole("REVIEWER")
    do assignReviewer(currentActor.id)

  transition UNDER_REVIEW -> APPROVED
    on reviewCompleted
    when event.decision == APPROVE
    do recordReviewer(event.reviewerId)

  transition UNDER_REVIEW -> REJECTED
    on reviewCompleted
    when event.decision == REJECT
    do saveRejectionReason(event.reason)

  transition APPROVED -> WAITING_FOR_PAYMENT
    on paymentRequested
    do createPaymentRequest(order.id, order.total)

  transition WAITING_FOR_PAYMENT -> PAID
    on payment.accepted
    when event.orderId == order.id
      and event.amount == order.total
    do setPaymentId(event.paymentId)

  transition WAITING_FOR_PAYMENT -> PAYMENT_FAILED
    on payment.declined
    do recordPaymentFailure(event.reason)

  transition DRAFT -> CANCELLED
    on cancel

  transition SUBMITTED -> CANCELLED
    on cancel

  transition APPROVED -> CANCELLED
    on cancel
}
~~~

This is an illustrative syntax example. A concrete DSL may require declaring events, context, actions, and security policies in separate sections.

### 23.1. Success flow

~~~text
DRAFT
  |
  | submit
  v
SUBMITTED
  |
  | reviewStarted
  v
UNDER_REVIEW
  |
  | reviewCompleted(decision = APPROVE)
  v
APPROVED
  |
  | paymentRequested
  v
WAITING_FOR_PAYMENT
  |
  | payment.accepted
  v
PAID
~~~

### 23.2. Rejection flow

If the reviewer submits a REJECT decision, the transition moves from UNDER_REVIEW to REJECTED. The workflow records the reason and ends in a final state.

### 23.3. Payment failure flow

If `payment.declined` arrives, the workflow transitions to PAYMENT_FAILED. From here, retry transitions or prompts for the user to choose another method can be added. If retries are permitted, PAYMENT_FAILED might not be a final state.

### 23.4. Guard checks

If a `payment.accepted` event has a different `orderId` or an amount not equal to `order.total`, the guard evaluates to false. The runtime must determine whether the event is rejected, sent to an unmatched-event queue, or logged as a security/business diagnostic.

### 23.5. Idempotency

If `payment.accepted` is delivered twice, the second delivery arrives when the state is already PAID. The runtime must not record the payment or emit `OrderPaid` a second time. Event ID, payment ID, and state guards can be used to deduplicate.

### 23.6. Transition history

An execution can record:

| Sequence | From | Event | To |
| ---: | --- | --- | --- |
| 1 | DRAFT | submit | SUBMITTED |
| 2 | SUBMITTED | reviewStarted | UNDER_REVIEW |
| 3 | UNDER_REVIEW | reviewCompleted | APPROVED |
| 4 | APPROVED | paymentRequested | WAITING_FOR_PAYMENT |
| 5 | WAITING_FOR_PAYMENT | payment.accepted | PAID |

The history should include timestamp, actor, definition version, and correlation ID.

## 24. Designing transition semantics in a DSL

A DSL needs to specify exactly how the runtime processes transitions so workflow authors can predict outcomes.

### 24.1. Event dispatch

Specify whether events are sent to:
- A specific instance.
- All subscribed instances.
- An aggregate or business key.
- A workflow type.

Events should not be broadcast arbitrarily if payloads could mutate multiple instances.

### 24.2. Candidate selection

The runtime finds transitions matching the source state and trigger, then evaluates guards against the context and event payload.

### 24.3. Ambiguity

If multiple transitions are simultaneously valid, the DSL can:
- Report a static configuration error if detectable.
- Use priorities.
- Allow parallel transitions.
- Reject the event at runtime.

The rule must be deterministic and provide diagnostics.

### 24.4. Atomicity

Define when state and context are committed. If an action fails, the runtime rolls back, retries, or transitions to error handling according to policy.

### 24.5. Re-entrant events

Are events emitted during a transition processed immediately or queued? Queuing is usually easier to control because it avoids nested transitions altering state mid-step.

### 24.6. Final state

Specify whether final states accept further events, whether reopening is permitted, and how long workflow instances are retained.

### 24.7. Undefined behavior

Cases like unmatched events, guard errors, or action timeouts should never result in implicit undefined behavior. Every case needs a defined outcome, diagnostic, and recovery policy.

## 25. Common design mistakes

**Using a status field instead of a state machine.** A status string can be updated arbitrarily and create invalid transitions. Declare a transition graph and enforce it at runtime.

**Declaring states without a clear initial state.** Instances may start in an undefined state. Specify a single initial state or deterministic initialization rule.

**Not distinguishing final success from final failure.** Reporting cannot distinguish business completion from rejection or cancellation. Model final outcomes as needed.

**Putting side effects in guards.** Guards may be evaluated multiple times and mutate the system. Keep guards pure and move side effects into actions.

**Multiple matching transitions.** Outcomes depend on deployment or declaration order. Ensure guards are mutually exclusive or define priorities.

**Not handling duplicate events.** Message redelivery can repeat side effects. Use idempotency keys, event IDs, and state validation.

**Not checking out-of-order events.** Stale events can move an instance into an invalid state. Use versions, sequences, or transition guards.

**External actions without timeouts.** Workflows can remain RUNNING indefinitely. Define timeouts, retries, and reconciliation.

**Confusing cancellation with compensation.** Stopping a workflow does not automatically undo past side effects. Model business compensation explicitly.

**Not persisting state durably.** Runtime restarts can lose instances or re-run actions. Persist checkpoints, contexts, and timers.

**Changing definitions while instances are running without migration.** Instances may reference states or context fields that no longer exist. Version workflows and define migration policies.

**Allowing direct state edits from clients.** Users can bypass transitions and invariants. Send commands/events and let the runtime validate them.

**Not testing concurrency.** Two concurrent events can both pass guards and conflict at commit time. Use versioning or serialization and test races.

## 26. Process for building states and transitions for a workflow DSL

Implementation can follow this sequence:

### Step 1: Model the business lifecycle

List meaningful stages, start conditions, completion conditions, and rejection, cancellation, or error branches.

### Step 2: Separate state from data

Put only modes that affect control flow into states. Values like attempt counts, payment codes, and error reasons belong in the context.

### Step 3: Define events and commands

Name events after things that happened, and commands after requests to execute. Define payloads and correlation keys.

### Step 4: Declare the transition graph

For each transition, define source, trigger, guard, target, and action. Explicitly define final states and internal transitions.

### Step 5: Define guard/action semantics

Guards should be pure. Actions need timeouts, retries, idempotency, and error policies. Define entry/exit behavior and commit order.

### Step 6: Define concurrency

Specify event ordering, optimistic versioning, parallel regions, joins, and cancellation propagation.

### Step 7: Design persistence and recovery

Persist instance state, context, timers, definition version, and transition history. Define how instances resume after restart.

### Step 8: Design versioning and migration

Version definitions and event schemas. Create state/context mappings if running instances need to be migrated.

### Step 9: Add security and observability

Check actor permissions, audit transitions, correlate logs, track state durations, and alert on stuck instances.

### Step 10: Test the model and runtime

Test individual transitions, invalid events, invariants, timeouts, retries, duplicates, concurrency, recovery, and end-to-end workflows.

## 27. Conclusion

State describes the current stage of a workflow or business object; transitions specify how the system moves from one state to another when receiving an event and satisfying a guard. State machines provide a clear model for initial states, final states, events, guards, actions, and transitions. A workflow DSL can extend that model with entry/exit actions, hierarchical states, parallel regions, timers, retries, compensation, and sub-workflows.

A reliable runtime must handle duplicate and out-of-order events, protect invariants, commit state and context consistently, persist instances durably, and recover after restarts. Definitions and events need versioning so long-running workflows continue working as the language evolves. Security, auditing, observability, and concurrency testing are also essential parts of the state model.

Model the phases that genuinely change behavior as states, express conditions with pure guards, and place side effects into actions with clear recovery policies. When the transition graph and runtime semantics are transparently defined, workflows become predictable, testable, operable, and extensible.
