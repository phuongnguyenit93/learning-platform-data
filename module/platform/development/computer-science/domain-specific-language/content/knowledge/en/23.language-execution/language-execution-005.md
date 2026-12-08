# State Management During DSL Execution

## Learning Objectives

After this lesson, learners can:

- Explain state during the execution of a DSL and distinguish it from syntax, static models, and input data.
- Identify kinds of state: local variables, execution context, session state, workflow state, and persistent state.
- Design the scope, lifetime, and ownership of state.
- Distinguish mutable and immutable state, as well as how state transitions are organized.
- Manage state across multiple executions, transactions, persistence, and recovery.
- Handle state under concurrency, errors, retries, or suspension.
- Design tracing, access control, and protection of state data.
- Build a DSL runtime with deterministic, testable, and operable behavior.

## 1. What is State in DSL Execution?

A DSL program describes rules, computations, queries, or processes. When the runtime executes that program, it must remember the information currently in effect at the present moment. That collection of information is called **state**.

For example, a DSL describing an approval workflow:

~~~text
workflow "purchase_approval" {
    state = "SUBMITTED"

    when amount <= 1000000:
        state = "APPROVED"

    when amount > 1000000:
        state = "WAITING_MANAGER"
}
~~~

At runtime, the runtime needs to know the value of `amount`, the workflow's current state, the requester, and variables created in each branch. When a condition is true, the state can be updated to reflect the next step.

State management is the set of mechanisms the runtime uses to:

- Initialize state.
- Determine where and how long a value is valid.
- Read and update values during execution.
- Control which components are permitted to change state.
- Persist state for reuse in later executions.
- Synchronize state when multiple tasks operate concurrently.
- Recover state on errors or system restarts.
- Record change history for auditing and tracing.

State is not just variables. It can include input data, local variables, intermediate results, session state, workflow state, transaction info, retry counters, and runtime metadata.

## 2. Why Does a DSL Runtime Need State Management?

A DSL that only evaluates pure expressions may not need mutable state. For example, the expression:

~~~text
subtotal = quantity * unitPrice
~~~

can be computed from inputs without remembering previous runs. However, many DSLs describe long-running processes, rules with side effects, user interactions, or external system integrations. Those programs require state.

Typical scenarios:

- **Business rules:** recording validation outcomes, application counts, or processing status.
- **Workflows:** storing the current step, assignee, and collected data.
- **Interactive queries:** holding filters, pagination, or cursors across multiple requests.
- **Simulations:** storing positions, energy, time, and object states.
- **Device control:** storing sensor state, operating mode, and event history.
- **Templates:** holding context variables and computed values while rendering content.
- **User sessions:** storing selections or temporary data during a session.

If state is not managed explicitly, the runtime may suffer bugs such as variables from a prior run leaking into the next run, two sessions overwriting each other's data, lost updates, retries executing side effects twice, or recovering a process into an inconsistent state.

## 3. Distinguishing Model, Input, and Runtime State

Three kinds of information often appear together yet play different roles.

| Information Kind | Meaning | Example |
|---|---|---|
| DSL model | Described program structure | Rule, workflow, expression, action |
| Input data | Data supplied for a single run | `order`, `customer`, `amount` |
| Runtime state | Information created or changed during the run | `currentStep`, `retryCount`, `approvalStatus` |

For instance, the workflow model specifies that a process has steps `SUBMITTED` and `APPROVED`. Input data contains an order with `amount` equal to 500000. Runtime state indicates whether this specific workflow instance has been approved or is still waiting.

State from a single run should not be written into the shared DSL model used across all runs. Doing so would cause two requests running the same workflow to interfere with each other.

### 3.1. Models Are Typically Immutable at Runtime

A common design compiles or normalizes the DSL model into a shared artifact, then creates a separate execution context for each run. The model describes logic; the context holds the data and state of the execution.

~~~text
             DSL source
                 |
                 v
          Compiled DSL model
                 |
          +------+------+
          |             |
          v             v
      Run A           Run B
    Context A       Context B
    State A         State B
~~~

This separation lets the runtime reuse the compiled model while isolating data for each run.

### 3.2. Inputs Can Become State

Initial inputs can be copied or referenced into the execution context. If the DSL allows mutating input data, it must be defined whether those changes exist only for that run or must be written back to the owning system.

One should not assume by default that reassigning a variable in the DSL updates a database or external object. External write behavior should be expressed through actions or APIs with explicit contracts.

## 4. Common State Scopes

State should be partitioned by scope and lifetime. Each category has different creation timing, ownership, and release timing.

### 4.1. Expression State

These are intermediate values while evaluating an expression:

~~~text
total = quantity * unitPrice + shippingFee
~~~

The runtime can store the result of `quantity * unitPrice` in a stack frame or temporary memory. Values typically need to exist only during expression evaluation.

### 4.2. Local State

Local variables are created inside a block or function:

~~~text
function calculateDiscount(order):
    let rate = 5%
    let discount = order.total * rate
    return discount
~~~

`rate` and `discount` are scoped to the function invocation. When the function finishes, the runtime can reclaim their storage if no closures or other mechanisms retain them.

### 4.3. Execution State

Execution state exists throughout a single DSL run. It may contain validated inputs, run-global variables, results of prior steps, executed actions, errors and diagnostic info, and cancellation or timeout state.

When the run ends, the state can be released or stored as an outcome.

### 4.4. Session State

Session state persists across multiple interactions within the same session:

~~~text
session.cart.items
session.currentPage
session.lastSearch
~~~

The runtime needs to define how sessions are created and expire, what data is kept, who can access it, and how to handle users opening multiple sessions.

### 4.5. Workflow State

Workflow state can live for hours, days, or longer. It usually needs durable persistence so it can resume after the runtime stops.

~~~text
workflowInstance {
    id = "WF-2048"
    currentState = "WAITING_MANAGER"
    assignedTo = "manager-17"
    retryCount = 1
}
~~~

### 4.6. Global Runtime State

Some data is shared across many runs, such as function registries, schema caches, or system configuration. This is runtime-scoped or process-scoped state.

User-specific or workflow-specific data should not be placed in global mutable state. Global state can be accessed simultaneously by many threads and is hard to isolate.

### 4.7. Lifecycle Summary Table

| Scope | Begins | Ends | Example |
|---|---|---|---|
| Expression | When evaluating expression | When evaluation finishes | Intermediate value |
| Block/function | On block entry or call | On block exit or return | Local variables |
| Execution | When starting a run | When completed or cancelled | Rule context |
| Session | When session opens | When closed or expired | Temporary cart |
| Workflow | When instance created | When finished or archived | Approval status |
| Runtime/process | When runtime starts | When runtime stops | Schema cache |

## 5. Execution Context

The execution context is the object or structure holding the information needed to execute a DSL program in a single run.

Conceptual example:

~~~text
ExecutionContext {
    executionId
    model
    input
    variables
    currentScope
    currentStep
    stateStore
    permissions
    deadline
    diagnostics
}
~~~

Not every runtime needs all of the fields above. What matters is clearly defining which data belongs in the context and which belongs to external services.

### 5.1. Execution ID

Each run should have a unique identifier to correlate logs, metrics, state, and side effects. When a workflow is retried or resumed, it must be defined whether that is the same execution or a new attempt belonging to the same workflow instance.

### 5.2. Model and Input

Models are usually shared immutably. Inputs can be snapshots or references to external data. If inputs change during execution, the runtime needs a consistency policy: use the initial snapshot, re-read fresh data every time, or check versions.

### 5.3. Variable Environment

The variable environment maps variable names or symbols to current values. Example:

~~~text
variables = {
    "amount": 750000,
    "approved": false,
    "retryCount": 0
}
~~~

In a real implementation, symbol IDs can be used instead of string names to avoid name collisions and speed up lookups.

### 5.4. Scope Stack

When entering a block or function, the runtime can push a new scope frame onto the stack. Upon exiting the block, the frame is popped.

~~~text
Global scope
    |
    +-- Workflow scope
            |
            +-- Function scope
                    |
                    +-- Block scope
~~~

Variable lookup usually starts in the innermost scope and walks outward following lexical scope rules. When the block ends, local variables are no longer accessible unless captured by a closure or stored in state with a longer lifetime.

### 5.5. Context Should Not Be an Arbitrary Data Bag

A context storing everything as an untyped map is easy to extend but makes checking access rights, types, and lifetimes difficult. Inputs, variables, workflow state, service capabilities, and diagnostics should be clearly grouped. For important data, use schemas or typed structures.

## 6. Variable Scope and Variable Lifetime

Scope determines where a variable name can be accessed. Lifetime determines how long the value lives. The two concepts are related but not identical.

### 6.1. Lexical Scope

In lexical scope, variable visibility is determined by source code structure:

~~~text
let status = "NEW"

if order.total > 100000:
    let message = "High value"
    log(message)

log(status)
~~~

`message` exists only inside the `if` block, while `status` can be used in the remainder of its enclosing scope.

### 6.2. Shadowing

A DSL may allow declaring a local variable with the same name as an outer variable:

~~~text
let status = "NEW"

if urgent:
    let status = "PRIORITY"
    process(status)

log(status)
~~~

If shadowing is supported, `status` inside the block is a different variable from `status` outside. The runtime must use symbols or scope frames to distinguish them.

A DSL can also forbid shadowing to reduce confusion. Whichever approach is chosen, the rules must be consistent across parser, semantic analysis, and runtime.

### 6.3. Captured Variables in Closures

A function or lambda can use variables from an outer scope:

~~~text
let threshold = 100
let predicate = item => item.total > threshold
~~~

If `predicate` is stored to be called after the original block ends, the runtime needs to retain `threshold` via a capture mechanism. Capture can be by value or by reference depending on DSL semantics.

### 6.4. Stack Frames

Each function call typically creates a stack frame holding parameters, local variables, and return info. When the function ends, the frame is reclaimed. Recursion creates multiple independent frames.

If the DSL supports pausing and resuming workflows, ordinary stack frames alone cannot be relied on because the stack may have been freed. The runtime needs to serialize a continuation or save sufficient state to reconstruct the resumption point.

## 7. Mutable and Immutable State

Mutable state can change after creation. Immutable state does not change; an update creates a new value.

### 7.1. Mutable State

Example:

~~~text
counter = 0
counter = counter + 1
counter = counter + 1
~~~

The runtime updates the same storage location. Mutable state is convenient for sequential algorithms but needs control when multiple tasks access it concurrently.

### 7.2. Immutable State

Example:

~~~text
state1 = { count: 0 }
state2 = state1 with { count: 1 }
state3 = state2 with { count: 2 }
~~~

Each version is a new value. Previous versions can be retained for auditing, undo, or comparison.

### 7.3. Comparison

| Criterion | Mutable | Immutable |
|---|---|---|
| Update | Mutates current object | Creates new version |
| Memory | Can save memory via in-place edits | May require allocations, though structural sharing can help |
| Concurrency | Requires synchronization or isolation | Easier to share safely |
| History | Must record changes manually | Can retain multiple versions |
| Debugging | Hard to know when values changed without logs | Easy to compare snapshots |
| Runtime integration | Fits imperative APIs | Fits reducers and event-based models |

### 7.4. Choosing the Right Model

There is no need to make the entire DSL immutable if the runtime or integrated systems rely on mutable objects. However, long-lived state or state shared across tasks often benefits from immutable snapshots or updates routed through a controlled API.

A hybrid approach uses mutable local variables within an execution frame, while all workflow state changes go through a state transition API.

## 8. State Transitions and State Machines

A state transition changes a state from its current value to the next value. A state machine defines the states and permitted transitions.

For example, an order has the states:

~~~text
NEW -> SUBMITTED -> APPROVED -> SHIPPED -> COMPLETED
                  |
                  +-> REJECTED
~~~

Not every transition is valid. An order that is already `SHIPPED` might not be allowed to revert to `NEW`.

### 8.1. Declaring States

A DSL can declare:

~~~text
state OrderStatus {
    NEW
    SUBMITTED
    APPROVED
    REJECTED
    SHIPPED
    COMPLETED
}
~~~

### 8.2. Declaring Transitions

~~~text
transition SUBMITTED -> APPROVED
    when manager.approves

transition SUBMITTED -> REJECTED
    when manager.rejects

transition APPROVED -> SHIPPED
    when payment.isConfirmed
~~~

The runtime checks the current state and conditions before applying a transition.

### 8.3. Guards

A guard is a condition that must hold before transitioning state:

~~~text
transition APPROVED -> SHIPPED
    guard payment.status == "PAID"
~~~

Guards should be evaluated in a context consistent with the update operation. If payment status can change between check time and write time, a transaction or version check mechanism is needed.

### 8.4. Entry and Exit Actions

A state machine can support actions upon entering or leaving a state:

~~~text
state APPROVED {
    onEnter:
        notifyWarehouse(order)
}
~~~

These actions have side effects. The runtime needs to define whether `onEnter` can re-execute when a transition fails or retries.

### 8.5. Atomic Transitions

Checking guards, changing state, and recording related events should be handled as an atomic operation if the system requires it. If only part updates, the workflow can fall into an inconsistent state.

## 9. State Store and State Access API

The runtime can provide a State Store for reading and updating state. Access should go through an API with a clear contract.

Conceptual example:

~~~text
stateStore.read(executionId, key)
stateStore.write(executionId, key, value)
stateStore.compareAndSet(executionId, key, expectedVersion, value)
stateStore.appendEvent(executionId, event)
~~~

### 9.1. Reading State

Reading state requires defining data scope, access rights, the version or snapshot read, behavior when a key does not exist, and the returned data type.

If a key does not exist, the runtime can return `Optional`, a default value, or an error. Backends should not handle this inconsistently.

### 9.2. Writing State

Writing state requires defining whether writing that key is permitted, whether the value matches type and schema, whether transitions need validation, whether writes apply immediately or only on commit, and whether change history must be recorded.

### 9.3. Compare-and-Set

Compare-and-set (CAS) updates only if the current version still equals the version the caller read. This prevents overwriting newer updates.

~~~text
read state version 7
compute next state
compareAndSet(expectedVersion = 7, newState)
~~~

If another task updated to version 8, the CAS operation fails and the caller must re-read, recompute, or report a conflict.

### 9.4. Separating State Logic from Storage

The DSL should describe the meaning of state. The runtime or adapter decides whether to store it in memory, a database, a distributed store, or an event log. Separating these two layers lets the same DSL run across multiple environments.

## 10. Ephemeral State and Persistent State

Ephemeral state exists only in memory or during a single run. Persistent state is saved to survive across runs or restarts.

### 10.1. Ephemeral State

Examples include intermediate expression values, local variables, counters within a computation, and short-lived caches for a single execution. When the execution ends, the runtime can release this data.

### 10.2. Persistent State

Examples include workflow instance state, approval history, checkpoint results, cursors for long-running processes, and session data needing recovery after reconnection.

Persistent state requires schemas, versions, retention policies, and access control mechanisms.

### 10.3. Snapshots

A snapshot stores all or part of the state at a point in time:

~~~text
WorkflowSnapshot {
    instanceId = "WF-2048"
    version = 12
    currentState = "WAITING_MANAGER"
    variables = {
        amount = 750000
        retryCount = 1
    }
}
~~~

Snapshots allow fast recovery without replaying the entire history. However, snapshots must be recorded consistently with the corresponding version and events.

### 10.4. Event Logs

Instead of storing only current state, a system can record events:

~~~text
OrderSubmitted
ManagerAssigned
ManagerApproved
PaymentConfirmed
OrderShipped
~~~

Current state is derived by applying events in order. This is the foundational idea of event sourcing.

### 10.5. Snapshots Combined with Event Logs

To avoid replaying too many events, a system can persist periodic snapshots and replay only events after the snapshot.

~~~text
Event 1 -> Event 2 -> Event 3 -> Event 4 -> Event 5
                         |
                         v
                    Snapshot 3
                         |
                         +-> Replay Event 4, Event 5
~~~

### 10.6. Choosing a Storage Approach

| Need | Suitable Storage Approach |
|---|---|
| Temporary values within one run | Memory |
| Resumable workflows | Database or durable state store |
| Complete audit of every change | Event log |
| Fast recovery of large state | Snapshot combined with event log |
| Caching computed results | Cache with TTL and invalidation |

## 11. Transactions and Consistency

A DSL operation can read multiple values, check conditions, and update multiple pieces of state. If an error occurs midway, the system needs to decide whether to retain partial updates or roll back.

### 11.1. Transactions

A transaction groups a set of operations into one unit:

~~~text
transaction:
    accountA.balance = accountA.balance - amount
    accountB.balance = accountB.balance + amount
    transfer.status = "COMPLETED"
~~~

If an update fails, the transaction can roll back all changes so balance is not broken.

### 11.2. Atomicity

Atomicity means the transaction is treated as completing entirely or not completing at all. With a transaction-capable state store, the runtime can persist multiple changes in a single commit.

### 11.3. Consistency

Consistency requires system invariants to remain true after a transaction. For instance, the total balance in an internal transfer must be conserved according to business rules.

### 11.4. Isolation

Isolation determines how concurrent transactions observe each other's changes. If two executions both read a balance of 100 and each subtracts 80, both might think the operation is valid without isolation or version checking.

### 11.5. Durability

Durability ensures committed data survives crashes per the storage guarantees.

### 11.6. Transaction Boundaries in a DSL

Not every DSL needs transaction syntax. The runtime can provide transaction boundaries at the action or workflow-step level. What matters is that designers know precisely which parts commit together.

## 12. Side Effects and Interactions with External Systems

A database transaction cannot automatically roll back an already sent email or an HTTP request that has reached another system.

Example:

~~~text
transaction:
    order.status = "APPROVED"
    sendEmail(customer.email, "Order approved")
~~~

If the database commit fails after the email was sent, the recipient may still receive the email even though the order was not updated.

### 12.1. Outbox Pattern

A common approach is writing state and the message to send inside the same transaction:

~~~text
transaction:
    order.status = "APPROVED"
    outbox.append(OrderApproved(order.id))
~~~

A separate worker reads the outbox and sends the notification. If sending fails, it can retry per policy. This avoids having committed state with a lost message.

### 12.2. Idempotency Keys

When retrying an action, the runtime can send the same idempotency key so the target system recognizes it as the same logical request. The target system needs to support this and store the corresponding result.

### 12.3. Sagas and Compensating Actions

For workflows spanning multiple services, a single distributed transaction cannot be kept open for long periods. A saga splits the process into steps with individual commits and **compensating actions** when a later step fails.

Example:
1. Reserve inventory.
2. Capture payment.
3. Create shipment.

If creating the shipment fails, the system can refund payment and release the inventory reservation. This is business compensation, not a physical rollback of every system.

### 12.4. Distinguishing Retry and Compensation

Retry re-attempts the same action when an error is likely transient. Compensation executes a different action to bring the system back to an acceptable business state. Confusing the two mechanisms can cause duplicate side effects or data loss.

## 13. Concurrent Execution and State Isolation

A runtime can process multiple executions simultaneously. If they share mutable state, access must be controlled.

### 13.1. Race Conditions

A race condition occurs when the result depends on the interleaving order of concurrent operations.

Example:

~~~text
current = state.counter
state.counter = current + 1
~~~

Two tasks can both read `counter = 4`, compute `5`, and write `5`. The final result is `5` instead of `6`. This is a lost update.

### 13.2. Locks

A mutex or lock can protect a read-update region:

~~~text
lock(state.counter):
    state.counter = state.counter + 1
~~~

Locks serialize access but can reduce throughput or cause deadlocks if lock acquisition order is inconsistent.

### 13.3. Atomic Operations

If only incrementing a counter is needed, an atomic increment may be more suitable than a separate read and write. APIs should supply atomic operations for common updates.

### 13.4. Optimistic Concurrency

Optimistic concurrency lets multiple executions compute concurrently, but checks versions on commit. If state has changed, an execution must retry or report a conflict.

### 13.5. Per-Execution Isolation

A safe approach is giving each execution its own context. Shared data is accessed only through a state store or service API. Global mutable variables should not hold request-specific data.

### 13.6. Actors or Mailboxes

For stateful workflows or entities, an actor model can ensure each instance processes messages sequentially. Messages are queued, and only one handler mutates an instance's state at a time.

### 13.7. Immutable State and Concurrency

Immutable snapshots can be read concurrently by many tasks. On update, the runtime creates a new version and uses CAS or a transaction to publish the new version. This reduces the risk of a task seeing a partially mutated object.

## 14. Pausing, Resuming, and Recovering Execution

Workflow DSLs often need to pause to wait for approvals, events, or future timestamps. The runtime must persist enough information to resume at the exact position.

### 14.1. Checkpoints

A checkpoint is a point where execution state is saved:

~~~text
Checkpoint {
    workflowInstanceId
    modelVersion
    currentStep
    variables
    pendingActions
    stateVersion
}
~~~

On resume, the runtime loads the checkpoint, checks the model version, and continues from `currentStep`.

### 14.2. Continuations

A continuation describes the remaining work after a suspension point. An interpreter can store a program counter and required frames, or compile the workflow into explicit steps for easier serialization.

Not every host language's stack frames can be serialized. Therefore, workflow runtimes usually design dedicated continuation state rather than trying to persist raw call stacks.

### 14.3. Model Versions

If DSL source changes while a workflow instance is paused, the runtime needs to know whether the instance continues on the old model version or migrates to the new version.

Options:
- Retain the compiled artifact of the old version until the instance finishes.
- Migrate state using a controlled migration.
- Cancel or require manual handling if migration is unsafe.

Old state should not be silently executed against a new model if variable structures or step meanings have changed.

### 14.4. Crash Recovery

After the runtime restarts, it can:
1. Find unfinished workflow instances.
2. Read the latest snapshot.
3. Replay events after the snapshot if using an event log.
4. Check pending actions or outbox status.
5. Restore the execution context.
6. Resume from the checkpoint or transition to an error state requiring intervention.

### 14.5. Exactly-Once and Distributed Reality

In distributed systems, guaranteeing an action runs exactly once in all scenarios is difficult. Typically, runtimes use at-least-once delivery combined with idempotency, deduplication, and transactions to achieve safe business outcomes.

An action should not be claimed as exactly-once if the target system provides no corresponding mechanism.

## 15. Handling Errors and Inconsistent State

When execution fails, the runtime needs to decide whether state is retained, rolled back, or transitioned to an error state.

### 15.1. Error Classification

- Input error: invalid data.
- DSL error: invalid reference, type, or structure.
- Execution error: failed operation or action.
- Infrastructure error: database, network, or service unavailable.
- Contention error: version conflict or lock timeout.
- System error: process crash or resource exhaustion.

Each error kind may require a different retry and recovery policy.

### 15.2. Error State

A workflow can have statuses `FAILED`, `CANCELLED`, or `COMPENSATING`. A single boolean flag should not be used if the system needs to distinguish causes and recovery steps.

~~~text
WorkflowState {
    status = "FAILED"
    failedStep = "CHARGE_PAYMENT"
    errorCode = "PAYMENT_TIMEOUT"
    retryCount = 2
    lastUpdatedAt = timestamp
}
~~~

### 15.3. Retry Policy

A retry policy can specify which error types are retryable, maximum attempts, wait intervals between attempts, linear or exponential backoff, jitter to prevent many tasks from retrying simultaneously, and stopping conditions or escalation to manual review.

Example:

~~~text
retry {
    maxAttempts = 4
    initialDelay = 2 seconds
    backoff = exponential
    retryOn = [TIMEOUT, TEMPORARY_UNAVAILABLE]
}
~~~

Retrying is only safe when the action is idempotent or has deduplication.

### 15.4. Dead-Letter or Manual Intervention

After exhausting retries, a workflow can move to a dead-letter queue or a state requiring operator handling. The last error, attempt history, and data needed for investigation should be retained.

### 15.5. Do Not Hold Locks During Long Waits

If a workflow waits hours for a human approver, database transactions or locks should not be held open during the wait. Commit the waiting state, release resources, and open a new transaction when the next event arrives.

## 16. Determinism and Reproducibility

A DSL program is deterministic if the same model, inputs, and initial state produce the same behavior per the language contract.

### 16.1. Sources of Nondeterminism

- System clock.
- Random numbers.
- Changing external data.
- Concurrent message processing order.
- Undefined collection iteration order.
- Default locale or timezone.
- Mutable global state.

### 16.2. Injecting Clock and Random Source

Instead of letting the DSL call a global clock directly, the runtime can provide a `Clock` interface. During testing, use a mock clock with a fixed timestamp. A random source can also accept a seed for reproducibility.

~~~text
context.clock.now()
context.random.nextInt()
~~~

### 16.3. Snapshotting Inputs

If inputs are read from external systems at multiple points in time, the same run could observe different data. Snapshots can be captured or read versions recorded to reproduce results.

### 16.4. Execution Trace

A trace can record execution ID and model version, input reference or input hash, state transitions, received events, action start and end, duration and outcomes, errors and retries.

Traces must balance diagnosability and storage cost, while avoiding recording unnecessary sensitive data.

## 17. Access Permissions and State Protection

State can contain personal data, financial info, tokens, or business outcomes. The runtime must control who can read and modify each part.

### 17.1. Capability-Based Authorization

Instead of providing the entire context to every DSL function, the runtime can pass specific capabilities:

~~~text
capabilities = [
    ReadOrder,
    UpdateOrderStatus,
    SendNotification
]
~~~

A rule with only the `ReadOrder` capability cannot arbitrarily write order status.

### 17.2. Least Privilege

Each execution should have only the minimum permissions required. A DSL script should not be able to access all environment variables or the state store simply because the runtime holds them.

### 17.3. Tenant Isolation

In multi-tenant systems, every state key or query must be bound to a tenant. Do not rely on the DSL passing the right tenant ID; the runtime must enforce authorization at the data access layer.

### 17.4. Secret State

Secrets such as access tokens should not be placed in ordinary DSL variables if the script does not need them. If needed, use secret references or capabilities for scoped access.

### 17.5. Logs and Sensitive Data

Do not log the entire state by default. Sensitive fields can be masked, hashed, or omitted. Audits must store enough info to explain actions while complying with data policies.

### 17.6. Resource Limits

State can grow unboundedly across loops or sessions. The runtime needs to cap state size, variable count and collection element count, stored event count, session lifetime, retry counts, and checkpoint size.

## 18. State Management in an Interpreter

Interpreters typically evaluate an AST or bytecode using an execution context. Each time an expression runs, it reads and updates the variable environment.

### 18.1. Environment

A simple environment can be a map:

~~~text
Environment {
    parent
    bindings
}
~~~

Variable lookup:

~~~text
function lookup(environment, symbol):
    if symbol exists in environment.bindings:
        return environment.bindings[symbol]
    if environment.parent exists:
        return lookup(environment.parent, symbol)
    raise UnknownVariable(symbol)
~~~

### 18.2. Variable Assignment

~~~text
function assign(environment, symbol, value):
    binding = resolveWritableBinding(environment, symbol)
    checkType(binding.type, value.type)
    binding.value = value
~~~

The assignment function must know which scope the binding belongs to and whether writing is allowed. If the variable is immutable or a read-only input, the runtime must reject the update.

### 18.3. Evaluation Stack

An interpreter can use a stack to hold intermediate values:

~~~text
PUSH order.quantity
PUSH order.unitPrice
MULTIPLY
STORE subtotal
~~~

This stack differs from workflow state. It only serves bytecode evaluation and generally does not need durable persistence.

### 18.4. External State Store

If the DSL supports persisting workflow state, the interpreter invokes the state store API rather than keeping everything in the environment. This enables durable persistence, transactions, and concurrency control.

### 18.5. Keeping the Interpreter Reentrant

An interpreter can be used concurrently for multiple executions if the model and shared lookup tables are immutable. All per-run mutable data must reside in a separate execution context or synchronized state store.

## 19. Designing a State API for a DSL

A DSL should provide syntax and APIs that clearly reflect the scope and effect of state operations.

### 19.1. Local Variables

~~~text
let subtotal = order.quantity * order.unitPrice
~~~

The variable exists only within the current scope.

### 19.2. Workflow State

~~~text
workflow.state.status = "WAITING_MANAGER"
workflow.state.retryCount = workflow.state.retryCount + 1
~~~

This API expresses data whose lifetime extends beyond local variables. The runtime can require transactions or valid transitions.

### 19.3. Typed State Reads

~~~text
let retryCount: Integer = state.get("retryCount", default = 0)
~~~

A good API should supply an expected type or schema to avoid untyped reads.

### 19.4. Updating via Transitions

~~~text
workflow.transition(to = "APPROVED", reason = "Manager accepted")
~~~

Instead of allowing arbitrary writes to `currentState`, a transition API can verify source state, guards, permissions, and record history.

### 19.5. Distinguishing Statements and Expressions

Reading state is typically a value-producing expression. Writing state is a side-effecting statement or action. This distinction helps the type checker and optimizer understand what can be recomputed or eliminated.

## 20. Observing and Operating State

State management does not stop when code runs. Operators need to know where an instance is, why it stopped, and how to intervene safely.

### 20.1. State Dashboard

An operations UI can display workflow instance ID, current state, pending step, last updated timestamp, responsible user or service, retry count, and latest error.

### 20.2. Audit Trail

The audit trail records who or which component changed state, what changed, when, and for what reason. For approval workflows, auditing may be a business or regulatory requirement.

### 20.3. Metrics

Useful metrics:

- Number of workflows in each state.
- Average time spent in a state.
- Retry counts.
- Failed transition rate.
- State update conflict count.
- State store size.
- Number of stuck or overdue executions.

### 20.4. Correlation ID

A workflow can invoke multiple services and emit many logs. A Correlation ID links events belonging to the same business process. Execution ID, workflow instance ID, and request ID can be distinct identifiers and should be clearly differentiated.

### 20.5. Manual Intervention

If operators can modify state directly, that operation needs clear permissions, reason and actor, invariant checks, an audit event, and rollback or compensation mechanisms if needed.

Arbitrary edits to critical state fields bypassing the state machine should not be permitted.

## 21. Common Design Pitfalls

### 21.1. Using Global Mutable State Across Executions

Runs can overwrite each other's data. Create per-execution contexts and share only components designed to be safe.

### 21.2. Failing to Distinguish Local Variables and Workflow State

Temporary variables can be lost when the runtime stops, whereas workflow state must be persisted. Specify separate lifetimes and storage.

### 21.3. Updating State Without Checking Transitions

A workflow could jump straight from `NEW` to `COMPLETED` even if mandatory steps never ran. Use state machines and guards to control transitions.

### 21.4. Non-Atomic Multi-Part State Writes

If one part of an update succeeds and another fails, state can become inconsistent. Define transaction boundaries and invariants.

### 21.5. Retrying Non-Idempotent Actions

Repeatedly transferring funds or sending emails can have severe consequences. Idempotency keys, deduplication, or compensation are needed.

### 21.6. Holding Locks While Waiting for Long-Running Events

Locks and transactions held too long cause system bottlenecks. Persist waiting state and release resources.

### 21.7. Not Versioning State

The model changes while old state is neither migrated nor version-identified, causing resume to misinterpret data.

### 21.8. Persisting the Entire Context Unfiltered

The context may contain secrets or large payloads. Serialize only fields needed for resumption and apply protection policies.

### 21.9. Missing Audits and Traces

When state changes unexpectedly, lacking history makes root-cause analysis difficult. Record transitions and appropriate correlation IDs.

### 21.10. Allowing State Writes Through Any API

If any arbitrary function can mutate state, the optimizer and DSL authors cannot easily predict side effects. Separate capabilities and classify read/write APIs.

## 22. Testing State Management

State tests must cover lifecycles, consistency, failures, and concurrency.

### 22.1. Scope Tests

- Local variables are inaccessible outside their block.
- Shadowing adheres to rules.
- Captured variables hold accurate values when closures execute later.
- Variables from execution A do not leak into execution B.

### 22.2. Transition Tests

- Valid transitions are applied.
- Invalid transitions are rejected.
- False guards do not alter state.
- Entry/exit actions run the exact expected number of times.
- Mid-transition errors do not leave state half-updated.

### 22.3. Persistence Tests

- Committed state survives restarts.
- Snapshots carry proper versions.
- Event replay reconstructs identical state.
- Migrations transform old state per rules.

### 22.4. Transaction Tests

- Commit persists all changes.
- Rollback leaves no partial updates.
- Conflicts are detected.
- Outbox events are written in the same transaction as related state.

### 22.5. Concurrency Tests

- Two executions updating a counter concurrently.
- Multiple messages arriving at the same workflow instance.
- CAS fails when version changes.
- Lock timeouts and deadlocks are handled.
- One tenant's state cannot be read by another tenant.

### 22.6. Retry and Recovery Tests

- Retries do not duplicate side effects.
- Exhausting retries transitions to the appropriate error state.
- Resuming from a checkpoint continues at the exact step.
- Crashes after commit but before acknowledgment do not cause duplicate processing.

### 22.7. Determinism Tests

With the same model, inputs, snapshot, and mock clock, results must be reproducible. If the runtime depends on external data, tests must mock or record that data.

### 22.8. Property-Based Testing

Random transition sequences can be generated to verify invariants, such as state always belonging to the declared state set, no unlisted transitions occurring, retry counts staying within limits, and an execution never committing two versions of current state simultaneously.

### 22.9. Load Testing

Measure throughput, latency, state size, conflict counts, and recovery time under many concurrent executions. A design correct at low load may encounter races or bottlenecks at high load.

## 23. Comprehensive Example: Order Approval Workflow

Consider the DSL:

~~~text
workflow "purchase_approval" {
    initialState = "SUBMITTED"

    state SUBMITTED
    state WAITING_MANAGER
    state APPROVED
    state REJECTED
    state COMPLETED

    on event Submit:
        set request.submittedAt = clock.now()
        transition to SUBMITTED

    in SUBMITTED:
        if request.amount <= 1000000:
            transition to APPROVED
        else:
            transition to WAITING_MANAGER

    in WAITING_MANAGER:
        wait for event ManagerDecision

        if event.approved:
            transition to APPROVED
        else:
            transition to REJECTED

    in APPROVED:
        transaction:
            reserveBudget(request.amount)
            createPurchaseOrder(request)
            transition to COMPLETED

    in REJECTED:
        notify(request.owner, "Request rejected")
}
~~~

### 23.1. Model and Instance State

The workflow model describes states and transitions. Each purchase request creates a workflow instance having:

~~~text
instanceId = "WF-2048"
currentState = "SUBMITTED"
variables = {
    requestId = "REQ-2048",
    amount = 750000,
    owner = "user-17"
}
version = 1
~~~

Two different requests share the same workflow model yet maintain separate state.

### 23.2. Creating and Updating State

Upon `Submit`, the runtime creates the instance and records the event. If `amount` does not exceed 1000000, the workflow transitions to `APPROVED`. If greater, it transitions to `WAITING_MANAGER`.

### 23.3. Waiting for Events

In `WAITING_MANAGER`, the workflow can suspend. The runtime saves a checkpoint, frees the worker, and waits for the `ManagerDecision` event. When the event arrives, the execution resumes with the latest state.

### 23.4. Transactions

In `APPROVED`, `reserveBudget` and `createPurchaseOrder` need a transaction boundary or an appropriate compensation process. If an external service cannot participate in the transaction, outbox or saga must be used.

### 23.5. Retries

If `createPurchaseOrder` times out, the runtime needs to know whether the request was already created in the target system. An idempotency key derived from the workflow instance and action ID prevents duplicate order creation.

### 23.6. Auditing

Each transition records previous and next states, triggering event, actor or service, timestamp, version, and reason or correlation ID.

Thus, operators can explain why a request moved from `WAITING_MANAGER` to `APPROVED`.

## 24. Process for Designing State Management for a DSL

When building a runtime, you can follow these steps:

1. List every state category the DSL needs: local, execution, session, workflow, and runtime.
2. Define scope, lifetime, and owner for each category.
3. Distinguish read-only data, mutable state, and immutable snapshots.
4. Design the execution context and scope stack.
5. Define state machines, transitions, and guards if processes exist.
6. Choose the state store and typed read/write APIs.
7. Identify transaction boundaries and invariants to protect.
8. Design concurrency control: isolation, locks, CAS, or actors.
9. Specify persistence, snapshots, event logs, checkpoints, and migrations.
10. Define retries, idempotency, compensation, and recovery.
11. Design access permissions, tenant isolation, and logging policies.
12. Add tracing, auditing, and metrics.
13. Write tests for scope, transitions, concurrency, crashes, and resumption.
14. Measure performance, state size, and recovery time on representative workloads.

## 25. Self-Check Exercises

### Exercise 1: State Classification

A workflow DSL has variables `total`, `currentStep`, `retryCount`, and `schemaCache`. Classify the appropriate scope and lifetime for each value. Explain why `schemaCache` should not contain workflow-specific data.

### Exercise 2: Execution Context

Propose an `ExecutionContext` structure for a single rule run. Distinguish model, inputs, local variables, diagnostics, and access permissions.

### Exercise 3: Scope and Shadowing

Given the DSL snippet:

~~~text
let status = "NEW"
if urgent:
    let status = "PRIORITY"
    process(status)
log(status)
~~~

If the DSL supports lexical scope and shadowing, which value does each call read? How must the runtime store the bindings?

### Exercise 4: State Transitions

An order has states `NEW`, `PAID`, `SHIPPED`, and `CANCELLED`. Propose valid transitions and a guard for transitioning to `SHIPPED`.

### Exercise 5: Mutable and Immutable

A workflow state is read concurrently by multiple workers. Compare in-place mutable updates with immutable snapshots plus CAS. List pros and cons.

### Exercise 6: Transactions

An action updates the balances of two accounts. Explain why the two writes must share a transaction and what could happen if only one write succeeds.

### Exercise 7: Retries and Idempotency

An action sending a payment request times out. The runtime does not know whether the payment system processed it. Design a safe retry strategy.

### Exercise 8: Checkpoint and Resume

A workflow waits hours for manager approval. Identify which state must be persisted, which resources must be released, and how to resume when the event arrives.

### Exercise 9: Concurrency

Two executions simultaneously increment a counter. Illustrate a lost update and propose at least two ways to prevent the bug.

### Exercise 10: Testing and Auditing

Create a test plan for an approval workflow covering transitions, persistence, retries, crash recovery, and audit trail. State key invariants to verify.

## Conclusion

State management is a core responsibility of a DSL runtime whenever programs must preserve data across multiple steps or interactions. Good design separates model, inputs, and runtime state; clearly defines scope, lifetime, and ownership; uses a dedicated execution context per run; and controls mutations through state transitions or typed APIs. For long-running processes, the runtime needs persistence, transactions, checkpoints, retries, and recovery. When multiple executions run concurrently, isolation and anti-lost-update mechanisms are required. State must also be protected via least privilege, tenant isolation, auditing, and resource limits. These rules keep DSL execution reliable, recoverable, and explainable even when workflows are complex or systems encounter failures.
